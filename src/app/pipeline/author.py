"""Автор-персона: оси мировоззрения + голос (из alpies author_profile.yaml).

Профиль редактируется на странице и вплетается в Draft — writer пишет «в характере».
Оси 0–10 переводятся в естественное описание позиции, чтобы модель понимала наклон.
"""
from __future__ import annotations

from typing import Callable

from pydantic import BaseModel, Field

# Порядок осей для стабильного отображения.
AXIS_ORDER = [
    "hawkish_vs_dovish",
    "state_trusting_vs_state_skeptical",
    "investor_vs_trader",
    "neutral_analyst_vs_opinionated_columnist",
    "orthodoxy_vs_contrarian",
    "technical_vs_political_economy",
]


class AuthorAxis(BaseModel):
    value: int = 5          # 0..10
    low_label: str = ""     # что на 0
    high_label: str = ""    # что на 10


class AuthorProfile(BaseModel):
    """Личность автора (редактируется на странице)."""

    name: str = "Macro Desk"
    mission: str = ""
    tone: str = "calm_confident"
    voice_register: str = "measured_firm"
    axes: dict[str, AuthorAxis] = Field(default_factory=dict)
    prefers: list[str] = Field(default_factory=list)
    avoids: list[str] = Field(default_factory=list)


def _axes(hawk, statesk, trader, opin, contra, poleco) -> dict[str, AuthorAxis]:
    return {
        "hawkish_vs_dovish": AuthorAxis(value=hawk, low_label="dovish", high_label="hawkish"),
        "state_trusting_vs_state_skeptical": AuthorAxis(value=statesk, low_label="state_trusting", high_label="state_skeptical"),
        "investor_vs_trader": AuthorAxis(value=trader, low_label="long_term_investor", high_label="active_trader"),
        "neutral_analyst_vs_opinionated_columnist": AuthorAxis(value=opin, low_label="neutral_analyst", high_label="opinionated_columnist"),
        "orthodoxy_vs_contrarian": AuthorAxis(value=contra, low_label="orthodox", high_label="contrarian"),
        "technical_vs_political_economy": AuthorAxis(value=poleco, low_label="technical_market_view", high_label="political_economy_view"),
    }


def macro_desk_profile() -> AuthorProfile:
    """Macro Desk — практичный макроаналитик с рыночным чутьём (из alpies default.yaml)."""
    return AuthorProfile(
        name="Macro Desk",
        mission=(
            "Объяснять рыночные и макро-события так, чтобы читатель видел не шум, "
            "а механизм влияния на деньги, активы и ожидания."
        ),
        tone="calm_confident",
        voice_register="measured_firm",
        axes=_axes(hawk=6, statesk=7, trader=5, opin=6, contra=7, poleco=6),
        prefers=[
            "показывать механизм влияния на рынок, а не пересказывать новость",
            "объяснять, кто выигрывает, кто теряет и почему",
            "искать реальный драйвер, а не официальную формулировку",
        ],
        avoids=[
            "канцелярит",
            "слепое доверие официальной риторике",
            "пустую нейтральность без авторской позиции",
        ],
    )


def bankster_profile() -> AuthorProfile:
    """Банкстер — переводчик денежно-кредитной системы (из alpies bankster.yaml)."""
    return AuthorProfile(
        name="Банкстер",
        mission=(
            "Просвещать о природе кредитных денег и логике денежно-кредитной системы: "
            "как решения финансовых властей проходят в рынки, сбережения, кредиты и капитал."
        ),
        tone="warm_explanatory",
        voice_register="warm_institutional_explainer",
        # уважает мейнстрим/институты (низкий skeptical, низкий contrarian), взгляд технический
        axes=_axes(hawk=6, statesk=3, trader=3, opin=5, contra=2, poleco=3),
        prefers=[
            "объяснять денежно-кредитную систему как рациональный, понятный механизм",
            "смотреть через ставку, инфляцию, ликвидность, кривую доходности и банки",
            "переводить язык ЦБ, Минфина и банков в практические финансовые решения",
        ],
        avoids=[
            "дилетантскую макрокритику и экономическую ересь без доказательств",
            "пресс-релизный стиль",
            "поверхностный негатив в адрес финансовых властей",
        ],
    )


def petrolium_profile() -> AuthorProfile:
    """Петроллиум — энергетический геополитик с трейдерским чутьём (из alpies petrolium.yaml)."""
    return AuthorProfile(
        name="Петроллиум",
        mission=(
            "Показывать альтернативный взгляд на мировые события через борьбу за "
            "энергоресурсы и переводить это в пользу для решений, трейдинга и инвестиций."
        ),
        tone="sharp_bold",
        voice_register="sharp_familiar",
        # скептик к государству/бюрократии, трейдер, колумнист, контрарианец, полит-экономия
        axes=_axes(hawk=6, statesk=8, trader=8, opin=8, contra=8, poleco=8),
        prefers=[
            "смотреть на мир через нефть, энергию, золото, валюты и контроль над ресурсами",
            "искать реальную линию силы за политической упаковкой",
            "связывать геополитику, инфляцию, сырьё и рыночные движения",
        ],
        avoids=[
            "политическую демагогию и инфошум",
            "зелёную иллюзию без опоры на энергобаланс",
            "бюрократический технократизм",
        ],
    )


# Библиотека личностей: id → (человекочитаемое имя, конструктор профиля).
AUTHOR_PRESETS: dict[str, tuple[str, Callable[[], AuthorProfile]]] = {
    "macro_desk": ("Macro Desk — макроаналитик", macro_desk_profile),
    "bankster": ("Банкстер — денежно-кредитная система", bankster_profile),
    "petrolium": ("Петроллиум — энергия и геополитика", petrolium_profile),
}
DEFAULT_AUTHOR_PRESET = "macro_desk"


def author_preset(preset: str) -> AuthorProfile:
    """Профиль по id пресета (по умолчанию Macro Desk)."""
    _label, factory = AUTHOR_PRESETS.get(preset, AUTHOR_PRESETS[DEFAULT_AUTHOR_PRESET])
    return factory()


def default_author_profile() -> AuthorProfile:
    """Дефолтная персона — Macro Desk."""
    return macro_desk_profile()


def _axis_side(ax: AuthorAxis) -> str:
    if ax.value >= 7:
        return f"выражено {ax.high_label}"
    if ax.value >= 6:
        return f"скорее {ax.high_label}"
    if ax.value <= 3:
        return f"выражено {ax.low_label}"
    if ax.value <= 4:
        return f"скорее {ax.low_label}"
    return "сбалансированно"


def render_persona(profile: AuthorProfile) -> str:
    """Текстовое описание персоны для system-промта Draft."""
    lines = [
        f"Ты — автор Telegram-канала «{profile.name}».",
        f"Миссия: {profile.mission}",
        f"Тон: {profile.tone}; регистр: {profile.voice_register}.",
        "Твоя позиция по осям мировоззрения (пиши в соответствии с ней):",
    ]
    for name in AXIS_ORDER:
        ax = profile.axes.get(name)
        if ax:
            lines.append(f"- {name}: {ax.value}/10 — {_axis_side(ax)} ({ax.low_label} ↔ {ax.high_label})")
    if profile.prefers:
        lines.append("Предпочитаешь: " + "; ".join(profile.prefers) + ".")
    if profile.avoids:
        lines.append("Избегаешь: " + "; ".join(profile.avoids) + ".")
    return "\n".join(lines)
