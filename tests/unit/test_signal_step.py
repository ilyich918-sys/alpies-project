"""Юнит-тесты сигнального движка (типизация + новизна), порт из alpies."""
from __future__ import annotations

from src.domain.pipeline.models import Candidate, SourceItem
from src.domain.pipeline.steps.signal import signal_step


def _cand(title="Новость", *, source_type="media", primary_status="media", merged=None) -> Candidate:
    return Candidate(
        item=SourceItem(id="1", source_id="s", source_name="X", title=title,
                        source_type=source_type, primary_status=primary_status),
        merged_ids=merged or [],
    )


def test_official_source_typed_official():
    c = signal_step([_cand(source_type="official", primary_status="official")]).output[0]
    assert c.signal_type == "official"


def test_media_source_typed_news():
    c = signal_step([_cand(source_type="media", primary_status="media")]).output[0]
    assert c.signal_type == "news"


def test_novelty_continuation_marker():
    c = signal_step([_cand("ЦБ снова повысил ставку")]).output[0]
    assert c.novelty == "continuation"


def test_novelty_repeated_when_merged():
    c = signal_step([_cand("Ставка повышена", merged=["2", "3"])]).output[0]
    assert c.novelty == "repeated_signal"


def test_novelty_new_by_default():
    c = signal_step([_cand("Уникальное событие")]).output[0]
    assert c.novelty == "new_turn"


def test_trace_has_type_and_novelty():
    c = signal_step([_cand()]).output[0]
    rules = {e.rule for e in c.traces["signal"].entries}
    assert rules == {"signal_type", "novelty"}
