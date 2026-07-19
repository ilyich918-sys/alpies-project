import json
import re
from datetime import datetime
from pathlib import Path

from fetch_rss import fetch_rss
from get_rss_sources import get_rss_sources
from load_sources import load_sources
from make_draft import make_draft
from normalize_rss_items import normalize_rss_items


STOPWORDS = {
    "и",
    "в",
    "во",
    "на",
    "по",
    "с",
    "со",
    "за",
    "из",
    "от",
    "до",
    "для",
    "при",
    "под",
    "над",
    "о",
    "об",
    "это",
    "как",
    "что",
    "кто",
    "где",
    "или",
    "но",
    "не",
    "уже",
    "после",
    "ради",
    "фон",
    "ждут",
    "может",
    "будет",
    "года",
    "году",
    "рынка",
    "рынок",
    "инвесторы",
}


def _tokenize(text):
    tokens = re.findall(r"[a-zA-Zа-яА-Я0-9]+", (text or "").lower())
    return [
        token
        for token in tokens
        if len(token) >= 4 and token not in STOPWORDS
    ]


def _extract_keywords(title):
    priority_tokens = []
    generic_tokens = []

    priority_markers = [
        "турц",
        "лир",
        "золот",
        "нефт",
        "доллар",
        "рубл",
        "став",
        "инфля",
        "бюдж",
        "фнб",
        "ипот",
        "иен",
        "санк",
        "войн",
    ]

    for token in _tokenize(title):
        if any(marker in token for marker in priority_markers):
            priority_tokens.append(token)
        else:
            generic_tokens.append(token)

    ordered = []
    for token in priority_tokens + generic_tokens:
        if token not in ordered:
            ordered.append(token)

    return ordered[:8]


def _build_recent_feed_map(sources, rss_lookup):
    runtime_source_sets = sources.get("runtime_source_sets", {})
    source_ids = []
    for group_name in ("core_daily", "reserve_news_context"):
        source_ids.extend(runtime_source_sets.get(group_name, []))

    recent_map = {}
    for source_id in source_ids:
        source = rss_lookup.get(source_id)
        if not source:
            continue
        try:
            rss_items = fetch_rss(source["rss_url"])
            normalized_items = normalize_rss_items(rss_items, source)
            recent_map[source_id] = normalized_items[:20]
        except Exception:
            recent_map[source_id] = []

    return recent_map


def _find_corroboration(item, recent_feed_map, sources_by_id):
    title = item.get("title", "")
    source_id = item.get("source_id")
    keywords = _extract_keywords(title)
    corroborating_hits = []

    for other_source_id, feed_items in recent_feed_map.items():
        if other_source_id == source_id:
            continue

        for feed_item in feed_items:
            other_title = feed_item.get("title", "")
            other_title_lower = other_title.lower()
            overlap = [kw for kw in keywords if kw in other_title_lower]

            if len(overlap) >= 2:
                corroborating_hits.append(
                    {
                        "source_id": other_source_id,
                        "source_name": sources_by_id.get(other_source_id, other_source_id),
                        "title": other_title,
                        "overlap_keywords": overlap,
                    }
                )
                break

    return keywords, corroborating_hits


def _select_format(item):
    analytical_brief = item.get("analytical_brief") or {}
    combined_text = " ".join(
        [
            (item.get("title") or "").lower(),
            analytical_brief.get("context", "").lower(),
            analytical_brief.get("mechanics", "").lower(),
            analytical_brief.get("watchpoints", "").lower(),
        ]
    )

    macro_markers = [
        "став",
        "инфля",
        "fomc",
        "fed",
        "ecb",
        "доллар",
        "рубл",
        "иен",
        "лир",
        "нефт",
        "золот",
        "газ",
        "бюдж",
        "фнб",
        "ипот",
        "доходност",
        "облигац",
    ]

    if any(marker in combined_text for marker in macro_markers):
        return "macro_note"

    return "market_note"


def _promote_item(item, corroborating_hits):
    analytical_brief = item.get("analytical_brief") or {}
    raw_score = item.get("raw_score") or 0
    hit_count = len(corroborating_hits)
    combined_text = " ".join(
        [
            (item.get("title") or "").lower(),
            analytical_brief.get("context", "").lower(),
            analytical_brief.get("mechanics", "").lower(),
        ]
    )

    if hit_count >= 2 and raw_score >= 10:
        return (
            "publish_candidate",
            "тема получила независимые подтверждения и уже выглядит достаточно сильной для полноценного материала",
        )

    if hit_count >= 1:
        return (
            "watchlist_candidate",
            "есть как минимум одно внешнее подтверждение, тему уже можно переводить в наблюдаемый редакционный кейс",
        )

    if raw_score >= 10 and any(
        marker in combined_text for marker in ["став", "инфля", "нефт", "золот", "доллар", "рубл", "лир", "иен"]
    ):
        return (
            "watchlist_candidate",
            "тема пока не подтверждена отдельным источником, но рыночный угол уже достаточно сильный, чтобы вынести ее в редакционное наблюдение",
        )

    return (
        "hold",
        "пока недостаточно внешнего подтверждения, тему лучше оставить в очереди до новых сигналов",
    )


def validate_and_promote():
    project_root = Path(__file__).resolve().parent.parent
    queue_path = project_root / "data" / "development_queue" / "latest.json"
    if not queue_path.exists():
        raise FileNotFoundError("development_queue/latest.json not found")

    with queue_path.open("r", encoding="utf-8") as file:
        queue_payload = json.load(file)

    sources = load_sources()
    rss_sources = get_rss_sources(sources)
    rss_lookup = {source["id"]: source for source in rss_sources}
    sources_by_id = {source["id"]: source["name"] for source in rss_sources}
    recent_feed_map = _build_recent_feed_map(sources, rss_lookup)

    reviewed_items = []

    for item in queue_payload.get("items", []):
        keywords, corroborating_hits = _find_corroboration(
            item, recent_feed_map, sources_by_id
        )
        promotion_status, promotion_reason = _promote_item(item, corroborating_hits)

        if promotion_status == "publish_candidate":
            format_type = _select_format(item)
            draft_preview = make_draft(
                item.get("analytical_brief") or {},
                format_type=format_type,
                allow_codex_editor=False,
                allow_deterministic_fallback=True,
            )
        elif promotion_status == "watchlist_candidate":
            format_type = "watchlist_note"
            draft_preview = make_draft(
                item.get("analytical_brief") or {},
                format_type=format_type,
                allow_codex_editor=False,
                allow_deterministic_fallback=True,
            )
        else:
            format_type = ""
            draft_preview = ""

        reviewed_items.append(
            {
                **item,
                "validation_keywords": keywords,
                "corroboration_count": len(corroborating_hits),
                "corroborating_hits": corroborating_hits,
                "promotion_status": promotion_status,
                "promotion_reason": promotion_reason,
                "recommended_format": format_type,
                "draft_preview": draft_preview,
            }
        )

    publish_candidates = [
        item for item in reviewed_items if item["promotion_status"] == "publish_candidate"
    ]
    watchlist_candidates = [
        item for item in reviewed_items if item["promotion_status"] == "watchlist_candidate"
    ]
    hold_items = [
        item for item in reviewed_items if item["promotion_status"] == "hold"
    ]

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    payload = {
        "run_timestamp": timestamp,
        "source_queue_timestamp": queue_payload.get("run_timestamp"),
        "reviewed_count": len(reviewed_items),
        "publish_candidate_count": len(publish_candidates),
        "watchlist_candidate_count": len(watchlist_candidates),
        "hold_count": len(hold_items),
        "items": reviewed_items,
        "publish_candidates": publish_candidates,
        "watchlist_candidates": watchlist_candidates,
        "hold_items": hold_items,
    }

    out_dir = project_root / "data" / "promotion_queue"
    out_dir.mkdir(parents=True, exist_ok=True)
    run_path = out_dir / f"promotion_queue_{timestamp}.json"
    latest_path = out_dir / "latest.json"

    with run_path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)

    with latest_path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)

    return run_path, payload


if __name__ == "__main__":
    run_path, payload = validate_and_promote()
    print(f"Promotion queue saved: {run_path}")
    print(
        "publish/watchlist/hold = "
        f"{payload['publish_candidate_count']}/"
        f"{payload['watchlist_candidate_count']}/"
        f"{payload['hold_count']}"
    )
