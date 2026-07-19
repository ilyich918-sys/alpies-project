import re

from author_control_panel import build_author_control_panel
from codex_brain import build_post_thesis_with_llm


def _clean_text(value):
    return " ".join((value or "").strip().split())


def _has_cyrillic(text):
    return any("а" <= char.lower() <= "я" or char.lower() == "ё" for char in text or "")


def _dedupe_items(values, limit=None):
    result = []
    seen = set()
    for value in values:
        cleaned = _clean_text(value)
        if not cleaned:
            continue
        signature = cleaned.lower()
        if signature in seen:
            continue
        seen.add(signature)
        result.append(cleaned)
        if limit and len(result) >= limit:
            break
    return result


def _normalize_signature(text):
    cleaned = _clean_text(text).lower()
    cleaned = re.sub(r"[^a-zа-яё0-9 ]+", "", cleaned)
    return " ".join(cleaned.split())


def _pick_core_thesis(factual_brief, analytical_brief, economic_reasoning_brief):
    title = _clean_text(factual_brief.get("title", ""))
    bottom_line = _clean_text(economic_reasoning_brief.get("bottom_line", ""))
    economic_signal = _clean_text(economic_reasoning_brief.get("economic_signal", ""))
    factual_takeaway = _clean_text(factual_brief.get("factual_takeaway", ""))
    factual_anchor = _clean_text(factual_brief.get("factual_anchor", ""))
    context = _clean_text(analytical_brief.get("context", ""))

    candidates = [
        bottom_line,
        economic_signal,
        factual_takeaway,
        factual_anchor,
        context,
    ]

    title_sig = _normalize_signature(title)
    for candidate in candidates:
        if not candidate:
            continue
        if not _has_cyrillic(candidate):
            continue
        candidate_sig = _normalize_signature(candidate)
        if candidate_sig and candidate_sig == title_sig:
            continue
        if len(candidate) < 25:
            continue
        return candidate

    return factual_takeaway or factual_anchor or context or title


def _acp_runtime_value(author_control_panel, section, key, default=""):
    panel = author_control_panel or {}
    section_payload = panel.get(section) or {}
    runtime = section_payload.get("runtime") or {}
    return runtime.get(key, default)


def _build_author_context_adapter(author_control_panel):
    if not author_control_panel:
        return {}

    professional_runtime = ((author_control_panel.get("professional") or {}).get("runtime") or {})
    content_runtime = ((author_control_panel.get("content_runtime") or {}).get("runtime") or {})
    human_runtime = ((author_control_panel.get("human") or {}).get("runtime") or {})
    communication_runtime = ((author_control_panel.get("communication") or {}).get("runtime") or {})
    writing_runtime = ((author_control_panel.get("writing") or {}).get("runtime") or {})

    adapted = {
        "author_fit_score": professional_runtime.get("author_fit_score", 0),
        "author_fit_band": professional_runtime.get("author_fit_band", ""),
        "author_fit_reason": professional_runtime.get("author_fit_reason", ""),
        "theme": professional_runtime.get("theme", ""),
        "series_theme": professional_runtime.get("series_theme", ""),
        "post_intent": professional_runtime.get("post_intent", ""),
        "decision": professional_runtime.get("decision", ""),
        "format": content_runtime.get("format", communication_runtime.get("format_type", "")),
        "reading_status": content_runtime.get("reading_status", ""),
        "factual_takeaway": content_runtime.get("factual_takeaway", ""),
        "bottom_line": content_runtime.get("bottom_line", ""),
        "draft_available": content_runtime.get("draft_available", False),
        "source_id": content_runtime.get("source_id", ""),
        "source_name": content_runtime.get("source_name", ""),
        "scan_mode": content_runtime.get("scan_mode", ""),
        "title": content_runtime.get("title", ""),
        "matched_markers": content_runtime.get("matched_markers", []),
        "authorial_mode": content_runtime.get("authorial_mode", ""),
        "continuity_mode": human_runtime.get("continuity_mode", ""),
        "continuity_reason": human_runtime.get("continuity_reason", ""),
        "recent_theme_count": human_runtime.get("recent_theme_count", 0),
        "recent_series_count": human_runtime.get("recent_series_count", 0),
        "recent_theme_titles": human_runtime.get("recent_theme_titles", []),
        "recent_series_titles": human_runtime.get("recent_series_titles", []),
        "format_type": writing_runtime.get("format_type", ""),
    }
    return adapted


def _pick_author_angle(analytical_brief, economic_reasoning_brief, author_control_panel):
    post_intent = _clean_text(_acp_runtime_value(author_control_panel, "professional", "post_intent", ""))
    author_reason = _clean_text(_acp_runtime_value(author_control_panel, "professional", "author_fit_reason", ""))
    market_relevance = _clean_text(economic_reasoning_brief.get("market_relevance", ""))
    mechanics = _clean_text(analytical_brief.get("mechanics", ""))
    economic_signal = _clean_text(economic_reasoning_brief.get("economic_signal", ""))

    if post_intent == "reaction_post" and mechanics:
        return mechanics
    if post_intent == "author_view" and author_reason:
        return author_reason
    if mechanics and _has_cyrillic(mechanics):
        return mechanics
    if economic_signal and _has_cyrillic(economic_signal):
        return economic_signal
    if (
        author_reason
        and _has_cyrillic(author_reason)
        and "редакционно уже" not in author_reason.lower()
        and author_reason.count(";") <= 1
    ):
        return author_reason
    if market_relevance and _has_cyrillic(market_relevance) and any(
        marker in market_relevance.lower()
        for marker in ["вли", "сигнал", "важ", "почему", "это"]
    ):
        return market_relevance
    if market_relevance:
        return market_relevance
    return mechanics


def _pick_why_now(analytical_brief, economic_reasoning_brief):
    transmission_chain = _clean_text(economic_reasoning_brief.get("transmission_chain", ""))
    wallet_relevance = _clean_text(economic_reasoning_brief.get("wallet_relevance", ""))
    context = _clean_text(analytical_brief.get("context", ""))

    if wallet_relevance:
        return wallet_relevance
    if transmission_chain:
        return transmission_chain
    return context


def _pick_opening_move(core_thesis, author_angle, format_type):
    combined = " ".join([_clean_text(core_thesis), _clean_text(author_angle)]).lower()
    if any(marker in combined for marker in ["формально", "но", "не ", "а не", "при этом"]):
        return "contrast"
    if format_type == "macro_digest":
        return "signal_first"
    if format_type in {"short_note", "market_note"}:
        return "fact_then_turn"
    return "direct_thesis"


def _build_must_include(factual_brief, analytical_brief):
    material_digest = factual_brief.get("material_digest") or {}
    core = material_digest.get("core") or {}
    values = []

    factual_anchor = _clean_text(factual_brief.get("factual_anchor", ""))
    factual_takeaway = _clean_text(factual_brief.get("factual_takeaway", ""))
    key_facts = factual_brief.get("key_facts") or []
    numeric_signals = factual_brief.get("numeric_signals") or []
    main_points = core.get("main_points") or material_digest.get("main_points") or []
    event = _clean_text(analytical_brief.get("event", ""))

    values.extend([factual_anchor, factual_takeaway, event])
    values.extend(key_facts[:3])
    values.extend(numeric_signals[:3])
    values.extend(main_points[:3])

    cyrillic_first = [value for value in values if _has_cyrillic(value)]
    preferred = _dedupe_items(cyrillic_first, limit=4)
    if preferred:
        return preferred

    return _dedupe_items(values, limit=3)


def _build_what_to_leave_out(format_type):
    if format_type == "macro_digest":
        return [
            "не дублировать одну и ту же цепочку дважды",
            "не тащить полный пересказ материала",
            "не распыляться на длинный список активов",
        ]
    if format_type == "short_note":
        return [
            "не уходить в длинный контекст",
            "не делать второй аналитический круг",
        ]
    if format_type == "watchlist_note":
        return [
            "не делать сильный вывод",
            "не притворяться уверенностью",
        ]
    return ["не распыляться на второстепенные детали"]


def _pick_tone_mode(format_type):
    mapping = {
        "macro_digest": "firm_explainer",
        "short_note": "compact_signal",
        "hyper_note": "plain_fast",
        "market_note": "market_reader",
        "watchlist_note": "restrained",
    }
    return mapping.get(format_type, "neutral")


def _pick_post_shape(format_type):
    mapping = {
        "macro_digest": "thesis -> support -> implication -> close",
        "short_note": "fact -> meaning -> watch",
        "hyper_note": "fact -> takeaway",
        "market_note": "signal -> market channel -> watch",
        "watchlist_note": "topic -> uncertainty -> what confirms",
    }
    return mapping.get(format_type, "fact -> meaning")


def is_weak_post_thesis(post_thesis) -> bool:
    if not post_thesis:
        return True

    core_thesis = _clean_text(post_thesis.get("core_thesis", ""))
    author_angle = _clean_text(post_thesis.get("author_angle", ""))
    opening_move = _clean_text(post_thesis.get("opening_move", ""))
    must_include = post_thesis.get("must_include") or []
    what_to_leave_out = post_thesis.get("what_to_leave_out") or []

    if not core_thesis or not author_angle or not opening_move or not must_include:
        return True
    if len(core_thesis) < 25:
        return True
    if not _has_cyrillic(core_thesis) or not _has_cyrillic(author_angle):
        return True
    if post_thesis.get("post_shape") == "thesis -> support -> implication -> close" and not what_to_leave_out:
        return True

    generic_markers = {
        "это важно для рынка",
        "есть сигнал",
        "нужно следить дальше",
    }
    if _clean_text(core_thesis).lower() in generic_markers:
        return True

    return False


def _build_deterministic_post_thesis(
    factual_brief,
    analytical_brief,
    economic_reasoning_brief,
    author_control_panel,
    format_type="short_note",
):
    factual_brief = factual_brief or {}
    analytical_brief = analytical_brief or {}
    economic_reasoning_brief = economic_reasoning_brief or {}

    core_thesis = _pick_core_thesis(
        factual_brief,
        analytical_brief,
        economic_reasoning_brief,
    )
    author_angle = _pick_author_angle(
        analytical_brief,
        economic_reasoning_brief,
        author_control_panel,
    )
    why_now = _pick_why_now(analytical_brief, economic_reasoning_brief)
    opening_move = _pick_opening_move(core_thesis, author_angle, format_type)
    must_include = _build_must_include(factual_brief, analytical_brief)
    what_to_leave_out = _build_what_to_leave_out(format_type)

    return {
        "core_thesis": core_thesis,
        "author_angle": author_angle,
        "why_now": why_now,
        "opening_move": opening_move,
        "must_include": must_include,
        "what_to_leave_out": what_to_leave_out,
        "tone_mode": _pick_tone_mode(format_type),
        "post_shape": _pick_post_shape(format_type),
        "source": "deterministic",
    }


def make_post_thesis(
    factual_brief,
    analytical_brief,
    economic_reasoning_brief,
    author_candidate_context,
    format_type="short_note",
    llm_author_path_allowed=True,
):
    if not llm_author_path_allowed:
        return None

    author_control_panel = build_author_control_panel(
        author_candidate_context=author_candidate_context,
        format_type=format_type,
    )
    author_context_adapter = _build_author_context_adapter(author_control_panel)

    llm_result = build_post_thesis_with_llm(
        factual_brief=factual_brief,
        analytical_brief=analytical_brief,
        economic_reasoning_brief=economic_reasoning_brief,
        author_candidate_context=author_context_adapter,
        author_control_panel=author_control_panel,
        format_type=format_type,
    )
    if llm_result and not is_weak_post_thesis(llm_result):
        return llm_result

    return None
