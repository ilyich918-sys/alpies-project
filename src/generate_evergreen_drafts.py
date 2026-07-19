import json
from datetime import datetime
from pathlib import Path

from make_draft import make_evergreen_draft


def generate_evergreen_drafts():
    queue_path = Path(__file__).resolve().parent.parent / "data" / "evergreen_queue" / "latest.json"
    if not queue_path.exists():
        raise FileNotFoundError("evergreen_queue/latest.json not found")

    with queue_path.open("r", encoding="utf-8") as file:
        payload = json.load(file)

    recommended_topics = payload.get("recommended_topics", [])
    draft_candidates = []

    for topic in recommended_topics:
        draft_candidates.append(
            {
                **topic,
                "draft_format": topic.get("format_hint", "educational_post"),
                "draft": make_evergreen_draft(topic),
            }
        )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    draft_payload = {
        "run_timestamp": timestamp,
        "evergreen_queue_timestamp": payload.get("run_timestamp"),
        "draft_count": len(draft_candidates),
        "draft_candidates": draft_candidates,
    }

    out_dir = Path(__file__).resolve().parent.parent / "data" / "evergreen_drafts"
    out_dir.mkdir(parents=True, exist_ok=True)
    run_path = out_dir / f"evergreen_drafts_{timestamp}.json"
    latest_path = out_dir / "latest.json"

    with run_path.open("w", encoding="utf-8") as file:
        json.dump(draft_payload, file, ensure_ascii=False, indent=2)

    with latest_path.open("w", encoding="utf-8") as file:
        json.dump(draft_payload, file, ensure_ascii=False, indent=2)

    return run_path, draft_payload


if __name__ == "__main__":
    run_path, payload = generate_evergreen_drafts()
    print(f"Evergreen drafts saved: {run_path}")
    print(f"draft_count: {payload['draft_count']}")
    for item in payload["draft_candidates"]:
        print(f"- {item['title']} [{item['draft_format']}]")
