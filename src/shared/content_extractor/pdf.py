"""PDF-дочитка: тело статьи из PDF-отчёта (Минэк/Минфин/IMF/LBMA и т.п.).

Некоторые сайты публикуют пустой HTML-каркас, а весь текст — во вложенном PDF
(или сам URL источника ведёт прямо на .pdf). Здесь: как распознать PDF-URL,
найти ссылку на PDF на странице и извлечь из PDF текст.

Зависимость `pypdf` мягкая: импортируется по требованию, чтобы пакет оставался
портируемым (без PDF-дочитки, если библиотека не установлена).
"""
from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

# href, ведущие на PDF: расширение .pdf ИЛИ типичный download-эндпоинт с файлом.
_PDF_HREF_RE = re.compile(r'href=["\']([^"\']+)["\']', re.IGNORECASE)
_PDF_URL_RE = re.compile(r"\.pdf(?:$|[?#])|/file/download/", re.IGNORECASE)


def is_pdf_url(url: str) -> bool:
    """URL ведёт прямо на PDF (по пути, без учёта query)."""
    return urlparse(url).path.lower().endswith(".pdf")


def find_pdf_link(base_url: str, html: str) -> str | None:
    """Найти на странице ссылку на PDF (тот же домен в приоритете). None — если нет."""
    if not html:
        return None
    base_host = urlparse(base_url).netloc.lower()
    same_domain: list[str] = []
    other: list[str] = []
    for href in _PDF_HREF_RE.findall(html):
        if not _PDF_URL_RE.search(href):
            continue
        absolute = urljoin(base_url, href)
        if not absolute.lower().startswith(("http://", "https://")):
            continue
        (same_domain if urlparse(absolute).netloc.lower() == base_host else other).append(absolute)
    ordered = list(dict.fromkeys(same_domain + other))  # приоритет своему домену, без дублей
    return ordered[0] if ordered else None


def extract_pdf_text(data: bytes, *, max_pages: int = 80, max_chars: int = 200_000) -> str:
    """Извлечь текст из PDF-байтов (первые max_pages страниц, обрезка по max_chars).

    Требует `pypdf`. Бросает ImportError, если библиотека не установлена.
    """
    import io

    from pypdf import PdfReader  # мягкий импорт — только когда реально нужен PDF

    reader = PdfReader(io.BytesIO(data))
    parts: list[str] = []
    total = 0
    for page in reader.pages[:max_pages]:
        chunk = page.extract_text() or ""
        if not chunk:
            continue
        parts.append(chunk)
        total += len(chunk)
        if total >= max_chars:
            break
    return "\n".join(parts).strip()[:max_chars]


def pdf_title(data: bytes) -> str:
    """Заголовок из метаданных PDF (пусто, если нет/недоступно)."""
    try:
        import io

        from pypdf import PdfReader

        meta = PdfReader(io.BytesIO(data)).metadata
        return (meta.title or "").strip() if meta else ""
    except Exception:  # noqa: BLE001
        return ""
