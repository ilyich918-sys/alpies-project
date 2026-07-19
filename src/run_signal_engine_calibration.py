from collections import Counter, defaultdict
from pathlib import Path
import json

import yaml

from author_attention import evaluate_author_attention
from author_control_panel_config import build_author_control_panel_from_build, load_author_build
from author_prioritization import evaluate_author_priority
from signal_diagnostics import build_signal_diagnostic_row
from signal_normalization import normalize_manual_signal, normalize_rss_signal
from signal_novelty import apply_signal_novelty
from signal_typing import apply_signal_typing


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CALIBRATION_SET_PATH = PROJECT_ROOT / "config" / "signal_calibration_set.yaml"
SOURCES_PATH = PROJECT_ROOT / "config" / "sources.yaml"
RUN_LATEST_PATH = PROJECT_ROOT / "data" / "runs" / "latest.json"
IDEA_RADAR_LATEST_PATH = PROJECT_ROOT / "data" / "idea_radar" / "latest.json"
AUTHOR_BUILD_PATHS = {
    "default": PROJECT_ROOT / "config" / "authors" / "default.yaml",
    "petrolium": PROJECT_ROOT / "config" / "authors" / "petrolium.yaml",
    "bankster": PROJECT_ROOT / "config" / "authors" / "bankster.yaml",
}


def _load_yaml(path):
    with Path(path).open("r", encoding="utf-8") as file:
        return yaml.safe_load(file) or {}


def _load_json(path):
    path = Path(path)
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def _prepare_signal(signal):
    return apply_signal_novelty(apply_signal_typing(signal))


def _source_lookup():
    payload = _load_yaml(SOURCES_PATH)
    lookup = {}
    for group_name, entries in payload.items():
        if not isinstance(entries, list):
            continue
        for source in entries:
            source_id = source.get("id")
            if source_id:
                lookup[source_id] = {**source, "source_group": group_name}
    return lookup


def _normalize_curated_signal(payload):
    source_meta = payload.get("source") or {}
    signal = normalize_manual_signal(
        payload,
        source_meta=source_meta,
        signal_type=payload.get("signal_type", "other"),
    )
    return _prepare_signal(signal)


def _load_curated_signals():
    payload = _load_yaml(CALIBRATION_SET_PATH)
    return [_normalize_curated_signal(item) for item in payload.get("signals", [])]


def _candidate_to_signal(result, candidate, source_meta):
    item = {
        "source_id": result.get("source_id", ""),
        "source_name": result.get("source_name", ""),
        "title": candidate.get("title", ""),
        "link": candidate.get("source_url") or candidate.get("link", ""),
        "source_url": candidate.get("source_url") or candidate.get("link", ""),
        "rss_summary": candidate.get("rss_summary", ""),
        "source_excerpt": candidate.get("source_excerpt", ""),
        "published_at": candidate.get("published_at", ""),
        "guid": candidate.get("guid", ""),
        "reading_status": candidate.get("reading_status", ""),
        "reading_method": candidate.get("reading_method", ""),
    }
    factual_brief = {
        "content_type": candidate.get("content_type", "other"),
        "reading_status": candidate.get("reading_status", ""),
        "reading_method": candidate.get("reading_method", ""),
        "key_facts": candidate.get("key_facts", []),
        "numeric_signals": candidate.get("numeric_signals", []),
        "material_highlights": candidate.get("material_highlights", []),
        "factual_anchor": candidate.get("factual_anchor", ""),
        "factual_takeaway": candidate.get("factual_takeaway", ""),
    }
    return _prepare_signal(normalize_rss_signal(item, factual_brief, source_meta=source_meta))


def _load_real_run_signals(limit=12):
    payload = _load_json(RUN_LATEST_PATH)
    lookup = _source_lookup()
    signals = []
    for result in payload.get("results", []):
        source_id = result.get("source_id")
        source_meta = lookup.get(source_id, {})
        for candidate in result.get("top_candidates", []) or []:
            if not candidate.get("title"):
                continue
            signals.append(_candidate_to_signal(result, candidate, source_meta))
            if len(signals) >= limit:
                return signals
    return signals


def _load_idea_radar_signals(limit=6):
    payload = _load_json(IDEA_RADAR_LATEST_PATH)
    lookup = _source_lookup()
    signals = []
    for topic in payload.get("topics", []) or []:
        source_id = topic.get("source_id", "")
        source_meta = lookup.get(source_id, {})
        signal = normalize_manual_signal(
            {
                "title": topic.get("title", ""),
                "summary": topic.get("decision_reason") or topic.get("next_step_reason") or "",
                "content_type": topic.get("content_type") or "weak_event",
                "related_topics": [],
                "evidence_density": "low",
            },
            source_meta={
                "source_id": source_id,
                "source_name": topic.get("source_name", source_id),
                "source_type": source_meta.get("source_type", "media"),
                "primary_status": source_meta.get("primary_status", "media"),
                "reliability_tier": source_meta.get("reliability_tier", "medium"),
                "language": source_meta.get("language", "ru"),
                "region": source_meta.get("region", "GLOBAL"),
            },
            signal_type="news",
        )
        signals.append(_prepare_signal(signal))
        if len(signals) >= limit:
            return signals
    return signals


def _dedup_signals(signals, limit=40):
    seen = set()
    deduped = []
    for signal in signals:
        key = (
            (signal.get("content") or {}).get("title", "").lower(),
            (signal.get("source") or {}).get("source_id", ""),
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(signal)
        if len(deduped) >= limit:
            break
    return deduped


def _load_author_panels():
    panels = []
    for build_id, path in AUTHOR_BUILD_PATHS.items():
        author_build = load_author_build(path)
        panel = build_author_control_panel_from_build(author_build, format_type="macro_note")
        panels.append((build_id, panel))
    return panels


def _evaluate_signals(signals, panels):
    evaluated = []
    for signal in signals:
        rows = []
        for build_id, panel in panels:
            attention = evaluate_author_attention(signal, panel)
            priority = evaluate_author_priority(signal, attention, panel)
            row = build_signal_diagnostic_row(signal, attention, priority)
            row["build_id"] = build_id
            rows.append(row)
        evaluated.append({"signal": signal, "rows": rows, "flags": _flag_suspicious(signal, rows)})
    return evaluated


def _signal_text(signal):
    content = signal.get("content") or {}
    topics = signal.get("topics") or {}
    return " ".join(
        [
            content.get("title", ""),
            content.get("summary", ""),
            content.get("excerpt", ""),
            " ".join(topics.get("topic_hints") or []),
            " ".join(topics.get("opinion_claims") or []),
        ]
    ).lower()


def _row(rows, build_id):
    return next((row for row in rows if row.get("build_id") == build_id), {})


def _flag_suspicious(signal, rows):
    flags = []
    text = _signal_text(signal)
    typing = signal.get("typing") or {}
    state = signal.get("state") or {}
    scores = [row["attention_score"] for row in rows]
    categories = {row["attention_category"] for row in rows}
    moves = {row["author_move"] for row in rows}

    if max(scores) - min(scores) <= 8 and len(categories) <= 1 and len(moves) <= 1:
        flags.append("low_author_differentiation")

    recurring_count = sum(1 for row in rows if row["attention_category"] == "recurring_line")
    if typing.get("context_subtype") == "none" and recurring_count >= 2:
        flags.append("recurring_line_maybe_too_broad")

    background_recurring_count = sum(1 for row in rows if row["attention_category"] == "recurring_line")
    if typing.get("context_subtype") == "background_context" and background_recurring_count >= 2:
        flags.append("background_context_treated_as_active_recurring")

    petrolium = _row(rows, "petrolium")
    bankster = _row(rows, "bankster")

    is_fomc = any(marker in text for marker in ["fomc", "federal reserve", "фрс"])
    has_energy_or_metals = any(marker in text for marker in ["oil", "brent", "wti", "gold", "нефт", "золот"])
    if is_fomc and not has_energy_or_metals and petrolium.get("attention_category") in {"core_beat", "recurring_line"}:
        flags.append("petrolium_fomc_core_or_recurring_check")

    is_energy = any(marker in text for marker in ["oil", "brent", "wti", "opec", "eia", "energy", "нефт", "газ", "энерг"])
    has_monetary_channel = any(marker in text for marker in ["inflation", "rate", "rates", "fx", "dollar", "рубл", "ставк", "инфляц", "центробанк"])
    if (
        is_energy
        and not has_monetary_channel
        and bankster.get("attention_category") in {"core_beat", "recurring_line"}
        and bankster.get("attention_score", 0) >= 45
    ):
        flags.append("bankster_energy_core_without_monetary_channel")

    if typing.get("signal_type") == "opinion":
        high_opinion_count = sum(1 for row in rows if row["priority_band"] == "high")
        if high_opinion_count >= 2 and state.get("evidence_density") in {"thin", "low"}:
            flags.append("opinion_priority_maybe_too_high_for_low_evidence")

    if typing.get("context_subtype") == "background_context":
        high_count = sum(1 for row in rows if row["priority_band"] in {"high", "medium"})
        if high_count >= 2:
            flags.append("background_context_priority_maybe_too_high")

    return flags


def _summarize_by_author(evaluated):
    summary = defaultdict(lambda: {"attention": [], "priority": [], "categories": Counter(), "moves": Counter(), "high_priority": 0})
    for item in evaluated:
        for row in item["rows"]:
            bucket = summary[row["build_id"]]
            bucket["attention"].append(row["attention_score"])
            bucket["priority"].append(row["priority_score"])
            bucket["categories"][row["attention_category"]] += 1
            bucket["moves"][row["author_move"]] += 1
            if row["priority_band"] == "high":
                bucket["high_priority"] += 1
    return summary


def _type_breakdown(signals):
    counter = Counter()
    for signal in signals:
        typing = signal.get("typing") or {}
        key = typing.get("signal_type", "other")
        if key == "context":
            key = f"context/{typing.get('context_subtype', 'none')}"
        counter[key] += 1
    return counter


def _print_summary(signals, evaluated):
    print("Author Attention Calibration v1")
    print(f"signals: {len(signals)}")
    print("type breakdown:")
    for key, value in _type_breakdown(signals).most_common():
        print(f"- {key}: {value}")

    print("\n=== Author Summary ===")
    for build_id, bucket in _summarize_by_author(evaluated).items():
        avg_attention = sum(bucket["attention"]) / max(1, len(bucket["attention"]))
        avg_priority = sum(bucket["priority"]) / max(1, len(bucket["priority"]))
        print(
            f"{build_id}: avg_attention={avg_attention:.1f}, "
            f"avg_priority={avg_priority:.1f}, high_priority={bucket['high_priority']}"
        )
        print(f"  categories: {dict(bucket['categories'].most_common(5))}")
        print(f"  moves: {dict(bucket['moves'].most_common(5))}")


def _print_signal_table(evaluated):
    print("\n=== Signal Review ===")
    for index, item in enumerate(evaluated, start=1):
        signal = item["signal"]
        typing = signal.get("typing") or {}
        content = signal.get("content") or {}
        print(
            f"\n[{index}] {content.get('title', '')}\n"
            f"type={typing.get('signal_type')} "
            f"context={typing.get('context_subtype')} "
            f"opinion_role={typing.get('opinion_role')}"
        )
        for row in item["rows"]:
            print(
                f"  {row['build_id']}: "
                f"A={row['attention_score']} {row['attention_category']} | "
                f"P={row['priority_score']} {row['priority_band']} | "
                f"trigger={row['trigger_type']} | move={row['author_move']} | "
                f"next={row['recommended_next_step']}"
            )
        if item["flags"]:
            print("  flags: " + ", ".join(item["flags"]))


def _print_flags_and_tuning(evaluated):
    flag_counter = Counter(flag for item in evaluated for flag in item["flags"])
    print("\n=== Suspicious Cases ===")
    if not flag_counter:
        print("No suspicious cases flagged by v1 heuristics.")
    else:
        for flag, count in flag_counter.most_common():
            print(f"- {flag}: {count}")
        for item in evaluated:
            if not item["flags"]:
                continue
            title = (item["signal"].get("content") or {}).get("title", "")
            print(f"  * {title}: {', '.join(item['flags'])}")

    print("\n=== Targeted Tuning Proposals ===")
    proposals = []
    if flag_counter.get("recurring_line_maybe_too_broad") or flag_counter.get("background_context_treated_as_active_recurring"):
        proposals.append("сузить serial/continuity matching: background_context не должен становиться recurring_line без active_continuity или сильного serial-theme hit")
    if flag_counter.get("petrolium_fomc_core_or_recurring_check"):
        proposals.append("для Петроллиума ослабить pure FOMC/rates совпадение, если нет oil/gold/dollar/geopolitical/resource channel")
    if flag_counter.get("bankster_energy_core_without_monetary_channel"):
        proposals.append("для Банкстера energy-сигналы без inflation/rates/fx/liquidity channel переводить в adjacent_beat, а не core/recurring")
    if flag_counter.get("opinion_priority_maybe_too_high_for_low_evidence"):
        proposals.append("для opinion signals с low/thin evidence ограничить high priority, кроме adversarial_voice + strong core beat")
    if flag_counter.get("low_author_differentiation"):
        proposals.append("добавить более жесткие author-specific penalties: off-domain official/news signals должны сильнее расходиться между builds")
    if not proposals:
        proposals.append("широкий рефактор не нужен; следующий шаг — подключить automatic real-signal diagnostic ingestion и накапливать ручные labels")
    for proposal in proposals:
        print(f"- {proposal}")


def run_calibration():
    curated = _load_curated_signals()
    real_run = _load_real_run_signals(limit=12)
    idea = _load_idea_radar_signals(limit=6)
    signals = _dedup_signals(curated + real_run + idea, limit=40)
    panels = _load_author_panels()
    evaluated = _evaluate_signals(signals, panels)
    _print_summary(signals, evaluated)
    _print_signal_table(evaluated)
    _print_flags_and_tuning(evaluated)


if __name__ == "__main__":
    run_calibration()
