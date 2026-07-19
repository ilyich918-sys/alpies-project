import html
import re
import subprocess
import tempfile
from urllib.request import Request, urlopen


MAX_HTML_BYTES = 600_000
MAX_RSS_SUMMARY_CHARS = 1_000
MAX_SOURCE_EXCERPT_CHARS = 3_500
PDF_READ_TIMEOUT_SECONDS = 20

STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "that",
    "this",
    "into",
    "amid",
    "about",
    "will",
    "have",
    "has",
    "its",
    "are",
    "was",
    "were",
    "how",
    "why",
    "what",
    "when",
    "european",
    "central",
    "bank",
    "russia",
    "россии",
    "банк",
    "цб",
    "для",
    "это",
    "что",
    "как",
    "при",
    "или",
    "если",
    "над",
    "под",
    "без",
    "после",
    "официальный",
    "официального",
    "курс",
}


def _clean_text(value):
    text = html.unescape(value or "")
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _truncate_text(text, limit):
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip() + "..."


def _extract_keywords(text):
    tokens = re.findall(r"[A-Za-zА-Яа-я0-9]+", (text or "").lower())
    keywords = []

    for token in tokens:
        if len(token) < 4:
            continue
        if token in STOPWORDS:
            continue
        if token not in keywords:
            keywords.append(token)

    return keywords[:12]


def _extract_pdf_text(raw_bytes):
    swift_script = r"""
import Foundation
import PDFKit

let args = CommandLine.arguments
guard args.count > 1 else {
    exit(1)
}

let url = URL(fileURLWithPath: args[1])
guard let document = PDFDocument(url: url) else {
    exit(2)
}

let text = document.string ?? ""
print(text)
"""

    pdf_path = None

    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as temp_file:
            temp_file.write(raw_bytes)
            pdf_path = temp_file.name

        result = subprocess.run(
            ["swift", "-", pdf_path],
            input=swift_script,
            text=True,
            capture_output=True,
            timeout=PDF_READ_TIMEOUT_SECONDS,
        )

        if result.returncode != 0:
            return ""

        return _truncate_text(_clean_text(result.stdout), MAX_SOURCE_EXCERPT_CHARS)
    except Exception:
        return ""
    finally:
        if pdf_path:
            try:
                import os

                os.unlink(pdf_path)
            except Exception:
                pass


def _pick_rss_summary(item):
    parts = []

    for field in ("description", "content"):
        cleaned = _clean_text(item.get(field, ""))
        if cleaned and cleaned not in parts:
            parts.append(cleaned)

    if not parts:
        return ""

    summary = " ".join(parts)
    return _truncate_text(summary, MAX_RSS_SUMMARY_CHARS)


def _is_boilerplate_paragraph(paragraph, source_id):
    paragraph_lower = paragraph.lower()

    global_markers = [
        "cookie",
        "privacy policy",
        "all rights reserved",
        "подписывайтесь",
        "telegram-канал",
    ]
    if any(marker in paragraph_lower for marker in global_markers):
        return True

    source_specific_markers = {
        "ecb": [
            "the european central bank (ecb) is the central bank",
            "our main task is to maintain price stability",
        ],
        "eia": [
            "energy information administration - eia - official energy statistics from the u.s. government",
            "crude oil, gasoline, heating oil, diesel, propane",
            "sales, revenue and prices, power plants",
            "reserves, production, prices, employment and productivity",
            "includes hydropower, solar, wind, geothermal, biomass and ethanol",
        ],
        "rbc": [
            "подписывайтесь на рбк",
        ],
    }

    return any(
        marker in paragraph_lower
        for marker in source_specific_markers.get(source_id, [])
    )


def _extract_title_from_html(html_text):
    match = re.search(r"<title[^>]*>(.*?)</title>", html_text, re.IGNORECASE | re.DOTALL)
    if not match:
        return ""
    return _clean_text(match.group(1))


def _extract_meta_description(html_text):
    patterns = [
        r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']',
        r'<meta[^>]+content=["\'](.*?)["\'][^>]+name=["\']description["\']',
        r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\'](.*?)["\']',
        r'<meta[^>]+content=["\'](.*?)["\'][^>]+property=["\']og:description["\']',
    ]

    for pattern in patterns:
        match = re.search(pattern, html_text, re.IGNORECASE | re.DOTALL)
        if match:
            description = _clean_text(match.group(1))
            if description:
                return description

    return ""


def _is_anti_bot_html(html_text):
    lowered = (html_text or "").lower()
    markers = [
        "servicepipe.ru/static/checkjs",
        "id_spinner",
        "id_captcha_frame_div",
        "get_cookie_spsn",
        "get_cookie_spid",
        "is_captcha",
    ]
    return sum(1 for marker in markers if marker in lowered) >= 2


def _extract_primary_html_block(html_text):
    for tag in ("article", "main"):
        match = re.search(
            rf"<{tag}\b[^>]*>(.*?)</{tag}>",
            html_text,
            re.IGNORECASE | re.DOTALL,
        )
        if match:
            return match.group(1)

    body_match = re.search(r"<body\b[^>]*>(.*?)</body>", html_text, re.IGNORECASE | re.DOTALL)
    if body_match:
        return body_match.group(1)

    return html_text


def _extract_paragraph_texts(html_text):
    html_text = re.sub(
        r"<(script|style|noscript|svg)[^>]*>.*?</\1>",
        " ",
        html_text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    block = _extract_primary_html_block(html_text)
    paragraphs = re.findall(r"<p\b[^>]*>(.*?)</p>", block, re.IGNORECASE | re.DOTALL)
    cleaned = [_clean_text(paragraph) for paragraph in paragraphs]
    cleaned = [paragraph for paragraph in cleaned if len(paragraph) >= 40]
    return cleaned


def _extract_list_item_texts(html_text):
    html_text = re.sub(
        r"<(script|style|noscript|svg)[^>]*>.*?</\1>",
        " ",
        html_text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    block = _extract_primary_html_block(html_text)
    items = re.findall(r"<li\b[^>]*>(.*?)</li>", block, re.IGNORECASE | re.DOTALL)
    cleaned = [_clean_text(item) for item in items]
    cleaned = [item for item in cleaned if len(item) >= 60]
    return cleaned


def _extract_eia_press_release_items(html_text):
    items = _extract_list_item_texts(html_text)
    if not items:
        return []

    useful_markers = [
        "crude oil",
        "brent",
        "wti",
        "short-term energy outlook",
        "forecast",
        "production",
        "middle east",
        "strait of hormuz",
        "natural gas",
        "henry hub",
        "liquefied natural gas",
        "lng",
        "demand",
        "prices",
        "exports",
        "storage",
        "barrels per day",
    ]

    scored = []
    for index, item in enumerate(items):
        lowered = item.lower()
        score = sum(1 for marker in useful_markers if marker in lowered)
        if any(char.isdigit() for char in item):
            score += 1
        if score > 0:
            scored.append((score, index, item))

    scored.sort(key=lambda value: (value[0], -value[1]), reverse=True)
    return [item for _, _, item in scored[:6]]


def _score_paragraph(paragraph, title_keywords, source_id):
    paragraph_lower = paragraph.lower()

    if _is_boilerplate_paragraph(paragraph, source_id):
        return -100

    score = 0

    for keyword in title_keywords:
        if keyword in paragraph_lower:
            score += 5

    if any(char.isdigit() for char in paragraph):
        score += 1

    if len(paragraph) >= 120:
        score += 1

    useful_markers = [
        "said",
        "announced",
        "released",
        "forecast",
        "expects",
        "will",
        "рост",
        "снижен",
        "вырос",
        "упал",
        "прогноз",
        "ожида",
        "решение",
        "ставк",
        "payments",
        "survey",
        "energy",
        "digital euro",
    ]
    if any(marker in paragraph_lower for marker in useful_markers):
        score += 2

    return score


def _build_source_excerpt(source_id, title, meta_description, paragraphs):
    title_keywords = _extract_keywords(title)
    scored = []

    for index, paragraph in enumerate(paragraphs):
        score = _score_paragraph(paragraph, title_keywords, source_id)
        if score > 0:
            scored.append((score, index, paragraph))

    scored.sort(key=lambda item: (item[0], -item[1]), reverse=True)
    selected = []

    if meta_description and not _is_boilerplate_paragraph(meta_description, source_id):
        selected.append(meta_description)

    for _, _, paragraph in scored[:5]:
        if paragraph not in selected:
            selected.append(paragraph)

    if not selected:
        for paragraph in paragraphs[:4]:
            if not _is_boilerplate_paragraph(paragraph, source_id):
                selected.append(paragraph)

    return _truncate_text(" ".join(selected), MAX_SOURCE_EXCERPT_CHARS)


def _build_eia_source_excerpt(html_text):
    items = _extract_eia_press_release_items(html_text)
    if not items:
        return ""

    selected = []
    for item in items:
        if item not in selected:
            selected.append(item)

    return _truncate_text(" ".join(selected), MAX_SOURCE_EXCERPT_CHARS)


def read_source_content(item):
    rss_summary = _pick_rss_summary(item)
    link = (item.get("link") or "").strip()
    source_id = item.get("source_id", "")

    result = {
        "rss_summary": rss_summary,
        "source_title": "",
        "source_excerpt": "",
        "source_url": link,
        "source_content_type": "",
        "reading_status": "rss_only" if rss_summary else "not_read",
        "reading_method": "rss_summary" if rss_summary else "",
    }

    if not link:
        return result

    request = Request(
        link,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            )
        },
    )

    try:
        with urlopen(request, timeout=15) as response:
            content_type = response.headers.get("Content-Type", "")
            raw_bytes = response.read(MAX_HTML_BYTES)
            final_url = response.geturl()
    except Exception as error:
        result["reading_status"] = "rss_only" if rss_summary else "link_fetch_error"
        result["reading_method"] = "rss_summary" if rss_summary else ""
        result["reading_error"] = str(error)
        return result

    result["source_url"] = final_url or link
    result["source_content_type"] = content_type

    if "pdf" in content_type.lower() or result["source_url"].lower().endswith(".pdf"):
        pdf_excerpt = _extract_pdf_text(raw_bytes)
        result["source_excerpt"] = pdf_excerpt
        result["reading_method"] = "pdf_link"
        if pdf_excerpt:
            result["reading_status"] = "full_text_read"
        else:
            result["reading_status"] = "pdf_not_processed"
        return result

    try:
        html_text = raw_bytes.decode("utf-8", errors="ignore")
    except Exception:
        html_text = raw_bytes.decode(errors="ignore")

    if _is_anti_bot_html(html_text):
        result["reading_status"] = "anti_bot_blocked" if rss_summary else "link_fetch_error"
        result["reading_method"] = "rss_summary" if rss_summary else ""
        result["reading_error"] = "anti-bot challenge page returned instead of article content"
        return result

    source_title = _extract_title_from_html(html_text)
    meta_description = _extract_meta_description(html_text)
    paragraphs = _extract_paragraph_texts(html_text)
    if source_id == "eia" and "/pressroom/releases/press" in result["source_url"].lower():
        source_excerpt = _build_eia_source_excerpt(html_text)
    else:
        source_excerpt = _build_source_excerpt(
            source_id,
            item.get("title", ""),
            meta_description,
            paragraphs,
        )

    result["source_title"] = source_title
    result["source_excerpt"] = source_excerpt

    if source_excerpt:
        result["reading_status"] = "full_text_read"
        result["reading_method"] = "html_page"
    elif rss_summary:
        result["reading_status"] = "rss_only"
        result["reading_method"] = "rss_summary"
    else:
        result["reading_status"] = "link_read_but_empty"
        result["reading_method"] = "html_page"

    return result
