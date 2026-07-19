import json
import re
from datetime import datetime
from pathlib import Path

from author_control_panel import (
    build_author_control_panel,
    get_author_axis_value,
    get_author_profile_from_panel,
)
from load_evergreen_topics import load_evergreen_topics


def _load_latest_run_results():
    latest_path = Path(__file__).resolve().parent.parent / "data" / "runs" / "latest.json"
    if not latest_path.exists():
        return []

    with latest_path.open("r", encoding="utf-8") as file:
        payload = json.load(file)

    return payload.get("results", [])


def _tokenize(text):
    return re.findall(r"[a-zA-Zа-яА-Я0-9]+", (text or "").lower())


def _collect_signal_text(run_results):
    signal_lines = []
    publish_count = 0
    editorial_watchlist_count = 0

    for result in run_results:
        scan_mode = result.get("scan_mode")
        for candidate in result.get("top_candidates", []):
            title = candidate.get("title", "")
            signal_lines.append(title)
            if candidate.get("decision") == "publish":
                publish_count += 1
            elif candidate.get("decision") == "watchlist" and scan_mode != "idea_radar":
                editorial_watchlist_count += 1

    low_news_day = publish_count <= 2 and editorial_watchlist_count <= 2

    return " ".join(signal_lines).lower(), publish_count, editorial_watchlist_count, low_news_day


def _score_topic(topic, signal_text, author_control_panel=None):
    score = topic.get("evergreen_priority", 0)
    tags = topic.get("tags", [])
    overlap = [tag for tag in tags if tag.lower() in signal_text]
    score += len(overlap) * 2

    if topic.get("good_for_low_news_day"):
        score += 1

    category = topic.get("category", "")
    investor_vs_trader = get_author_axis_value(
        author_control_panel,
        "investor_vs_trader",
        5,
    )
    political_economy = get_author_axis_value(
        author_control_panel,
        "technical_vs_political_economy",
        5,
    )
    state_skeptical = get_author_axis_value(
        author_control_panel,
        "state_trusting_vs_state_skeptical",
        5,
    )

    if investor_vs_trader >= 7 and category in {"market_mechanics", "framework", "audience_education"}:
        score += 2

    if political_economy >= 7 and category in {"political_economy", "public_economics"}:
        score += 2

    if state_skeptical >= 7 and category == "media_literacy":
        score += 2

    return score, overlap


def _select_recommended_topics(scored_topics, limit=3):
    selected = []
    selected_ids = set()

    format_groups = {}
    for topic in scored_topics:
        format_groups.setdefault(topic.get("format_hint", "educational_post"), []).append(topic)

    for format_name in ("educational_post", "explain_note", "framework_post"):
        group = format_groups.get(format_name, [])
        if not group:
            continue
        best_topic = group[0]
        if best_topic["id"] not in selected_ids:
            selected.append(best_topic)
            selected_ids.add(best_topic["id"])
        if len(selected) >= limit:
            return selected[:limit]

    for topic in scored_topics:
        if topic["id"] in selected_ids:
            continue
        selected.append(topic)
        selected_ids.add(topic["id"])
        if len(selected) >= limit:
            break

    return selected[:limit]


def generate_evergreen_queue():
    run_results = _load_latest_run_results()
    evergreen_config = load_evergreen_topics()
    topics = evergreen_config.get("topics", [])
    author_control_panel = build_author_control_panel(format_type="")
    author_profile = get_author_profile_from_panel(author_control_panel)

    signal_text, publish_count, editorial_watchlist_count, low_news_day = _collect_signal_text(run_results)
    scored_topics = []

    for topic in topics:
        score, overlap = _score_topic(
            topic,
            signal_text,
            author_control_panel=author_control_panel,
        )
        if low_news_day and topic.get("good_for_low_news_day"):
            score += 2

        rationale = []
        if overlap:
            rationale.append(f"перекликается с текущим новостным фоном: {', '.join(overlap)}")
        if low_news_day and topic.get("good_for_low_news_day"):
            rationale.append("день выглядит относительно слабым по плотности сильных новостей")
        if not rationale:
            rationale.append("тема evergreen и полезна аудитории сама по себе")

        scored_topics.append(
            {
                "id": topic.get("id"),
                "title": topic.get("title"),
                "category": topic.get("category"),
                "format_hint": topic.get("format_hint"),
                "reader_value": topic.get("reader_value"),
                "score": score,
                "signal_overlap": overlap,
                "selection_rationale": "; ".join(rationale),
            }
        )

    scored_topics.sort(key=lambda item: item["score"], reverse=True)
    recommended_topics = _select_recommended_topics(scored_topics, limit=3)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    payload = {
        "run_timestamp": timestamp,
        "low_news_day": low_news_day,
        "publish_count": publish_count,
        "editorial_watchlist_count": editorial_watchlist_count,
        "author_name": author_profile.get("profile", {}).get("name"),
        "recommended_count": len(recommended_topics),
        "recommended_topics": recommended_topics,
        "all_scored_topics": scored_topics,
    }

    out_dir = Path(__file__).resolve().parent.parent / "data" / "evergreen_queue"
    out_dir.mkdir(parents=True, exist_ok=True)
    run_path = out_dir / f"evergreen_queue_{timestamp}.json"
    latest_path = out_dir / "latest.json"

    with run_path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)

    with latest_path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)

    return run_path, payload


if __name__ == "__main__":
    run_path, payload = generate_evergreen_queue()
    print(f"Evergreen queue saved: {run_path}")
    print(
        "recommended topics: "
        f"{payload['recommended_count']} | "
        f"low_news_day={payload['low_news_day']}"
    )
    for topic in payload["recommended_topics"]:
        print(f"- {topic['title']}")
        print(f"  rationale: {topic['selection_rationale']}")
