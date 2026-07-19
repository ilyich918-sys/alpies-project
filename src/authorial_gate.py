def _clean_text(value):
    return " ".join(str(value or "").strip().split())


def _is_bad_reading_status(reading_status):
    blocked_statuses = {
        "anti_bot_blocked",
        "not_read",
        "no_full_text",
        "rss_only",
        "title_only",
    }
    return _clean_text(reading_status) in blocked_statuses


def _has_minimum_evidence(factual_brief):
    factual_brief = factual_brief or {}
    material_digest = factual_brief.get("material_digest") or {}

    evidence_buckets = [
        factual_brief.get("key_facts") or [],
        factual_brief.get("numeric_signals") or [],
        factual_brief.get("material_highlights") or [],
        material_digest.get("evidence_points") or [],
        (material_digest.get("core") or {}).get("main_points") or [],
    ]

    if _clean_text(factual_brief.get("factual_anchor", "")):
        return True

    for bucket in evidence_buckets:
        if any(_clean_text(item) for item in bucket):
            return True

    return False


def _is_generic_mechanics(analytical_brief):
    mechanics = _clean_text((analytical_brief or {}).get("mechanics", ""))
    if not mechanics:
        return True

    generic_markers = [
        "влияет на рынок (пока заглушка)",
        "требует наблюдения и уточнения влияния на рынок",
        "следить за развитием",
        "может повлиять на рынок",
    ]
    lowered = mechanics.lower()
    if lowered in generic_markers:
        return True
    if "заглуш" in lowered:
        return True
    if "требует наблюдения" in lowered and len(lowered) < 80:
        return True
    if "может повлиять на рынок" in lowered and len(lowered) < 90:
        return True
    return False


def should_run_llm_author_path(
    factual_brief,
    analytical_brief,
    decision,
    format_type="",
    author_candidate_context=None,
):
    factual_brief = factual_brief or {}
    analytical_brief = analytical_brief or {}
    author_candidate_context = author_candidate_context or {}
    material_digest = factual_brief.get("material_digest") or {}
    source_density = _clean_text(material_digest.get("source_density", ""))
    content_type = _clean_text(factual_brief.get("content_type", ""))
    reading_status = _clean_text(factual_brief.get("reading_status", ""))
    format_type = _clean_text(format_type)
    decision = _clean_text(decision)

    if decision != "publish":
        return {
            "allowed": False,
            "reason": f"blocked_authorial_path: decision={decision or 'unknown'}",
        }

    if format_type not in {"macro_digest", "macro_note", "market_note", "short_note"}:
        return {
            "allowed": False,
            "reason": f"blocked_authorial_path: format={format_type or 'unknown'}",
        }

    if _is_bad_reading_status(reading_status):
        return {
            "allowed": False,
            "reason": f"blocked_authorial_path: reading_status={reading_status}",
        }

    if source_density == "thin":
        return {
            "allowed": False,
            "reason": "blocked_authorial_path: thin_material",
        }

    if content_type == "weak_event" and not _has_minimum_evidence(factual_brief):
        return {
            "allowed": False,
            "reason": "blocked_authorial_path: weak_event_without_evidence",
        }

    if not _has_minimum_evidence(factual_brief):
        return {
            "allowed": False,
            "reason": "blocked_authorial_path: empty_evidence_layer",
        }

    if _is_generic_mechanics(analytical_brief):
        return {
            "allowed": False,
            "reason": "blocked_authorial_path: generic_mechanics",
        }

    return {
        "allowed": True,
        "reason": "allowed_authorial_path: sufficient_material_quality",
    }
