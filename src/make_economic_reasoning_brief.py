from author_profile import (
    get_behavioral_profile,
    get_cognitive_profile,
    get_editorial_triggers,
)
from author_control_panel import get_author_profile_from_panel


def _clean_text(value):
    return " ".join((value or "").strip().split())


def _combined_text(factual_brief):
    parts = [
        factual_brief.get("title", ""),
        factual_brief.get("rss_summary", ""),
        factual_brief.get("source_excerpt", ""),
        " ".join(factual_brief.get("material_highlights") or []),
        " ".join(factual_brief.get("key_facts") or []),
        " ".join(factual_brief.get("numeric_signals") or []),
        factual_brief.get("factual_takeaway", ""),
    ]
    return " ".join(_clean_text(part) for part in parts if part).strip()


def _has_any(text, markers):
    lowered = (text or "").lower()
    return any(marker in lowered for marker in markers)


def _build_authorial_wallet_relevance(combined_text):
    text = (combined_text or "").lower()

    if _has_any(text, ["ипотек", "кредит", "банк", "ставк", "fomc", "фрс", "ecb", "ецб"]):
        return (
            "Для читателя это важно через стоимость кредита, ипотеку, доходность депозитов "
            "и общую цену денег в экономике."
        )

    if _has_any(text, ["рубл", "доллар", "евро", "юан", "usd", "eur", "cny", "курс"]):
        return (
            "Для кошелька это важно через курс, импортные цены, сбережения в валюте "
            "и общую чувствительность цен к движению рубля."
        )

    if _has_any(text, ["нефт", "brent", "wti", "газ", "lng", "топлив", "eia", "opec"]):
        return (
            "Для читателя это важно через топливо, инфляционные ожидания, бюджетный контур "
            "и косвенное влияние на курс и стоимость денег."
        )

    if _has_any(text, ["бюджет", "дефицит", "фнб", "минфин", "ликвид", "денежная база"]):
        return (
            "Для кошелька это приходит не мгновенно, а через ликвидность, ставку, курс, "
            "доходности и в итоге через цену кредита и динамику цен."
        )

    return ""


def _normalize_market_channels(channels):
    result = []
    for channel in channels or []:
        cleaned = _clean_text(channel)
        if not cleaned:
            continue
        lowered = cleaned.lower()
        if lowered in {item.lower() for item in result}:
            continue
        result.append(cleaned)
    return result[:4]


def _get_cognitive_profile_base(author_control_panel=None):
    profile = get_author_profile_from_panel(author_control_panel)
    return profile.get("cognitive_profile") or get_cognitive_profile()


def _get_behavioral_profile_base(author_control_panel=None):
    profile = get_author_profile_from_panel(author_control_panel)
    return profile.get("behavioral_profile") or get_behavioral_profile()


def _get_editorial_triggers_base(author_control_panel=None):
    profile = get_author_profile_from_panel(author_control_panel)
    return profile.get("editorial_triggers") or get_editorial_triggers()


def _build_authorial_bottom_line(factual_brief, analytical_brief, author_control_panel=None):
    cognitive_profile = _get_cognitive_profile_base(author_control_panel)
    editorial_triggers = _get_editorial_triggers_base(author_control_panel)
    title = _clean_text(factual_brief.get("title", ""))
    factual_takeaway = _clean_text(factual_brief.get("factual_takeaway", ""))
    event = _clean_text(analytical_brief.get("event", ""))
    context = _clean_text(analytical_brief.get("context", ""))
    mechanics = _clean_text(analytical_brief.get("mechanics", ""))
    combined = " ".join([title, factual_takeaway, event, context, mechanics]).lower()

    biases = " ".join(cognitive_profile.get("interpretation_biases", [])).lower()
    likes_to_explain = " ".join(editorial_triggers.get("likes_to_explain", [])).lower()

    if _has_any(combined, ["нефт", "brent", "wti", "газ", "lng", "топлив"]):
        return "Нерв темы здесь в том, как сырьевой сигнал быстро пересобирает ожидания по инфляции, бюджету и валюте."

    if _has_any(combined, ["фрс", "fed", "fomc", "ecb", "ецб", "ставк", "инфляц"]):
        return "Главное здесь не формальная формулировка, а то, как меняется карта ожиданий по ставке, инфляции и цене денег."

    if _has_any(combined, ["рубл", "доллар", "евро", "юан", "курс", "usd", "eur", "cny"]):
        return "Главное здесь в том, что валютный сюжет почти всегда быстро переходит из макро в бытовые цены, ожидания и поведение людей."

    if _has_any(combined, ["бюджет", "дефицит", "фнб", "минфин"]):
        return "Для автора здесь важен не сам бюрократический факт, а то, как он меняет бюджетный контур, ликвидность и цену риска."

    if "рынок может переоценивать или недооценивать событие" in biases:
        return "Сейчас важнее всего не перепутать структурный сигнал с шумом и понять, не ошибается ли рынок в масштабе реакции."

    if "кошелек" in likes_to_explain or "кошелёк" in likes_to_explain:
        return "Ключ к теме в том, как макро- и рыночный сигнал потом дотягивается до кошелька, кредита, цен и личных решений."

    return ""


def _build_fed_statement_reasoning(factual_brief, author_control_panel=None):
    combined = _combined_text(factual_brief).lower()
    behavioral_profile = _get_behavioral_profile_base(author_control_panel)
    cognitive_profile = _get_cognitive_profile_base(author_control_panel)

    has_rate_hold = _has_any(
        combined,
        [
            "maintain the target range",
            "maintained the target range",
            "сохранила ставку",
            "сохранил ставку",
            "3,5-3,75%",
            "3‑1/2 to 3‑3/4 percent",
        ],
    )
    has_dissent = _has_any(
        combined,
        [
            "preferred to lower",
            "1/4 percentage point",
            "25 б.п.",
            "voting against this action",
        ],
    )
    economy_solid = _has_any(
        combined,
        [
            "expanding at a solid pace",
            "solid pace",
            "устойчивыми темпами",
        ],
    )
    jobs_soft = _has_any(
        combined,
        [
            "job gains have remained low",
            "рост числа рабочих мест остается низким",
            "payroll",
        ],
    )
    unemployment_stable = _has_any(
        combined,
        [
            "unemployment rate has been little changed",
            "уровень безработицы",
        ],
    )
    inflation_elevated = _has_any(
        combined,
        [
            "inflation remains somewhat elevated",
            "inflation remains elevated",
            "инфляция остается несколько повышенной",
            "returning inflation to its 2 percent objective",
        ],
    )
    uncertainty_high = _has_any(
        combined,
        [
            "uncertainty about the economic outlook remains elevated",
            "неопределенность в отношении экономических перспектив остается высокой",
            "balance of risks",
        ],
    )
    middle_east_risk = _has_any(
        combined,
        [
            "middle east",
            "ближнем востоке",
        ],
    )

    fact_core = "ФРС выпустила новое заявление FOMC."
    if has_rate_hold and has_dissent:
        fact_core = "ФРС сохранила ставку на уровне 3,5-3,75%, но внутри комитета уже появился голос за снижение на 25 б.п."
    elif has_rate_hold:
        fact_core = "ФРС сохранила ставку на уровне 3,5-3,75% и оставила дальнейшие шаги привязанными к данным."

    coverage_checklist = []
    if has_rate_hold:
        coverage_checklist.append("ставка оставлена без изменений")
    if economy_solid:
        coverage_checklist.append("экономика все еще растет устойчиво")
    if jobs_soft:
        coverage_checklist.append("прирост занятости остается слабым")
    if unemployment_stable:
        coverage_checklist.append("безработица почти не меняется")
    if inflation_elevated:
        coverage_checklist.append("инфляция все еще выше комфортного уровня")
    if uncertainty_high:
        coverage_checklist.append("неопределенность остается высокой")
    if middle_east_risk:
        coverage_checklist.append("Ближний Восток выделен как внешний риск")
    if has_dissent:
        coverage_checklist.append("внутри комитета уже есть голос за снижение ставки")

    if (
        economy_solid
        or jobs_soft
        or unemployment_stable
        or inflation_elevated
        or uncertainty_high
        or middle_east_risk
    ):
        economic_signal = (
            "Внутри самого заявления ФРС рисует довольно сложную картину: "
            f"{'экономика по-прежнему растет устойчиво, ' if economy_solid else ''}"
            f"{'рынок труда остывает, ' if jobs_soft else ''}"
            f"{'безработица почти не меняется, ' if unemployment_stable else ''}"
            f"{'а инфляция все еще остается выше желаемого уровня. ' if inflation_elevated else ''}"
            f"{'Одновременно регулятор подчеркивает высокую неопределенность. ' if uncertainty_high else ''}"
            f"{'Отдельно ФРС выносит Ближний Восток как внешний риск для экономики США.' if middle_east_risk else ''}"
        )
        economic_signal = _clean_text(economic_signal)
    else:
        economic_signal = (
            "ФРС через формулировки заявления показывает, как именно сейчас видит баланс между ростом, занятостью и инфляцией."
        )

    market_conflict = ""
    if has_dissent:
        market_conflict = (
            "Формально это по-прежнему решение без изменения ставки, но для рынка важнее другое: "
            "внутри комитета впервые появился открытый голос за снижение. "
            "Именно здесь нейтральный на поверхности релиз превращается в более мягкий сигнал."
        )
    elif jobs_soft and inflation_elevated:
        market_conflict = (
            "Внешне заявление выглядит осторожным и ровным, но внутри него уже виден старый конфликт ФРС: "
            "инфляция все еще мешает быстро смягчаться, а рынок труда уже не дает чувствовать себя спокойно."
        )

    market_chain_steps = [
        "ожидания по ставке ФРС",
        "доходности краткосрочных гособлигаций США",
        "курс доллара",
        "мировые финансовые условия и аппетит к риску",
    ]
    transmission_chain = (
        "Быстрее всего этот сдвиг видно в краткосрочных доходностях США и в долларе, а уже потом — в более широком спросе на риск. "
        "Поэтому голос за снижение внутри ФРС важен не как внутренняя деталь, а как ранний маркер смещения всей рыночной карты."
    )

    wallet_relevance = (
        "Для читателя это важно через курс доллара, доходность американских облигаций и общую стоимость заимствований в мире. "
        "Со временем это отражается в ставках по кредитам, отношении к риску и ценах активов уже на локальных рынках."
    )
    if behavioral_profile.get("preferred_reader_outcome"):
        wallet_relevance = (
            "Для читателя это важно через доллар, доходность американских облигаций и стоимость денег в мировой системе. "
            "Дальше это обычно приходит в курс, кредит, спрос на риск и цены активов уже на локальных рынках."
        )

    reader_translation = (
        "Проще говоря, это история про доллар, кредит и цены активов: чем мягче рынок начинает читать ФРС, тем слабее давление доллара и тем легче становятся условия для риска."
    )
    external_risk_note = ""
    if middle_east_risk:
        external_risk_note = (
            "Отдельно важно, что ФРС уже выносит Ближний Восток в список внешних рисков: это значит, что геополитика для нее сейчас не фон, а часть макро-картины."
        )

    market_relevance = (
        "Смотреть прежде всего на доходности 2-летних гособлигаций США, индекс доллара и золото: именно там быстрее всего видно, начинает ли рынок сдвигать ожидания по первому снижению. Уже потом — на Nasdaq и валюты развивающихся стран."
    )

    actionability = "watch"
    if has_rate_hold and has_dissent:
        actionability = "prepare"
    if behavioral_profile.get("opportunity_sensitivity") == "high" and has_dissent:
        actionability = "prepare"

    bottom_line = (
        "Это еще не разворот, но жесткость ФРС уже не выглядит монолитной."
        if has_dissent
        else "Главный сигнал здесь не в формальном решении, а в том, как ФРС описывает экономику перед следующим шагом."
    )
    if "скрытый сигнал" in " ".join(cognitive_profile.get("interpretation_biases", [])).lower() and has_dissent:
        bottom_line = (
            "Это еще не разворот, но рынок уже увидел главное: слабость занятости внутри ФРС начинает весить заметнее, чем раньше."
        )

    return {
        "mode": "macro_overview",
        "fact_core": fact_core,
        "economic_signal": economic_signal,
        "market_conflict": market_conflict,
        "coverage_checklist": coverage_checklist,
        "market_chain_steps": market_chain_steps,
        "transmission_chain": transmission_chain,
        "reader_translation": reader_translation,
        "external_risk_note": external_risk_note,
        "wallet_relevance": wallet_relevance,
        "market_relevance": market_relevance,
        "actionability": actionability,
        "bottom_line": bottom_line,
    }


def _build_eia_steo_reasoning(factual_brief, author_control_panel=None):
    combined = _combined_text(factual_brief).lower()
    behavioral_profile = _get_behavioral_profile_base(author_control_panel)
    cognitive_profile = _get_cognitive_profile_base(author_control_panel)

    has_brent_spike = _has_any(
        combined,
        [
            "brent settled at $94",
            "brent prices increase to average more than $95",
            "brent crude oil prices rose from about $63",
            "рост примерно на 50%",
            "скачком brent к $94",
        ],
    )
    has_middle_east_risk = _has_any(
        combined,
        [
            "middle east",
            "strait of hormuz",
            "through the strait of hormuz",
            "risk of supply interruptions",
            "ближневосточ",
        ],
    )
    has_later_easing = _has_any(
        combined,
        [
            "below $80/b in the fourth quarter",
            "average $64/b in 2027",
            "decline to average less than $70",
            "below $70",
            "2027",
        ],
    )
    has_us_supply_response = _has_any(
        combined,
        [
            "u.s. crude oil production",
            "14 million b/d",
            "14 million barrels per day",
            "record high levels",
            "production growth",
        ],
    )
    has_gas_signal = _has_any(
        combined,
        [
            "henry hub",
            "natural gas spot prices",
            "highest inflation-adjusted annual average",
            "lng",
            "natural gas",
        ],
    )

    fact_core = "EIA выпустило свежий Short-Term Energy Outlook с обновленными ориентирами по нефти, газу и энергетическому балансу."
    if has_brent_spike and has_middle_east_risk:
        fact_core = (
            "EIA в новом прогнозе описывает нефть как рынок со скачком Brent к $94 за баррель "
            "на фоне риска перебоев в поставках через Ближний Восток."
        )
    elif has_brent_spike:
        fact_core = (
            "EIA в новом прогнозе уже фиксирует резкий скачок Brent и более напряженную картину на нефтяном рынке."
        )

    coverage_checklist = []
    if has_brent_spike:
        coverage_checklist.append("Brent резко вырос на фоне нового нефтяного шока")
    if has_middle_east_risk:
        coverage_checklist.append("ключевой риск идет через Ближний Восток и Ормузский пролив")
    if has_later_easing:
        coverage_checklist.append("EIA все еще видит последующее снижение цен при ослаблении шока")
    if has_us_supply_response:
        coverage_checklist.append("американская добыча остается частью будущего охлаждения рынка")
    if has_gas_signal:
        coverage_checklist.append("газовый рынок тоже получает более жесткий ценовой сигнал")

    economic_signal_parts = []
    if has_brent_spike:
        economic_signal_parts.append(
            "Важный сигнал в том, что EIA уже не описывает нефть как нейтральный фон, а фиксирует полноценный ценовой шок."
        )
    if has_middle_east_risk:
        economic_signal_parts.append(
            "Источник этого шока в прогнозе назван довольно прямо: рынок закладывает риск перебоев в поставках через Ближний Восток."
        )
    if has_later_easing:
        economic_signal_parts.append(
            "При этом EIA не уходит в сценарий вечного дефицита и все еще предполагает, что позже цены могут откатиться, если физические перебои не закрепятся."
        )
    if has_us_supply_response:
        economic_signal_parts.append(
            "То есть рынок получает не только историю про страх, но и намек на будущий ответ со стороны предложения, в том числе через добычу в США."
        )
    if has_gas_signal:
        economic_signal_parts.append(
            "Дополнительный слой здесь дает газ: более жесткий энергетический фон начинает давить не только на нефть, но и на более широкий инфляционный контур."
        )

    economic_signal = _clean_text(" ".join(economic_signal_parts))
    if not economic_signal:
        economic_signal = (
            "Новый прогноз EIA важен тем, что он обновляет карту ожиданий по нефти, газу и инфляционному фону через энергорынок."
        )

    market_chain_steps = [
        "ожидания по поставкам нефти и цене Brent",
        "топливный и инфляционный фон",
        "валюты и активы сырьевых стран",
        "доходности и общий аппетит к риску",
    ]

    transmission_chain = (
        "Если рынок начинает верить, что нефтяной шок окажется устойчивым, это быстро поднимает инфляционные ожидания, поддерживает доллар и ухудшает условия для облигаций и риск-активов. "
        "Если же страх по поставкам начнет отступать, часть этого давления пойдет в обратную сторону."
    )

    reader_translation = (
        "Проще говоря, более дорогая нефть сначала чувствуется через топливо и инфляцию, а потом уже через курс, ставочные ожидания, стоимость кредита и настроение на рынках. "
        "Поэтому такие прогнозы важны не только для трейдеров нефти, но и для всех, кто следит за ценами, валютой и доходностью сбережений."
    )

    wallet_relevance = (
        "Для читателя это важно через цены на топливо, инфляцию, курс сырьевых валют и то, как энергорынок потом переходит в ставочные ожидания и стоимость денег."
    )

    market_relevance = (
        "Brent, WTI, нефтяные спрэды, инфляционные ожидания, доллар, валюты сырьевых стран и доходности облигаций."
    )

    actionability = "watch"
    if behavioral_profile.get("opportunity_sensitivity") == "high" and has_brent_spike:
        actionability = "prepare"

    bottom_line = (
        "Главное здесь не сам факт обновления прогноза, а то, что EIA уже признает полноценный нефтяной шок из-за ближневосточного риска, но при этом не отменяет сценарий более мягкого рынка позже, если перебои не материализуются."
    )
    if "скрытый сигнал" in " ".join(cognitive_profile.get("interpretation_biases", [])).lower():
        bottom_line = (
            "Ключевой сигнал здесь в том, что рынок сейчас живет не только цифрой по Brent, а изменением всей карты риска: от нефти и инфляции до доллара, облигаций и валют сырьевых стран."
        )

    return {
        "mode": "macro_overview",
        "fact_core": fact_core,
        "economic_signal": economic_signal,
        "market_conflict": "",
        "coverage_checklist": coverage_checklist,
        "market_chain_steps": market_chain_steps,
        "transmission_chain": transmission_chain,
        "reader_translation": reader_translation,
        "external_risk_note": "",
        "wallet_relevance": wallet_relevance,
        "market_relevance": market_relevance,
        "actionability": actionability,
        "bottom_line": bottom_line,
    }


def _build_generic_reasoning(factual_brief, analytical_brief, author_control_panel=None):
    cognitive_profile = _get_cognitive_profile_base(author_control_panel)
    behavioral_profile = _get_behavioral_profile_base(author_control_panel)
    material_digest = factual_brief.get("material_digest") or {}
    core = material_digest.get("core") or {}
    optional_blocks = material_digest.get("optional_blocks") or {}
    factual_takeaway = _clean_text(factual_brief.get("factual_takeaway", ""))
    event = _clean_text(analytical_brief.get("event", ""))
    context = _clean_text(analytical_brief.get("context", ""))
    mechanics = _clean_text(analytical_brief.get("mechanics", ""))
    watchpoints = _clean_text(analytical_brief.get("watchpoints", ""))
    combined = _combined_text(factual_brief)
    digest_summary = _clean_text(core.get("summary") or material_digest.get("summary", ""))
    digest_base = _clean_text(
        optional_blocks.get("base_scenario") or material_digest.get("base_scenario", "")
    )
    digest_risk = _clean_text(
        optional_blocks.get("risk_scenario") or material_digest.get("risk_scenario", "")
    )
    digest_channels = (
        optional_blocks.get("market_channels")
        or core.get("market_channels")
        or material_digest.get("market_channels")
        or []
    )
    digest_points = core.get("main_points") or material_digest.get("main_points") or []
    reader_value = _clean_text(
        optional_blocks.get("reader_value") or material_digest.get("reader_value", "")
    )
    wallet_relevance = _build_authorial_wallet_relevance(combined)
    bottom_line = _build_authorial_bottom_line(
        factual_brief,
        analytical_brief,
        author_control_panel=author_control_panel,
    )
    actionability = "watch"

    if (
        behavioral_profile.get("opportunity_sensitivity") == "high"
        and factual_brief.get("content_type") in {"event", "weak_event"}
        and factual_brief.get("reading_status") == "full_text_read"
        and _has_any(
            combined,
            [
                "ставк",
                "fomc",
                "fed",
                "ecb",
                "инфляц",
                "рубл",
                "доллар",
                "нефт",
                "brent",
                "wti",
                "ипотек",
                "бюджет",
            ],
        )
    ):
        actionability = "prepare"

    if "предпочитать причинно-следственную логику" in " ".join(
        cognitive_profile.get("interpretation_biases", [])
    ).lower():
        if not mechanics and context:
            mechanics = context

    fact_core = factual_takeaway or digest_summary or event
    economic_signal = context
    if digest_summary and digest_summary.lower() not in economic_signal.lower():
        economic_signal = _clean_text(f"{digest_summary} {economic_signal}")

    transmission_chain = mechanics
    if digest_base and digest_base.lower() not in transmission_chain.lower():
        transmission_chain = _clean_text(f"{transmission_chain} {digest_base}".strip())

    reader_translation = ""
    if digest_risk:
        reader_translation = digest_risk
    elif reader_value:
        reader_translation = reader_value

    normalized_channels = _normalize_market_channels(digest_channels)

    market_relevance = watchpoints
    if normalized_channels:
        channels_note = ", ".join(normalized_channels)
        if channels_note.lower() not in market_relevance.lower():
            market_relevance = (
                f"{market_relevance}; каналы влияния: {channels_note}"
                if market_relevance
                else f"каналы влияния: {channels_note}"
            )

    coverage_checklist = []
    for point in digest_points[:4]:
        cleaned = _clean_text(point)
        if cleaned:
            coverage_checklist.append(cleaned)
    if not coverage_checklist:
        for point in (material_digest.get("evidence_points") or [])[:3]:
            cleaned = _clean_text(point)
            if cleaned:
                coverage_checklist.append(cleaned)

    market_chain_steps = normalized_channels

    return {
        "mode": "generic",
        "fact_core": fact_core,
        "economic_signal": economic_signal,
        "market_conflict": "",
        "coverage_checklist": coverage_checklist,
        "market_chain_steps": market_chain_steps,
        "transmission_chain": transmission_chain,
        "reader_translation": reader_translation,
        "wallet_relevance": wallet_relevance,
        "market_relevance": market_relevance,
        "actionability": actionability,
        "bottom_line": bottom_line,
    }


def make_economic_reasoning_brief(factual_brief, analytical_brief, author_control_panel=None):
    source_id = factual_brief.get("source_id", "")
    title = (factual_brief.get("title") or "").lower()

    if source_id == "federal_reserve" and (
        "fomc statement" in title or "issues fomc statement" in title
    ):
        return _build_fed_statement_reasoning(
            factual_brief,
            author_control_panel=author_control_panel,
        )

    if source_id == "eia" and "short-term energy outlook" in title:
        return _build_eia_steo_reasoning(
            factual_brief,
            author_control_panel=author_control_panel,
        )

    return _build_generic_reasoning(
        factual_brief,
        analytical_brief,
        author_control_panel=author_control_panel,
    )
