from copy import deepcopy


def _copy_signal(signal):
    return deepcopy(signal) if isinstance(signal, dict) else {}


def _clean(value):
    return str(value or "").strip().lower()


def infer_signal_type(signal):
    source = signal.get("source") or {}
    typing = signal.get("typing") or {}
    explicit_type = _clean(typing.get("signal_type"))
    if explicit_type in {"official", "news", "opinion", "context", "other"} and explicit_type != "other":
        return explicit_type

    source_type = _clean(source.get("source_type"))
    primary_status = _clean(source.get("primary_status"))
    context_subtype = _clean(typing.get("context_subtype"))
    opinion_role = _clean(typing.get("opinion_role"))

    if context_subtype in {"background_context", "active_continuity_context"}:
        return "context"
    if source_type == "opinion_source" or opinion_role not in {"", "none"}:
        return "opinion"
    if source_type in {"official", "market_infrastructure", "industry_body"}:
        return "official"
    if primary_status in {"official", "filing", "press_release"} and source_type != "media":
        return "official"
    if source_type in {"media", "company_release", "rating_agency"}:
        return "news"
    if primary_status in {"media", "newswire", "aggregator"}:
        return "news"
    return "other"


def apply_signal_typing(signal):
    updated = _copy_signal(signal)
    updated.setdefault("typing", {})
    updated["typing"]["signal_type"] = infer_signal_type(updated)

    content_type = _clean(updated["typing"].get("content_type"))
    if not content_type or content_type == "other":
        if updated["typing"]["signal_type"] == "opinion":
            updated["typing"]["content_type"] = "commentary"
        elif updated["typing"]["signal_type"] == "context":
            updated["typing"]["content_type"] = "background"
        else:
            updated["typing"]["content_type"] = "other"

    return updated
