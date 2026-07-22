"""Юнит-тесты: эвристику считаем ПО ТЕЛУ статьи вместе с заголовком.

Материал без тела в конвейер не идёт (откладывается), по заголовку не судим.
"""
from __future__ import annotations

from src.app.pipeline.orchestrator import run_pipeline
from src.domain.pipeline.config import DedupConfig, MarkerGroup, ScoringConfig, default_pipeline_config
from src.domain.pipeline.models import Candidate, SourceItem
from src.domain.pipeline.steps.dedup import dedup_step
from src.domain.pipeline.steps.normalize import normalize_step
from src.domain.pipeline.steps.score import score_step


def _cand(title: str, *, text: str = "", cid: str = "x", content_type: str = "event") -> Candidate:
    return Candidate(
        item=SourceItem(
            id=cid, source_id="s", source_name="РБК", title=title,
            content_type=content_type, text=text,
        )
    )


# --- Score: по телу вместе с заголовком, полный вес ---------------------------

def _cfg(**kw) -> ScoringConfig:
    return ScoringConfig(
        content_type_scores={"event": 0},  # изолируем вклад маркеров
        marker_groups=[MarkerGroup(name="positive", weight=10, markers=["нефт"])],
        threshold=0,
        **kw,
    )


def test_body_marker_scores_full_weight():
    # "нефт" только в теле → полный вес 10 (не пониженный)
    cand = score_step([_cand("Заголовок без маркера", text="Речь о ценах на нефть.")],
                      _cfg()).output[0]
    assert cand.score == 10
    assert any(e.rule == "marker:positive" for e in cand.traces["score"].entries)


def test_title_marker_not_double_counted_with_body():
    # "нефт" и в заголовке, и в теле → маркер засчитан РАЗОВО (полный вес 10)
    cand = score_step([_cand("Цены на нефть", text="Снова про нефть и рынок.")], _cfg()).output[0]
    assert cand.score == 10


def test_issuer_found_in_body():
    cfg = _cfg(issuer_tier1=["Газпром"], issuer_tier1_bonus=5)
    cand = score_step([_cand("Крупная сделка", text="Компания Газпром объявила о слиянии.")],
                      cfg).output[0]
    assert cand.score == 5
    assert any(e.rule == "issuer_tier1" for e in cand.traces["score"].entries)


# --- Normalize: числа из тела -------------------------------------------------

def test_normalize_pulls_numbers_from_body():
    cand = normalize_step([_cand("Ставка изменена", text="Ставка повышена до 18% на фоне роста.")]).output[0]
    assert "18%" in cand.numeric_signals
    assert any(e.rule == "numeric_signal:body" for e in cand.traces["normalize"].entries)


# --- Dedup: near-miss заголовков подтверждается телом -------------------------

def test_dedup_merges_near_miss_by_body():
    body = "Банк России повысил ключевую ставку до восемнадцати процентов на заседании совета."
    cands = [
        _cand("ЦБ поднял ставку до 18 процентов", text=body, cid="a"),
        _cand("Ключевая ставка выросла резко сегодня", text=body, cid="b"),
    ]
    cfg = DedupConfig(similarity_threshold=0.6, min_word_len=4,
                      body_verify_band=0.6, body_similarity_threshold=0.5)
    out = dedup_step(cands, cfg).output
    assert len(out) == 1
    assert out[0].merged_ids == ["b"]


# --- Orchestrator: материал без тела откладывается, не оценивается ------------

def test_pipeline_drops_items_without_body():
    items = [
        SourceItem(id="a", source_id="s", source_name="РБК", title="Есть тело",
                   content_type="event", text="Полный текст статьи про ставку и нефть."),
        SourceItem(id="b", source_id="s", source_name="РБК", title="Нет тела",
                   content_type="event", text=""),
    ]
    res = run_pipeline(items, default_pipeline_config())
    # в конвейер попал только материал с телом
    ingest = [s for s in res.steps if s.name == "ingest"][0]
    assert ingest.count == 1
    assert ingest.candidates[0].item.id == "a"
    # материал без тела — в dropped, не оценён
    assert [it.id for it in res.dropped] == ["b"]
