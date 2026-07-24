"""Фетч и разбор RSS/Atom-лент в SourceItem (только stdlib).

Толерантен к пространствам имён: тег определяется по локальному имени, поэтому
работает и с RSS 2.0 (<item>), и с Atom (<entry>).
"""
from __future__ import annotations

import os
import ssl
import xml.etree.ElementTree as ET
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from src.domain.pipeline.models import SourceItem
from src.infrastructure.fetch.sources import Source
from src.shared.dates import published_date
from src.shared.log_config import get_logger

logger = get_logger(__name__)

USER_AGENT = "Mozilla/5.0 (compatible; AlpiesBot/0.1; +https://example.local)"


def _ssl_context() -> ssl.SSLContext:
    """SSL-контекст для фетча.

    По умолчанию — проверка сертификатов через certifi (если установлен), иначе
    системные CA. Флаг RSS_INSECURE_SSL=1 отключает проверку — обход для
    окружений с MITM-прокси или сломанной цепочкой сертификатов (только dev!).
    """
    if os.getenv("RSS_INSECURE_SSL", "").lower() in ("1", "true", "yes"):
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _local(tag: str) -> str:
    """Локальное имя тега без namespace, в нижнем регистре."""
    return tag.rsplit("}", 1)[-1].lower()


def _child_text(item: ET.Element, names: set[str]) -> str:
    for child in item:
        if _local(child.tag) in names and child.text:
            return child.text.strip()
    return ""


def _child_link(item: ET.Element) -> str:
    """RSS: <link>текст</link>; Atom: <link href="..."/>."""
    for child in item:
        if _local(child.tag) == "link":
            if child.text and child.text.strip():
                return child.text.strip()
            href = child.attrib.get("href")
            if href:
                return href.strip()
    return ""


def parse_feed(xml_bytes: bytes, source: Source, limit: int = 15) -> list[SourceItem]:
    """Разобрать байты ленты в список SourceItem (до limit штук)."""
    root = ET.fromstring(xml_bytes)
    items: list[SourceItem] = []
    for elem in root.iter():
        if _local(elem.tag) not in ("item", "entry"):
            continue
        title = _child_text(elem, {"title"})
        if not title:
            continue
        guid = _child_text(elem, {"guid", "id"}) or str(len(items))
        # Дата публикации: RSS <pubDate>, Atom <published>/<updated>, Dublin Core <dc:date>.
        raw_date = _child_text(elem, {"pubdate", "published", "updated", "date"})
        items.append(
            SourceItem(
                id=f"{source.id}:{guid}",
                source_id=source.id,
                source_name=source.name,
                title=title,
                url=_child_link(elem) or None,
                lang=source.language,
                published=published_date(raw_date),
                content_type="event",
                source_type=source.source_type,
                primary_status=source.primary_status,
            )
        )
        if len(items) >= limit:
            break
    return items


def fetch_source(
    source: Source, *, limit: int = 15, timeout: float = 8.0
) -> tuple[list[SourceItem], str | None]:
    """Загрузить и разобрать одну ленту. Возвращает (items, error|None)."""
    if not source.rss_url:
        return [], "нет rss_url"
    try:
        request = Request(source.rss_url, headers={"User-Agent": USER_AGENT})
        with urlopen(request, timeout=timeout, context=_ssl_context()) as response:
            data = response.read()
        items = parse_feed(data, source, limit=limit)
        logger.info(f"RSS {source.id}: получено {len(items)} материалов")
        return items, None
    except (HTTPError, URLError) as exc:
        error = f"сеть: {exc}"
    except ET.ParseError as exc:
        error = f"парсинг: {exc}"
    except Exception as exc:  # noqa: BLE001 — фетч не должен ронять пайплайн
        error = f"{type(exc).__name__}: {exc}"
    logger.warning(f"RSS {source.id} ошибка: {error}")
    return [], error
