from author_control_panel import get_author_axis_value, get_author_profile_from_panel


def _band(score):
    if score >= 70:
        return "high"
    if score >= 45:
        return "medium"
    if score >= 25:
        return "low"
    if score >= 12:
        return "hold"
    return "skip"


def _fit_to_line(attention):
    category = attention.get("attention_category")
    score = attention.get("attention_score", 0)
    if category in {"core_beat", "recurring_line"} and score >= 55:
        return "strong"
    if category in {"core_beat", "recurring_line", "opinion_environment"} and score >= 35:
        return "medium"
    if score >= 22:
        return "weak"
    return "none"


def _choose_trigger_type(signal, attention):
    typing = signal.get("typing") or {}
    state = signal.get("state") or {}
    content_type = typing.get("content_type")
    if not attention.get("noticed"):
        return "no_trigger"
    if typing.get("signal_type") == "opinion":
        if typing.get("opinion_role") == "adversarial_voice":
            return "opinion_conflict"
        return "consensus_break"
    if state.get("continuity_state") in {"active_line", "recurring_theme"}:
        return "recurring_theme"
    if typing.get("signal_type") == "context":
        return "context_return"
    if content_type == "event":
        return "fact_event"
    if content_type == "weak_event":
        return "weak_signal"
    if attention.get("attention_category") == "core_beat":
        return "market_reaction"
    return "no_trigger"


def _choose_author_move(signal, attention, trigger_type, author_control_panel):
    typing = signal.get("typing") or {}
    category = attention.get("attention_category")
    if not attention.get("noticed"):
        return "ignore"
    if trigger_type == "opinion_conflict":
        return "dispute"
    if trigger_type == "consensus_break":
        contrarian = get_author_axis_value(author_control_panel, "orthodoxy_vs_contrarian", 5)
        return "use_as_counterpoint" if contrarian >= 6 else "contextualize"
    if trigger_type in {"recurring_theme", "context_return"}:
        return "integrate_into_series" if category == "recurring_line" else "contextualize"
    if typing.get("signal_type") == "official":
        technical = get_author_axis_value(author_control_panel, "technical_vs_political_economy", 5)
        return "explain" if technical <= 5 else "contextualize"
    if trigger_type == "weak_signal":
        return "hold_for_watchlist"
    return "contextualize"


def _recommended_next_step(signal, priority_band, author_move, trigger_type):
    state = signal.get("state") or {}
    typing = signal.get("typing") or {}
    evidence_density = state.get("evidence_density")
    if priority_band == "skip":
        return "skip"
    if author_move == "hold_for_watchlist" or priority_band == "hold":
        return "hold"
    if typing.get("signal_type") == "opinion" and priority_band in {"medium", "low"}:
        return "opinion_monitoring"
    if evidence_density == "thin" and priority_band in {"medium", "high"}:
        return "factual_verification"
    if trigger_type in {"context_return", "recurring_theme"} and priority_band != "high":
        return "context_expansion"
    if priority_band in {"high", "medium"}:
        return "editorial_handoff"
    return "hold"


def evaluate_author_priority(signal, attention, author_control_panel):
    profile = get_author_profile_from_panel(author_control_panel)
    persona = profile.get("profile") or {}
    state = signal.get("state") or {}
    typing = signal.get("typing") or {}

    attention_score = int(attention.get("attention_score", 0))
    trigger_type = _choose_trigger_type(signal, attention)
    author_move = _choose_author_move(signal, attention, trigger_type, author_control_panel)
    fit = _fit_to_line(attention)

    urgency_score = 0
    if typing.get("content_type") == "event":
        urgency_score += 12
    if state.get("novelty") == "new_turn":
        urgency_score += 10
    elif state.get("novelty") == "continuation":
        urgency_score += 5
    elif state.get("novelty") == "stale_repetition":
        urgency_score -= 15

    continuity_score = 12 if state.get("continuity_state") in {"active_line", "recurring_theme"} else 0
    opinion_conflict_score = 12 if trigger_type == "opinion_conflict" else 0
    evidence_quality_score = {
        "high": 12,
        "medium": 8,
        "low": 2,
        "thin": -10,
    }.get(state.get("evidence_density"), 0)

    score = int(
        attention_score * 0.65
        + urgency_score
        + continuity_score
        + opinion_conflict_score
        + evidence_quality_score
    )
    score = max(0, min(100, score))
    priority_band = _band(score)
    next_step = _recommended_next_step(signal, priority_band, author_move, trigger_type)

    content = signal.get("content") or {}
    why_now = (
        f"{trigger_type}: {state.get('novelty', 'unknown')} / "
        f"{attention.get('attention_category', 'unknown')}"
    )
    angle = attention.get("attention_reason", "")

    return {
        "signal_id": signal.get("signal_id", ""),
        "author_build_id": persona.get("name", "Author"),
        "author_name": persona.get("name", "Author"),
        "priority_score": score,
        "priority_band": priority_band,
        "trigger_type": trigger_type,
        "author_move": author_move,
        "fit_to_author_line": fit,
        "why_now_for_author": why_now,
        "author_interest_angle": angle,
        "recommended_next_step": next_step,
        "research_needs": _research_needs(next_step, trigger_type, signal),
        "handoff_payload": {
            "suggested_editorial_mode": _suggested_mode(priority_band, next_step),
            "suggested_format_hint": _suggested_format(author_move, signal),
            "suggested_post_intent": _suggested_post_intent(author_move, content.get("title", "")),
        },
        "diagnostics": {
            "attention_score_used": attention_score,
            "urgency_score": urgency_score,
            "author_fit_score": score,
            "continuity_score": continuity_score,
            "opinion_conflict_score": opinion_conflict_score,
            "evidence_quality_score": evidence_quality_score,
            "novelty_score": urgency_score,
        },
    }


def _research_needs(next_step, trigger_type, signal):
    if next_step == "factual_verification":
        return ["read_primary_source", "verify_numbers"]
    if next_step == "opinion_monitoring":
        return ["collect_more_opinion_claims", "check_primary_fact_anchor"]
    if next_step == "context_expansion":
        return ["retrieve_related_context", "check_series_continuity"]
    if trigger_type == "opinion_conflict":
        return ["contradiction_check", "primary_fact_check"]
    return []


def _suggested_mode(priority_band, next_step):
    if next_step == "editorial_handoff" and priority_band == "high":
        return "publish"
    if next_step in {"editorial_handoff", "hold", "opinion_monitoring", "context_expansion"}:
        return "watchlist"
    return "skip"


def _suggested_format(author_move, signal):
    if author_move in {"explain", "contextualize", "integrate_into_series"}:
        return "macro_note"
    if author_move in {"dispute", "use_as_counterpoint"}:
        return "framework_post"
    return "watchlist_note"


def _suggested_post_intent(author_move, title):
    if author_move == "explain":
        return f"объяснить механизм за сигналом: {title}"
    if author_move == "dispute":
        return f"оспорить слабую или спорную трактовку: {title}"
    if author_move == "use_as_counterpoint":
        return f"использовать как контртезис для авторской позиции: {title}"
    if author_move == "integrate_into_series":
        return f"вернуть сигнал в текущую авторскую линию: {title}"
    if author_move == "hold_for_watchlist":
        return f"оставить в наблюдении до подтверждения: {title}"
    return f"дать авторский контекст к сигналу: {title}"
