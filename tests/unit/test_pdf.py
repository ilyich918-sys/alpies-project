"""Юнит-тесты PDF-дочитки: распознавание PDF-URL и поиск PDF-ссылки на странице.

Извлечение самого текста (pypdf) требует байтов реального PDF — проверяется
интеграционно; здесь — чистые функции без сети.
"""
from __future__ import annotations

from src.shared.content_extractor.pdf import find_pdf_link, is_pdf_url


# --- is_pdf_url ---------------------------------------------------------------

def test_is_pdf_url_by_extension():
    assert is_pdf_url("https://cdn.lbma.org.uk/downloads/ASM-Report_final.pdf")
    assert is_pdf_url("https://www.imf.org/-/media/files/weo/2025/text.PDF")


def test_is_pdf_url_ignores_query_and_html():
    assert is_pdf_url("https://x.ru/report.pdf?v=2")
    assert not is_pdf_url("https://economy.gov.ru/material/o_dinamike.html")
    assert not is_pdf_url("https://x.ru/pdf-viewer/article")  # 'pdf' в пути, но не файл


# --- find_pdf_link ------------------------------------------------------------

def test_find_pdf_link_download_endpoint():
    # Минэк: тело в PDF по download-эндпоинту без расширения .pdf в конце пути.
    html = '<a href="/material/file/download/abc123/2026_07_22.pdf">Скачать</a>'
    got = find_pdf_link("https://economy.gov.ru/material/obzor.html", html)
    assert got == "https://economy.gov.ru/material/file/download/abc123/2026_07_22.pdf"


def test_find_pdf_link_prefers_same_domain():
    html = (
        '<a href="https://cdn.other.com/a.pdf">внешний</a>'
        '<a href="https://economy.gov.ru/files/b.pdf">свой</a>'
    )
    got = find_pdf_link("https://economy.gov.ru/obzor.html", html)
    assert got == "https://economy.gov.ru/files/b.pdf"


def test_find_pdf_link_none_when_absent():
    assert find_pdf_link("https://x.ru/a.html", '<a href="/other.html">нет pdf</a>') is None
    assert find_pdf_link("https://x.ru/a.html", "") is None
