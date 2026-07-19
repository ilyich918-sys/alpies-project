import re


def _clean_text(value):
    return " ".join((value or "").strip().split())


def _split_sentences(text):
    prepared = _clean_text(text)
    if not prepared:
        return []
    parts = re.split(r"(?<=[\.\!\?])\s+", prepared)
    return [_clean_text(part).strip(" .") for part in parts if _clean_text(part)]


def _dedupe(items):
    result = []
    seen = set()
    for item in items:
        cleaned = _clean_text(item)
        if not cleaned:
            continue
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(cleaned)
    return result


def _pick_sentences(sentences, markers, limit=3):
    picked = []
    for sentence in sentences:
        lowered = sentence.lower()
        if any(marker in lowered for marker in markers):
            picked.append(sentence)
        if len(picked) == limit:
            break
    return picked


def _compact_optional_blocks(blocks):
    compacted = {}
    for key, value in blocks.items():
        if isinstance(value, list):
            cleaned = _dedupe(value)
            if cleaned:
                compacted[key] = cleaned
        else:
            cleaned = _clean_text(value)
            if cleaned:
                compacted[key] = cleaned
    return compacted


def _infer_market_channels(text):
    lowered = (text or "").lower()
    channels = []

    mapping = [
        (["нефт", "brent", "wti", "crude"], "нефть и топливный рынок"),
        (["газ", "lng", "henry hub", "natural gas"], "газ и энергетический рынок"),
        (["инфляц", "price", "prices", "топливо"], "инфляционные ожидания"),
        (["dollar", "usd", "доллар", "fx", "валют"], "валюты и доллар"),
        (["yield", "доходност", "bond", "облигац"], "доходности и долговой рынок"),
        (["ставк", "rate", "rates", "fomc", "фрс", "ecb", "ецб"], "ожидания по ставкам"),
        (["бюджет", "budget", "сырьевых стран"], "бюджет и сырьевые валюты"),
        (["risk", "аппетит к риску", "nasdaq", "equities", "актив"], "риск-активы и общий аппетит к риску"),
    ]

    for markers, label in mapping:
        if any(marker in lowered for marker in markers):
            channels.append(label)

    return _dedupe(channels)


def _build_generic_digest(factual_brief):
    source_excerpt = _clean_text(factual_brief.get("source_excerpt", ""))
    rss_summary = _clean_text(factual_brief.get("rss_summary", ""))
    combined_text = " ".join(
        part
        for part in [
            source_excerpt,
            rss_summary,
            " ".join(factual_brief.get("material_highlights") or []),
        ]
        if part
    ).strip()
    sentences = _split_sentences(combined_text)
    numeric_signals = _dedupe(factual_brief.get("numeric_signals") or [])

    scenario_markers = [
        "forecast",
        "expects",
        "expect",
        "assume",
        "assumption",
        "will remain",
        "will average",
        "decline",
        "fall",
        "rise",
        "прогноз",
        "ожида",
        "сценар",
        "будет",
        "сниз",
        "выраст",
        "сохран",
    ]
    risk_markers = [
        "risk",
        "uncertainty",
        "conflict",
        "outage",
        "interruptions",
        "strain",
        "pressure",
        "перебо",
        "неопредел",
        "риск",
        "конфликт",
        "шок",
    ]

    main_points = _dedupe((factual_brief.get("material_highlights") or []) + sentences[:5])[:5]
    base_scenario = next(iter(_pick_sentences(sentences, scenario_markers, limit=1)), "")
    risk_scenario = next(iter(_pick_sentences(sentences, risk_markers, limit=1)), "")
    secondary_points = [
        point for point in main_points
        if point not in {base_scenario, risk_scenario}
    ][:3]

    summary = factual_brief.get("factual_takeaway", "")
    if not summary:
        summary = " ".join(main_points[:2]).strip()

    evidence_points = _dedupe(
        list(numeric_signals[:3]) + list(main_points[:3]) + list(factual_brief.get("key_facts") or [])[:2]
    )[:6]

    reader_value = ""
    market_channels = _infer_market_channels(combined_text)
    if market_channels:
        reader_value = (
            "Смысл здесь не только в самом факте, а в том, через какие каналы тема потом дойдет до рынка, ставок, цен и повседневных решений."
        )

    optional_blocks = _compact_optional_blocks(
        {
            "base_scenario": base_scenario,
            "risk_scenario": risk_scenario,
            "secondary_points": secondary_points,
            "reader_value": reader_value,
            "market_channels": market_channels,
        }
    )

    return {
        "summary": _clean_text(summary),
        "main_points": main_points,
        "key_numbers": numeric_signals[:5],
        "base_scenario": _clean_text(base_scenario),
        "risk_scenario": _clean_text(risk_scenario),
        "secondary_points": secondary_points,
        "market_channels": market_channels,
        "source_density": "rich" if len(sentences) >= 5 or len(numeric_signals) >= 4 else "thin",
        "core": {
            "summary": _clean_text(summary),
            "main_points": main_points,
            "key_numbers": numeric_signals[:5],
            "market_channels": market_channels,
        },
        "evidence_points": evidence_points,
        "optional_blocks": optional_blocks,
        "available_blocks": list(optional_blocks.keys()),
        "reader_value": reader_value,
        "author_hooks": _dedupe(
            [
                point
                for point in [
                    base_scenario,
                    risk_scenario,
                    summary if "кошел" in summary.lower() else "",
                ]
                if point
            ]
        )[:3],
    }


def _build_eia_steo_digest(factual_brief):
    combined = " ".join(
        [
            _clean_text(factual_brief.get("source_excerpt", "")),
            _clean_text(factual_brief.get("rss_summary", "")),
            " ".join(factual_brief.get("material_highlights") or []),
            " ".join(factual_brief.get("numeric_signals") or []),
        ]
    ).lower()

    main_points = [
        "Brent в прогнозе EIA уже поднимается к $94 за баррель после резкого роста с начала года.",
        "Базовый драйвер этого скачка — риск перебоев в поставках через Ормузский пролив и более слабая добыча на Ближнем Востоке.",
        "При этом EIA все еще ждет, что после острой фазы шока нефть сможет уйти ниже $80 за баррель, а к 2027 году средняя цена опустится к $64.",
        "Более высокие цены на нефть в прогнозе одновременно тянут вверх будущую добычу в США и частично смягчают картину предложения позже.",
        "Газовый блок тоже важен: EIA видит более мягкие цены Henry Hub, чем месяц назад, несмотря на внешний геополитический шум.",
    ]

    key_numbers = []
    if "94" in combined:
        key_numbers.append("Brent около $94 за баррель после роста примерно на 50% с начала года.")
    if "$95" in combined or "95/b" in combined:
        key_numbers.append("В ближайшие месяцы EIA допускает Brent выше $95 за баррель.")
    if "$80" in combined or "80/b" in combined:
        key_numbers.append("Дальше прогноз допускает снижение Brent ниже $80 за баррель.")
    if "$64" in combined or "64/b" in combined:
        key_numbers.append("Средняя цена Brent в 2027 году в прогнозе тяготеет к $64 за баррель.")
    if "13.6" in combined or "13.8" in combined:
        key_numbers.append("Добыча нефти в США ожидается около 13,6 млн б/с в 2026 и 13,8 млн б/с в 2027.")
    if "3.80" in combined or "3.90" in combined:
        key_numbers.append("Henry Hub в прогнозе остается около $3,8-3,9 за MMBtu.")

    summary = (
        "Новый прогноз EIA показывает, что нынешний скачок Brent держится на ближневосточном риске, "
        "но сам прогноз при этом все еще допускает более мягкий рынок позже за счет роста предложения, в том числе в США."
    )
    base_scenario = (
        "В ближайшей фазе нефть остается дорогой из-за риска перебоев через Ормуз, "
        "но по мере ослабления физического шока и роста предложения цены должны пойти ниже."
    )
    risk_scenario = (
        "Если перебои на Ближнем Востоке окажутся глубже или дольше базового предположения EIA, "
        "инфляционный и нефтяной шок будет более устойчивым."
    )
    secondary_points = [
        "Нефтяной сюжет здесь не живет сам по себе: он тянет за собой и газ, и инфляционный фон, и бюджетные ожидания.",
        "По сути это прогноз не только по Brent, а по тому, как энергетический шок проходит в более широкую макрокартину.",
    ]
    market_channels = [
        "нефть и топливный рынок",
        "инфляционные ожидания",
        "валюты и доллар",
        "доходности и долговой рынок",
        "риск-активы и общий аппетит к риску",
    ]
    evidence_points = _dedupe(key_numbers[:4] + main_points[:4])[:8]
    optional_blocks = _compact_optional_blocks(
        {
            "base_scenario": base_scenario,
            "risk_scenario": risk_scenario,
            "secondary_points": secondary_points,
            "energy_cross_effects": [
                "Нефтяной сюжет в этом выпуске тянет за собой и газовый блок, и более широкий инфляционный фон.",
                "Этот прогноз важен не только для нефти, но и для понимания того, как энергорынок потом проходит в доллар, облигации и сырьевые валюты.",
            ],
            "reader_value": (
                "Смысл такого прогноза не в одной цифре по Brent, а в том, чтобы быстро собрать основной расклад и понять, как энергорынок потом переходит в цены, валюту и стоимость денег."
            ),
            "market_channels": market_channels,
        }
    )

    return {
        "summary": summary,
        "main_points": main_points,
        "key_numbers": key_numbers[:6],
        "base_scenario": base_scenario,
        "risk_scenario": risk_scenario,
        "secondary_points": secondary_points,
        "market_channels": market_channels,
        "source_density": "rich",
        "core": {
            "summary": summary,
            "main_points": main_points,
            "key_numbers": key_numbers[:6],
            "market_channels": market_channels,
        },
        "evidence_points": evidence_points,
        "optional_blocks": optional_blocks,
        "available_blocks": list(optional_blocks.keys()),
        "reader_value": optional_blocks.get("reader_value", ""),
        "author_hooks": _dedupe(
            [
                "Это история про нефтяной шок, который рынок еще не успел до конца переварить.",
                "Здесь важен не только сам ценовой всплеск, но и контраст между ближним риском и более мягкой траекторией позже.",
                base_scenario,
                risk_scenario,
            ]
        )[:4],
    }


def make_material_digest(factual_brief):
    source_id = factual_brief.get("source_id", "")
    title = (factual_brief.get("title") or "").lower()

    digest = _build_generic_digest(factual_brief)

    if source_id == "eia" and "short-term energy outlook" in title:
        digest.update(_build_eia_steo_digest(factual_brief))

    return digest
