"""Разбор дат публикации и определение «сегодня» по часовому поясу источника.

Дата статьи = календарная дата её timestamp В ЕГО СОБСТВЕННОМ часовом поясе (то, что
опубликовал издатель), без пересчёта. «Сегодня» считается в TZ источника — так статьи
поздних часов не «утекают» на соседний день из-за расхождения поясов.

Форматы на входе:
  - RFC 822 (RSS pubDate): "Thu, 24 Jul 2026 21:00:00 +0300"
  - ISO 8601 (Atom/trafilatura): "2026-07-24T21:00:00+03:00", "2026-07-24"
"""
from __future__ import annotations

from datetime import date, datetime
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# Дефолтный TZ по языку источника (переопределяется полем Source.timezone).
_TZ_BY_LANG = {"ru": "Europe/Moscow", "en": "UTC"}
_FALLBACK_TZ = "UTC"


def source_timezone(*, timezone: str | None, language: str) -> str:
    """TZ источника: явный override → по языку → UTC."""
    return timezone or _TZ_BY_LANG.get(language, _FALLBACK_TZ)


def _zone(tz: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo(_FALLBACK_TZ)


def parse_dt(raw: str) -> datetime | None:
    """Разобрать дату/время из строки (RFC 822 или ISO 8601). None, если не вышло."""
    s = (raw or "").strip()
    if not s:
        return None
    # RFC 822 (RSS) — с учётом offset
    try:
        dt = parsedate_to_datetime(s)
        if dt is not None:
            return dt
    except (TypeError, ValueError):
        pass
    # ISO 8601 (Atom / trafilatura), в т.ч. дата-только "YYYY-MM-DD"
    for candidate in (s.replace("Z", "+00:00"), s[:10]):
        try:
            return datetime.fromisoformat(candidate)
        except ValueError:
            continue
    return None


def published_date(raw: str) -> date | None:
    """Календарная дата публикации из строки-timestamp (в его собственном поясе)."""
    dt = parse_dt(raw)
    return dt.date() if dt else None  # aware .date() = дата в собственном offset издателя


def today_in(tz: str) -> date:
    """Текущая календарная дата в часовом поясе источника."""
    return datetime.now(_zone(tz)).date()
