def _clean_text(value):
    return " ".join((value or "").strip().split())


def _has_any(text, markers):
    lowered = (text or "").lower()
    return any(marker in lowered for marker in markers)


def _acp_runtime_value(author_control_panel, section_name, key, default=""):
    if not isinstance(author_control_panel, dict):
        return default

    section = author_control_panel.get(section_name) or {}
    runtime = section.get("runtime") or {}
    return runtime.get(key, default)


def recommend_editorial_format(
    analytical_brief,
    factual_brief=None,
    economic_reasoning_brief=None,
    author_candidate_context=None,
    author_control_panel=None,
    decision="publish",
):
    factual_brief = factual_brief or {}
    economic_reasoning_brief = economic_reasoning_brief or {}
    author_candidate_context = author_candidate_context or {}

    if decision == "watchlist":
        return {
            "primary_format": "watchlist_note",
            "alternative_formats": [],
            "confidence": 0.9,
            "length_class": "short",
            "tone_mode": "cautious",
            "format_reason": "watchlist keeps the theme visible without overcommitting editorial weight",
            "override_allowed": True,
        }

    event = _clean_text(analytical_brief.get("event", ""))
    context = _clean_text(analytical_brief.get("context", ""))
    mechanics = _clean_text(analytical_brief.get("mechanics", ""))
    watchpoints = _clean_text(analytical_brief.get("watchpoints", ""))
    combined = " ".join([event, context, mechanics, watchpoints]).lower()

    material_digest = factual_brief.get("material_digest") or {}
    core = material_digest.get("core") or {}
    main_points = core.get("main_points") or material_digest.get("main_points") or []
    key_numbers = core.get("key_numbers") or material_digest.get("key_numbers") or []
    available_blocks = material_digest.get("available_blocks") or []
    source_density = material_digest.get("source_density", "")
    reading_status = factual_brief.get("reading_status", "")
    author_fit_score = (
        _acp_runtime_value(author_control_panel, "professional", "author_fit_score", 0)
        if author_control_panel
        else author_candidate_context.get("author_fit_score", 0)
    )
    post_intent = (
        _acp_runtime_value(author_control_panel, "professional", "post_intent", "")
        if author_control_panel
        else author_candidate_context.get("post_intent", "")
    )

    macro_markers = [
        "ставк",
        "инфляц",
        "фрс",
        "federal reserve",
        "fomc",
        "ecb",
        "ецб",
        "eia",
        "opec",
        "brent",
        "wti",
        "oil",
        "crude",
        "gas",
        "treasury",
        "yield",
        "доллар",
        "рубл",
        "бюджет",
        "офз",
        "ипотек",
    ]

    score_digest = 0
    score_short = 0
    score_hyper = 0
    score_market = 0

    if reading_status == "full_text_read":
        score_digest += 2
        score_short += 1
    if source_density == "rich":
        score_digest += 3
    if len(main_points) >= 4:
        score_digest += 2
    if len(key_numbers) >= 4:
        score_digest += 2
    if len(available_blocks) >= 3:
        score_digest += 2
    if post_intent == "macro_overview":
        score_digest += 2
    if author_fit_score >= 18:
        score_digest += 1

    if _has_any(combined, macro_markers):
        score_short += 2
        score_market += 1

    if reading_status != "full_text_read":
        score_hyper += 2
        score_short += 1
    if len(main_points) <= 2 and len(key_numbers) <= 2:
        score_hyper += 2
        score_short += 1
    if "может повлиять" in mechanics.lower():
        score_hyper += 1
    if author_fit_score < 12:
        score_hyper += 1

    if _has_any(combined, ["акци", "облигац", "дивиденд", "rating", "earnings", "эмитент"]):
        score_market += 3

    candidates = [
        ("macro_digest", score_digest),
        ("short_note", score_short),
        ("hyper_note", score_hyper),
        ("market_note", score_market),
    ]
    candidates.sort(key=lambda item: item[1], reverse=True)

    primary_format, primary_score = candidates[0]
    alternative_formats = [name for name, score in candidates[1:] if score > 0][:2]

    reason_map = {
        "macro_digest": "material is dense enough to deserve a richer digest rather than a simple note",
        "short_note": "theme looks meaningful, but the day likely needs a compact, readable note instead of a long post",
        "hyper_note": "signal looks real but thin enough for a very short format",
        "market_note": "story reads more like a market-facing note than a macro digest",
    }
    length_map = {
        "macro_digest": "long",
        "short_note": "medium",
        "hyper_note": "short",
        "market_note": "medium",
    }
    tone_map = {
        "macro_digest": "explainer",
        "short_note": "neutral",
        "hyper_note": "neutral",
        "market_note": "authorial",
    }

    confidence = min(0.95, 0.45 + max(primary_score, 0) * 0.05)

    return {
        "primary_format": primary_format,
        "alternative_formats": alternative_formats,
        "confidence": round(confidence, 2),
        "length_class": length_map.get(primary_format, "medium"),
        "tone_mode": tone_map.get(primary_format, "neutral"),
        "format_reason": reason_map.get(primary_format, "format selected by editorial recommendation layer"),
        "override_allowed": True,
    }
