"""Юнит-тесты дат: разбор timestamp, дата из URL, фильтр «сегодня» по TZ источника."""
from __future__ import annotations

from datetime import date

from src.app.pipeline.date_filter import article_published, classify, date_from_url
from src.domain.pipeline.models import SourceItem
from src.infrastructure.fetch.sources import Source
from src.shared.dates import published_date, source_timezone


# --- published_date: дата в собственном поясе timestamp -----------------------

def test_published_date_rfc822_keeps_publisher_offset():
    # 23:30 +0300 — это ещё 24-е в поясе издателя (не «утекает» на 25-е).
    assert published_date("Thu, 24 Jul 2026 23:30:00 +0300") == date(2026, 7, 24)


def test_published_date_iso_and_date_only():
    assert published_date("2026-07-24T09:00:00+00:00") == date(2026, 7, 24)
    assert published_date("2026-07-24") == date(2026, 7, 24)
    assert published_date("2026-07-24T00:30:00Z") == date(2026, 7, 24)


def test_published_date_garbage_is_none():
    assert published_date("вчера") is None
    assert published_date("") is None


# --- date_from_url: дата прямо в адресе (до дочитки) --------------------------

def test_date_from_url_prime_yyyymmdd():
    assert date_from_url("https://1prime.ru/20260724/peskov-871697091.html") == date(2026, 7, 24)


def test_date_from_url_reuters_dashed():
    assert date_from_url("https://www.reuters.com/markets/foo-2026-07-24/") == date(2026, 7, 24)


def test_date_from_url_slashed():
    assert date_from_url("https://x.ru/news/2026/07/24/foo") == date(2026, 7, 24)


def test_date_from_url_none_and_invalid():
    assert date_from_url("https://www.nalog.gov.ru/rn77/news/x/16638770/") is None
    assert date_from_url("https://x.ru/20261332/foo.html") is None  # 13-й месяц → невалидно
    assert date_from_url(None) is None


def test_article_published_prefers_url_over_meta():
    got = article_published("https://1prime.ru/20260724/x.html", "2020-01-01")
    assert got == date(2026, 7, 24)  # дата из URL приоритетнее метаданных
    assert article_published("https://x.ru/no-date", "2026-07-24") == date(2026, 7, 24)


# --- source_timezone ----------------------------------------------------------

def test_source_timezone_defaults_and_override():
    assert source_timezone(timezone=None, language="ru") == "Europe/Moscow"
    assert source_timezone(timezone=None, language="en") == "UTC"
    assert source_timezone(timezone="America/New_York", language="en") == "America/New_York"


# --- classify -----------------------------------------------------------------

def _item(published):
    return SourceItem(id="i", source_id="s", source_name="S", title="t", published=published)


def test_classify_keep_old_nodate():
    src = Source(id="s", name="S", language="ru")
    on = date(2026, 7, 24)
    assert classify(_item(date(2026, 7, 24)), src, on=on) == "keep"
    assert classify(_item(date(2026, 7, 23)), src, on=on) == "old"
    assert classify(_item(None), src, on=on) == "nodate"
