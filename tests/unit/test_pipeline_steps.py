"""Юнит-тесты шагов Normalize / Dedup / Decide / Format."""
from __future__ import annotations

from src.domain.pipeline.config import DecideConfig, DedupConfig, default_format_config
from src.domain.pipeline.models import Candidate, SourceItem
from src.domain.pipeline.steps.decide import decide_step
from src.domain.pipeline.steps.dedup import dedup_step
from src.domain.pipeline.steps.format import format_step
from src.domain.pipeline.steps.normalize import normalize_step


def _cand(title: str, *, id: str = "x", source_name: str = "РБК") -> Candidate:
    return Candidate(item=SourceItem(id=id, source_id="s", source_name=source_name, title=title))


# --- Normalize --------------------------------------------------------------


def test_normalize_extracts_numeric_signals_and_cleans_title():
    cand = normalize_step([_cand("Ставка   до 18%  и рост 5.3%")]).output[0]
    assert cand.clean_title == "Ставка до 18% и рост 5.3%"
    assert "18%" in cand.numeric_signals
    assert "5.3%" in cand.numeric_signals


def test_normalize_no_numbers():
    cand = normalize_step([_cand("Рубль укрепился")]).output[0]
    assert cand.numeric_signals == []


# --- Dedup ------------------------------------------------------------------


def test_dedup_merges_similar_titles():
    items = [
        _cand("Банк России повысил ключевую ставку до восемнадцати процентов", id="1"),
        _cand("Банк России повысил ключевую ставку до восемнадцати процентов сегодня", id="2"),
        _cand("Минфин разместил ОФЗ на рекордную сумму", id="3"),
    ]
    normalized = normalize_step(items).output
    out = dedup_step(normalized, DedupConfig(similarity_threshold=0.6)).output
    assert len(out) == 2  # первые два склеились
    rep = next(c for c in out if c.item.id == "1")
    assert "2" in rep.merged_ids


def test_dedup_keeps_distinct_when_threshold_high():
    items = normalize_step([
        _cand("Ставка повышена банком", id="1"),
        _cand("Ставка повышена регулятором", id="2"),
    ]).output
    out = dedup_step(items, DedupConfig(similarity_threshold=0.95)).output
    assert len(out) == 2


# --- Decide -----------------------------------------------------------------


def test_decide_maps_score_to_decision():
    config = DecideConfig(publish_threshold=7, watchlist_threshold=5, digest_threshold=3)
    cands = [
        _cand("a").model_copy(update={"score": 8}),
        _cand("b").model_copy(update={"score": 5}),
        _cand("c").model_copy(update={"score": 3}),
        _cand("d").model_copy(update={"score": 1}),
    ]
    decisions = [c.decision for c in decide_step(cands, config).output]
    assert decisions == ["publish", "watchlist", "digest", "skip"]


# --- Format -----------------------------------------------------------------


def test_format_matches_rule_then_falls_back_to_default():
    config = default_format_config()
    out = format_step([_cand("Почему рубль слабеет"), _cand("Нейтральный заголовок")], config).output
    assert out[0].fmt == "explanatory_analysis"   # по маркеру "почему"
    assert out[1].fmt == config.default_format
