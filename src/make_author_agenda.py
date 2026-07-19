import json
from datetime import datetime
from pathlib import Path

from author_profile import (
    get_author_operating_model,
    get_author_profile,
    get_behavioral_profile,
    get_cognitive_profile,
    get_editorial_triggers,
)
from author_control_panel import get_author_axis_value, get_author_profile_from_panel
from make_author_memory import build_author_memory_context


THEME_MARKERS = {
    "rates_inflation_labor": [
        "ставк",
        "fomc",
        "фрс",
        "fed",
        "ecb",
        "ецб",
        "инфляц",
        "cpi",
        "рынок труда",
        "занятост",
        "безработиц",
        "payroll",
        "nfp",
    ],
    "budget_fiscal_liquidity": [
        "бюджет",
        "дефицит",
        "профицит",
        "фнб",
        "минфин",
        "казнач",
        "ликвид",
        "денежная база",
        "доходы",
        "расходы",
        "ruonia",
    ],
    "fx_ruble_balance": [
        "рубл",
        "доллар",
        "евро",
        "юан",
        "валют",
        "fx",
        "usd",
        "eur",
        "cny",
        "курс",
        "своп",
        "dxy",
    ],
    "oil_energy_commodities": [
        "нефт",
        "brent",
        "wti",
        "eia",
        "opec",
        "газ",
        "lng",
        "топлив",
        "gold",
        "золот",
        "silver",
        "серебр",
        "platinum",
        "palladium",
        "сырь",
    ],
    "banks_credit_housing": [
        "банк",
        "кредит",
        "депозит",
        "ипотек",
        "ипотеч",
        "сбер",
        "жиль",
        "девелоп",
        "недвиж",
        "офз",
        "доходност",
    ],
    "corporate_balance_sheet_and_capital": [
        "дивиденд",
        "buyback",
        "байбэк",
        "мсфо",
        "рсбу",
        "ifrs",
        "отчет",
        "результат",
        "прибыл",
        "долг",
        "оферт",
        "сделк",
        "эмитент",
        "rating",
        "рейтинг",
    ],
    "geopolitical_risk_and_transmission": [
        "санкц",
        "ближн",
        "middle east",
        "войн",
        "конфликт",
        "пошлин",
        "тариф",
        "экспорт",
        "импорт",
        "геополит",
        "эмбарго",
    ],
}


def _acp_static_payload(author_control_panel, section_name):
    if not isinstance(author_control_panel, dict):
        return {}

    section = author_control_panel.get(section_name) or {}
    payload = section.get("static") or {}
    if isinstance(payload, dict):
        return payload
    return {}


def _get_author_profile_base(author_control_panel=None):
    if isinstance(author_control_panel, dict):
        return get_author_profile_from_panel(author_control_panel)
    return get_author_profile()


def _get_operating_model_base(author_control_panel=None):
    profile = _get_author_profile_base(author_control_panel)
    return profile.get("author_operating_model") or get_author_operating_model()


def _get_cognitive_profile_base(author_control_panel=None):
    profile = _get_author_profile_base(author_control_panel)
    return profile.get("cognitive_profile") or get_cognitive_profile()


def _get_behavioral_profile_base(author_control_panel=None):
    profile = _get_author_profile_base(author_control_panel)
    return profile.get("behavioral_profile") or get_behavioral_profile()


def _get_editorial_triggers_base(author_control_panel=None):
    profile = _get_author_profile_base(author_control_panel)
    return profile.get("editorial_triggers") or get_editorial_triggers()


def _load_latest_evergreen_payload():
    path = Path(__file__).resolve().parent.parent / "data" / "evergreen_queue" / "latest.json"
    if not path.exists():
        return None

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def _candidate_text(candidate, source_name):
    parts = [
        candidate.get("title", ""),
        source_name or "",
        candidate.get("factual_takeaway", ""),
        candidate.get("factual_anchor", ""),
    ]
    analytical_brief = candidate.get("analytical_brief") or {}
    parts.extend(
        [
            analytical_brief.get("event", ""),
            analytical_brief.get("context", ""),
            analytical_brief.get("mechanics", ""),
            analytical_brief.get("watchpoints", ""),
        ]
    )
    reasoning = candidate.get("economic_reasoning_brief") or {}
    parts.extend(
        [
            reasoning.get("fact_core", ""),
            reasoning.get("economic_signal", ""),
            reasoning.get("transmission_chain", ""),
            reasoning.get("wallet_relevance", ""),
            reasoning.get("market_relevance", ""),
            reasoning.get("bottom_line", ""),
        ]
    )
    return " ".join(part for part in parts if part).lower()


def _infer_theme(text):
    theme_scores = {}
    for theme_name, markers in THEME_MARKERS.items():
        score = sum(1 for marker in markers if marker in text)
        if score:
            theme_scores[theme_name] = score

    if not theme_scores:
        return "broad_macro_context", []

    best_theme = max(theme_scores, key=theme_scores.get)
    matched_markers = [
        marker for marker in THEME_MARKERS.get(best_theme, []) if marker in text
    ]
    return best_theme, matched_markers[:4]


def _pick_series_theme(theme_name, serial_themes):
    for theme in serial_themes:
        if theme_name in theme.get("beats", []):
            return theme.get("title", "")
    return ""


def _fit_band(score):
    if score >= 18:
        return "core"
    if score >= 12:
        return "strong"
    if score >= 6:
        return "tentative"
    if score >= 3:
        return "weak"
    return "noise"


def _score_author_fit(
    candidate,
    source_result,
    theme_name,
    matched_markers,
    operating_model,
    cognitive_profile,
    behavioral_profile,
    editorial_triggers,
    author_control_panel=None,
):
    score = 0
    reasons = []
    decision = candidate.get("decision", "")
    scan_mode = source_result.get("scan_mode", "")
    reading_status = candidate.get("reading_status", "")
    format_type = candidate.get("format", "")
    reasoning = candidate.get("economic_reasoning_brief") or {}
    text = _candidate_text(candidate, source_result.get("source_name", ""))

    if decision == "publish":
        score += 6
        reasons.append("редакционно уже тянет на publish")
    elif decision == "watchlist":
        score += 3
        reasons.append("сигнал еще сырой, но уже в поле автора")

    if scan_mode == "core_daily":
        score += 3
    elif scan_mode == "reserve_news_context":
        score += 1
    elif scan_mode == "idea_radar":
        score += 2
        reasons.append("тема пришла из idea radar и может усилить авторский угол")

    if reading_status == "full_text_read":
        score += 3
        reasons.append("есть прочитанный исходный материал")
    elif reading_status in {"rss_only", "anti_bot_blocked"}:
        score -= 3
        reasons.append("нет надежного чтения полного текста")

    if theme_name in operating_model.get("core_beats", []):
        score += 5
        reasons.append("тема входит в core beats автора")

    series_theme = _pick_series_theme(theme_name, operating_model.get("serial_themes", []))
    if series_theme:
        score += 2
        reasons.append(f"тема ложится в серию: {series_theme}")

    if reasoning.get("wallet_relevance"):
        score += 2
        reasons.append("есть связь с кошельком и повседневной экономикой")

    if reasoning.get("transmission_chain"):
        score += 2
        reasons.append("есть явная экономическая цепочка передачи")

    if format_type == "macro_note":
        score += 2

    if candidate.get("numeric_signals"):
        score += 1

    interpretation_biases = cognitive_profile.get("interpretation_biases", [])
    opportunity_sensitivity = behavioral_profile.get("opportunity_sensitivity", "")
    action_bias = behavioral_profile.get("action_bias", "")
    risk_posture = behavioral_profile.get("risk_posture", "")
    dominant_fear = behavioral_profile.get("dominant_fear", "")
    reacts_fast_to = editorial_triggers.get("reacts_fast_to", [])
    likes_to_explain = editorial_triggers.get("likes_to_explain", [])
    likely_to_ignore = editorial_triggers.get("likely_to_ignore", [])

    if "скрытый сигнал" in " ".join(interpretation_biases).lower():
        if candidate.get("decision") == "watchlist" and reading_status == "full_text_read":
            score += 2
            reasons.append("автор любит вытаскивать скрытый сигнал из еще неочевидных тем")

    if "рынок может переоценивать или недооценивать событие" in " ".join(interpretation_biases).lower():
        if scan_mode == "idea_radar":
            score += 2
            reasons.append("автор чувствителен к возможным рыночным перекосам")

    if opportunity_sensitivity == "high" and candidate.get("decision") in {"publish", "watchlist"}:
        score += 1

    if action_bias == "selective_not_hyperactive" and candidate.get("decision") == "watchlist":
        score += 1
        reasons.append("автор не требует действовать сразу и умеет держать тему в поле")

    if risk_posture == "opportunistic_balanced" and theme_name in {
        "fx_ruble_balance",
        "oil_energy_commodities",
        "banks_credit_housing",
        "rates_inflation_labor",
    }:
        score += 1

    if "missing_opportunities" in dominant_fear and candidate.get("decision") == "watchlist":
        score += 1

    trigger_text = " ".join(reacts_fast_to).lower()
    if theme_name == "rates_inflation_labor" and (
        "ставк" in trigger_text or "инфляц" in trigger_text or "рынку труда" in trigger_text
    ):
        score += 2
        reasons.append("это тип темы, на который автор реагирует быстрее обычного")
    if theme_name == "oil_energy_commodities" and (
        "нефть" in trigger_text or "энерг" in trigger_text
    ):
        score += 2
        reasons.append("энергетика и нефть входят в быстрые триггеры автора")
    if theme_name == "geopolitical_risk_and_transmission" and (
        "официальной риторикой и рыночной реальностью" in trigger_text
        or "ранние сигналы" in trigger_text
    ):
        score += 1

    explain_text = " ".join(likes_to_explain).lower()
    if theme_name in {"rates_inflation_labor", "budget_fiscal_liquidity", "fx_ruble_balance"} and (
        "кошелек" in explain_text or "кошелёк" in explain_text
    ):
        score += 2
        reasons.append("автор любит доводить такие темы до кошелька и бытовой пользы")

    hawkish = get_author_axis_value(author_control_panel, "hawkish_vs_dovish", 5)
    state_skeptical = get_author_axis_value(
        author_control_panel,
        "state_trusting_vs_state_skeptical",
        5,
    )
    investor_vs_trader = get_author_axis_value(
        author_control_panel,
        "investor_vs_trader",
        5,
    )
    opinionated = get_author_axis_value(
        author_control_panel,
        "neutral_analyst_vs_opinionated_columnist",
        5,
    )
    political_economy = get_author_axis_value(
        author_control_panel,
        "technical_vs_political_economy",
        5,
    )

    if hawkish >= 6 and theme_name in {"rates_inflation_labor", "budget_fiscal_liquidity"}:
        score += 1
    if investor_vs_trader >= 6 and theme_name in {"fx_ruble_balance", "oil_energy_commodities", "banks_credit_housing"}:
        score += 1
    if state_skeptical >= 7 and source_result.get("source_id") in {"cbr", "federal_reserve", "ecb"}:
        score += 1
        reasons.append("автор склонен проверять и раскладывать официальную риторику")
    if opinionated >= 6 and scan_mode == "idea_radar":
        score += 1
    if political_economy >= 6 and theme_name in {"budget_fiscal_liquidity", "geopolitical_risk_and_transmission"}:
        score += 1

    noise_markers = operating_model.get("noise_markers", [])
    if any(marker in text for marker in noise_markers):
        score -= 6
        reasons.append("тема похожа на шум, который автор обычно режет")

    if any(ignore_marker.lower() in text for ignore_marker in likely_to_ignore):
        score -= 4
        reasons.append("сюжет совпадает с тем, что автор обычно считает пустым шумом")

    if "headline_only" in noise_markers and not candidate.get("factual_takeaway"):
        score -= 3
        reasons.append("пока слишком похоже на headline-only историю")

    return score, reasons, matched_markers, series_theme


def _pick_post_intent(candidate, theme_name):
    decision = candidate.get("decision", "")
    scan_mode = candidate.get("scan_mode", "")
    reasoning = candidate.get("economic_reasoning_brief") or {}

    if reasoning.get("mode") == "macro_overview":
        return "macro_overview"
    if scan_mode == "idea_radar":
        return "author_view"
    if decision == "watchlist":
        return "signal_note"
    if theme_name in {"rates_inflation_labor", "budget_fiscal_liquidity", "oil_energy_commodities"}:
        return "reaction_post"
    return "market_note"


def _build_story_candidates(run_results, operating_model, author_control_panel=None):
    story_candidates = []
    cognitive_profile = _get_cognitive_profile_base(author_control_panel)
    behavioral_profile = _get_behavioral_profile_base(author_control_panel)
    editorial_triggers = _get_editorial_triggers_base(author_control_panel)

    for source_result in run_results:
        source_name = source_result.get("source_name", "")
        source_id = source_result.get("source_id", "")
        scan_mode = source_result.get("scan_mode", "")

        for candidate in source_result.get("top_candidates", []):
            text = _candidate_text(candidate, source_name)
            theme_name, matched_markers = _infer_theme(text)
            author_fit_score, reasons, matched_markers, series_theme = _score_author_fit(
                candidate,
                source_result,
                theme_name,
                matched_markers,
                operating_model,
                cognitive_profile,
                behavioral_profile,
                editorial_triggers,
                author_control_panel=author_control_panel,
            )
            post_intent = _pick_post_intent(
                {**candidate, "scan_mode": scan_mode},
                theme_name,
            )

            story_candidates.append(
                {
                    "source_id": source_id,
                    "source_name": source_name,
                    "scan_mode": scan_mode,
                    "title": candidate.get("title", ""),
                    "decision": candidate.get("decision", ""),
                    "format": candidate.get("format", ""),
                    "theme": theme_name,
                    "matched_markers": matched_markers,
                    "author_fit_score": author_fit_score,
                    "author_fit_band": _fit_band(author_fit_score),
                    "author_fit_reason": "; ".join(reasons),
                    "series_theme": series_theme,
                    "post_intent": post_intent,
                    "reading_status": candidate.get("reading_status", ""),
                    "factual_takeaway": candidate.get("factual_takeaway", ""),
                    "bottom_line": (candidate.get("economic_reasoning_brief") or {}).get(
                        "bottom_line", ""
                    ),
                    "draft_available": bool(candidate.get("draft")),
                }
            )

    story_candidates.sort(
        key=lambda item: (
            item["author_fit_score"],
            1 if item["decision"] == "publish" else 0,
            1 if item["reading_status"] == "full_text_read" else 0,
        ),
        reverse=True,
    )
    return story_candidates


def build_author_candidate_context(source_result, candidate, author_control_panel=None):
    operating_model = _get_operating_model_base(author_control_panel)
    cognitive_profile = _get_cognitive_profile_base(author_control_panel)
    behavioral_profile = _get_behavioral_profile_base(author_control_panel)
    editorial_triggers = _get_editorial_triggers_base(author_control_panel)

    source_name = source_result.get("source_name", "")
    source_id = source_result.get("source_id", "")
    scan_mode = source_result.get("scan_mode", "")
    text = _candidate_text(candidate, source_name)
    theme_name, matched_markers = _infer_theme(text)
    author_fit_score, reasons, matched_markers, series_theme = _score_author_fit(
        candidate,
        source_result,
        theme_name,
        matched_markers,
        operating_model,
        cognitive_profile,
        behavioral_profile,
        editorial_triggers,
        author_control_panel=author_control_panel,
    )
    post_intent = _pick_post_intent({**candidate, "scan_mode": scan_mode}, theme_name)

    context = {
        "source_id": source_id,
        "source_name": source_name,
        "scan_mode": scan_mode,
        "title": candidate.get("title", ""),
        "decision": candidate.get("decision", ""),
        "format": candidate.get("format", ""),
        "theme": theme_name,
        "matched_markers": matched_markers,
        "author_fit_score": author_fit_score,
        "author_fit_band": _fit_band(author_fit_score),
        "author_fit_reason": "; ".join(reasons),
        "series_theme": series_theme,
        "post_intent": post_intent,
        "reading_status": candidate.get("reading_status", ""),
        "factual_takeaway": candidate.get("factual_takeaway", ""),
        "bottom_line": (candidate.get("economic_reasoning_brief") or {}).get(
            "bottom_line", ""
        ),
        "draft_available": bool(candidate.get("draft")),
    }
    context.update(build_author_memory_context(context))
    return context


def _select_evergreen_slot(evergreen_payload, operating_model, story_candidates, write_without_news):
    if not evergreen_payload:
        return None

    recommended_topics = evergreen_payload.get("recommended_topics", [])
    if not recommended_topics:
        return None

    lead_themes = {item["theme"] for item in story_candidates[:3] if item.get("theme")}
    serial_titles = {
        theme.get("title", ""): set(theme.get("beats", []))
        for theme in operating_model.get("serial_themes", [])
    }

    best_topic = None
    best_score = -999

    for topic in recommended_topics:
        score = topic.get("score", 0)
        title_lower = topic.get("title", "").lower()

        if write_without_news:
            score += 3

        for beats in serial_titles.values():
            if any(beat.split("_")[0] in title_lower for beat in beats):
                score += 1

        if any(theme.split("_")[0] in title_lower for theme in lead_themes):
            score += 1

        if score > best_score:
            best_score = score
            best_topic = topic

    return best_topic


def make_author_agenda(run_results, evergreen_payload=None, author_control_panel=None):
    author_profile = _get_author_profile_base(author_control_panel)
    operating_model = _get_operating_model_base(author_control_panel)
    story_candidates = _build_story_candidates(
        run_results,
        operating_model,
        author_control_panel=author_control_panel,
    )

    viable_candidates = [
        candidate for candidate in story_candidates if candidate["author_fit_score"] >= 6
    ]
    lead_theme = viable_candidates[0] if viable_candidates else None

    secondary_themes = []
    seen_titles = {lead_theme["title"]} if lead_theme else set()
    for candidate in viable_candidates[1:]:
        if candidate["title"] in seen_titles:
            continue
        secondary_themes.append(candidate)
        seen_titles.add(candidate["title"])
        if len(secondary_themes) >= 3:
            break

    follow_up_themes = [
        candidate
        for candidate in story_candidates
        if candidate["decision"] == "watchlist" and candidate["author_fit_score"] >= 7
    ][:3]

    ignored_noise = [
        candidate
        for candidate in story_candidates
        if candidate["author_fit_score"] <= 2
    ][:3]

    publish_like = [
        candidate
        for candidate in story_candidates
        if candidate["decision"] == "publish" and candidate["author_fit_score"] >= 8
    ]
    write_without_news = not publish_like

    if evergreen_payload is None:
        evergreen_payload = _load_latest_evergreen_payload()

    evergreen_slot = _select_evergreen_slot(
        evergreen_payload,
        operating_model,
        story_candidates,
        write_without_news,
    )

    authorial_mode = "lead_with_event"
    if write_without_news and evergreen_slot:
        authorial_mode = "lead_with_explainer"
    elif lead_theme and lead_theme.get("post_intent") == "author_view":
        authorial_mode = "lead_with_author_view"

    notes = []
    if lead_theme:
        notes.append(
            f"Сегодня автору логично вести тему: {lead_theme['title']}"
        )
    if follow_up_themes:
        notes.append("Есть темы, которые лучше не терять и вернуть follow-up постом")
    if write_without_news:
        notes.append("Сильной новости, которую обязательно надо вести первой, немного")
    if evergreen_slot:
        notes.append(
            f"Есть повод для самостоятельного поста без новости: {evergreen_slot.get('title', '')}"
        )

    payload = {
        "run_timestamp": datetime.now().strftime("%Y%m%d_%H%M%S"),
        "author_name": author_profile.get("profile", {}).get("name", "Author"),
        "authorial_mode": authorial_mode,
        "write_without_news": write_without_news,
        "lead_theme": lead_theme,
        "secondary_themes": secondary_themes,
        "follow_up_themes": follow_up_themes,
        "ignored_noise": ignored_noise,
        "evergreen_slot": evergreen_slot,
        "story_candidates": story_candidates,
        "notes": notes,
    }

    out_dir = Path(__file__).resolve().parent.parent / "data" / "author_agenda"
    out_dir.mkdir(parents=True, exist_ok=True)
    run_path = out_dir / f"author_agenda_{payload['run_timestamp']}.json"
    latest_path = out_dir / "latest.json"

    with run_path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)

    with latest_path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)

    return run_path, payload


if __name__ == "__main__":
    latest_path = Path(__file__).resolve().parent.parent / "data" / "runs" / "latest.json"
    if not latest_path.exists():
        raise FileNotFoundError("data/runs/latest.json not found")

    with latest_path.open("r", encoding="utf-8") as file:
        run_payload = json.load(file)

    run_path, payload = make_author_agenda(run_payload.get("results", []))
    print(f"Author agenda saved: {run_path}")
    print(f"authorial_mode: {payload['authorial_mode']}")
    if payload.get("lead_theme"):
        print(f"lead_theme: {payload['lead_theme']['title']}")
