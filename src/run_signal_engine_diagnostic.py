from pathlib import Path

from author_attention import evaluate_author_attention
from author_control_panel_config import (
    build_author_control_panel_from_build,
    load_author_build,
)
from author_prioritization import evaluate_author_priority
from opinion_environment import load_context_signals, load_opinion_environment
from signal_diagnostics import build_signal_diagnostic_row, format_signal_diagnostics
from signal_normalization import normalize_manual_signal
from signal_novelty import apply_signal_novelty
from signal_typing import apply_signal_typing


PROJECT_ROOT = Path(__file__).resolve().parent.parent
AUTHOR_BUILD_PATHS = {
    "default": PROJECT_ROOT / "config" / "authors" / "default.yaml",
    "petrolium": PROJECT_ROOT / "config" / "authors" / "petrolium.yaml",
    "bankster": PROJECT_ROOT / "config" / "authors" / "bankster.yaml",
}


def _prepare_signal(signal):
    return apply_signal_novelty(apply_signal_typing(signal))


def _curated_official_and_news_signals():
    signals = []
    signals.append(
        normalize_manual_signal(
            {
                "title": "Federal Reserve issues FOMC statement",
                "summary": (
                    "ФРС сохранила ставку и оставила рынку сигнал, что дальнейшая "
                    "траектория зависит от инфляции, рынка труда и финансовых условий."
                ),
                "key_facts": [
                    "FOMC maintained the target range for the federal funds rate.",
                    "The statement emphasized inflation, labor market and risks to the outlook.",
                ],
                "numeric_facts": ["target range unchanged", "inflation remains above 2%"],
                "related_topics": ["fed", "fomc", "rates", "inflation", "labor_market"],
                "content_type": "event",
                "evidence_density": "medium",
                "has_primary_source": True,
            },
            source_meta={
                "source_id": "federal_reserve",
                "source_name": "Federal Reserve / FOMC",
                "source_type": "official",
                "primary_status": "official",
                "reliability_tier": "high",
                "language": "en",
                "region": "US",
            },
        )
    )
    signals.append(
        normalize_manual_signal(
            {
                "title": "EIA releases Short-Term Energy Outlook amid Middle East conflict",
                "summary": (
                    "EIA обновляет прогноз по нефти и газу на фоне конфликта на Ближнем "
                    "Востоке, скачка Brent и риска перебоев поставок."
                ),
                "key_facts": [
                    "EIA released a new Short-Term Energy Outlook.",
                    "The forecast discusses Brent, production, supply risk and Middle East conflict.",
                ],
                "numeric_facts": ["Brent price shock", "oil production forecast updated"],
                "related_topics": ["eia", "oil", "brent", "energy", "geopolitical_risk", "inflation"],
                "content_type": "event",
                "evidence_density": "medium",
                "has_primary_source": True,
            },
            source_meta={
                "source_id": "eia",
                "source_name": "U.S. Energy Information Administration",
                "source_type": "official",
                "primary_status": "official",
                "reliability_tier": "high",
                "language": "en",
                "region": "US",
            },
        )
    )
    signals.append(
        normalize_manual_signal(
            {
                "title": "Рубль ослаб на фоне ожиданий по ставке, нефти и бюджетным операциям",
                "summary": (
                    "Деловые медиа связывают движение рубля с ожиданиями по ставке, "
                    "ценой нефти, бюджетными платежами и спросом на валюту."
                ),
                "key_facts": [
                    "Рубль снизился против доллара.",
                    "Участники рынка обсуждают ставку, нефть и бюджетные операции.",
                ],
                "numeric_facts": ["рубль снизился", "нефть влияет на экспортную выручку"],
                "related_topics": ["ruble", "fx", "rates", "oil", "budget", "liquidity"],
                "content_type": "weak_event",
                "evidence_density": "low",
            },
            source_meta={
                "source_id": "rbc",
                "source_name": "РБК",
                "source_type": "media",
                "primary_status": "media",
                "reliability_tier": "medium",
                "language": "ru",
                "region": "RU",
            },
        )
    )
    return [_prepare_signal(signal) for signal in signals]


def _load_author_panels():
    panels = []
    for build_id, path in AUTHOR_BUILD_PATHS.items():
        author_build = load_author_build(path)
        panel = build_author_control_panel_from_build(author_build, format_type="macro_note")
        panels.append((build_id, panel))
    return panels


def _build_test_signals():
    signals = []
    signals.extend(_curated_official_and_news_signals())
    signals.extend(load_opinion_environment())
    signals.extend(load_context_signals())
    return signals


def run_diagnostic():
    panels = _load_author_panels()
    signals = _build_test_signals()
    print("Author-Adaptive Signal Engine Diagnostic v1")
    print(f"authors: {', '.join(build_id for build_id, _ in panels)}")
    print(f"signals: {len(signals)}")
    print("")

    for signal in signals:
        rows = []
        for _, panel in panels:
            attention = evaluate_author_attention(signal, panel)
            priority = evaluate_author_priority(signal, attention, panel)
            rows.append(build_signal_diagnostic_row(signal, attention, priority))
        print(format_signal_diagnostics(signal, rows))
        print("\n" + "=" * 96 + "\n")


if __name__ == "__main__":
    run_diagnostic()
