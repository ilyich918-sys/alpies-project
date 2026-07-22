"""Конфигурация критериев шагов — то, что крутит настройщик.

Критерии — это ДАННЫЕ (Pydantic-модели), а не код. UI редактирует эти модели,
шаги лишь применяют их. `PipelineConfig` — агрегат конфигов всех шагов.
"""
from __future__ import annotations

from pydantic import BaseModel, Field


# --- Score ------------------------------------------------------------------


class MarkerGroup(BaseModel):
    """Группа слов-маркеров с общим весом (может быть отрицательным)."""

    name: str
    weight: int
    markers: list[str] = Field(default_factory=list)


class ScoringConfig(BaseModel):
    """Критерии шага Score."""

    content_type_scores: dict[str, int] = Field(
        default_factory=lambda: {"event": 3, "weak_event": 1, "non_event": 0}
    )
    marker_groups: list[MarkerGroup] = Field(default_factory=list)
    tier1_sources: list[str] = Field(default_factory=list)
    tier1_bonus: int = 2
    tier2_sources: list[str] = Field(default_factory=list)
    tier2_bonus: int = 1
    # Issuer watchlist (голубые фишки). Бонус даётся РАЗОВО за наличие, tier1
    # имеет приоритет над tier2 (как в alpies score_candidate).
    issuer_tier1: list[str] = Field(default_factory=list)
    issuer_tier1_bonus: int = 5
    issuer_tier2: list[str] = Field(default_factory=list)
    issuer_tier2_bonus: int = 3
    threshold: int = 5  # passed = score >= threshold
    # Примечание: Score считает по ЗАГОЛОВКУ + ТЕЛУ статьи (материал без тела в скоринг
    # не попадает — отсеивается в run_pipeline). Отдельного «веса тела» нет: тело и есть основа.


# --- Dedup ------------------------------------------------------------------


class DedupConfig(BaseModel):
    """Критерии шага Dedup (склейка похожих заголовков)."""

    # Порог Jaccard по значимым словам заголовка: >= → тот же кластер.
    similarity_threshold: float = 0.6
    # Слова короче этой длины игнорируются при сравнении.
    min_word_len: int = 4
    # Гибрид: «почти дубль» по заголовку (в полосе чуть ниже порога) подтверждается
    # телом статьи. Так склеиваются перепечатки с разными заголовками. 0 → выкл.
    body_verify_band: float = 0.15         # ширина полосы под порогом
    body_similarity_threshold: float = 0.5  # порог Jaccard по телу для подтверждения
    body_lead_chars: int = 600             # сколько символов тела берём для сверки


# --- Decide -----------------------------------------------------------------


class DecideConfig(BaseModel):
    """Критерии шага Decide: по баллу выбирается редакционное решение."""

    publish_threshold: int = 7
    watchlist_threshold: int = 5
    digest_threshold: int = 3
    # score < digest_threshold → skip


# --- Format -----------------------------------------------------------------


class FormatRule(BaseModel):
    """Правило: если в заголовке есть маркер — назначить формат."""

    fmt: str
    markers: list[str] = Field(default_factory=list)


class FormatConfig(BaseModel):
    """Критерии шага Format. Первое сработавшее правило побеждает."""

    rules: list[FormatRule] = Field(default_factory=list)
    default_format: str = "market_navigation"


# --- Агрегат ----------------------------------------------------------------


class PipelineConfig(BaseModel):
    """Критерии всего пайплайна (снимок сохраняется вместе с прогоном)."""

    scoring: ScoringConfig = Field(default_factory=ScoringConfig)
    dedup: DedupConfig = Field(default_factory=DedupConfig)
    decide: DecideConfig = Field(default_factory=DecideConfig)
    fmt: FormatConfig = Field(default_factory=FormatConfig)


def default_scoring_config() -> ScoringConfig:
    """Дефолтные критерии Score (перенос из alpies main.py:score_candidate)."""
    return ScoringConfig(
        content_type_scores={"event": 3, "weak_event": 1, "non_event": 0},
        marker_groups=[
            MarkerGroup(
                name="positive",
                weight=2,
                markers=[
                    "ставк", "ruonia", "miacr", "валют", "своп", "рубл",
                    "доходност", "офз", "нефт", "инфляц", "ценных бумаг", "депозит",
                ],
            ),
            MarkerGroup(
                name="negative",
                weight=-2,
                markers=[
                    "обзор", "сведения", "инсайдерская информация",
                    "проекты нормативных документов",
                ],
            ),
            MarkerGroup(
                name="global_market",
                weight=1,
                markers=[
                    "brent", "wti", "crude", "газ", "lng", "золот", "серебр",
                    "fomc", "fed", "ecb", "cpi", "opec", "доллар", "юан",
                ],
            ),
        ],
        tier1_sources=["банк россии", "цб"],
        tier1_bonus=2,
        tier2_sources=["минфин"],
        tier2_bonus=1,
        issuer_tier1=[
            "Сбербанк", "ВТБ", "Газпром", "Лукойл", "Роснефть", "НОВАТЭК",
            "Норникель", "Полюс", "Северсталь", "НЛМК", "ММК", "Сургутнефтегаз",
            "Татнефть", "МТС", "Яндекс", "X5 Group", "Магнит", "Интер РАО",
            "Московская биржа", "АФК Система", "Газпром нефть", "Транснефть",
            "Россети", "РусГидро", "ФосАгро",
        ],
        issuer_tier1_bonus=5,
        issuer_tier2=[
            "ЕвроХим", "СИБУР", "Ростелеком", "АЛРОСА", "VK", "Совкомбанк",
            "Т-Технологии", "СПБ Биржа", "ПИК", "Самолет", "ЛСР", "Эталон",
            "Сегежа Групп", "Мечел", "Русал", "ТМК", "РЖД", "Bloomberg",
        ],
        issuer_tier2_bonus=3,
        threshold=5,
    )


def default_format_config() -> FormatConfig:
    """Дефолтные правила выбора редакционного блока."""
    return FormatConfig(
        rules=[
            FormatRule(fmt="trading_analysis", markers=["покупать", "продавать", "лонг", "шорт", "уровень"]),
            FormatRule(fmt="forecast_analysis", markers=["прогноз", "ожида", "сценар", "риск"]),
            FormatRule(fmt="explanatory_analysis", markers=["почему", "что значит", "как ", "разбор"]),
        ],
        default_format="market_navigation",
    )


def default_pipeline_config() -> PipelineConfig:
    """Полный дефолтный конфиг пайплайна."""
    return PipelineConfig(
        scoring=default_scoring_config(),
        dedup=DedupConfig(),
        decide=DecideConfig(),
        fmt=default_format_config(),
    )
