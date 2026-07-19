from pathlib import Path

import yaml

from signal_normalization import normalize_context_signal, normalize_opinion_signal
from signal_novelty import apply_signal_novelty
from signal_typing import apply_signal_typing


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OPINION_SOURCES_PATH = PROJECT_ROOT / "config" / "opinion_sources.yaml"
DEFAULT_CONTEXT_SIGNALS_PATH = PROJECT_ROOT / "config" / "context_signals.yaml"


def _load_yaml(path):
    with Path(path).open("r", encoding="utf-8") as file:
        return yaml.safe_load(file) or {}


def load_opinion_environment(path=None):
    payload = _load_yaml(path or DEFAULT_OPINION_SOURCES_PATH)
    sources = {
        source.get("id"): source
        for source in payload.get("opinion_sources", [])
        if source.get("id") and source.get("enabled", True)
    }
    signals = []
    for item in payload.get("manual_opinion_items", []) or []:
        source_meta = sources.get(item.get("source_id"), {})
        if not source_meta:
            continue
        signal = normalize_opinion_signal(
            {
                **item,
                "opinion_role": item.get("opinion_role") or source_meta.get("opinion_role"),
                "ingestion_adapter": source_meta.get("ingestion_adapter", "manual"),
            },
            source_meta={
                "source_id": source_meta.get("id"),
                "source_name": source_meta.get("name"),
                "source_type": source_meta.get("source_type", "opinion_source"),
                "primary_status": source_meta.get("primary_status", "author"),
                "reliability_tier": source_meta.get("reliability_tier", "medium"),
                "language": source_meta.get("language", "ru"),
                "region": source_meta.get("region", "GLOBAL"),
                "source_url": source_meta.get("source_url", ""),
            },
        )
        signals.append(apply_signal_novelty(apply_signal_typing(signal)))
    return signals


def load_context_signals(path=None):
    payload = _load_yaml(path or DEFAULT_CONTEXT_SIGNALS_PATH)
    signals = []
    for item in payload.get("context_signals", []) or []:
        if not item.get("enabled", True):
            continue
        signal = normalize_context_signal(item)
        signals.append(apply_signal_novelty(apply_signal_typing(signal)))
    return signals
