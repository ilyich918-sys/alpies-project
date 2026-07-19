from dedup_items import dedup_items
from fetch_rss import fetch_rss
from get_rss_sources import get_rss_sources
from load_sources import load_sources
from make_analytical_brief import make_analytical_brief
from make_author_agenda import build_author_candidate_context
from author_control_panel import build_author_control_panel
from authorial_gate import should_run_llm_author_path
from make_draft import make_draft
from make_editorial_format import recommend_editorial_format
from make_economic_reasoning_brief import make_economic_reasoning_brief
from make_editorial_decision import make_editorial_decision
from make_factual_brief import make_factual_brief
from make_material_digest import make_material_digest
from make_post_thesis import make_post_thesis
from normalize_rss_items import normalize_rss_items
from read_source_content import read_source_content
from save_run_results import save_run_results
import time


def score_candidate(factual_brief, tier1_names, tier2_names) -> int:
    title = factual_brief["title"].lower()
    score = 0
    priority_bonus = 0

    if factual_brief["content_type"] == "event":
        score += 3
    elif factual_brief["content_type"] == "weak_event":
        score += 1

    positive_markers = [
        "ставк",
        "ruonia",
        "miacr",
        "валют",
        "своп",
        "рубл",
        "доходност",
        "офз",
        "нефт",
        "инфляц",
        "ценных бумаг",
        "депозит",
    ]

    negative_markers = [
        "обзор",
        "сведения",
        "инсайдерская информация",
        "проекты нормативных документов",
    ]

    for marker in positive_markers:
        if marker in title:
            score += 2

    for marker in negative_markers:
        if marker in title:
            score -= 2

    tier1_hit = any(name in title for name in tier1_names)
    tier2_hit = any(name in title for name in tier2_names)

    global_market_markers = [
        "нефт",
        "brent",
        "wti",
        "crude",
        "газ",
        "lng",
        "бензин",
        "топлив",
        "золот",
        "silver",
        "серебр",
        "platinum",
        "платин",
        "palladium",
        "паллад",
        "fomc",
        "fed",
        "ecb",
        "cpi",
        "nfp",
        "payroll",
        "treasury",
        "treasuries",
        "yield",
        "yields",
        "opec",
        "eia",
        "usd",
        "dollar",
        "доллар",
        "рубл",
        "yuan",
        "юан",
    ]

    rating_markers = [
        "рейтинг",
        "rating",
        "outlook",
        "повышен",
        "понижен",
        "пересмотр рейтинга",
    ]

    bond_markers = [
        "облигац",
        "bond",
        "выпуск",
        "размещ",
        "купон",
        "оферт",
        "погашен",
        "дефолт",
        "реструктур",
    ]

    dividend_markers = [
        "дивиденд",
        "dividend",
        "payout",
    ]

    reporting_markers = [
        "мсфо",
        "рсбу",
        "ifrs",
        "earnings",
        "results",
        "отчет",
        "отчёт",
        "результат",
    ]

    guidance_markers = [
        "прогноз",
        "guidance",
        "комментарий менеджмента",
        "conference call",
        "презентация",
    ]

    if tier1_hit:
        priority_bonus += 5
    elif tier2_hit:
        priority_bonus += 3

    if any(marker in title for marker in global_market_markers):
        priority_bonus += 5

    if any(marker in title for marker in rating_markers):
        priority_bonus += 4

    if any(marker in title for marker in bond_markers):
        priority_bonus += 4

    if any(marker in title for marker in dividend_markers):
        priority_bonus += 3

    if any(marker in title for marker in reporting_markers):
        priority_bonus += 3

    if any(marker in title for marker in guidance_markers):
        priority_bonus += 3

    score += min(priority_bonus, 12)

    return score


def decision_priority(decision: str) -> int:
    priorities = {
        "publish": 3,
        "watchlist": 2,
        "skip": 1,
    }
    return priorities.get(decision, 0)


def is_market_relevant(title: str, tier1_names=None, tier2_names=None) -> bool:
    title_lower = title.lower()
    market_markers = [
        "ставк",
        "инфляц",
        "нефт",
        "рубл",
        "доллар",
        "евро",
        "юан",
        "валют",
        "своп",
        "miacr",
        "ruonia",
        "офз",
        "доходност",
        "облигац",
        "акци",
        "индекс",
        "дивиденд",
        "отчет",
        "отчёт",
        "банк",
        "цб",
        "банк россии",
        "минфин",
        "бюджет",
        "дефицит",
        "экспорт",
        "импорт",
        "ликвид",
        "депозит",
        "кредит",
        "ценных бумаг",
        "рынок",
        "мосбирж",
        "финанс",
        "fed",
        "federal reserve",
        "fomc",
        "ecb",
        "bank of england",
        "treasury",
        "treasuries",
        "yield",
        "yields",
        "cpi",
        "nfp",
        "payroll",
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
        "эмитент",
        "сделк",
        "санкц",
        "buyback",
        "байбэк",
        "капзатрат",
        "капвлож",
        "приватиза",
        "spo",
        "ipo",
    ]

    tier1_names = tier1_names or []
    tier2_names = tier2_names or []

    if any(name in title_lower for name in tier1_names):
        return True

    if any(name in title_lower for name in tier2_names):
        return True

    return any(marker in title_lower for marker in market_markers)


def select_publish_format(analytical_brief, factual_brief=None) -> str:
    combined_text = " ".join(
        [
            analytical_brief.get("event", "").lower(),
            analytical_brief.get("context", "").lower(),
            analytical_brief.get("mechanics", "").lower(),
            analytical_brief.get("watchpoints", "").lower(),
        ]
    )
    source_id = ""
    if factual_brief:
        source_id = factual_brief.get("source_id", "")

    macro_source_ids = {
        "cbr",
        "rosstat",
        "minfin_ru",
        "minec",
        "government_ru",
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
        "imf",
        "world_bank",
    }

    macro_markers = [
        "ставк",
        "инфляц",
        "цб",
        "банк россии",
        "минфин",
        "бюджет",
        "дефицит",
        "фрс",
        "federal reserve",
        "fomc",
        "ecb",
        "ецб",
        "treasury",
        "treasuries",
        "yield",
        "yields",
        "cpi",
        "nfp",
        "payroll",
        "opec",
        "eia",
        "brent",
        "wti",
        "oil",
        "crude",
        "gas",
        "gold",
        "silver",
        "platinum",
        "palladium",
        "фнб",
        "денежная база",
        "ликвид",
        "ипотек",
        "ипотеч",
        "pmi",
        "деловой активности",
        "ввп",
        "нефтегазов",
        "демпфер",
    ]

    corporate_market_markers = [
        "дивиденд",
        "рейтинг",
        "rating",
        "мсфо",
        "рсбу",
        "ifrs",
        "earnings",
        "results",
        "сделк",
        "компани",
        "эмитент",
        "выручк",
        "марж",
        "долг",
        "бумаг",
        "объемы торгов",
        "торгов",
        "производствен",
        "мощност",
        "постав",
    ]

    finam_macro_markers = [
        "фнб",
        "денежная база",
        "ликвид",
        "ипотек",
        "ипотеч",
        "pmi",
        "деловой активности",
        "ввп",
        "нефтегазов",
        "бюджет",
        "дефицит",
        "минфин",
        "офз",
        "ставк",
        "нефт",
        "топливн",
        "демпфер",
        "сырьев",
        "экспорт",
    ]

    if source_id == "finam_conews" and any(
        marker in combined_text for marker in finam_macro_markers
    ):
        return "macro_note"

    if source_id in macro_source_ids and not any(
        marker in combined_text for marker in corporate_market_markers
    ):
        return "macro_note"

    if any(marker in combined_text for marker in corporate_market_markers):
        return "market_note"

    if any(marker in combined_text for marker in macro_markers):
        return "macro_note"

    return "market_note"


def analyze_source(
    source,
    tier1_names,
    tier2_names,
    scan_limit=20,
    max_candidates=1,
    evaluation_limit=1,
    include_drafts=True,
    scan_mode="core_daily",
):
    source_started = time.monotonic()
    print(f"\n=== Источник: {source['name']} ===")
    if scan_mode != "core_daily":
        print(f"режим: {scan_mode}")

    source_result = {
        "source_id": source["id"],
        "source_name": source["name"],
        "scan_mode": scan_mode,
    }

    try:
        rss_items = fetch_rss(source["rss_url"])
        normalized_items = normalize_rss_items(rss_items, source)
        deduped_items = dedup_items(normalized_items)
    except Exception as error:
        print(f"fetch error: {error}")
        source_result["status"] = "fetch_error"
        source_result["error"] = str(error)
        return source_result

    if not deduped_items:
        print("Нет новостей после dedup")
        source_result["status"] = "empty_after_dedup"
        source_result["scanned_items"] = 0
        source_result["market_relevant_count"] = 0
        source_result["candidate_count"] = 0
        source_result["top_candidates"] = []
        return source_result

    scanned_items = deduped_items[:scan_limit]
    candidate_pairs = []
    market_relevant_count = 0

    for raw_item in scanned_items:
        if not is_market_relevant(raw_item["title"], tier1_names, tier2_names):
            continue

        market_relevant_count += 1
        factual_brief = make_factual_brief(raw_item, use_codex=False)
        if factual_brief["is_event"]:
            candidate_pairs.append((raw_item, factual_brief))

    scored_candidates = []
    for raw_item, factual_brief in candidate_pairs:
        raw_score = score_candidate(factual_brief, tier1_names, tier2_names)
        scored_candidates.append((raw_score, raw_item, factual_brief))

    scored_candidates.sort(key=lambda item: item[0], reverse=True)

    print(f"Сканировано: {len(scanned_items)}")
    print(f"Рыночно релевантных: {market_relevant_count}")
    print(f"Кандидатов: {len(scored_candidates)}")

    source_result["status"] = "ok"
    source_result["scanned_items"] = len(scanned_items)
    source_result["market_relevant_count"] = market_relevant_count
    source_result["candidate_count"] = len(scored_candidates)
    source_result["displayed_candidates"] = min(max_candidates, len(scored_candidates))

    if not scored_candidates:
        print("Нет событий для дальнейшего анализа")
        source_result["top_candidates"] = []
        return source_result

    analyzed_candidates = []

    for raw_score, raw_item, factual_brief in scored_candidates[:evaluation_limit]:
        candidate_started = time.monotonic()
        source_reading = read_source_content(raw_item)
        reading_elapsed = time.monotonic() - candidate_started
        print(
            f"  reading done: {raw_item['title'][:90]} "
            f"[{reading_elapsed:.1f}s]"
        )
        enriched_item = {**raw_item, **source_reading}
        enriched_factual_brief = make_factual_brief(enriched_item, use_codex=False)
        enriched_factual_brief["material_digest"] = make_material_digest(
            enriched_factual_brief
        )
        base_author_control_panel = build_author_control_panel(format_type="")
        analytical_brief = make_analytical_brief(
            enriched_factual_brief,
            allow_codex=False,
            author_control_panel=base_author_control_panel,
        )
        economic_reasoning_brief = make_economic_reasoning_brief(
            enriched_factual_brief,
            analytical_brief,
            author_control_panel=base_author_control_panel,
        )
        author_candidate_context = build_author_candidate_context(
            source_result,
            {
                "title": enriched_item.get("title", ""),
                "decision": "",
                "format": "",
                "reading_status": enriched_factual_brief.get("reading_status", ""),
                "factual_takeaway": enriched_factual_brief.get("factual_takeaway", ""),
                "draft": "",
                "economic_reasoning_brief": economic_reasoning_brief,
                "analytical_brief": analytical_brief,
                "factual_anchor": enriched_factual_brief.get("factual_anchor", ""),
            },
            author_control_panel=base_author_control_panel,
        )
        author_control_panel = build_author_control_panel(
            author_candidate_context=author_candidate_context,
            format_type="",
        )
        decision_result = make_editorial_decision(
            analytical_brief,
            factual_brief=enriched_factual_brief,
            economic_reasoning_brief=economic_reasoning_brief,
            author_candidate_context=author_candidate_context,
            author_control_panel=author_control_panel,
        )
        decision = decision_result["decision"]

        if decision == "publish":
            format_recommendation = recommend_editorial_format(
                analytical_brief,
                factual_brief=enriched_factual_brief,
                economic_reasoning_brief=economic_reasoning_brief,
                author_candidate_context=author_candidate_context,
                author_control_panel=author_control_panel,
                decision=decision,
            )
            format_type = format_recommendation["primary_format"]
        elif decision == "watchlist":
            format_recommendation = recommend_editorial_format(
                analytical_brief,
                factual_brief=enriched_factual_brief,
                economic_reasoning_brief=economic_reasoning_brief,
                author_candidate_context=author_candidate_context,
                author_control_panel=author_control_panel,
                decision=decision,
            )
            format_type = "watchlist_note"
        else:
            format_recommendation = {}
            format_type = ""

        final_author_candidate_context = build_author_candidate_context(
            source_result,
            {
                "title": enriched_item.get("title", ""),
                "decision": decision,
                "format": format_type,
                "reading_status": enriched_factual_brief.get("reading_status", ""),
                "factual_takeaway": enriched_factual_brief.get("factual_takeaway", ""),
                "draft": "",
                "economic_reasoning_brief": economic_reasoning_brief,
                "analytical_brief": analytical_brief,
                "factual_anchor": enriched_factual_brief.get("factual_anchor", ""),
            },
            author_control_panel=author_control_panel,
        )
        final_author_control_panel = build_author_control_panel(
            author_candidate_context=final_author_candidate_context,
            format_type=format_type or "short_note",
        )
        llm_author_gate = should_run_llm_author_path(
            factual_brief=enriched_factual_brief,
            analytical_brief=analytical_brief,
            decision=decision,
            format_type=format_type or "short_note",
            author_candidate_context=final_author_candidate_context,
        )
        llm_author_path_allowed = llm_author_gate["allowed"]
        llm_author_path_reason = llm_author_gate["reason"]

        if decision == "publish" and not llm_author_path_allowed:
            decision = "watchlist"
            format_type = "watchlist_note"
            decision_result = {
                **decision_result,
                "decision": decision,
                "reason": llm_author_path_reason,
                "source": f"{decision_result.get('source', 'system')}_gate",
            }

        post_thesis = make_post_thesis(
            factual_brief=enriched_factual_brief,
            analytical_brief=analytical_brief,
            economic_reasoning_brief=economic_reasoning_brief,
            author_candidate_context=final_author_candidate_context,
            format_type=format_type or "short_note",
            llm_author_path_allowed=llm_author_path_allowed,
        )

        analyzed_candidates.append(
            {
                "raw_score": raw_score,
                "raw_item": enriched_item,
                "factual_brief": enriched_factual_brief,
                "analytical_brief": analytical_brief,
                "economic_reasoning_brief": economic_reasoning_brief,
                "decision_result": decision_result,
                "decision": decision,
                "format_type": format_type,
                "format_recommendation": format_recommendation,
                "author_candidate_context": final_author_candidate_context,
                "author_control_panel": final_author_control_panel,
                "post_thesis": post_thesis,
                "llm_author_path_allowed": llm_author_path_allowed,
                "llm_author_path_reason": llm_author_path_reason,
            }
        )
        candidate_elapsed = time.monotonic() - candidate_started
        print(
            f"  candidate analyzed: {raw_item['title'][:90]} "
            f"[{candidate_elapsed:.1f}s]"
        )

    analyzed_candidates.sort(
        key=lambda item: (
            decision_priority(item["decision"]),
            item["raw_score"],
            1 if item["factual_brief"]["content_type"] == "event" else 0,
        ),
        reverse=True,
    )

    top_candidates = []

    for index, candidate in enumerate(analyzed_candidates[:max_candidates], start=1):
        raw_item = candidate["raw_item"]
        factual_brief = candidate["factual_brief"]
        analytical_brief = candidate["analytical_brief"]
        economic_reasoning_brief = candidate["economic_reasoning_brief"]
        author_candidate_context = candidate["author_candidate_context"]
        author_control_panel = candidate.get("author_control_panel")
        decision_result = candidate["decision_result"]
        decision = candidate["decision"]
        format_type = candidate["format_type"]
        format_recommendation = candidate.get("format_recommendation", {})
        post_thesis = candidate.get("post_thesis")
        llm_author_path_allowed = candidate.get("llm_author_path_allowed", True)
        llm_author_path_reason = candidate.get("llm_author_path_reason", "")

        print(f"\n[{index}] {raw_item['title']}")
        print(f"type: {factual_brief['content_type']}")
        print(f"raw score: {candidate['raw_score']}")
        print(f"decision: {decision}")
        print(f"decision source: {decision_result['source']}")
        print(f"decision reason: {decision_result['reason']}")
        print(f"llm author path: {'allowed' if llm_author_path_allowed else 'blocked'}")
        if llm_author_path_reason:
            print(f"llm author path reason: {llm_author_path_reason}")
        if format_type:
            print(f"format: {format_type}")
        if format_recommendation:
            print(
                f"format reason: {format_recommendation.get('format_reason', '')}"
            )

        if include_drafts:
            draft_started = time.monotonic()
            if decision == "publish":
                draft = make_draft(
                    analytical_brief,
                    format_type=format_type,
                    factual_brief=factual_brief,
                    economic_reasoning_brief=economic_reasoning_brief,
                    post_thesis=post_thesis,
                    author_control_panel=author_control_panel,
                    allow_codex_editor=False,
                    llm_author_path_allowed=llm_author_path_allowed,
                )
                print(draft)
            elif decision == "watchlist":
                draft = make_draft(
                    analytical_brief,
                    format_type=format_type,
                    factual_brief=factual_brief,
                    economic_reasoning_brief=economic_reasoning_brief,
                    post_thesis=post_thesis,
                    author_control_panel=author_control_panel,
                    allow_codex_editor=False,
                    llm_author_path_allowed=llm_author_path_allowed,
                )
                print(draft)
            else:
                draft = ""
                print("skip: нет достаточной значимости")
            if draft:
                draft_elapsed = time.monotonic() - draft_started
                print(f"  draft built [{draft_elapsed:.1f}s]")
        else:
            draft = ""
            if scan_mode == "idea_radar":
                if decision in ("publish", "watchlist"):
                    print("idea radar: тема/угол найден, draft не генерируем в light mode")
                else:
                    print("idea radar: явного usable-угла пока нет")
            else:
                if decision == "publish":
                    print("reserve scan: publish candidate найден, draft не генерируем в light mode")
                elif decision == "watchlist":
                    print("reserve scan: watchlist candidate найден, draft не генерируем в light mode")
                else:
                    print("skip: нет достаточной значимости")

        if (
            not draft
            and decision == "publish"
            and scan_mode == "idea_radar"
            and format_type
        ):
            draft = make_draft(
                analytical_brief,
                format_type=format_type,
                factual_brief=factual_brief,
                economic_reasoning_brief=economic_reasoning_brief,
                post_thesis=post_thesis,
                allow_codex_editor=False,
                llm_author_path_allowed=llm_author_path_allowed,
            )
            print("idea radar: strong theme graduated to publish, draft generated")

        top_candidates.append(
            {
                "rank": index,
                "title": raw_item["title"],
                "raw_score": candidate["raw_score"],
                "content_type": factual_brief["content_type"],
                "decision": decision,
                "decision_source": decision_result["source"],
                "decision_reason": decision_result["reason"],
                "format": format_type,
                "format_recommendation": format_recommendation,
                "reading_status": factual_brief.get("reading_status", "not_read"),
                "rss_summary": factual_brief.get("rss_summary", ""),
                "source_excerpt": factual_brief.get("source_excerpt", ""),
                "material_highlights": factual_brief.get("material_highlights", []),
                "key_facts": factual_brief.get("key_facts", []),
                "numeric_signals": factual_brief.get("numeric_signals", []),
                "factual_anchor": factual_brief.get("factual_anchor", ""),
                "factual_takeaway": factual_brief.get("factual_takeaway", ""),
                "material_digest": factual_brief.get("material_digest", {}),
                "analytical_brief": analytical_brief,
                "economic_reasoning_brief": economic_reasoning_brief,
                "author_candidate_context": author_candidate_context,
                "post_thesis": post_thesis,
                "llm_author_path_allowed": llm_author_path_allowed,
                "llm_author_path_reason": llm_author_path_reason,
                "draft": draft,
            }
        )

    source_result["top_candidates"] = top_candidates
    source_elapsed = time.monotonic() - source_started
    print(f"source completed in {source_elapsed:.1f}s")
    return source_result


def main() -> None:
    sources = load_sources()
    rss_sources = get_rss_sources(sources)
    run_results = []
    runtime_source_sets = sources.get("runtime_source_sets", {})
    tier1_names = [
        issuer["name"].lower()
        for issuer in sources.get("ru_issuer_watchlist_tier1", [])
    ]
    tier2_names = [
        issuer["name"].lower()
        for issuer in sources.get("ru_issuer_watchlist_tier2", [])
    ]
    active_source_ids = runtime_source_sets.get(
        "core_daily",
        [
            "cbr",
            "finam_conews",
            "federal_reserve",
            "eia",
            "ecb",
        ],
    )
    reserve_news_context_ids = runtime_source_sets.get("reserve_news_context", [])
    idea_radar_ids = runtime_source_sets.get("idea_radar_light", [])
    rss_lookup = {source["id"]: source for source in rss_sources}
    active_rss_sources = [rss_lookup[source_id] for source_id in active_source_ids if source_id in rss_lookup]
    reserve_rss_sources = [
        rss_lookup[source_id]
        for source_id in reserve_news_context_ids
        if source_id in rss_lookup
    ]
    idea_radar_sources = [
        rss_lookup[source_id]
        for source_id in idea_radar_ids
        if source_id in rss_lookup
    ]
    core_scan_limit = 20
    reserve_scan_limit = 15
    idea_scan_limit = 10
    default_max_candidates = 1
    source_max_candidates = {
        "finam_conews": 3,
    }
    default_evaluation_limit = 1
    source_evaluation_limits = {
        "finam_conews": 5,
    }

    if not active_rss_sources:
        print("Нет активных RSS-источников для mixed run")
        return

    if reserve_news_context_ids:
        print(
            "Резервный news-context слой: "
            + ", ".join(reserve_news_context_ids)
        )
    if idea_radar_ids:
        print("Idea radar слой: " + ", ".join(idea_radar_ids))

    core_publish_count = 0
    core_candidate_count = 0

    for source in active_rss_sources:
        max_candidates = source_max_candidates.get(source["id"], default_max_candidates)
        evaluation_limit = source_evaluation_limits.get(
            source["id"], default_evaluation_limit
        )
        source_result = analyze_source(
            source,
            tier1_names,
            tier2_names,
            scan_limit=core_scan_limit,
            max_candidates=max_candidates,
            evaluation_limit=evaluation_limit,
            include_drafts=True,
            scan_mode="core_daily",
        )
        run_results.append(source_result)

        core_candidate_count += source_result.get("candidate_count", 0)
        for candidate in source_result.get("top_candidates", []):
            if candidate.get("decision") == "publish":
                core_publish_count += 1

    should_run_reserve_scan = (
        reserve_rss_sources
        and (core_publish_count == 0 or core_candidate_count < 3)
    )

    if should_run_reserve_scan:
        print("\n=== Reserve News Context Scan ===")
        print("core_daily дал мало сильных результатов, подключаем резервный слой")

        for source in reserve_rss_sources:
            source_result = analyze_source(
                source,
                tier1_names,
                tier2_names,
                scan_limit=reserve_scan_limit,
                max_candidates=1,
                evaluation_limit=1,
                include_drafts=False,
                scan_mode="reserve_news_context",
            )
            run_results.append(source_result)

    if idea_radar_sources:
        print("\n=== Idea Radar Scan ===")
        print("Смотрим отдельный слой идей, рыночных углов и аналитических гипотез")

        for source in idea_radar_sources:
            source_result = analyze_source(
                source,
                tier1_names,
                tier2_names,
                scan_limit=idea_scan_limit,
                max_candidates=1,
                evaluation_limit=1,
                include_drafts=False,
                scan_mode="idea_radar",
            )
            run_results.append(source_result)

    run_path = save_run_results(run_results)
    print(f"\nRun saved: {run_path}")


if __name__ == "__main__":
    main()
