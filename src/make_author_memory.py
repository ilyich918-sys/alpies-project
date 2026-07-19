import json
from collections import Counter, defaultdict
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
RUNS_DIR = PROJECT_ROOT / "data" / "runs"
AUTHOR_MEMORY_DIR = PROJECT_ROOT / "data" / "author_memory"

_MEMORY_CACHE = None


def _load_recent_run_payloads(limit=6):
    if not RUNS_DIR.exists():
        return []

    payloads = []
    for path in sorted(RUNS_DIR.glob("run_*.json"))[-limit:]:
        try:
            payloads.append(json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            continue
    return payloads


def _iter_relevant_candidates(payloads):
    for payload in payloads:
        for result in payload.get("results", []):
            for candidate in result.get("top_candidates", []):
                if candidate.get("decision") not in {"publish", "watchlist"}:
                    continue

                author_context = candidate.get("author_candidate_context") or {}
                yield {
                    "title": candidate.get("title", ""),
                    "theme": author_context.get("theme", ""),
                    "series_theme": author_context.get("series_theme", ""),
                }


def _build_memory_payload():
    payloads = _load_recent_run_payloads()
    theme_counter = Counter()
    series_counter = Counter()
    titles_by_theme = defaultdict(list)
    titles_by_series = defaultdict(list)

    for item in _iter_relevant_candidates(payloads):
        theme = item.get("theme", "")
        series_theme = item.get("series_theme", "")
        title = item.get("title", "")

        if theme:
            theme_counter[theme] += 1
            if title and title not in titles_by_theme[theme]:
                titles_by_theme[theme].append(title)

        if series_theme:
            series_counter[series_theme] += 1
            if title and title not in titles_by_series[series_theme]:
                titles_by_series[series_theme].append(title)

    recurring_themes = [
        {
            "theme": theme,
            "recent_count": count,
            "recent_titles": titles_by_theme.get(theme, [])[:4],
        }
        for theme, count in theme_counter.most_common(8)
    ]

    ongoing_narratives = [
        {
            "series_theme": series_theme,
            "recent_count": count,
            "recent_titles": titles_by_series.get(series_theme, [])[:4],
        }
        for series_theme, count in series_counter.most_common(8)
        if series_theme
    ]

    return {
        "run_count": len(payloads),
        "recurring_themes": recurring_themes,
        "ongoing_narratives": ongoing_narratives,
    }


def load_author_memory(force_refresh=False):
    global _MEMORY_CACHE

    if _MEMORY_CACHE is not None and not force_refresh:
        return _MEMORY_CACHE

    latest_path = AUTHOR_MEMORY_DIR / "latest.json"
    if latest_path.exists() and not force_refresh:
        try:
            _MEMORY_CACHE = json.loads(latest_path.read_text(encoding="utf-8"))
            return _MEMORY_CACHE
        except Exception:
            pass

    _MEMORY_CACHE = _build_memory_payload()
    return _MEMORY_CACHE


def save_author_memory():
    payload = _build_memory_payload()
    AUTHOR_MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    latest_path = AUTHOR_MEMORY_DIR / "latest.json"
    latest_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    global _MEMORY_CACHE
    _MEMORY_CACHE = payload
    return latest_path, payload


def build_author_memory_context(author_candidate_context):
    memory = load_author_memory()
    theme = author_candidate_context.get("theme", "")
    series_theme = author_candidate_context.get("series_theme", "")

    theme_entry = next(
        (
            item
            for item in memory.get("recurring_themes", [])
            if item.get("theme") == theme
        ),
        None,
    )
    series_entry = next(
        (
            item
            for item in memory.get("ongoing_narratives", [])
            if item.get("series_theme") == series_theme
        ),
        None,
    )

    recent_theme_count = (theme_entry or {}).get("recent_count", 0)
    recent_series_count = (series_entry or {}).get("recent_count", 0)

    continuity_mode = "fresh"
    continuity_reason = ""
    if recent_series_count >= 2 and series_theme:
        continuity_mode = "serial_continuation"
        continuity_reason = "это уже не разовый сюжет, а продолжение серийной авторской линии"
    elif recent_theme_count >= 2 and theme:
        continuity_mode = "recurring_theme"
        continuity_reason = "тема уже повторяется в повестке и начинает складываться в устойчивую линию"

    return {
        "continuity_mode": continuity_mode,
        "continuity_reason": continuity_reason,
        "recent_theme_count": recent_theme_count,
        "recent_series_count": recent_series_count,
        "recent_theme_titles": (theme_entry or {}).get("recent_titles", [])[:3],
        "recent_series_titles": (series_entry or {}).get("recent_titles", [])[:3],
    }
