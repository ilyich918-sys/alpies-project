from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import re


def _copy_dict(value):
    return deepcopy(value) if isinstance(value, dict) else {}


def _copy_list(value):
    return deepcopy(value) if isinstance(value, list) else []


def _clean_text(value):
    return " ".join(str(value or "").strip().split())


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _hash_id(*parts):
    joined = "|".join(_clean_text(part) for part in parts if _clean_text(part))
    digest = hashlib.sha1(joined.encode("utf-8")).hexdigest()[:16]
    return f"sig_{digest}"


def _infer_evidence_density(factual_brief=None, payload=None):
    factual_brief = factual_brief or {}
    payload = payload or {}
    evidence_count = 0
    for key in ("key_facts", "numeric_signals", "material_highlights", "evidence_points"):
        values = factual_brief.get(key) or payload.get(key) or []
        if isinstance(values, list):
            evidence_count += len([item for item in values if _clean_text(item)])
    if _clean_text(factual_brief.get("factual_anchor") or payload.get("factual_anchor")):
        evidence_count += 1
    if evidence_count >= 5:
        return "high"
    if evidence_count >= 3:
        return "medium"
    if evidence_count >= 1:
        return "low"
    return "thin"


def _base_signal(
    *,
    source_meta=None,
    title="",
    summary="",
    excerpt="",
    full_text="",
    published_at="",
    source_url="",
    adapter="manual",
    raw_ref=None,
):
    source_meta = source_meta or {}
    title = _clean_text(title)
    summary = _clean_text(summary)
    excerpt = _clean_text(excerpt)
    full_text = _clean_text(full_text)
    source_url = _clean_text(source_url or source_meta.get("source_url") or source_meta.get("base_url"))
    source_id = _clean_text(source_meta.get("source_id") or source_meta.get("id") or "manual")
    source_name = _clean_text(source_meta.get("source_name") or source_meta.get("name") or source_id)

    return {
        "signal_id": _hash_id(source_id, source_url, published_at, title, summary),
        "source": {
            "source_id": source_id,
            "source_name": source_name,
            "source_url": source_url,
            "source_type": _clean_text(source_meta.get("source_type") or "other"),
            "primary_status": _clean_text(source_meta.get("primary_status") or "unknown"),
            "reliability_tier": _clean_text(source_meta.get("reliability_tier") or "unknown"),
            "language": _clean_text(source_meta.get("language") or "other"),
            "region": _clean_text(source_meta.get("region") or "other"),
        },
        "ingestion": {
            "adapter": adapter,
            "ingested_at": _now_iso(),
            "published_at": _clean_text(published_at),
            "raw_ref": raw_ref or {},
        },
        "content": {
            "title": title,
            "summary": summary,
            "excerpt": excerpt,
            "full_text": full_text,
            "full_text_available": bool(full_text or excerpt),
            "reading_status": "not_read",
            "reading_method": adapter,
        },
        "typing": {
            "signal_type": "other",
            "content_type": "other",
            "context_subtype": "none",
            "opinion_role": "none",
        },
        "facts": {
            "entities": [],
            "numeric_facts": [],
            "key_facts": [],
            "evidence_points": [],
            "factual_anchor": "",
            "factual_takeaway": "",
        },
        "topics": {
            "topic_hints": [],
            "matched_beats": [],
            "claim_hints": [],
            "opinion_claims": [],
        },
        "state": {
            "novelty": "unknown",
            "continuity_state": "none",
            "evidence_density": "thin",
            "has_numbers": any(char.isdigit() for char in " ".join([title, summary, excerpt, full_text])),
            "has_primary_source": False,
            "is_duplicate": False,
            "dedup_key": _hash_id(source_id, title, source_url),
        },
    }


def normalize_rss_signal(item, factual_brief=None, source_meta=None):
    item = item or {}
    factual_brief = factual_brief or {}
    source_meta = {
        **_copy_dict(source_meta),
        "source_id": item.get("source_id") or (source_meta or {}).get("id"),
        "source_name": item.get("source_name") or (source_meta or {}).get("name"),
    }
    signal = _base_signal(
        source_meta=source_meta,
        title=item.get("title", ""),
        summary=item.get("rss_summary") or item.get("description") or "",
        excerpt=item.get("source_excerpt") or "",
        published_at=item.get("published_at", ""),
        source_url=item.get("source_url") or item.get("link", ""),
        adapter="rss",
        raw_ref={
            "guid": item.get("guid", ""),
            "link": item.get("link", ""),
            "source_group": (source_meta or {}).get("source_group", ""),
        },
    )
    signal["content"]["reading_status"] = factual_brief.get("reading_status") or item.get("reading_status") or "rss_only"
    signal["content"]["reading_method"] = factual_brief.get("reading_method") or item.get("reading_method") or "rss_summary"
    signal["typing"]["content_type"] = factual_brief.get("content_type") or "other"
    signal["facts"].update(
        {
            "numeric_facts": _copy_list(factual_brief.get("numeric_signals")),
            "key_facts": _copy_list(factual_brief.get("key_facts")),
            "evidence_points": _copy_list(factual_brief.get("material_highlights")),
            "factual_anchor": _clean_text(factual_brief.get("factual_anchor")),
            "factual_takeaway": _clean_text(factual_brief.get("factual_takeaway")),
        }
    )
    signal["topics"]["topic_hints"] = _extract_topic_hints(
        signal["content"]["title"],
        signal["content"]["summary"],
        signal["content"]["excerpt"],
    )
    signal["state"]["evidence_density"] = _infer_evidence_density(factual_brief=factual_brief)
    signal["state"]["has_primary_source"] = signal["source"]["primary_status"] == "official"
    return signal


def normalize_manual_signal(payload, source_meta=None, signal_type="other"):
    payload = payload or {}
    source_meta = {**_copy_dict(source_meta), **_copy_dict(payload.get("source"))}
    signal = _base_signal(
        source_meta=source_meta,
        title=payload.get("title", ""),
        summary=payload.get("summary", ""),
        excerpt=payload.get("excerpt", ""),
        full_text=payload.get("full_text", ""),
        published_at=payload.get("published_at", ""),
        source_url=payload.get("source_url", ""),
        adapter=payload.get("ingestion_adapter") or "manual",
        raw_ref={"links": _copy_list(payload.get("links"))},
    )
    signal["typing"]["signal_type"] = signal_type
    signal["typing"]["content_type"] = payload.get("content_type") or signal["typing"]["content_type"]
    signal["typing"]["context_subtype"] = payload.get("context_subtype") or signal["typing"]["context_subtype"]
    signal["typing"]["opinion_role"] = payload.get("opinion_role") or signal["typing"]["opinion_role"]
    signal["facts"]["numeric_facts"] = _copy_list(payload.get("numeric_facts"))
    signal["facts"]["key_facts"] = _copy_list(payload.get("key_facts"))
    signal["facts"]["evidence_points"] = _copy_list(payload.get("evidence_points"))
    signal["facts"]["factual_anchor"] = _clean_text(payload.get("factual_anchor"))
    signal["facts"]["factual_takeaway"] = _clean_text(payload.get("factual_takeaway"))
    signal["topics"]["topic_hints"] = _copy_list(payload.get("related_topics")) or _extract_topic_hints(
        signal["content"]["title"],
        signal["content"]["summary"],
        signal["content"]["excerpt"],
    )
    signal["topics"]["claim_hints"] = _copy_list(payload.get("claim_hints"))
    signal["topics"]["opinion_claims"] = _copy_list(payload.get("opinion_claims"))
    signal["state"]["novelty"] = payload.get("novelty") or signal["state"]["novelty"]
    signal["state"]["continuity_state"] = payload.get("continuity_state") or signal["state"]["continuity_state"]
    signal["state"]["evidence_density"] = payload.get("evidence_density") or _infer_evidence_density(payload=payload)
    signal["state"]["has_primary_source"] = bool(payload.get("has_primary_source", False))
    return signal


def normalize_opinion_signal(opinion_item, source_meta=None):
    source_meta = {
        "source_type": "opinion_source",
        "primary_status": "author",
        **_copy_dict(source_meta),
    }
    return normalize_manual_signal(opinion_item, source_meta=source_meta, signal_type="opinion")


def normalize_context_signal(context_item):
    context_item = context_item or {}
    source_meta = {
        "source_id": context_item.get("source_id", "context_manual"),
        "source_name": context_item.get("source_name", "Context Signals"),
        "source_type": "internal",
        "primary_status": "internal",
        "reliability_tier": "medium",
        "language": context_item.get("language", "ru"),
        "region": context_item.get("region", "GLOBAL"),
    }
    payload = {
        **context_item,
        "content_type": context_item.get("content_type") or "background",
        "context_subtype": context_item.get("context_subtype") or "background_context",
        "continuity_state": (
            "active_line"
            if context_item.get("context_subtype") == "active_continuity_context"
            else "background"
        ),
    }
    return normalize_manual_signal(payload, source_meta=source_meta, signal_type="context")


def _extract_topic_hints(*chunks):
    text = " ".join(_clean_text(chunk).lower() for chunk in chunks if _clean_text(chunk))
    tokens = re.findall(r"[a-zа-яё0-9_]+", text)
    stopwords = {
        "the",
        "and",
        "for",
        "with",
        "from",
        "что",
        "это",
        "как",
        "для",
        "или",
        "при",
        "will",
        "was",
        "were",
    }
    hints = []
    for token in tokens:
        if len(token) < 4 or token in stopwords:
            continue
        if token not in hints:
            hints.append(token)
        if len(hints) >= 12:
            break
    return hints
