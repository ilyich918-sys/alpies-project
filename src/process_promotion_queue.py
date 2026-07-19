import json
from datetime import datetime
from pathlib import Path

from make_draft import make_draft


def process_promotion_queue():
    project_root = Path(__file__).resolve().parent.parent
    queue_path = project_root / "data" / "promotion_queue" / "latest.json"
    if not queue_path.exists():
        raise FileNotFoundError("promotion_queue/latest.json not found")

    with queue_path.open("r", encoding="utf-8") as file:
        queue_payload = json.load(file)

    auto_draft_candidates = []
    watchlist_review_candidates = []
    hold_items = []

    for item in queue_payload.get("items", []):
        promotion_status = item.get("promotion_status")
        analytical_brief = item.get("analytical_brief") or {}
        recommended_format = item.get("recommended_format") or "market_note"
        draft_preview = item.get("draft_preview") or ""

        if promotion_status == "publish_candidate":
            if not draft_preview and analytical_brief:
                draft_preview = make_draft(
                    analytical_brief,
                    format_type=recommended_format,
                    allow_codex_editor=False,
                    allow_deterministic_fallback=True,
                )

            auto_draft_candidates.append(
                {
                    **item,
                    "semi_auto_status": "draft_ready",
                    "semi_auto_reason": "publish_candidate автоматически поднят в готовый draft-кандидат",
                    "final_format": recommended_format,
                    "final_draft": draft_preview,
                }
            )
        elif promotion_status == "watchlist_candidate":
            watchlist_review_candidates.append(
                {
                    **item,
                    "semi_auto_status": "needs_quick_review",
                    "semi_auto_reason": "watchlist_candidate оставлен на быстрый человеческий просмотр",
                }
            )
        else:
            hold_items.append(
                {
                    **item,
                    "semi_auto_status": "hold",
                    "semi_auto_reason": "недостаточно подтверждения для продвижения дальше",
                }
            )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    payload = {
        "run_timestamp": timestamp,
        "promotion_queue_timestamp": queue_payload.get("run_timestamp"),
        "auto_draft_count": len(auto_draft_candidates),
        "review_count": len(watchlist_review_candidates),
        "hold_count": len(hold_items),
        "auto_draft_candidates": auto_draft_candidates,
        "watchlist_review_candidates": watchlist_review_candidates,
        "hold_items": hold_items,
    }

    out_dir = project_root / "data" / "semi_auto_editorial"
    out_dir.mkdir(parents=True, exist_ok=True)
    run_path = out_dir / f"semi_auto_editorial_{timestamp}.json"
    latest_path = out_dir / "latest.json"

    with run_path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)

    with latest_path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)

    return run_path, payload


if __name__ == "__main__":
    run_path, payload = process_promotion_queue()
    print(f"Semi-auto editorial saved: {run_path}")
    print(
        "draft/review/hold = "
        f"{payload['auto_draft_count']}/"
        f"{payload['review_count']}/"
        f"{payload['hold_count']}"
    )

    if payload["auto_draft_candidates"]:
        print("\n=== Draft Ready ===")
        for item in payload["auto_draft_candidates"]:
            print(f"- {item['title']}")
            print(f"  format: {item['final_format']}")
            print(f"  reason: {item['semi_auto_reason']}")

    if payload["watchlist_review_candidates"]:
        print("\n=== Quick Review ===")
        for item in payload["watchlist_review_candidates"]:
            print(f"- {item['title']}")
            print(f"  reason: {item['promotion_reason']}")
            if item.get("corroboration_count") is not None:
                print(f"  corroboration_count: {item['corroboration_count']}")

    if payload["hold_items"]:
        print("\n=== Hold ===")
        for item in payload["hold_items"]:
            print(f"- {item['title']}")
            print(f"  reason: {item['semi_auto_reason']}")
