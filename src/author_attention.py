from author_control_panel import get_author_axis_value, get_author_profile_from_panel


BEAT_KEYWORDS = {
    "oil_energy_commodities": [
        "oil",
        "brent",
        "wti",
        "crude",
        "eia",
        "opec",
        "gas",
        "lng",
        "energy",
        "fuel",
        "нефт",
        "газ",
        "энерг",
        "топлив",
        "бензин",
    ],
    "geopolitical_risk_and_transmission": [
        "war",
        "conflict",
        "middle east",
        "sanction",
        "geopolitical",
        "войн",
        "конфликт",
        "санкц",
        "геополит",
    ],
    "rates_inflation_labor": [
        "rate",
        "rates",
        "inflation",
        "cpi",
        "ppi",
        "labor",
        "payroll",
        "unemployment",
        "ставк",
        "инфляц",
        "безработ",
        "рынок труда",
    ],
    "budget_fiscal_liquidity": [
        "budget",
        "fiscal",
        "liquidity",
        "treasury",
        "deficit",
        "минфин",
        "бюджет",
        "ликвид",
        "дефицит",
        "казнач",
    ],
    "banks_credit_housing": [
        "bank",
        "banks",
        "credit",
        "mortgage",
        "loan",
        "банки",
        "банк",
        "кредит",
        "ипотек",
        "заем",
    ],
    "fx_ruble_balance": [
        "ruble",
        "rouble",
        "fx",
        "currency",
        "dollar",
        "usd",
        "eur",
        "рубл",
        "валют",
        "доллар",
        "евро",
        "юан",
    ],
    "corporate_balance_sheet_and_capital": [
        "earnings",
        "dividend",
        "debt",
        "issuer",
        "rating",
        "отчет",
        "дивиденд",
        "долг",
        "эмитент",
        "рейтинг",
    ],
    "global_equity_indices_and_debt": [
        "yield",
        "yields",
        "treasuries",
        "bond",
        "equity",
        "index",
        "доходност",
        "облигац",
        "индекс",
        "акци",
        "офз",
    ],
    "monetary_policy_and_central_banks": [
        "fed",
        "fomc",
        "federal reserve",
        "ecb",
        "central bank",
        "monetary policy",
        "rate",
        "цб",
        "банк россии",
        "фрс",
        "ецб",
        "дкп",
        "ставк",
    ],
    "money_market_and_interbank_liquidity": [
        "money market",
        "interbank",
        "liquidity",
        "ruonia",
        "miacr",
        "repo",
        "денежн",
        "межбанк",
        "ликвид",
        "репо",
    ],
}


def _clean(value):
    return str(value or "").strip()


def _lower_text(*values):
    return " ".join(_clean(value).lower() for value in values if _clean(value))


def _signal_text(signal):
    content = signal.get("content") or {}
    facts = signal.get("facts") or {}
    topics = signal.get("topics") or {}
    return _lower_text(
        content.get("title"),
        content.get("summary"),
        content.get("excerpt"),
        facts.get("factual_anchor"),
        facts.get("factual_takeaway"),
        " ".join(facts.get("key_facts") or []),
        " ".join(facts.get("numeric_facts") or []),
        " ".join(topics.get("topic_hints") or []),
        " ".join(topics.get("claim_hints") or []),
        " ".join(topics.get("opinion_claims") or []),
    )


def _list_from_path(payload, *keys):
    cursor = payload
    for key in keys:
        if not isinstance(cursor, dict):
            return []
        cursor = cursor.get(key)
    return cursor if isinstance(cursor, list) else []


def _dict_from_path(payload, *keys):
    cursor = payload
    for key in keys:
        if not isinstance(cursor, dict):
            return {}
        cursor = cursor.get(key)
    return cursor if isinstance(cursor, dict) else {}


def _match_values(values, text):
    matches = []
    for value in values or []:
        lowered = _clean(value).lower()
        if lowered and lowered in text:
            matches.append(value)
    return matches


def _match_beat(beat, text):
    keywords = BEAT_KEYWORDS.get(beat, [])
    return any(keyword in text for keyword in keywords + [beat.replace("_", " ")])


def _match_serial_theme(theme, text):
    title = _clean(theme.get("title"))
    if title and title.lower() in text:
        return True
    beats = theme.get("beats") or []
    matched_beats = [beat for beat in beats if _match_beat(beat, text)]
    return len(matched_beats) >= 2


def _score_band(score):
    if score >= 65:
        return "high"
    if score >= 40:
        return "medium"
    if score >= 22:
        return "low"
    return "ignored"


def _attention_category(signal, core_matches, serial_matches, trigger_matches, noise_matches, score):
    typing = signal.get("typing") or {}
    state = signal.get("state") or {}
    if score < 22:
        return "ignored"
    if noise_matches and score < 35:
        return "noise"
    if typing.get("signal_type") == "opinion":
        return "opinion_environment"
    if state.get("continuity_state") in {"active_line", "recurring_theme"} or serial_matches:
        return "recurring_line"
    if core_matches:
        return "core_beat"
    if trigger_matches:
        return "weak_signal"
    if typing.get("context_subtype") == "background_context":
        return "background_only"
    return "adjacent_beat"


def evaluate_author_attention(signal, author_control_panel):
    profile = get_author_profile_from_panel(author_control_panel)
    persona = profile.get("profile") or {}
    operating_model = profile.get("author_operating_model") or {}
    triggers = profile.get("editorial_triggers") or {}
    cognitive = profile.get("cognitive_profile") or {}
    worldview = profile.get("worldview") or {}

    text = _signal_text(signal)
    typing = signal.get("typing") or {}
    state = signal.get("state") or {}
    source = signal.get("source") or {}

    core_beats = operating_model.get("core_beats") or []
    core_matches = [beat for beat in core_beats if _match_beat(beat, text)]

    serial_matches = []
    for theme in operating_model.get("serial_themes") or []:
        title = _clean(theme.get("title"))
        beats = theme.get("beats") or []
        if _match_serial_theme(theme, text):
            serial_matches.append(title or ",".join(beats))

    reacts_fast = triggers.get("reacts_fast_to") or []
    likes_to_explain = triggers.get("likes_to_explain") or []
    likely_to_ignore = triggers.get("likely_to_ignore") or []
    priority_rules = operating_model.get("priority_rules") or []
    noise_markers = operating_model.get("noise_markers") or []
    interpretation_biases = _list_from_path(cognitive, "interpretation_biases")
    prefers = worldview.get("prefers") or []
    avoids = worldview.get("avoids") or []

    trigger_matches = _match_values(reacts_fast, text)
    explain_matches = _match_values(likes_to_explain, text)
    priority_matches = _match_values(priority_rules, text)
    bias_matches = _match_values(interpretation_biases + prefers, text)
    noise_matches = _match_values(likely_to_ignore + noise_markers + avoids, text)

    source_match_score = 0
    if source.get("reliability_tier") == "high":
        source_match_score += 4
    if typing.get("signal_type") == "official":
        state_skeptic = get_author_axis_value(author_control_panel, "state_trusting_vs_state_skeptical", 5)
        source_match_score += max(0, 8 - state_skeptic)
    if typing.get("signal_type") == "opinion":
        opinionated = get_author_axis_value(author_control_panel, "neutral_analyst_vs_opinionated_columnist", 5)
        contrarian = get_author_axis_value(author_control_panel, "orthodoxy_vs_contrarian", 5)
        source_match_score += max(0, opinionated - 3) + max(0, contrarian - 4)

    topic_match_score = min(40, len(core_matches) * 14 + len(serial_matches) * 8)
    trigger_match_score = min(24, len(trigger_matches) * 10 + len(explain_matches) * 5 + len(priority_matches) * 5)
    continuity_score = 10 if state.get("continuity_state") in {"active_line", "recurring_theme"} else 0
    opinion_role_score = 0
    if typing.get("opinion_role") == "high_trust_expert":
        opinion_role_score = 8
    elif typing.get("opinion_role") == "adversarial_voice":
        opinion_role_score = 10
    elif typing.get("opinion_role") == "environment_voice":
        opinion_role_score = 5

    novelty_modifier = {
        "new_turn": 8,
        "continuation": 5,
        "repeated_signal": -8,
        "stale_repetition": -16,
    }.get(state.get("novelty"), 0)
    noise_penalty = min(30, len(noise_matches) * 10)

    score = (
        10
        + source_match_score
        + topic_match_score
        + trigger_match_score
        + continuity_score
        + opinion_role_score
        + min(10, len(bias_matches) * 3)
        + novelty_modifier
        - noise_penalty
    )
    score = max(0, min(100, int(score)))
    band = _score_band(score)
    noticed = band != "ignored"
    category = _attention_category(
        signal,
        core_matches,
        serial_matches,
        trigger_matches + explain_matches + priority_matches,
        noise_matches,
        score,
    )

    reason_parts = []
    if core_matches:
        reason_parts.append("core beats: " + ", ".join(core_matches[:3]))
    if trigger_matches:
        reason_parts.append("fast trigger matched")
    if serial_matches:
        reason_parts.append("serial theme matched")
    if typing.get("signal_type") == "opinion":
        reason_parts.append(f"opinion role: {typing.get('opinion_role')}")
    if noise_matches:
        reason_parts.append("noise/avoid markers present")
    if not reason_parts:
        reason_parts.append("weak or adjacent match")

    return {
        "signal_id": signal.get("signal_id", ""),
        "author_build_id": persona.get("name", "Author"),
        "author_name": persona.get("name", "Author"),
        "noticed": noticed,
        "attention_score": score,
        "attention_band": band,
        "attention_category": category,
        "attention_reason": "; ".join(reason_parts),
        "matched_author_fields": {
            "core_beats": core_matches,
            "reacts_fast_to": trigger_matches,
            "likes_to_explain": explain_matches,
            "serial_themes": serial_matches,
            "priority_rules": priority_matches,
            "worldview_axes": [],
            "cognitive_biases": bias_matches,
        },
        "negative_attention_factors": noise_matches,
        "diagnostics": {
            "source_match_score": source_match_score,
            "topic_match_score": topic_match_score,
            "trigger_match_score": trigger_match_score,
            "continuity_score": continuity_score,
            "opinion_role_score": opinion_role_score,
            "noise_penalty": noise_penalty,
            "trust_modifier": source_match_score,
            "novelty_modifier": novelty_modifier,
        },
    }
