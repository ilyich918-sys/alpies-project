"""Точка входа конструктора (Фаза 1).

Запуск (нужны env DATABASE_URL и, в dev-песочнице, RSS_INSECURE_SSL=1):
    DATABASE_URL=postgresql+asyncpg://alpies:alpies@127.0.0.1:5435/alpies \\
        .venv/bin/uvicorn src.app.web.alpies.app:app --reload

Пайплайн: живой RSS (Ingest) → Normalize → Dedup → Score → Decide → Format.
Слева — критерии всех шагов, справа — выход каждого шага с трассой. Прогоны
можно сохранять в PostgreSQL (снимок входа + критериев) и загружать из истории —
пересчёт идёт на замороженных данных снимка.
"""
from __future__ import annotations

from dotenv import load_dotenv

load_dotenv()  # подхватить .env (OPENAI_API_KEY и пр.) до инициализации LLM-клиентов; .env в .gitignore

from datetime import date
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from src.app.pipeline.analytical_brief import (
    AnalyticalBriefConfig,
    build_analytical,
    default_analytical_config,
)
from src.app.pipeline.article_text import enrich_texts
from src.app.pipeline.author import (
    AUTHOR_PRESETS,
    AXIS_ORDER,
    DEFAULT_AUTHOR_PRESET,
    AuthorAxis,
    AuthorProfile,
    author_preset,
    default_author_profile,
)
from src.app.pipeline.draft import (
    DraftConfig,
    build_drafts,
    default_draft_config,
)
from src.app.pipeline.factual_brief import (
    AVAILABLE_MODELS,
    LLMBriefConfig,
    build_briefs,
    default_brief_config,
)
from src.app.pipeline.ingest import collect_items
from src.app.pipeline.orchestrator import RunResult, run_pipeline
from src.domain.pipeline.config import (
    DecideConfig,
    DedupConfig,
    MarkerGroup,
    PipelineConfig,
    ScoringConfig,
    default_format_config,
    default_pipeline_config,
)
from src.domain.pipeline.models import SourceItem
from src.infrastructure.db.engine import SessionFactory
from src.infrastructure.db.repositories.pipeline_run_repo import PipelineRunRepository
from src.shared.log_config import get_logger

logger = get_logger(__name__)

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

app = FastAPI(title="Alpies Configurator", version="0.1.0", redirect_slashes=False)


def _summary(result: RunResult) -> dict:
    """Компактная сводка результата для истории: счётчики шагов и решений."""
    steps = {s.name: s.count for s in result.steps}
    decisions: dict[str, int] = {}
    decide = next((s for s in result.steps if s.name == "decide"), None)
    if decide:
        for cand in decide.candidates:
            key = cand.decision or "skip"
            decisions[key] = decisions.get(key, 0) + 1
    return {"steps": steps, "decisions": decisions}


async def _save_run(config: PipelineConfig, items: list[SourceItem], result: RunResult) -> int:
    """Сохранить прогон (снимок входа + критериев + сводка). Возвращает id."""
    async with SessionFactory() as session:
        repo = PipelineRunRepository(session)
        run = await repo.save(
            item_count=len(items),
            note=f"{len(items)} материалов",
            config=config.model_dump(),
            input_items=[it.model_dump() for it in items],
            summary=_summary(result),
        )
        await session.commit()
        return run.id


async def _recent_runs(limit: int = 12) -> list:
    """История прогонов; при недоступной БД — пустой список (не роняем страницу)."""
    try:
        async with SessionFactory() as session:
            return await PipelineRunRepository(session).list_recent(limit)
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"история прогонов недоступна: {exc}")
        return []


def _split_markers(raw: str) -> list[str]:
    parts: list[str] = []
    for line in raw.replace(",", "\n").splitlines():
        cleaned = line.strip()
        if cleaned:
            parts.append(cleaned)
    return parts


def _int(form, key: str, default: int) -> int:
    try:
        return int(form.get(key, default))
    except (TypeError, ValueError):
        return default


def _float(form, key: str, default: float) -> float:
    try:
        return float(form.get(key, default))
    except (TypeError, ValueError):
        return default


def _config_from_form(form) -> PipelineConfig:
    """Собрать PipelineConfig из данных формы (редактируемые критерии всех шагов)."""
    base = default_pipeline_config()

    # Score: пороговый балл + группы маркеров.
    groups: list[MarkerGroup] = []
    index = 0
    while f"name_{index}" in form:
        groups.append(
            MarkerGroup(
                name=form.get(f"name_{index}", f"group_{index}"),
                weight=_int(form, f"weight_{index}", 0),
                markers=_split_markers(form.get(f"markers_{index}", "")),
            )
        )
        index += 1
    if not groups:
        groups = base.scoring.marker_groups

    issuer_t1 = _split_markers(form["issuer_tier1"]) if "issuer_tier1" in form else base.scoring.issuer_tier1
    issuer_t2 = _split_markers(form["issuer_tier2"]) if "issuer_tier2" in form else base.scoring.issuer_tier2

    scoring = ScoringConfig(
        content_type_scores=base.scoring.content_type_scores,
        marker_groups=groups,
        tier1_sources=base.scoring.tier1_sources,
        tier1_bonus=base.scoring.tier1_bonus,
        tier2_sources=base.scoring.tier2_sources,
        tier2_bonus=base.scoring.tier2_bonus,
        issuer_tier1=issuer_t1,
        issuer_tier1_bonus=_int(form, "issuer_tier1_bonus", base.scoring.issuer_tier1_bonus),
        issuer_tier2=issuer_t2,
        issuer_tier2_bonus=_int(form, "issuer_tier2_bonus", base.scoring.issuer_tier2_bonus),
        threshold=_int(form, "threshold", base.scoring.threshold),
    )

    dedup = DedupConfig(
        similarity_threshold=_float(form, "dedup_threshold", base.dedup.similarity_threshold),
        min_word_len=base.dedup.min_word_len,
    )

    decide = DecideConfig(
        publish_threshold=_int(form, "publish_threshold", base.decide.publish_threshold),
        watchlist_threshold=_int(form, "watchlist_threshold", base.decide.watchlist_threshold),
        digest_threshold=_int(form, "digest_threshold", base.decide.digest_threshold),
    )

    fmt = default_format_config()
    if form.get("default_format"):
        fmt.default_format = form.get("default_format")

    return PipelineConfig(scoring=scoring, dedup=dedup, decide=decide, fmt=fmt)


def _brief_config_from_form(form) -> LLMBriefConfig:
    """Собрать LLMBriefConfig из формы (модель + промты + params)."""
    base = default_brief_config()
    model = form.get("llm_model") or base.model
    if model not in AVAILABLE_MODELS:
        model = base.model
    return LLMBriefConfig(
        model=model,
        system_prompt=form.get("llm_system") or base.system_prompt,
        user_template=form.get("llm_template") or base.user_template,
        max_tokens=_int(form, "llm_max_tokens", base.max_tokens),
        temperature=_float(form, "llm_temperature", base.temperature),
        top_p=_float(form, "llm_top_p", base.top_p),
        limit=_int(form, "llm_limit", base.limit),
    )


def _analytical_config_from_form(form) -> AnalyticalBriefConfig:
    base = default_analytical_config()
    model = form.get("an_model") or base.model
    if model not in AVAILABLE_MODELS:
        model = base.model
    return AnalyticalBriefConfig(
        model=model,
        system_prompt=form.get("an_system") or base.system_prompt,
        user_template=form.get("an_template") or base.user_template,
        max_tokens=_int(form, "an_max_tokens", base.max_tokens),
        temperature=_float(form, "an_temperature", base.temperature),
        top_p=_float(form, "an_top_p", base.top_p),
        limit=_int(form, "an_limit", base.limit),
    )


def _draft_config_from_form(form) -> DraftConfig:
    base = default_draft_config()
    model = form.get("dr_model") or base.model
    if model not in AVAILABLE_MODELS:
        model = base.model
    return DraftConfig(
        model=model,
        system_prompt=form.get("dr_system") or base.system_prompt,
        user_template=form.get("dr_template") or base.user_template,
        max_tokens=_int(form, "dr_max_tokens", base.max_tokens),
        temperature=_float(form, "dr_temperature", base.temperature),
        top_p=_float(form, "dr_top_p", base.top_p),
        limit=_int(form, "dr_limit", base.limit),
    )


def _author_from_form(form) -> AuthorProfile:
    # База — выбранная личность (пресет); поля формы её переопределяют.
    base = author_preset(form.get("author_preset") or DEFAULT_AUTHOR_PRESET)
    axes = {}
    for name in AXIS_ORDER:
        b = base.axes[name]
        axes[name] = AuthorAxis(
            value=max(0, min(10, _int(form, f"axis_{name}", b.value))),
            low_label=b.low_label,
            high_label=b.high_label,
        )
    return AuthorProfile(
        name=form.get("author_name") or base.name,
        mission=form.get("author_mission") or base.mission,
        tone=form.get("author_tone") or base.tone,
        voice_register=form.get("author_register") or base.voice_register,
        axes=axes,
        prefers=_split_markers(form["author_prefers"]) if "author_prefers" in form else base.prefers,
        avoids=_split_markers(form["author_avoids"]) if "author_avoids" in form else base.avoids,
    )


def _page_ctx(config, result, **extra) -> dict:
    ctx = {
        "config": config,
        "result": result,
        "runs": [],
        "loaded_run": None,
        "brief_config": default_brief_config(),
        "analytical_config": default_analytical_config(),
        "draft_config": default_draft_config(),
        "author_profile": default_author_profile(),
        "axis_order": AXIS_ORDER,
        "available_models": AVAILABLE_MODELS,
        "author_presets": [(pid, label) for pid, (label, _f) in AUTHOR_PRESETS.items()],
        "current_preset": DEFAULT_AUTHOR_PRESET,
    }
    ctx.update(extra)
    return ctx


@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    config = default_pipeline_config()
    items, report = await collect_items()
    result = run_pipeline(items, config, ingest_notes=report.notes, sources=report.sources)
    return templates.TemplateResponse(
        request, "configurator.html", _page_ctx(config, result, runs=await _recent_runs())
    )


@app.get("/enrich-status", response_class=HTMLResponse)
async def enrich_status_route(request: Request) -> HTMLResponse:
    """Фрагмент прогресс-бара дочитки. Пока active — сам себя перезапрашивает (poll);
    по завершении — разово подтягивает дочитанное в результаты."""
    from src.app.pipeline.article_text import enrich_status
    return templates.TemplateResponse(request, "_enrich_status.html", {"e": enrich_status()})


@app.get("/usage", response_class=HTMLResponse)
async def usage_route(request: Request) -> HTMLResponse:
    """Плашка расходов LLM по этапам (токены + рубли, курс из ЦБ РФ)."""
    from src.app.web.services.llm_usage_tracker import ensure_rate, stage_totals
    await ensure_rate(date.today().isoformat())
    return templates.TemplateResponse(request, "_usage.html", {"usage": stage_totals()})


@app.get("/author-preset", response_class=HTMLResponse)
async def author_preset_route(request: Request) -> HTMLResponse:
    """Подставить поля выбранной личности в панель «Автор-персона»."""
    pid = request.query_params.get("author_preset") or DEFAULT_AUTHOR_PRESET
    return templates.TemplateResponse(
        request, "_author_fields.html",
        {"author_profile": author_preset(pid), "axis_order": AXIS_ORDER},
    )


@app.post("/run", response_class=HTMLResponse)
async def run(request: Request) -> HTMLResponse:
    form = await request.form()
    config = _config_from_form(form)
    force_refresh = bool(form.get("refresh"))
    items, report = await collect_items(force_refresh=force_refresh)
    result = run_pipeline(items, config, ingest_notes=report.notes, sources=report.sources)
    resp = templates.TemplateResponse(request, "_results.html", {"result": result})
    if force_refresh:
        # «Обновить» запустил новый фоновый сбор — просим прогресс-бар перезапустить опрос.
        resp.headers["HX-Trigger"] = "enrichStarted"
    return resp


@app.post("/save", response_class=HTMLResponse)
async def save(request: Request) -> HTMLResponse:
    """Сохранить текущий прогон в БД, вернуть обновлённую историю."""
    form = await request.form()
    config = _config_from_form(form)
    items, report = await collect_items()  # из кеша — те же данные, что на экране
    result = run_pipeline(items, config, ingest_notes=report.notes, sources=report.sources)
    try:
        run_id = await _save_run(config, items, result)
        logger.info(f"прогон сохранён: #{run_id}")
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"не удалось сохранить прогон: {exc}")
    return templates.TemplateResponse(
        request, "_history.html", {"runs": await _recent_runs(), "loaded_run": None}
    )


@app.post("/brief", response_class=HTMLResponse)
async def brief(request: Request) -> HTMLResponse:
    """LLM factual brief по топ publish-кандидатам (по требованию)."""
    form = await request.form()
    config = _config_from_form(form)
    items, report = await collect_items()
    result = run_pipeline(items, config, ingest_notes=report.notes, sources=report.sources)

    final = next((s for s in result.steps if s.name == "format"), None)
    publish = [c for c in (final.candidates if final else []) if c.decision == "publish"]
    brief_cfg = _brief_config_from_form(form)
    # Дочитываем полный текст статей (content_extractor) → в бриф пойдёт не только заголовок.
    await enrich_texts(publish, limit=brief_cfg.limit)
    from src.app.web.services.llm_usage_tracker import ensure_rate
    await ensure_rate(date.today().isoformat())  # свежий курс USD→RUB перед подсчётом
    payload = await build_briefs(publish, brief_cfg)
    resp = templates.TemplateResponse(request, "_briefs.html", {"briefs": payload})
    resp.headers["HX-Trigger"] = "usageChanged"  # обновить плашку расходов LLM
    return resp


@app.post("/analytical", response_class=HTMLResponse)
async def analytical(request: Request) -> HTMLResponse:
    """LLM analytical brief (факты → рыночный смысл) по топ publish-кандидатам."""
    form = await request.form()
    config = _config_from_form(form)
    items, report = await collect_items()
    result = run_pipeline(items, config, ingest_notes=report.notes, sources=report.sources)

    final = next((s for s in result.steps if s.name == "format"), None)
    publish = [c for c in (final.candidates if final else []) if c.decision == "publish"]
    from src.app.web.services.llm_usage_tracker import ensure_rate
    await ensure_rate(date.today().isoformat())
    payload = await build_analytical(publish, _analytical_config_from_form(form))
    resp = templates.TemplateResponse(request, "_analytical.html", {"an": payload})
    resp.headers["HX-Trigger"] = "usageChanged"
    return resp


@app.post("/draft", response_class=HTMLResponse)
async def draft(request: Request) -> HTMLResponse:
    """LLM draft — текст поста по брифам (кульминация флоу)."""
    form = await request.form()
    config = _config_from_form(form)
    items, report = await collect_items()
    result = run_pipeline(items, config, ingest_notes=report.notes, sources=report.sources)

    final = next((s for s in result.steps if s.name == "format"), None)
    publish = [c for c in (final.candidates if final else []) if c.decision == "publish"]
    from src.app.web.services.llm_usage_tracker import ensure_rate
    await ensure_rate(date.today().isoformat())
    payload = await build_drafts(publish, _draft_config_from_form(form), _author_from_form(form))
    resp = templates.TemplateResponse(request, "_draft.html", {"dr": payload})
    resp.headers["HX-Trigger"] = "usageChanged"
    return resp


@app.get("/runs/{run_id}", response_class=HTMLResponse)
async def load_run(request: Request, run_id: int) -> HTMLResponse:
    """Загрузить сохранённый прогон: пересчёт на снимке входа с его критериями."""
    async with SessionFactory() as session:
        run = await PipelineRunRepository(session).get(run_id)
    if run is None:
        return HTMLResponse("Прогон не найден", status_code=404)

    config = PipelineConfig(**run.config)
    items = [SourceItem(**d) for d in run.input_items]
    note = f"загружен снимок прогона #{run.id} от {run.created_at:%Y-%m-%d %H:%M}"
    result = run_pipeline(items, config, ingest_notes=[note])
    return templates.TemplateResponse(
        request,
        "configurator.html",
        _page_ctx(config, result, runs=await _recent_runs(), loaded_run=run.id),
    )
