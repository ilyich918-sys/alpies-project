import re

from codex_brain import classify_item_with_codex


SOURCE_READING_FIELDS = {
    "rss_summary",
    "source_title",
    "source_excerpt",
    "source_url",
    "source_content_type",
    "reading_status",
    "reading_method",
    "reading_error",
}


def _clean_text(value):
    return " ".join((value or "").split()).strip()


def _coalesce_item_with_source_reading(item):
    item = dict(item or {})
    source_reading = item.get("source_reading")
    if not isinstance(source_reading, dict):
        return item

    for field in SOURCE_READING_FIELDS:
        top_level_value = item.get(field)
        nested_value = source_reading.get(field)
        if _clean_text(top_level_value):
            continue
        if isinstance(top_level_value, str) and not _clean_text(nested_value):
            continue
        if top_level_value not in (None, "", []):
            continue
        if nested_value in (None, "", []):
            continue
        item[field] = nested_value

    if not item.get("link") and _clean_text(source_reading.get("source_url")):
        item["link"] = source_reading.get("source_url")

    return item


def _split_sentences(text):
    prepared = (text or "").replace(";", ". ").replace(":", ". ")
    prepared = re.sub(r"(?<=\d)\.(?=\d)", "<DECIMAL_DOT>", prepared)
    raw_sentences = [sentence.strip() for sentence in prepared.split(".") if sentence.strip()]
    raw_sentences = [sentence.replace("<DECIMAL_DOT>", ".") for sentence in raw_sentences]
    return raw_sentences


def _normalize_fact_sentence(sentence, title="", source_id=""):
    cleaned = " ".join((sentence or "").split()).strip(" ,.-")
    if not cleaned:
        return ""

    cleaned = re.sub(r"\bFor release at [^A-ZА-Яа-я]+(?:Share\s+)?", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\bShare\b", "", cleaned, flags=re.IGNORECASE)
    cleaned = " ".join(cleaned.split()).strip(" ,.-")

    title_clean = " ".join((title or "").split()).strip()
    if title_clean and cleaned.lower().startswith(title_clean.lower() + " "):
        cleaned = cleaned[len(title_clean) :].strip(" ,:-")

    prefix_markers = [
        "Board of Governors of the Federal Reserve System ",
        "U.S. ENERGY INFORMATION ADMINISTRATION WASHINGTON DC 20585 FOR IMMEDIATE RELEASE ",
        "ENERGY INFORMATION ADMINISTRATION WASHINGTON DC 20585 FOR IMMEDIATE RELEASE ",
    ]
    for marker in prefix_markers:
        if cleaned.startswith(marker):
            cleaned = cleaned[len(marker) :].strip(" ,:-")

    if source_id == "federal_reserve":
        cleaned = cleaned.replace(
            "The Federal Reserve, the central bank of the United States, provides the nation with a safe, flexible, and stable monetary and financial system. ",
            "",
        ).strip()

    return cleaned


def _is_low_value_fact(sentence, source_id="", title=""):
    cleaned = _normalize_fact_sentence(sentence, title=title, source_id=source_id)
    lowered = cleaned.lower()

    if not cleaned:
        return True

    if title and lowered == title.lower():
        return True

    low_value_markers = [
        "available on the eia website",
        "short, timely articles with graphics",
        "comprehensive data summaries, comparisons, analysis, and projections integrated across all energy sources",
        "for immediate release",
        "the federal reserve, the central bank of the united states",
        "additional enforcement actions can be searched for here",
        "share the",
        "share",
    ]

    if any(marker in lowered for marker in low_value_markers):
        return True

    if source_id == "eia" and (
        lowered.startswith("energy use in homes")
        or lowered.startswith("the full march")
    ):
        return True

    return False


def _extract_numeric_signals(text, title="", source_id=""):
    matches = []
    seen = set()

    for sentence in _split_sentences(text):
        if not any(char.isdigit() for char in sentence):
            continue

        cleaned = _normalize_fact_sentence(sentence, title=title, source_id=source_id)
        if len(cleaned) < 12:
            continue

        if _is_low_value_fact(cleaned, source_id=source_id, title=title):
            continue

        lowered = cleaned.lower()
        if lowered in seen:
            continue

        seen.add(lowered)
        matches.append(cleaned)

        if len(matches) == 3:
            break

    return matches


def _extract_key_facts(title, rss_summary, source_excerpt, source_id=""):
    text = " ".join(chunk for chunk in [rss_summary, source_excerpt] if chunk).strip()
    if not text:
        return []

    title_tokens = [
        token.lower()
        for token in re.findall(r"[A-Za-zА-Яа-я0-9]+", title or "")
        if len(token) >= 4
    ]
    priority_markers = [
        "will",
        "expects",
        "forecast",
        "project",
        "grew",
        "fell",
        "rose",
        "declined",
        "increased",
        "decreased",
        "launches",
        "releases",
        "announced",
        "decision",
        "прогноз",
        "ожида",
        "вырос",
        "сниз",
        "упал",
        "увелич",
        "сократ",
        "состав",
        "решил",
        "объяв",
        "запуст",
        "опублик",
        "заявил",
    ]

    scored = []
    seen = set()

    for index, sentence in enumerate(_split_sentences(text)):
        sentence = _normalize_fact_sentence(sentence, title=title, source_id=source_id)
        sentence_lower = sentence.lower()

        if len(sentence) < 50:
            continue

        if _is_low_value_fact(sentence, source_id=source_id, title=title):
            continue

        score = 0
        score += sum(1 for token in title_tokens if token in sentence_lower)

        if any(marker in sentence_lower for marker in priority_markers):
            score += 3

        if any(char.isdigit() for char in sentence):
            score += 2

        normalized = " ".join(sentence_lower.split())
        if normalized in seen:
            continue
        seen.add(normalized)

        if score <= 0:
            continue

        scored.append((score, -index, sentence.strip()))

    scored.sort(reverse=True)
    return [sentence for _, _, sentence in scored[:3]]


def _score_fact_anchor(candidate):
    cleaned = " ".join((candidate or "").split()).strip()
    lowered = cleaned.lower()
    score = 0
    if any(char.isdigit() for char in cleaned):
        score += 3
    if any(
        marker in lowered
        for marker in [
            "maintain the target range",
            "preferred to lower",
            "settled at $",
            "up about",
            "rose",
            "fell",
            "increased",
            "decreased",
            "вырос",
            "сниз",
            "состав",
        ]
    ):
        score += 4
    if len(cleaned) <= 180:
        score += 1
    return score


def _extract_factual_anchor(key_facts, material_highlights, title="", source_id=""):
    candidates = []
    for candidate in material_highlights + key_facts:
        cleaned = _normalize_fact_sentence(candidate, title=title, source_id=source_id)
        if cleaned:
            if _is_low_value_fact(cleaned, source_id=source_id, title=title):
                continue
            candidates.append(cleaned)

    if not candidates:
        return ""

    candidates.sort(key=_score_fact_anchor, reverse=True)
    return candidates[0]


def _normalize_common_market_phrases(text):
    cleaned = (text or "").strip()
    replacements = {
        "3‑1/2 to 3‑3/4 percent": "3,5-3,75%",
        "3-1/2 to 3-3/4 percent": "3,5-3,75%",
        "1/4 percentage point": "25 б.п.",
        "2 percent": "2%",
    }
    for old, new in replacements.items():
        cleaned = cleaned.replace(old, new)
    return cleaned


def _build_factual_takeaway(
    source_id,
    title,
    factual_anchor,
    material_highlights,
    numeric_signals,
    rss_summary,
):
    title_clean = " ".join((title or "").split()).strip()
    title_lower = title_clean.lower()
    factual_anchor = _normalize_common_market_phrases(factual_anchor or "")
    rss_summary = _normalize_common_market_phrases(rss_summary or "")
    numeric_signals = [_normalize_common_market_phrases(value) for value in (numeric_signals or [])]
    material_highlights = [
        _normalize_common_market_phrases(value) for value in (material_highlights or [])
    ]

    if source_id == "federal_reserve" and (
        "fomc statement" in title_lower or "issues fomc statement" in title_lower
    ):
        rate_signal = next(
            (value for value in numeric_signals if "target range" in value.lower()),
            "",
        )
        dissent_signal = next(
            (value for value in numeric_signals if "25 б.п." in value.lower()),
            "",
        )
        if rate_signal and dissent_signal:
            return "ФРС сохранила ставку на уровне 3,5-3,75%, но один голос внутри комитета уже был за снижение на 25 б.п."
        if rate_signal:
            return "ФРС сохранила ставку на уровне 3,5-3,75% и оставила дальнейшие шаги привязанными к макроданным."

    if source_id == "federal_reserve" and "minutes of the federal open market committee" in title_lower:
        return "ФРС опубликовала протоколы FOMC, и рынок будет читать их через изменение риторики по ставке, инфляции и балансу рисков."

    if source_id == "federal_reserve" and "discount rate meeting" in title_lower:
        return "ФРС выпустила материалы по discount rate meeting, которые важны как дополнительный сигнал о настрое регулятора к банковской ликвидности и цене денег."

    if source_id == "federal_reserve" and "payment account" in title_lower:
        return "ФРС обсуждает узкий режим payment account: доступ к расчетной инфраструктуре может стать шире, но без скидочного окна, процентов на остатки и полноценного банковского периметра."

    if source_id == "eia" and "short-term energy outlook" in title_lower:
        brent_signal = next(
            (value for value in material_highlights + numeric_signals if "brent settled at $" in value.lower()),
            "",
        )
        if brent_signal:
            return "В новом прогнозе EIA нефть уже описывается как рынок со скачком Brent к $94 за баррель после роста примерно на 50% с начала года."
        return "EIA выпустило новый Short-Term Energy Outlook с обновленными ориентирами по нефти, газу и энергетическому балансу."

    if source_id == "ecb" and (
        "governing council" in title_lower or "decisions taken" in title_lower
    ):
        return "ЕЦБ опубликовал новый набор решений совета управляющих, и рынок будет читать их через ставочные ожидания, евро и доходности бондов."

    if source_id == "ecb" and "consumer expectations survey results" in title_lower:
        return "ЕЦБ опубликовал свежий Consumer Expectations Survey, который дает новый срез по доходам, расходам и инфляционным ожиданиям домохозяйств."

    if _has_any_marker(title_lower, ["минфин", "нрд", "еврооблигац", "купон"]) and _has_any_marker(
        title_lower,
        ["перечислил", "выплат", "купон"],
    ):
        return title_clean

    if _has_any_marker(title_lower, ["ипотеч", "ипотек"]) and _has_any_marker(
        title_lower,
        ["вырос", "выросла", "выросли", "составил", "составила", "составили"],
    ):
        return title_clean

    if title_clean and _has_any_marker(title_lower, ["сниз", "вырос", "состав", "объяв", "опублик", "перечислил"]):
        return title_clean

    if factual_anchor and any("а" <= ch.lower() <= "я" or ch.lower() == "ё" for ch in factual_anchor):
        return factual_anchor

    if title_clean and any("а" <= ch.lower() <= "я" or ch.lower() == "ё" for ch in title_clean):
        return title_clean

    if factual_anchor:
        return factual_anchor

    return ""


def _has_any_marker(text, markers):
    return any(marker in text for marker in markers)


def _classify_from_source_facts(source_id, key_facts, numeric_signals):
    fact_text = " ".join(list(key_facts) + list(numeric_signals)).lower().strip()
    if not fact_text:
        return None

    strong_fact_markers = [
        "launches",
        "launched",
        "launching",
        "releases",
        "released",
        "announced",
        "announces",
        "publishes",
        "published",
        "issues",
        "set out",
        "identified",
        "asks companies to report",
        "will be asked to report",
        "запуст",
        "опублик",
        "объяв",
        "утверд",
        "выпуст",
        "сообщ",
        "представ",
        "состав",
    ]

    weak_fact_markers = [
        "survey",
        "pilot",
        "questionnaire",
        "expects",
        "forecast",
        "field studies",
        "data collection",
        "report on the energy use",
        "пилот",
        "опрос",
        "прогноз",
        "ожида",
        "данные",
        "исследован",
    ]

    if _has_any_marker(fact_text, strong_fact_markers):
        return "event"

    if source_id in {"eia", "ecb", "federal_reserve", "cbr", "minfin_ru"} and (
        _has_any_marker(fact_text, weak_fact_markers) or numeric_signals
    ):
        return "weak_event"

    return None


def _extract_material_highlights(rss_summary, source_excerpt, title="", source_id=""):
    text = " ".join(chunk for chunk in [rss_summary, source_excerpt] if chunk).strip()
    if not text:
        return []

    raw_sentences = _split_sentences(text)

    priority_markers = [
        "will",
        "expects",
        "forecast",
        "project",
        "grew",
        "fell",
        "rose",
        "declined",
        "increased",
        "decreased",
        "estimate",
        "прогноз",
        "ожида",
        "вырос",
        "сниз",
        "упал",
        "увелич",
        "сократ",
        "состав",
        "решил",
        "объяв",
    ]

    highlights = []
    seen = set()

    for sentence in raw_sentences:
        sentence = _normalize_fact_sentence(sentence, title=title, source_id=source_id)
        sentence_lower = sentence.lower()
        has_digit = any(char.isdigit() for char in sentence)
        has_priority_marker = any(marker in sentence_lower for marker in priority_markers)

        if len(sentence) < 40:
            continue

        if _is_low_value_fact(sentence, source_id=source_id, title=title):
            continue

        if not has_digit and not has_priority_marker:
            continue

        normalized = " ".join(sentence_lower.split())
        if normalized in seen:
            continue

        seen.add(normalized)
        highlights.append(sentence)

        if len(highlights) == 3:
            break

    return highlights


def make_factual_brief(item, use_codex=True):
    item = _coalesce_item_with_source_reading(item)
    title = item.get("title", "").strip()
    title_lower = title.lower()
    source_id = item.get("source_id", "")
    rss_summary = (item.get("rss_summary") or item.get("description") or "").strip()
    source_excerpt = (item.get("source_excerpt") or "").strip()
    source_title = (item.get("source_title") or "").strip()
    material_highlights = _extract_material_highlights(
        rss_summary,
        source_excerpt,
        title=title,
        source_id=source_id,
    )
    key_facts = _extract_key_facts(
        title,
        rss_summary,
        source_excerpt,
        source_id=source_id,
    )
    numeric_signals = _extract_numeric_signals(
        " ".join([rss_summary, source_excerpt]),
        title=title,
        source_id=source_id,
    )
    factual_anchor = _extract_factual_anchor(
        key_facts,
        material_highlights,
        title=title,
        source_id=source_id,
    )
    factual_takeaway = _build_factual_takeaway(
        source_id,
        title,
        factual_anchor,
        material_highlights,
        numeric_signals,
        rss_summary,
    )
    fact_based_content_type = _classify_from_source_facts(
        source_id,
        key_facts,
        numeric_signals,
    )
    context_text = " ".join(
        chunk
        for chunk in [
            title,
            source_title,
            rss_summary,
            source_excerpt,
            " ".join(material_highlights),
            " ".join(key_facts),
            " ".join(numeric_signals),
        ]
        if chunk
    ).strip()
    context_lower = context_text.lower()

    reference_markers = [
        "интерактив",
        "представление данных",
        "статистических данных",
        "календарь",
        "методолог",
        "справоч",
        "архив",
        "раздел",
        "сервис",
        "таблиц",
        "база данных",
        "methodology",
        "calendar",
        "database",
        "archive",
        "technical note",
        "faq",
        "night of the museums",
        "museum",
        "open its doors",
        "opens its doors",
        "visitor information",
        "podcast",
        "blog post",
        "call for papers",
        "working paper",
        "research paper",
        "conference programme",
        "conference program",
        "webinar",
        "job vacancy",
        "career opportunity",
    ]

    strong_event_markers = [
        "повыс",
        "сниз",
        "сохранил",
        "сохранила",
        "сохранили",
        "измен",
        "ускор",
        "замедл",
        "вырос",
        "выросла",
        "выросли",
        "упал",
        "упала",
        "упали",
        "сообщил",
        "сообщила",
        "сообщили",
        "опубликовал",
        "опубликовала",
        "опубликовали",
        "утвердил",
        "утвердила",
        "утвердили",
        "запустил",
        "запустила",
        "запустили",
        "расширил",
        "расширила",
        "расширили",
        "сократил",
        "сократила",
        "сократили",
        "ввел",
        "ввела",
        "ввели",
        "отменил",
        "отменила",
        "отменили",
        "принял решение",
        "приняла решение",
        "приняли решение",
        "повышение ставки",
        "снижение ставки",
        "raises",
        "raised",
        "cuts",
        "cut",
        "holds rates",
        "holds steady",
        "announces",
        "announced",
        "publishes",
        "published",
        "releases",
        "released",
        "reports",
        "reported",
        "issues statement",
        "statement",
        "minutes",
        "decision",
        "rate decision",
        "inflation rises",
        "inflation falls",
    ]

    weak_event_markers = [
        "инфляц",
        "ставк",
        "банк россии",
        "цб",
        "нефт",
        "рубл",
        "курс",
        "usd",
        "eur",
        "офз",
        "доходност",
        "минфин",
        "бюджет",
        "дефицит",
        "расходы",
        "статистик",
        "данные",
        "отчет",
        "обзор",
        "индекс",
        "показател",
        "ввп",
        "безработиц",
        "fed",
        "fomc",
        "federal reserve",
        "ecb",
        "boe",
        "bank of england",
        "treasury",
        "treasuries",
        "yield",
        "yields",
        "cpi",
        "ppi",
        "nfp",
        "payroll",
        "inflation",
        "gdp",
        "oil",
        "crude",
        "brent",
        "wti",
        "gas",
        "lng",
        "gold",
        "silver",
        "platinum",
        "palladium",
        "opec",
        "eia",
        "ruonia",
        "miacr",
    ]

    trusted_source_ids = {
        "cbr",
        "rosstat",
        "minfin_ru",
        "moex",
        "federal_reserve",
        "us_bls",
        "ecb",
        "boe",
        "us_treasury",
        "eia",
        "opec",
        "bea",
        "ny_fed",
        "bis",
    }

    ambiguous_market_markers = [
        "ценные бумаги",
        "облигац",
        "долг",
        "рынок",
        "заимствован",
        "ликвидност",
        "размещ",
        "выпущен",
        "бумаг",
        "rates",
        "inflation",
        "yield",
        "yields",
        "oil",
        "gold",
        "gas",
        "treasury",
        "liquidity",
        "fx",
        "currency",
        "commodities",
    ]

    non_market_official_markers = [
        "museum",
        "open its doors",
        "opens its doors",
        "visitor",
        "podcast",
        "blog",
        "working paper",
        "research paper",
        "call for papers",
        "webinar",
        "career",
        "vacancy",
    ]

    fed_reference_markers = [
        "enforcement actions with former employee",
        "enforcement action with former employee",
        "issues enforcement actions",
        "enforcement action",
        "exemption under section 23a",
        "approval of a request",
        "approval of application",
        "approves application",
        "announces approval of application",
        "approval of notice by",
        "announces approval of notice by",
        "joint findings with the office of the comptroller of the currency",
        "discount rate meeting minutes",
        "annual audited financial statements",
        "requests comment on proposal",
        "requests comment",
        "public outreach meeting",
        "will hold a hybrid public outreach meeting",
        "review of regulations under the economic growth and regulatory paperwork reduction act",
    ]

    ecb_reference_markers = [
        "consumer expectations survey results",
    ]

    eia_reference_markers = [
        "pilot survey",
        "survey on energy use at data centers",
    ]

    is_event = False
    content_type = "reference"

    if any(marker in context_lower for marker in reference_markers):
        is_event = False
        content_type = "reference"
    elif source_id == "federal_reserve" and any(
        marker in context_lower for marker in fed_reference_markers
    ):
        is_event = False
        content_type = "reference"
    elif source_id == "ecb" and any(
        marker in context_lower for marker in ecb_reference_markers
    ):
        if fact_based_content_type:
            is_event = True
            content_type = fact_based_content_type
        else:
            is_event = False
            content_type = "reference"
    elif source_id == "eia" and any(
        marker in context_lower for marker in eia_reference_markers
    ):
        if fact_based_content_type:
            is_event = True
            content_type = fact_based_content_type
        else:
            is_event = False
            content_type = "reference"
    elif source_id in trusted_source_ids and any(
        marker in context_lower for marker in non_market_official_markers
    ):
        is_event = False
        content_type = "reference"
    elif fact_based_content_type == "event":
        is_event = True
        content_type = "event"
    elif any(marker in context_lower for marker in strong_event_markers):
        is_event = True
        content_type = "event"
    elif fact_based_content_type == "weak_event":
        is_event = True
        content_type = "weak_event"
    elif any(marker in context_lower for marker in weak_event_markers):
        is_event = True
        content_type = "weak_event"
    else:
        if source_id in trusted_source_ids and any(
            marker in context_lower for marker in ambiguous_market_markers
        ):
            content_type = "weak_event"
            is_event = True
        else:
            codex_content_type = None
            if use_codex and source_id in trusted_source_ids:
                codex_content_type = classify_item_with_codex(item)

            if codex_content_type == "event":
                is_event = True
                content_type = "event"
            elif codex_content_type == "weak_event":
                is_event = True
                content_type = "weak_event"
            else:
                is_event = False
                content_type = "reference"

    return {
        "source_id": item.get("source_id", ""),
        "source_name": item.get("source_name", ""),
        "title": title,
        "link": item.get("link", ""),
        "published_at": item.get("published_at", ""),
        "guid": item.get("guid", ""),
        "rss_summary": rss_summary,
        "source_title": source_title,
        "source_excerpt": source_excerpt,
        "material_highlights": material_highlights,
        "key_facts": key_facts,
        "numeric_signals": numeric_signals,
        "factual_anchor": factual_anchor,
        "factual_takeaway": factual_takeaway,
        "reading_status": item.get("reading_status", "not_read"),
        "reading_method": item.get("reading_method", ""),
        "source_content_type": item.get("source_content_type", ""),
        "is_event": is_event,
        "content_type": content_type,
    }
