from author_control_panel import get_author_axis_value
from codex_brain import build_analytical_brief_with_codex


def has_any_marker(text, markers):
    return any(marker in text for marker in markers)


def _has_source_material(factual_brief):
    return bool(
        (factual_brief.get("rss_summary") or "").strip()
        or (factual_brief.get("source_excerpt") or "").strip()
    )


def _has_cyrillic(text):
    return any("а" <= char.lower() <= "я" or char.lower() == "ё" for char in text or "")


def _source_detail_note(factual_brief):
    material_digest = factual_brief.get("material_digest") or {}
    core = material_digest.get("core") or {}
    optional_blocks = material_digest.get("optional_blocks") or {}
    digest_summary = (core.get("summary") or material_digest.get("summary") or "").strip()
    digest_base = (
        optional_blocks.get("base_scenario")
        or material_digest.get("base_scenario")
        or ""
    ).strip()
    digest_risk = (
        optional_blocks.get("risk_scenario")
        or material_digest.get("risk_scenario")
        or ""
    ).strip()
    factual_takeaway = (factual_brief.get("factual_takeaway") or "").strip()
    factual_anchor = (factual_brief.get("factual_anchor") or "").strip()
    rss_summary = (factual_brief.get("rss_summary") or "").strip()
    source_excerpt = (factual_brief.get("source_excerpt") or "").strip()
    detail = (
        digest_summary
        or factual_takeaway
        or factual_anchor
        or digest_base
        or digest_risk
        or source_excerpt
        or rss_summary
    )
    if not detail:
        return ""
    detail = " ".join(detail.split())
    if not _has_cyrillic(detail):
        return ""
    if len(detail) > 220:
        detail = detail[:220].rsplit(" ", 1)[0].rstrip() + "..."
    return detail


def _apply_material_facts(factual_brief, brief):
    material_digest = factual_brief.get("material_digest") or {}
    core = material_digest.get("core") or {}
    factual_takeaway = (factual_brief.get("factual_takeaway") or "").strip()
    key_facts = factual_brief.get("key_facts") or []
    numeric_signals = factual_brief.get("numeric_signals") or []
    digest_main_points = core.get("main_points") or material_digest.get("main_points") or []
    digest_key_numbers = core.get("key_numbers") or material_digest.get("key_numbers") or []
    reading_status = (factual_brief.get("reading_status") or "").strip()
    context = brief.get("context", "")
    mechanics = brief.get("mechanics", "")
    watchpoints = brief.get("watchpoints", "")
    fact_intro = (
        "По данным в RSS-описании главное"
        if reading_status in {"rss_only", "anti_bot_blocked"}
        else "По материалу главное"
    )

    if factual_takeaway and _has_cyrillic(factual_takeaway):
        if factual_takeaway.lower() not in context.lower():
            context = f"{context}. {fact_intro}: {factual_takeaway}"
    elif digest_main_points:
        lead_digest_point = " ".join(digest_main_points[0].split())
        if _has_cyrillic(lead_digest_point) and lead_digest_point.lower() not in context.lower():
            context = f"{context}. {fact_intro}: {lead_digest_point}"
    elif key_facts:
        lead_fact = " ".join(key_facts[0].split())
        if _has_cyrillic(lead_fact) and lead_fact.lower() not in context.lower():
            context = f"{context}. {fact_intro}: {lead_fact}"

    if numeric_signals:
        filtered_numeric = [value for value in numeric_signals if _has_cyrillic(value)]
        numeric_note = "; ".join(filtered_numeric[:2])
        if numeric_note and numeric_note.lower() not in watchpoints.lower():
            watchpoints = (
                f"{watchpoints}; ключевые цифры: {numeric_note}"
                if watchpoints
                else f"ключевые цифры: {numeric_note}"
            )
    elif digest_key_numbers:
        numeric_note = "; ".join(
            value for value in digest_key_numbers[:2] if _has_cyrillic(value)
        )
        if numeric_note and numeric_note.lower() not in watchpoints.lower():
            watchpoints = (
                f"{watchpoints}; ключевые цифры: {numeric_note}"
                if watchpoints
                else f"ключевые цифры: {numeric_note}"
            )

    return {
        "event": brief.get("event", ""),
        "context": context,
        "mechanics": mechanics,
        "watchpoints": watchpoints,
    }


def _apply_author_axes(title, brief, author_control_panel=None):
    skepticism_axis = get_author_axis_value(
        author_control_panel,
        "state_trusting_vs_state_skeptical",
        5,
    )
    trader_axis = get_author_axis_value(author_control_panel, "investor_vs_trader", 5)
    political_economy_axis = get_author_axis_value(
        author_control_panel,
        "technical_vs_political_economy",
        5,
    )

    official_markers = [
        "цб",
        "банк россии",
        "минфин",
        "правительств",
        "регулятор",
        "fed",
        "fomc",
        "federal reserve",
        "ecb",
        "bank of england",
    ]
    political_markers = [
        "бюдж",
        "минфин",
        "санк",
        "правительств",
        "государств",
        "цб",
        "fomc",
        "ecb",
        "fed",
        "войн",
        "конфликт",
    ]
    market_reaction_markers = [
        "рубл",
        "доллар",
        "нефт",
        "золот",
        "доходност",
        "облигац",
        "акци",
        "индекс",
        "валют",
    ]

    context = brief.get("context", "")
    mechanics = brief.get("mechanics", "")
    watchpoints = brief.get("watchpoints", "")
    combined_text = " ".join([title, context.lower(), mechanics.lower(), watchpoints.lower()])

    if skepticism_axis >= 7 and has_any_marker(combined_text, official_markers):
        watchpoints = (
            f"{watchpoints}, подтверждение практическими шагами и реакция рынка"
            if watchpoints
            else "подтверждение практическими шагами и реакция рынка"
        )

    if political_economy_axis >= 7 and has_any_marker(combined_text, political_markers):
        if "политэконом" not in context.lower() and "стимул" not in context.lower():
            context = (
                f"{context}; важны не только цифры, но и стимулы государства, регулятора и крупных участников вокруг этого сюжета"
            )

    if trader_axis >= 7 and has_any_marker(combined_text, market_reaction_markers):
        watchpoints = (
            f"{watchpoints}, первая реакция ликвидных активов и поведение цены в моменте"
            if watchpoints
            else "первая реакция ликвидных активов и поведение цены в моменте"
        )

    return {
        "event": brief.get("event", ""),
        "context": context,
        "mechanics": mechanics,
        "watchpoints": watchpoints,
    }


def make_analytical_brief(factual_brief, allow_codex=False, author_control_panel=None):
    raw_title = factual_brief.get("title", "").strip()
    title = raw_title.lower()
    content_type = factual_brief.get("content_type", "reference")
    source_detail = _source_detail_note(factual_brief)
    incident_markers = [
        "пожар",
        "авар",
        "взрыв",
        "инцидент",
        "сбой",
        "погиб",
        "пострад",
        "жертв",
        "уголовн",
        "следком",
        "останов",
        "приостанов",
        "простой",
        "поврежден",
        "эвакуа",
    ]
    facility_markers = [
        "завод",
        "предприят",
        "площадк",
        "территори",
        "производств",
        "нпз",
        "нефтехим",
        "комбинат",
        "цех",
    ]
    corporate_transaction_markers = [
        "оферт",
        "миноритар",
        "выкуп",
        "buyback",
        "m&a",
        "сделк",
        "поглощен",
        "поглощени",
        "слияни",
        "конвертац",
        "условия сделки",
        "цену оферты",
    ]
    rate_markers = [
        "ключев",
        "ставка",
        "ставки",
        "процентн",
        "interest rate",
        "interest rates",
        "policy rate",
        "key rate",
    ]
    cbr_markers = [
        "банк россии",
        "цб",
        "денежно-кредитн",
        "денежный рынок",
        "ruonia",
        "miacr",
        "валютный своп",
    ]
    oil_markers = ["нефт", "oil", "crude", "brent", "wti"]
    currency_markers = [
        "курс рубля",
        "рубль",
        "рубля",
        "доллар",
        "евро",
        "юань",
        "usd",
        "eur",
        "cny",
        "fx",
    ]
    budget_markers = [
        "минфин",
        "бюджет",
        "дефицит",
        "расходы",
        "фискал",
    ]
    fnb_markers = [
        "фнб",
        "фонд национального благосостояния",
    ]
    liquidity_markers = [
        "денежная база",
        "денежной базы",
        "ликвидност",
        "денежная масса",
    ]
    mortgage_markers = [
        "ипотек",
        "ипотеч",
        "жиль",
        "девелоп",
        "строительн",
    ]
    pmi_markers = [
        "pmi",
        "деловой активности",
        "индекс менеджеров",
    ]
    demper_markers = [
        "демпфер",
        "топливн",
    ]
    export_energy_markers = [
        "спг",
        "поставки нефти",
        "поставк нефти",
        "поставки газа",
        "экспорт нефти",
        "экспорт газа",
        "экспортные поставки",
    ]
    oil_budget_markers = [
        "нефтегазов",
        "доходы бюджета",
    ]
    digital_payments_markers = [
        "digital euro",
        "цифровой евро",
        "payments",
        "payment",
        "retail payments",
        "cross-border transactions",
        "wholesale",
        "payment strategy",
    ]
    survey_markers = [
        "pilot survey",
        "survey",
        "questionnaire",
        "field studies",
        "data collection",
        "voluntary pilot",
        "опрос",
        "пилот",
        "анкет",
    ]
    speech_markers = [
        "speech",
        "remarks",
        "let me explain",
        "hosting this event",
        "thank you",
        "выступлен",
        "речь",
        "заявление на мероприятии",
    ]

    event = raw_title
    if len(event) > 120:
        event = event[:120] + "..."

    # --- REFERENCE / НЕ НОВОСТЬ ---
    if content_type == "reference":
        return {
            "event": "",
            "context": "это не новостное событие, а справочный или служебный контент",
            "mechanics": "",
            "watchpoints": "",
        }

    if allow_codex and _has_source_material(factual_brief):
        codex_brief = build_analytical_brief_with_codex(factual_brief)
        if codex_brief:
            return _apply_author_axes(
                title,
                _apply_material_facts(factual_brief, codex_brief),
                author_control_panel=author_control_panel,
            )

    # --- WEAK EVENT / СЛАБЫЙ СИГНАЛ ---
    if content_type == "weak_event":
        context = "рынок получил новый ориентир или набор данных, который может повлиять на ожидания участников"
        mechanics = "требует наблюдения и уточнения влияния на рынок"
        watchpoints = "следить за развитием темы, реакцией рынка и дополнительными деталями"

        if has_any_marker(title, incident_markers) and has_any_marker(
            title, facility_markers
        ):
            context = "в центре внимания корпоративная история, которая может повлиять на операционную деятельность компании и оценку ее рисков"
            mechanics = "если инцидент затронет мощности, отгрузки или сроки восстановления, это может повлиять на восприятие бумаг и долга компании, но не обязательно на весь рынок"
            watchpoints = "масштаб ущерба, комментарии компании, влияние на мощности, сроки восстановления и реакция бумаг или облигаций"

        elif has_any_marker(title, corporate_transaction_markers):
            context = "в центре внимания корпоративная сделка или оферта, которая может изменить оценку компании и условия для миноритариев"
            mechanics = "может повлиять на рыночную оценку бумаги, дисконт или премию к текущей цене, а также на ожидания по дальнейшим корпоративным шагам"
            watchpoints = "параметры оферты или сделки, реакция акций, комментарии компании и позицию миноритариев"

        elif has_any_marker(title, export_energy_markers):
            context = "рынок получил новый ориентир по экспортным потокам сырья и доступу к внешнему спросу"
            mechanics = "может повлиять на экспортную выручку компаний, валютные поступления и ожидания по загрузке нефтегазового сектора"
            watchpoints = "объемы поставок, географию экспорта, цены на нефть и СПГ и реакцию бумаг экспортеров"

        elif has_any_marker(title, demper_markers):
            context = "рынок получил новый ориентир по внутренней экономике нефтепереработки и бюджетной поддержке сектора"
            mechanics = "может повлиять на маржу нефтяников на внутреннем рынке, объем компенсаций из бюджета и ожидания по топливному рынку"
            watchpoints = "размер выплат по демпферу, маржу переработки, цены на топливо и бюджетные параметры"

        elif has_any_marker(title, fnb_markers):
            context = "рынок получил новый ориентир по запасу бюджетной устойчивости и возможностям государства финансировать дефицит"
            mechanics = "может повлиять на ожидания по заимствованиям, бюджетной подушке и устойчивости фискальной политики"
            watchpoints = "объем ФНБ, траекторию дефицита, планы заимствований и реакцию рублевого долга"

        elif has_any_marker(title, liquidity_markers):
            context = "рынок получил новый ориентир по ликвидности финансовой системы и стоимости коротких денег"
            mechanics = "может повлиять на денежный рынок, краткосрочные ставки и ожидания по условиям фондирования"
            watchpoints = "ликвидность банков, ставки денежного рынка, операции ЦБ и динамику коротких облигаций"

        elif "инфляц" in title:
            context = "рынок получил новый ориентир по инфляции, а это важно для ожиданий по денежно-кредитной политике"
            mechanics = "может изменить ожидания по ставке, доходностям и оценке устойчивости спроса"
            watchpoints = "динамика цен, ожидания по ставке, реакция рынка"

        elif has_any_marker(title, cbr_markers):
            context = "в центре внимания новый комментарий или шаг Банка России по теме регулирования и денежного рынка"
            mechanics = "может повлиять на ожидания по ставке, ликвидности и поведению рынка"
            watchpoints = "риторика ЦБ, реакция рынка, дальнейшие сигналы регулятора"

        elif has_any_marker(title, oil_budget_markers):
            context = "рынок получил новый ориентир по связи сырьевых доходов с состоянием бюджета"
            mechanics = "может повлиять на ожидания по дефициту, объему заимствований и чувствительности рубля к нефтяному фону"
            watchpoints = "нефтегазовые доходы, траекторию дефицита, планы Минфина и рубль"

        elif has_any_marker(title, digital_payments_markers):
            context = "рынок получил новый ориентир по будущей архитектуре платежной системы и роли цифровых денег в Европе"
            mechanics = "может повлиять на ожидания по регулированию платежной инфраструктуры, позиции банков и провайдеров платежных сервисов, хотя прямой немедленной реакции широкого рынка может не быть"
            watchpoints = "риторику ЕЦБ, дальнейшие решения по digital euro, реакцию банковского сектора и платежной инфраструктуры"

        elif has_any_marker(title, survey_markers):
            context = "это пока скорее инфраструктурный или исследовательский шаг, чем готовый рыночный триггер, но он показывает, куда регулятор или ведомство начинает смотреть внимательнее"
            mechanics = "сам по себе такой сюжет редко двигает широкий рынок немедленно, но может подсветить будущую статистику, регуляторные решения или новый сектор интереса"
            watchpoints = "будут ли после этого выходить новые данные, официальные выводы, регуляторные шаги и появится ли реакция профильных компаний"

        elif has_any_marker(title, oil_markers):
            context = "рынок получил новый ориентир по нефтяному фону"
            mechanics = "может повлиять на рубль, экспортные доходы и ожидания по бюджету"
            watchpoints = "динамика нефти, курс рубля, бюджетные последствия"

        elif has_any_marker(title, currency_markers):
            context = "в центре внимания новый повод для движения валютного рынка"
            mechanics = "может повлиять на инфляционные ожидания, импорт и оценку устойчивости рубля"
            watchpoints = "курс рубля, реакция рынка, дальнейшие факторы давления"

        elif "офз" in title or "доходност" in title:
            context = "рынок получил новый ориентир по долговому рынку"
            mechanics = "может повлиять на ожидания по ставке, стоимости денег и настроения участников рынка"
            watchpoints = "доходности ОФЗ, ожидания по ставке, реакция инвесторов"

        elif has_any_marker(title, budget_markers):
            context = "в центре внимания новый повод для пересмотра ожиданий по бюджету и фискальной политике"
            mechanics = "может повлиять на ликвидность, заимствования и ожидания по денежному рынку"
            watchpoints = "параметры бюджета, заимствования, реакция долгового рынка"

        elif "fed" in title or "fomc" in title or "federal reserve" in title:
            context = "рынок получил новый ориентир от ФРС, который сразу читается через ожидания по ставке, доллару и доходностям Treasuries"
            mechanics = "может повлиять на траекторию ставки ФРС, доходности U.S. Treasuries, курс доллара и через это на глобальный риск-аппетит"
            watchpoints = "формулировки ФРС, ожидания по ставке, реакция Treasury yields, DXY и S&P 500"

        elif "ecb" in title or "european central bank" in title:
            context = "рынок получил новый ориентир от ЕЦБ, который важен для ожиданий по ставке в еврозоне и курса евро"
            mechanics = "может повлиять на ожидания по ставкам ЕЦБ, доходности европейских облигаций и динамику EUR/USD"
            watchpoints = "риторика ЕЦБ, ожидания по ставке, доходности бондов еврозоны и курс евро"

        elif "bank of england" in title:
            context = "рынок получил новый ориентир от Банка Англии, который читается через ставку и курс фунта"
            mechanics = "может повлиять на ожидания по ставке BoE, доходности gilts и динамику фунта"
            watchpoints = "ожидания по ставке BoE, доходности gilts и GBP"

        elif has_any_marker(title, rate_markers):
            context = "рынок получил новый ориентир по теме ключевой ставки и денежно-кредитной политики"
            mechanics = "может повлиять на ожидания по ставке, доходности и поведению участников рынка"
            watchpoints = "ожидания по ставке, реакция облигаций, комментарии ЦБ"

        elif "eia" in title:
            context = "рынок получил новый ориентир по энергетическому рынку США, а это может повлиять на нефть, газ и инфляционные ожидания"
            mechanics = "может повлиять на ожидания по балансам нефти и газа, цены на энергоносители и через них на инфляцию и валюты сырьевых стран"
            watchpoints = "Brent, WTI, natural gas, запасы, прогнозы спроса и инфляционные ожидания"

        elif "opec" in title:
            context = "рынок получил новый ориентир от OPEC, который сразу переносится в ожидания по предложению нефти"
            mechanics = "может повлиять на баланс нефтяного рынка, цену Brent и через нефть на валюты и инфляционные ожидания"
            watchpoints = "квоты OPEC+, цена Brent, реакция валют сырьевых стран и инфляционные ожидания"

        elif "treasury" in title or "treasuries" in title or "yield" in title:
            context = "рынок получил новый ориентир по рынку госдолга США, а это важно для глобальной оценки стоимости денег"
            mechanics = "может повлиять на глобальные ставки дисконтирования, курс доллара и аппетит к риску в акциях и сырье"
            watchpoints = "доходности UST, DXY, Nasdaq, S&P 500 и золото"

        elif "oil" in title or "crude" in title or "brent" in title or "wti" in title:
            context = "рынок получил новый ориентир по нефтяному рынку, а это важно для инфляции, валют и сырьевых активов"
            mechanics = "может повлиять на экспортные доходы, инфляционные ожидания, курс доллара и валюты сырьевых стран"
            watchpoints = "Brent, WTI, рубль, CAD, инфляционные ожидания и акции сырьевого сектора"

        elif (
            "gold" in title
            or "silver" in title
            or "platinum" in title
            or "palladium" in title
        ):
            context = "рынок получил новый ориентир по металлам, который будет читаться через защитные активы, промышленный спрос и доллар"
            mechanics = "может повлиять на спрос на защитные активы, инфляционные ожидания и оценку глобального риска"
            watchpoints = "цены на металлы, доходности UST, доллар и риск-аппетит"

        fallback_brief = {
            "event": event,
            "context": context,
            "mechanics": mechanics,
            "watchpoints": watchpoints,
        }

        if source_detail and source_detail.lower() not in context.lower():
            fallback_brief["context"] = f"{fallback_brief['context']}. По самому материалу в фокусе: {source_detail}"

        return _apply_author_axes(
            title,
            _apply_material_facts(factual_brief, fallback_brief),
            author_control_panel=author_control_panel,
        )

    # --- STRONG EVENT / СОБЫТИЕ ---
    context = "на рынке вышло новое событие"
    mechanics = "влияет на рынок (пока заглушка)"
    watchpoints = "следить за развитием"

    # --- СТАВКА ---
    if has_any_marker(title, cbr_markers):
        context = "Банк России выступает регулятором финансовой системы и задает параметры денежно-кредитной политики"
        mechanics = "действия и сигналы ЦБ влияют на ожидания по ставке, ликвидность, валюту и поведение участников рынка"
        watchpoints = "риторика ЦБ, сигналы по ставке, реакция рынка и дальнейшие действия регулятора"

    # --- ИНФЛЯЦИЯ ---
    elif "инфляц" in title:
        context = "инфляция отражает рост цен и формирует ожидания по будущей денежно-кредитной политике"
        mechanics = "ускорение или замедление инфляции влияет на решения по ставке, доходности и поведение участников рынка"
        watchpoints = "ожидания по ставке, динамика цен, комментарии ЦБ"

    # --- FED / FOMC ---
    elif "fed" in title or "fomc" in title or "federal reserve" in title:
        context = "решения и сигналы ФРС задают глобальную цену денег и влияют на доллар, доходности Treasuries и оценку риска по всему миру"
        mechanics = "изменение риторики или параметров политики ФРС влияет на ожидания по ставке, кривую доходностей США, курс доллара и через это на акции, сырье и валюты"
        watchpoints = "формулировки FOMC, dot plot, Treasury yields, DXY, S&P 500, Nasdaq и золото"

    # --- ECB ---
    elif "ecb" in title or "european central bank" in title:
        context = "сигналы ЕЦБ важны для стоимости денег в еврозоне, курса евро и общего глобального монетарного фона"
        mechanics = "изменение политики или риторики ЕЦБ влияет на ожидания по ставке, доходности европейских облигаций и динамику EUR/USD"
        watchpoints = "формулировки ЕЦБ, ожидания по ставке, EUR/USD и доходности бондов еврозоны"

    # --- BOE ---
    elif "bank of england" in title:
        context = "сигналы Банка Англии важны для ожиданий по ставке, стоимости денег в Великобритании и динамики фунта"
        mechanics = "изменение риторики или параметров политики BoE влияет на доходности gilts, GBP и общий глобальный монетарный фон"
        watchpoints = "решения BoE, GBP, gilts и ожидания по инфляции"

    # --- СТАВКА ---
    elif has_any_marker(title, rate_markers):
        context = "ключевая ставка Банка России задает стоимость денег в экономике и отражает текущую линию денежно-кредитной политики"
        mechanics = "изменение ставки влияет на стоимость кредита, охлаждает или разгоняет спрос, формирует давление на инфляцию и меняет привлекательность рублевых инструментов"
        watchpoints = "реакция облигаций, курс рубля, сигналы по инфляции, риторика ЦБ и ожидания дальнейших решений"

    # --- CORPORATE INCIDENT ---
    elif has_any_marker(title, incident_markers) and has_any_marker(
        title, facility_markers
    ):
        context = "это корпоративный инцидент, который в первую очередь важен для конкретной компании, ее производственного контура и восприятия рисков"
        mechanics = "если инцидент приведет к остановке мощностей, сбоям поставок или дополнительным расходам, рынок будет переоценивать влияние на выручку, маржу, долг и бумаги эмитента"
        watchpoints = "масштаб ущерба, статус производственных линий, комментарии компании, сроки восстановления и реакция акций или облигаций"

    # --- CORPORATE TRANSACTION / OFFER ---
    elif has_any_marker(title, corporate_transaction_markers):
        context = "корпоративная сделка, оферта или изменение условий для миноритариев могут быстро влиять на оценку компании и поведение держателей бумаги"
        mechanics = "изменение цены оферты или параметров сделки влияет на справедливую стоимость бумаги, ожидания по корпоративному контролю и готовность инвесторов держать или продавать актив"
        watchpoints = "параметры сделки, реакция цены, комментарии эмитента, сроки оферты и поведение миноритариев"

    # --- ИПОТЕКА / ЖИЛЬЕ ---
    elif has_any_marker(title, mortgage_markers):
        context = "ипотека напрямую влияет на спрос на жилье, нагрузку на банки и оценку устойчивости рынка недвижимости"
        mechanics = "изменение выдач или условий ипотечного кредитования влияет на продажи девелоперов, стоимость фондирования банков и ожидания по будущему спросу"
        watchpoints = "объем новых выдач, условия субсидирования, акции девелоперов и банков, а также динамику цен на жилье"

    # --- PMI / ДЕЛОВАЯ АКТИВНОСТЬ ---
    elif has_any_marker(title, pmi_markers):
        context = "PMI дает быстрый срез деловой активности и помогает рынку оценить, ускоряется экономика или теряет импульс"
        mechanics = "изменение индекса влияет на ожидания по росту ВВП, корпоративной выручке, ставке и чувствительных к циклу бумагах"
        watchpoints = "уровень индекса относительно 50 пунктов, динамику новых заказов, рубль и реакцию акций циклических секторов"

    # --- ДЕНЕЖНАЯ БАЗА / ЛИКВИДНОСТЬ ---
    elif has_any_marker(title, liquidity_markers):
        context = "денежная база показывает состояние ликвидности системы и помогает понять, становится ли рынку проще или сложнее жить с текущей стоимостью денег"
        mechanics = "снижение или рост денежной базы влияет на краткосрочные ставки, спрос банков на фондирование и поведение денежного рынка"
        watchpoints = "ликвидность банков, ставки овернайт, операции ЦБ и короткий конец кривой доходности"

    # --- ФНБ ---
    elif has_any_marker(title, fnb_markers):
        context = "объем ФНБ остается маркером бюджетной подушки и возможностей государства сглаживать дефицит и поддерживать отдельные сектора"
        mechanics = "изменение размера фонда влияет на ожидания по бюджетной устойчивости, объему заимствований и чувствительности рынка к нефтяному фону"
        watchpoints = "размер ФНБ, дефицит бюджета, планы Минфина по заимствованиям и реакцию рублевого долга"

    # --- НЕФТЕГАЗОВЫЕ ДОХОДЫ БЮДЖЕТА ---
    elif has_any_marker(title, oil_budget_markers):
        context = "нефтегазовые доходы бюджета остаются одним из ключевых индикаторов фискальной устойчивости и связи сырьевого цикла с рынком"
        mechanics = "рост или снижение этих доходов влияет на оценку дефицита, потребность в заимствованиях и чувствительность рубля к нефтяному фону"
        watchpoints = "динамику нефтегазовых поступлений, планы Минфина, рубль и спрос на ОФЗ"

    # --- SURVEY / DATA COLLECTION / PILOT ---
    elif has_any_marker(title, survey_markers):
        context = "это содержательное событие, но по рыночной силе оно ближе к раннему сигналу о новом направлении данных или регулирования, чем к немедленному market-moving кейсу"
        mechanics = "сам факт запуска пилотного опроса или сбора данных редко двигает широкий рынок сразу, но может стать основой для будущих оценок спроса, регулирования или отраслевых решений"
        watchpoints = "последующие публикации по теме, новые цифры, реакцию профильных компаний и превращается ли сюжет в полноценный policy или market signal"

    # --- DIGITAL EURO / PAYMENTS INFRASTRUCTURE ---
    elif has_any_marker(title, digital_payments_markers):
        context = "сюжеты вокруг цифрового евро и платежной инфраструктуры важны не как обычная валютная новость, а как сигнал о будущем устройстве расчетов и роли банков в Европе"
        mechanics = "если проект цифрового евро будет двигаться вперед, рынок начнет переоценивать риски и возможности для банков, платежных провайдеров и трансграничных расчетных сервисов"
        watchpoints = "следующие шаги ЕЦБ по digital euro, реакцию банковского сектора, платежных компаний и регуляторную рамку проекта"

    # --- SPEECH / PROGRAMMATIC REMARKS ---
    elif has_any_marker(title, speech_markers):
        context = "это скорее программное выступление или рамочная речь, которая помогает понять направление мысли регулятора или чиновника, но не всегда означает немедленный рыночный шаг"
        mechanics = "влияние на рынок появляется только если из такой речи начинают следовать новые policy-сигналы, сроки решений или более жесткая риторика"
        watchpoints = "появляются ли после выступления конкретные решения, новые сроки, подтверждение намерений и реакция чувствительных активов"

    # --- ТОПЛИВНЫЙ ДЕМПФЕР ---
    elif has_any_marker(title, demper_markers):
        context = "выплаты по топливному демпферу важны для экономики нефтепереработки, внутреннего рынка топлива и бюджетных расходов"
        mechanics = "изменение размера компенсаций влияет на маржу нефтяников, стимулы держать топливо внутри страны и оценку фискальной нагрузки"
        watchpoints = "размер выплат, цены на бензин и дизель, маржу переработки и бумаги нефтяного сектора"

    # --- ЭКСПОРТ НЕФТИ / СПГ ---
    elif has_any_marker(title, export_energy_markers):
        context = "новости о поставках нефти и СПГ важны для оценки экспортной выручки, географии спроса и загрузки крупнейших компаний сектора"
        mechanics = "изменение экспортных потоков влияет на валютные поступления, прогнозы по выручке компаний и чувствительность рынка к внешнему спросу"
        watchpoints = "объемы поставок, направления экспорта, цены на нефть и СПГ, а также реакцию бумаг экспортеров"

    # --- НЕФТЬ ---
    elif has_any_marker(title, oil_markers):
        context = "цены на нефть влияют на экспортные доходы и состояние бюджета"
        mechanics = "изменение цен на нефть влияет на валютные поступления, курс рубля и бюджетные параметры"
        watchpoints = "динамика рубля, бюджетные доходы, сырьевые рынки"

    # --- ВАЛЮТА / РУБЛЬ ---
    elif has_any_marker(title, currency_markers):
        context = "курс рубля влияет на инфляцию, импорт и оценку устойчивости финансовых потоков"
        mechanics = "изменение курса влияет на импортные цены, инфляционные ожидания и поведение участников рынка"
        watchpoints = "динамика рубля, инфляция, реакция денежного рынка"

    # --- ОФЗ / ДОХОДНОСТИ ---
    elif "офз" in title or "доходност" in title:
        context = "долговой рынок отражает ожидания по ставке, ликвидности и стоимости денег"
        mechanics = "изменение доходностей влияет на цены облигаций, ожидания по ставке и привлекательность рублевых активов"
        watchpoints = "кривая доходности, ожидания по ставке, реакция инвесторов"

    # --- МИНФИН / БЮДЖЕТ ---
    elif has_any_marker(title, budget_markers):
        context = "бюджетная и долговая политика государства влияет на ликвидность, заимствования и финансовые ожидания"
        mechanics = "изменение бюджетных параметров влияет на объем заимствований, состояние денежного рынка и восприятие рисков"
        watchpoints = "дефицит бюджета, планы заимствований, реакция долгового рынка"

    # --- EIA ---
    elif "eia" in title:
        context = "отчеты и прогнозы EIA задают важную часть ожиданий по нефти, газу, топливу и инфляционному фону"
        mechanics = "новые оценки спроса, предложения или запасов влияют на цены энергоносителей, инфляционные ожидания и валюты сырьевых стран"
        watchpoints = "Brent, WTI, natural gas, запасы, спрос, ожидания по инфляции и валюты сырьевых стран"

    # --- OPEC ---
    elif "opec" in title:
        context = "решения OPEC и OPEC+ важны для глобального баланса нефтяного рынка и ожиданий по цене нефти"
        mechanics = "изменение квот или риторики OPEC влияет на предложение нефти, цену Brent и через нефть на инфляцию, валюты и акции сырьевого сектора"
        watchpoints = "квоты OPEC+, Brent, реакции валют сырьевых стран и инфляционные ожидания"

    # --- UST / YIELDS ---
    elif "treasury" in title or "treasuries" in title or "yield" in title:
        context = "рынок госдолга США задает глобальный ориентир стоимости денег и дисконтирования"
        mechanics = "изменение доходностей U.S. Treasuries влияет на доллар, оценку риска в акциях и привлекательность золота и других активов"
        watchpoints = "кривая UST, DXY, S&P 500, Nasdaq, золото и кредитные спрэды"

    # --- OIL ---
    elif "oil" in title or "crude" in title or "brent" in title or "wti" in title:
        context = "нефть влияет на инфляцию, экспортные доходы, валюты сырьевых стран и оценку глобального спроса"
        mechanics = "изменение нефтяных цен влияет на инфляционные ожидания, бюджетные параметры сырьевых экономик и поведение инвесторов в energy-секторе"
        watchpoints = "Brent, WTI, рубль, CAD, инфляционные ожидания и energy equities"

    # --- PRECIOUS / INDUSTRIAL METALS ---
    elif (
        "gold" in title
        or "silver" in title
        or "platinum" in title
        or "palladium" in title
    ):
        context = "металлы чувствительны к реальным ставкам, доллару, промышленному спросу и глобальному риск-аппетиту"
        mechanics = "изменение цен на металлы влияет на защитный спрос, ожидания по инфляции и оценку глобального цикла"
        watchpoints = "цены на металлы, реальные доходности США, доллар и промышленные индикаторы"

    fallback_brief = {
        "event": event,
        "context": context,
        "mechanics": mechanics,
        "watchpoints": watchpoints,
    }

    if source_detail and source_detail.lower() not in context.lower():
        fallback_brief["context"] = f"{fallback_brief['context']}. По самому материалу в фокусе: {source_detail}"

    return _apply_author_axes(
        title,
        _apply_material_facts(factual_brief, fallback_brief),
        author_control_panel=author_control_panel,
    )
