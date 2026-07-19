from copy import deepcopy


def _copy_signal(signal):
    return deepcopy(signal) if isinstance(signal, dict) else {}


def _text(signal):
    content = signal.get("content") or {}
    topics = signal.get("topics") or {}
    return " ".join(
        str(value or "")
        for value in [
            content.get("title"),
            content.get("summary"),
            content.get("excerpt"),
            " ".join(topics.get("topic_hints") or []),
            " ".join(topics.get("claim_hints") or []),
        ]
    ).lower()


def infer_novelty(signal, known_dedup_keys=None, active_topics=None):
    known_dedup_keys = set(known_dedup_keys or [])
    active_topics = set(active_topics or [])
    state = signal.get("state") or {}
    typing = signal.get("typing") or {}
    current = state.get("novelty")
    if current and current != "unknown":
        return current

    dedup_key = state.get("dedup_key")
    if dedup_key and dedup_key in known_dedup_keys:
        return "repeated_signal"

    context_subtype = typing.get("context_subtype")
    if context_subtype == "active_continuity_context":
        return "continuation"
    if context_subtype == "background_context":
        return "unknown"

    text = _text(signal)
    continuation_markers = [
        "continues",
        "again",
        "still",
        "снова",
        "продолж",
        "очередн",
        "вновь",
    ]
    stale_markers = [
        "без новых данных",
        "ничего нового",
        "same story",
        "no new",
        "old debate",
    ]
    if any(marker in text for marker in stale_markers):
        return "stale_repetition"
    if any(marker in text for marker in continuation_markers):
        return "continuation"
    if active_topics and any(topic in text for topic in active_topics):
        return "continuation"
    return "new_turn"


def infer_continuity_state(signal):
    typing = signal.get("typing") or {}
    state = signal.get("state") or {}
    current = state.get("continuity_state")
    if current and current != "none":
        return current
    if typing.get("context_subtype") == "active_continuity_context":
        return "active_line"
    if typing.get("context_subtype") == "background_context":
        return "background"
    if state.get("novelty") == "continuation":
        return "recurring_theme"
    if state.get("novelty") == "stale_repetition":
        return "exhausted_theme"
    return "none"


def apply_signal_novelty(signal, known_dedup_keys=None, active_topics=None):
    updated = _copy_signal(signal)
    updated.setdefault("state", {})
    updated["state"]["novelty"] = infer_novelty(
        updated,
        known_dedup_keys=known_dedup_keys,
        active_topics=active_topics,
    )
    updated["state"]["continuity_state"] = infer_continuity_state(updated)
    return updated
