"""Юнит-тесты шага Score (чистая функция над Candidate)."""
from __future__ import annotations

from src.domain.pipeline.config import MarkerGroup, ScoringConfig, default_scoring_config
from src.domain.pipeline.models import Candidate, SourceItem
from src.domain.pipeline.steps.score import score_step


def _cand(title: str, *, source_name: str = "РБК", content_type: str = "event") -> Candidate:
    return Candidate(
        item=SourceItem(
            id="x", source_id="s", source_name=source_name, title=title, content_type=content_type
        )
    )


def test_strong_event_passes_threshold():
    cand = score_step([_cand("Банк России повысил ключевую ставку", source_name="Банк России")],
                      default_scoring_config()).output[0]
    # event(+3) + "ставк"(+2) + tier1 "банк россии"(+2) = 7 >= 5
    assert cand.score == 7
    assert cand.passed is True


def test_negative_markers_reduce_score():
    cand = score_step([_cand("Обзор рисков", content_type="weak_event")],
                      default_scoring_config()).output[0]
    assert cand.score == -1
    assert cand.passed is False


def test_threshold_is_configurable():
    items = [_cand("Инфляция ускорилась")]  # event(+3) + "инфляц"(+2) = 5
    assert score_step(items, default_scoring_config().model_copy(update={"threshold": 5})).output[0].passed is True
    assert score_step(items, default_scoring_config().model_copy(update={"threshold": 6})).output[0].passed is False


def test_trace_explains_every_contribution():
    config = ScoringConfig(
        content_type_scores={"event": 3},
        marker_groups=[MarkerGroup(name="positive", weight=2, markers=["нефт"])],
        threshold=4,
    )
    cand = score_step([_cand("Цены на нефть выросли")], config).output[0]
    trace = cand.traces["score"]
    rules = {e.rule for e in trace.entries}
    assert "content_type" in rules and "marker:positive" in rules
    assert sum(e.contribution for e in trace.entries) == cand.score


def test_issuer_tier1_bonus_once_and_priority_over_tier2():
    config = default_scoring_config()
    # "Газпром" (tier1) + "Русал" (tier2) в одном заголовке → только tier1 (+5), разово
    cand = score_step([_cand("Газпром и Русал договорились о поставках")], config).output[0]
    entries = cand.traces["score"].entries
    rules = [e.rule for e in entries]
    assert "issuer_tier1" in rules
    assert "issuer_tier2" not in rules  # tier1 приоритетнее (elif)
    t1 = next(e for e in entries if e.rule == "issuer_tier1")
    assert t1.contribution == 5  # разовый бонус


def test_issuer_tier2_when_no_tier1():
    config = default_scoring_config()
    cand = score_step([_cand("Мечел отчитался за квартал")], config).output[0]
    rules = [e.rule for e in cand.traces["score"].entries]
    assert "issuer_tier2" in rules and "issuer_tier1" not in rules


def test_output_sorted_by_score_desc():
    items = [_cand("Прочее сообщение", content_type="non_event"),
             _cand("Ставка ЦБ и ОФЗ и инфляция", source_name="Банк России")]
    scores = [c.score for c in score_step(items, default_scoring_config()).output]
    assert scores == sorted(scores, reverse=True)
