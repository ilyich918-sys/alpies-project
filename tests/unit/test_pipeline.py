"""End-to-end тест оркестратора run_pipeline."""
from __future__ import annotations

from src.app.pipeline.orchestrator import run_pipeline
from src.domain.pipeline.config import default_pipeline_config
from src.domain.pipeline.models import SourceItem


def _items() -> list[SourceItem]:
    # У всех есть тело — иначе материал в конвейер не идёт (судим статью, не заголовок).
    return [
        SourceItem(id="1", source_id="cbr", source_name="Банк России",
                   title="Банк России повысил ключевую ставку до 18%", content_type="event",
                   text="Совет директоров Банка России повысил ключевую ставку до 18% годовых."),
        SourceItem(id="2", source_id="rbc", source_name="РБК",
                   title="Банк России повысил ключевую ставку до 18% сегодня", content_type="event",
                   text="Регулятор поднял ключевую ставку до 18% на фоне ускорения инфляции."),
        SourceItem(id="3", source_id="cbr", source_name="Банк России",
                   title="Обзор рисков", content_type="non_event",
                   text="Обзор основных рисков финансовой стабильности за квартал."),
    ]


def test_pipeline_produces_all_step_snapshots_in_order():
    result = run_pipeline(_items(), default_pipeline_config())
    names = [s.name for s in result.steps]
    assert names == ["ingest", "normalize", "dedup", "signal", "score", "decide", "format"]


def test_pipeline_dedup_reduces_count_downstream():
    result = run_pipeline(_items(), default_pipeline_config())
    by = {s.name: s for s in result.steps}
    assert by["ingest"].count == 3
    assert by["dedup"].count == 2          # два похожих склеились
    assert by["format"].count == by["dedup"].count  # дальше число не растёт


def test_pipeline_every_candidate_has_trace_for_each_passed_step():
    result = run_pipeline(_items(), default_pipeline_config())
    fmt_step = next(s for s in result.steps if s.name == "format")
    for cand in fmt_step.candidates:
        # к финалу у кандидата есть трассы всех обогащающих шагов
        assert {"normalize", "dedup", "signal", "score", "decide", "format"} <= set(cand.traces.keys())
        assert cand.decision in {"publish", "watchlist", "digest", "skip"}
        assert cand.fmt is not None


def test_pipeline_snapshots_are_independent():
    # score появляется на шаге score, но НЕ должен «протекать» в снимок ingest
    result = run_pipeline(_items(), default_pipeline_config())
    ingest = next(s for s in result.steps if s.name == "ingest")
    assert all(c.score is None for c in ingest.candidates)
