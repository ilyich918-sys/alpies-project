import json
from datetime import datetime
from pathlib import Path


def _classify_idea_topic(topic):
    title = (topic.get("title") or "").lower()
    content_type = topic.get("content_type") or ""
    decision = topic.get("decision") or ""
    raw_score = topic.get("raw_score") or 0
    analytical_brief = topic.get("analytical_brief") or {}
    combined_text = " ".join(
        [
            title,
            analytical_brief.get("context", "").lower(),
            analytical_brief.get("mechanics", "").lower(),
            analytical_brief.get("watchpoints", "").lower(),
        ]
    )

    high_conviction_markers = [
        "ставк",
        "инфляц",
        "рубл",
        "доллар",
        "иен",
        "лир",
        "нефт",
        "золот",
        "газ",
        "брент",
        "wti",
        "fomc",
        "fed",
        "ecb",
        "pmi",
        "доходност",
        "облигац",
        "s&p",
        "мосбирж",
        "войн",
        "санкц",
        "турци",
    ]

    has_high_conviction_marker = any(
        marker in combined_text for marker in high_conviction_markers
    )

    if decision == "publish":
        return "develop", "editorial decision already sees this as publish-worthy"

    if content_type == "event" and raw_score >= 8:
        return "develop", "event-level idea with enough market weight for validation"

    if raw_score >= 10 and has_high_conviction_marker:
        return "develop", "strong cross-market angle worth validating and expanding"

    if raw_score >= 12:
        return "develop", "high raw score makes this worth moving into validation"

    return "observe", "keep on radar until signal strengthens or gets confirmation"


def _extract_idea_radar_payload(timestamp, results):
    idea_sources = []
    idea_candidates = []

    for result in results:
        if result.get("scan_mode") != "idea_radar":
            continue

        top_candidates = result.get("top_candidates", [])
        source_payload = {
            "source_id": result.get("source_id"),
            "source_name": result.get("source_name"),
            "status": result.get("status"),
            "scanned_items": result.get("scanned_items", 0),
            "market_relevant_count": result.get("market_relevant_count", 0),
            "candidate_count": result.get("candidate_count", 0),
            "top_candidates": top_candidates,
        }
        idea_sources.append(source_payload)

        for candidate in top_candidates:
            topic = {
                "source_id": result.get("source_id"),
                "source_name": result.get("source_name"),
                "title": candidate.get("title"),
                "content_type": candidate.get("content_type"),
                "decision": candidate.get("decision"),
                "decision_reason": candidate.get("decision_reason"),
                "raw_score": candidate.get("raw_score"),
                "format": candidate.get("format"),
                "analytical_brief": candidate.get("analytical_brief"),
            }
            next_step, next_step_reason = _classify_idea_topic(topic)
            topic["next_step"] = next_step
            topic["next_step_reason"] = next_step_reason
            idea_candidates.append(topic)

    develop_topics = [
        topic for topic in idea_candidates if topic.get("next_step") == "develop"
    ]
    observe_topics = [
        topic for topic in idea_candidates if topic.get("next_step") == "observe"
    ]

    return {
        "run_timestamp": timestamp,
        "source_count": len(idea_sources),
        "topic_count": len(idea_candidates),
        "develop_count": len(develop_topics),
        "observe_count": len(observe_topics),
        "sources": idea_sources,
        "topics": idea_candidates,
        "develop_topics": develop_topics,
        "observe_topics": observe_topics,
    }


def _save_idea_radar_results(timestamp, results):
    idea_payload = _extract_idea_radar_payload(timestamp, results)
    idea_dir = Path(__file__).resolve().parent.parent / "data" / "idea_radar"
    idea_dir.mkdir(parents=True, exist_ok=True)

    run_path = idea_dir / f"idea_radar_{timestamp}.json"
    latest_path = idea_dir / "latest.json"

    with run_path.open("w", encoding="utf-8") as file:
        json.dump(idea_payload, file, ensure_ascii=False, indent=2)

    with latest_path.open("w", encoding="utf-8") as file:
        json.dump(idea_payload, file, ensure_ascii=False, indent=2)

    return run_path


def _extract_development_queue_payload(timestamp, idea_payload):
    queue_items = []

    for topic in idea_payload.get("develop_topics", []):
        queue_items.append(
            {
                "source_id": topic.get("source_id"),
                "source_name": topic.get("source_name"),
                "title": topic.get("title"),
                "content_type": topic.get("content_type"),
                "raw_score": topic.get("raw_score"),
                "decision": topic.get("decision"),
                "decision_reason": topic.get("decision_reason"),
                "next_step_reason": topic.get("next_step_reason"),
                "queue_stage": "pending_validation",
                "development_note": "Проверить факт/контекст и решить, тянет ли тема на полноценный материал.",
                "analytical_brief": topic.get("analytical_brief"),
            }
        )

    return {
        "run_timestamp": timestamp,
        "queue_count": len(queue_items),
        "queue_stage": "pending_validation",
        "items": queue_items,
    }


def _save_development_queue(timestamp, idea_payload):
    queue_payload = _extract_development_queue_payload(timestamp, idea_payload)
    queue_dir = Path(__file__).resolve().parent.parent / "data" / "development_queue"
    queue_dir.mkdir(parents=True, exist_ok=True)

    run_path = queue_dir / f"development_queue_{timestamp}.json"
    latest_path = queue_dir / "latest.json"

    with run_path.open("w", encoding="utf-8") as file:
        json.dump(queue_payload, file, ensure_ascii=False, indent=2)

    with latest_path.open("w", encoding="utf-8") as file:
        json.dump(queue_payload, file, ensure_ascii=False, indent=2)

    return run_path


def save_run_results(results):
    runs_dir = Path(__file__).resolve().parent.parent / "data" / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_path = runs_dir / f"run_{timestamp}.json"
    latest_path = runs_dir / "latest.json"

    payload = {
        "run_timestamp": timestamp,
        "results": results,
    }

    with run_path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)

    with latest_path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)

    idea_payload = _extract_idea_radar_payload(timestamp, results)
    idea_dir = Path(__file__).resolve().parent.parent / "data" / "idea_radar"
    idea_dir.mkdir(parents=True, exist_ok=True)
    idea_run_path = idea_dir / f"idea_radar_{timestamp}.json"
    idea_latest_path = idea_dir / "latest.json"

    with idea_run_path.open("w", encoding="utf-8") as file:
        json.dump(idea_payload, file, ensure_ascii=False, indent=2)

    with idea_latest_path.open("w", encoding="utf-8") as file:
        json.dump(idea_payload, file, ensure_ascii=False, indent=2)

    _save_development_queue(timestamp, idea_payload)

    return run_path
