from author_control_panel import get_author_axis_value
from codex_brain import run_codex_editor
from load_editorial_rules import load_editorial_rules


def _append_reason(reason, addition):
    if not addition:
        return reason
    return f"{reason}; {addition}" if reason else addition


def _acp_runtime_value(author_control_panel, section_name, key, default=""):
    if not isinstance(author_control_panel, dict):
        return default

    section = author_control_panel.get(section_name) or {}
    runtime = section.get("runtime") or {}
    return runtime.get(key, default)


def make_editorial_decision(
    analytical_brief,
    factual_brief=None,
    economic_reasoning_brief=None,
    author_candidate_context=None,
    author_control_panel=None,
):
    rules = load_editorial_rules()
    allowed_actions = rules["decision_defaults"]["allowed_actions"]
    default_action = rules["decision_defaults"]["default_action"]

    event = analytical_brief.get("event", "")
    mechanics = analytical_brief.get("mechanics", "").lower()
    context = analytical_brief.get("context", "").lower()
    watchpoints = analytical_brief.get("watchpoints", "").lower()
    skepticism_axis = get_author_axis_value(
        author_control_panel, "state_trusting_vs_state_skeptical", 5
    )
    trader_axis = get_author_axis_value(author_control_panel, "investor_vs_trader", 5)
    columnist_axis = get_author_axis_value(
        author_control_panel, "neutral_analyst_vs_opinionated_columnist", 5
    )
    contrarian_axis = get_author_axis_value(
        author_control_panel, "orthodoxy_vs_contrarian", 5
    )

    strong_market_markers = [
        "став",
        "доходност",
        "облига",
        "рубл",
        "валют",
        "нефт",
        "бюджет",
        "минфин",
        "ипотек",
        "бан",
        "ликвид",
        "экспорт",
        "доллар",
        "юан",
        "нефтя",
    ]

    global_macro_markers = [
        "fomc",
        "federal reserve",
        "фрс",
        "ecb",
        "ецб",
        "bank of england",
        "eia",
        "opec",
        "treasury",
        "treasuries",
        "dxy",
        "nasdaq",
        "s&p 500",
        "eur/usd",
        "brent",
        "wti",
        "natural gas",
        "treasury yields",
    ]

    corporate_incident_markers = [
        "корпоративный инцидент",
        "мощност",
        "сроки восстановления",
        "масштаб ущерба",
        "производственных линий",
        "остановке мощностей",
        "сбоям поставок",
    ]

    corporate_transaction_markers = [
        "корпоративная сделка",
        "оферта",
        "миноритар",
        "цена оферты",
        "параметры сделки",
        "позицию миноритариев",
        "премию к текущей цене",
        "дальнейшим корпоративным шагам",
    ]
    low_conviction_event_markers = [
        "pilot survey",
        "survey",
        "questionnaire",
        "field studies",
        "data collection",
        "пилот",
        "опрос",
        "анкет",
        "программное выступление",
        "рамочная речь",
        "не всегда означает немедленный рыночный шаг",
        "редко двигает широкий рынок сразу",
        "скорее инфраструктурный или исследовательский шаг",
        "раннему сигналу о новом направлении данных",
    ]

    weak_signal_context_markers = [
        "появился новый сигнал",
        "вышел новый сигнал",
        "новый сигнал",
        "рынок получил новый ориентир",
        "в центре внимания новый повод",
        "в центре внимания новый комментарий",
        "в центре внимания новый шаг",
    ]

    weak_signal_mechanics_markers = [
        "может повлиять",
        "требует наблюдения",
    ]

    generic_mechanics = {
        "влияет на рынок (пока заглушка)",
        "требует наблюдения и уточнения влияния на рынок",
    }

    official_policy_markers = [
        "банк россии",
        "цб",
        "минфин",
        "правительств",
        "регулятор",
        "fomc",
        "federal reserve",
        "фрс",
        "ecb",
        "ецб",
        "bank of england",
        "eia",
        "opec",
    ]

    asset_reaction_markers = [
        "реакция",
        "доходност",
        "рубл",
        "доллар",
        "brent",
        "wti",
        "dxy",
        "s&p 500",
        "nasdaq",
        "eur/usd",
        "акций",
        "облигац",
    ]

    decision_text = " ".join([event.lower(), context, mechanics])
    combined_text = " ".join([event.lower(), context, mechanics, watchpoints])
    factual_brief = factual_brief or {}
    economic_reasoning_brief = economic_reasoning_brief or {}
    author_candidate_context = author_candidate_context or {}
    reading_status = factual_brief.get(
        "reading_status",
        (
            _acp_runtime_value(author_control_panel, "content_runtime", "reading_status", "")
            if author_control_panel
            else author_candidate_context.get("reading_status", "")
        ),
    )
    author_fit_score = (
        _acp_runtime_value(author_control_panel, "professional", "author_fit_score", 0)
        if author_control_panel
        else author_candidate_context.get("author_fit_score", 0)
    )
    author_fit_band = (
        _acp_runtime_value(author_control_panel, "professional", "author_fit_band", "")
        if author_control_panel
        else author_candidate_context.get("author_fit_band", "")
    )
    post_intent = (
        _acp_runtime_value(author_control_panel, "professional", "post_intent", "")
        if author_control_panel
        else author_candidate_context.get("post_intent", "")
    )
    author_theme = (
        _acp_runtime_value(author_control_panel, "professional", "theme", "")
        if author_control_panel
        else author_candidate_context.get("theme", "")
    )
    author_reason = (
        _acp_runtime_value(author_control_panel, "professional", "author_fit_reason", "")
        if author_control_panel
        else author_candidate_context.get("author_fit_reason", "")
    )
    continuity_reason = (
        _acp_runtime_value(author_control_panel, "human", "continuity_reason", "")
        if author_control_panel
        else author_candidate_context.get("continuity_reason", "")
    )
    wallet_relevance = economic_reasoning_brief.get("wallet_relevance", "")
    transmission_chain = economic_reasoning_brief.get("transmission_chain", "")
    actionability = economic_reasoning_brief.get("actionability", "")

    source_id = factual_brief.get("source_id", "")
    if continuity_reason:
        author_reason = _append_reason(author_reason, continuity_reason)

    if author_fit_band == "noise":
        return {
            "decision": "skip",
            "reason": "fallback: author agenda marked this as noise",
            "source": "fallback",
        }

    if (
        reading_status in {"rss_only", "anti_bot_blocked"}
        and source_id in {"finam_conews", "rbc", "interfax", "kommersant"}
    ):
        return {
            "decision": "watchlist",
            "reason": "fallback: source was not fully read, keep as watchlist until we have full material",
            "source": "fallback",
        }

    if not event:
        candidate = "skip"
        reason = "empty event"
    elif author_fit_score <= 1:
        candidate = "skip"
        reason = "fallback: author agenda treats this as low-value noise"
    elif mechanics in generic_mechanics:
        candidate = "watchlist"
        reason = "mechanics still too generic"
    elif (
        skepticism_axis >= 7
        and any(marker in decision_text for marker in official_policy_markers)
        and any(marker in mechanics for marker in weak_signal_mechanics_markers)
    ):
        candidate = "watchlist"
        reason = "fallback: official signal still needs proof beyond formal framing"
    elif any(marker in context for marker in weak_signal_context_markers) and any(
        marker in mechanics for marker in weak_signal_mechanics_markers
    ):
        candidate = "watchlist"
        reason = "fallback: signal is relevant but still needs confirmation"
    elif any(marker in combined_text for marker in corporate_transaction_markers) and (
        "может повлиять" in mechanics
    ):
        candidate = "watchlist"
        reason = "fallback: corporate transaction needs price reaction and final terms"
    elif any(marker in combined_text for marker in low_conviction_event_markers):
        candidate = "watchlist"
        reason = "fallback: event is real but still too early or indirect for publish"
    elif (
        author_fit_score >= 16
        and reading_status == "full_text_read"
        and post_intent in {"macro_overview", "reaction_post"}
        and transmission_chain
        and wallet_relevance
        and actionability in {"prepare", "act_now", "watch"}
    ):
        candidate = "publish"
        reason = "fallback: author agenda sees a strong, reader-valuable theme with full-text support"
    elif (
        author_fit_score >= 14
        and post_intent == "author_view"
        and reading_status == "full_text_read"
    ):
        candidate = "watchlist"
        reason = "fallback: author agenda likes the angle, but it still needs editorial development"
    elif any(marker in combined_text for marker in corporate_incident_markers):
        candidate = "watchlist"
        reason = "fallback: corporate incident needs confirmed scale and market effect"
    elif any(marker in combined_text for marker in global_macro_markers) and any(
        marker in combined_text for marker in strong_market_markers
    ):
        candidate = "publish"
        reason = "fallback: clear global macro transmission into markets"
    elif (
        trader_axis >= 7
        and any(marker in mechanics for marker in strong_market_markers)
        and any(marker in watchpoints for marker in asset_reaction_markers)
    ):
        candidate = "publish"
        reason = "fallback: trader-oriented profile sees clear market setup"
    elif (
        columnist_axis >= 7
        and contrarian_axis >= 7
        and any(marker in mechanics for marker in strong_market_markers)
        and not any(marker in mechanics for marker in weak_signal_mechanics_markers)
    ):
        candidate = "publish"
        reason = "fallback: opinionated profile allows stronger editorial move"
    elif any(marker in mechanics for marker in strong_market_markers) and (
        "для рынка это важно" in context
        or "тема важна" in context
        or "канал влияния" in mechanics
        or "влияет" in mechanics
    ):
        candidate = "publish"
        reason = "fallback: strong market mechanics"
    else:
        candidate = None
        reason = ""

    if candidate is None:
        codex_result = run_codex_editor(analytical_brief)
        if codex_result:
            return {
                "decision": codex_result["decision"],
                "reason": codex_result.get("reason", "codex editor decision"),
                "source": codex_result.get("source", "codex"),
            }

        candidate = "publish"
        reason = "fallback: non-empty event and usable mechanics"

    if candidate == "publish" and author_fit_score <= 4:
        candidate = "watchlist"
        reason = "fallback: mechanics exist, but this is weakly aligned with author agenda"

    if candidate == "publish" and reading_status in {"rss_only", "anti_bot_blocked"}:
        candidate = "watchlist"
        reason = "fallback: publish blocked because full text was not reliably read"

    if candidate == "watchlist" and author_fit_score >= 18 and author_theme in {
        "rates_inflation_labor",
        "budget_fiscal_liquidity",
        "oil_energy_commodities",
        "fx_ruble_balance",
    }:
        reason = _append_reason(reason, "author agenda wants to keep this theme close")

    if author_reason and candidate in {"publish", "watchlist"}:
        reason = _append_reason(reason, author_reason)

    if candidate in {"publish", "watchlist"} and author_fit_band:
        reason = _append_reason(reason, f"author fit band: {author_fit_band}")

    if candidate in allowed_actions:
        return {
            "decision": candidate,
            "reason": reason,
            "source": "fallback",
        }

    return {
        "decision": default_action,
        "reason": "fallback: candidate not allowed, used default action",
        "source": "fallback",
    }
