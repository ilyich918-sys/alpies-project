import json
from pathlib import Path

from author_control_panel import build_author_control_panel, get_author_profile_from_panel
from make_author_agenda import make_author_agenda
from make_author_memory import save_author_memory
from generate_evergreen_drafts import generate_evergreen_drafts
from generate_evergreen_queue import generate_evergreen_queue
from main import main as run_main_pipeline
from process_promotion_queue import process_promotion_queue
from telegram_sender import send_test_channel_publishes
from validate_and_promote import validate_and_promote


def _load_latest_run_results():
    latest_path = Path(__file__).resolve().parent.parent / "data" / "runs" / "latest.json"
    if not latest_path.exists():
        return []

    with latest_path.open("r", encoding="utf-8") as file:
        payload = json.load(file)

    return payload.get("results", [])


def _print_daily_summary(run_results, editorial_payload, evergreen_payload, evergreen_drafts_payload):
    publish_items = []
    editorial_watchlist_items = []
    idea_radar_watchlist_items = []

    for result in run_results:
        scan_mode = result.get("scan_mode")
        for candidate in result.get("top_candidates", []):
            item = {
                "source_name": result.get("source_name"),
                "title": candidate.get("title"),
                "format": candidate.get("format"),
                "decision": candidate.get("decision"),
                "scan_mode": scan_mode,
            }
            if candidate.get("decision") == "publish":
                publish_items.append(item)
            elif candidate.get("decision") == "watchlist":
                if scan_mode == "idea_radar":
                    idea_radar_watchlist_items.append(item)
                else:
                    editorial_watchlist_items.append(item)

    print("\n=== Daily Summary ===")
    print("\nОсновной output")
    print(f"publish: {len(publish_items)}")
    for item in publish_items:
        format_label = f" [{item['format']}]" if item.get("format") else ""
        print(f"- {item['source_name']}: {item['title']}{format_label}")

    print(f"\neditorial watchlist: {len(editorial_watchlist_items)}")
    for item in editorial_watchlist_items:
        format_label = f" [{item['format']}]" if item.get("format") else ""
        print(f"- {item['source_name']}: {item['title']}{format_label}")

    print("\nIdea radar")
    print(f"signals to watch: {len(idea_radar_watchlist_items)}")
    for item in idea_radar_watchlist_items:
        print(f"- {item['source_name']}: {item['title']}")

    print("\nQuick review")
    print(f"needs attention: {editorial_payload['review_count']}")
    for item in editorial_payload["watchlist_review_candidates"]:
        print(f"- {item['title']}")

    print("\nEvergreen ideas")
    print(f"recommended: {evergreen_payload['recommended_count']}")
    for topic in evergreen_payload["recommended_topics"]:
        print(f"- {topic['title']}")

    print("\nEvergreen drafts")
    print(f"draft_ready: {evergreen_drafts_payload['draft_count']}")
    for topic in evergreen_drafts_payload["draft_candidates"]:
        print(f"- {topic['title']} [{topic['draft_format']}]")


def _print_author_agenda(agenda_payload):
    print("\n=== Author Agenda ===")
    print(f"mode: {agenda_payload.get('authorial_mode', '')}")
    print(f"write_without_news: {agenda_payload.get('write_without_news', False)}")

    lead_theme = agenda_payload.get("lead_theme")
    if lead_theme:
        print("\nLead theme")
        print(f"- {lead_theme.get('title', '')}")
        print(
            f"  theme: {lead_theme.get('theme', '')} | "
            f"intent: {lead_theme.get('post_intent', '')} | "
            f"fit: {lead_theme.get('author_fit_score', '')}"
        )
        if lead_theme.get("author_fit_reason"):
            print(f"  why: {lead_theme.get('author_fit_reason', '')}")
        if lead_theme.get("series_theme"):
            print(f"  series: {lead_theme.get('series_theme', '')}")
        if lead_theme.get("bottom_line"):
            print(f"  bottom line: {lead_theme.get('bottom_line', '')}")

    secondary_themes = agenda_payload.get("secondary_themes", [])
    print(f"\nSecondary themes: {len(secondary_themes)}")
    for item in secondary_themes:
        print(
            f"- {item.get('title', '')} "
            f"[{item.get('theme', '')} | {item.get('post_intent', '')} | fit={item.get('author_fit_score', '')}]"
        )

    follow_up_themes = agenda_payload.get("follow_up_themes", [])
    print(f"\nFollow-up themes: {len(follow_up_themes)}")
    for item in follow_up_themes:
        print(
            f"- {item.get('title', '')} "
            f"[{item.get('theme', '')} | fit={item.get('author_fit_score', '')}]"
        )

    evergreen_slot = agenda_payload.get("evergreen_slot")
    print("\nAuthorial opportunity")
    if evergreen_slot:
        print(
            f"- {evergreen_slot.get('title', '')} "
            f"[{evergreen_slot.get('format_hint', '')}]"
        )
    else:
        print("- явного отдельного evergreen-слота сегодня нет")

    ignored_noise = agenda_payload.get("ignored_noise", [])
    print(f"\nNoise to ignore: {len(ignored_noise)}")
    for item in ignored_noise:
        print(f"- {item.get('title', '')}")

    notes = agenda_payload.get("notes", [])
    if notes:
        print("\nAgenda notes")
        for note in notes:
            print(f"- {note}")


def _print_author_memory(memory_payload):
    print("\n=== Author Memory ===")
    recurring_themes = memory_payload.get("recurring_themes", [])
    ongoing_narratives = memory_payload.get("ongoing_narratives", [])

    print(f"recurring themes: {len(recurring_themes)}")
    for item in recurring_themes[:3]:
        print(f"- {item.get('theme', '')} [recent_count={item.get('recent_count', 0)}]")

    print(f"\nongoing narratives: {len(ongoing_narratives)}")
    for item in ongoing_narratives[:3]:
        print(
            f"- {item.get('series_theme', '')} "
            f"[recent_count={item.get('recent_count', 0)}]"
        )


def _print_profile_summary():
    author_control_panel = build_author_control_panel(format_type="")
    profile = get_author_profile_from_panel(author_control_panel)
    persona = profile.get("profile", {})
    worldview = profile.get("worldview", {})
    editorial_style = profile.get("editorial_style", {})
    voice = profile.get("voice", {})
    axes = profile.get("worldview_axes", {})

    print("\n=== Author Profile ===")
    print(f"name: {persona.get('name', 'Author')}")
    print(f"mission: {persona.get('channel_mission', '')}")
    print(
        "stance: "
        f"{worldview.get('macro_school', '')}, "
        f"{worldview.get('central_bank_stance', '')}, "
        f"{worldview.get('government_policy_stance', '')}"
    )
    print(
        "style: "
        f"{editorial_style.get('tone', '')}, "
        f"{editorial_style.get('register', '')}, "
        f"voice={voice.get('style_preset', '')}"
    )

    axis_order = [
        "hawkish_vs_dovish",
        "state_trusting_vs_state_skeptical",
        "investor_vs_trader",
        "neutral_analyst_vs_opinionated_columnist",
        "orthodoxy_vs_contrarian",
        "technical_vs_political_economy",
    ]
    print("axes:")
    for axis_name in axis_order:
        axis = axes.get(axis_name)
        if not axis:
            continue
        print(
            f"- {axis_name}: {axis.get('value', '')}/10 "
            f"({axis.get('low_label', '')} -> {axis.get('high_label', '')})"
        )


def run_daily_workflow():
    print("=== Daily Workflow ===")
    _print_profile_summary()
    print("1. Core pipeline + reserve/news + idea radar")
    run_main_pipeline()
    run_results = _load_latest_run_results()

    print("\n2. Validate and promote development queue")
    promotion_path, promotion_payload = validate_and_promote()
    print(f"Promotion queue saved: {promotion_path}")
    print(
        "publish/watchlist/hold = "
        f"{promotion_payload['publish_candidate_count']}/"
        f"{promotion_payload['watchlist_candidate_count']}/"
        f"{promotion_payload['hold_count']}"
    )

    print("\n3. Semi-auto editorial review")
    editorial_path, editorial_payload = process_promotion_queue()
    print(f"Semi-auto editorial saved: {editorial_path}")
    print(
        "draft/review/hold = "
        f"{editorial_payload['auto_draft_count']}/"
        f"{editorial_payload['review_count']}/"
        f"{editorial_payload['hold_count']}"
    )

    if editorial_payload["auto_draft_candidates"]:
        print("\n=== Draft Ready ===")
        for item in editorial_payload["auto_draft_candidates"]:
            print(f"- {item['title']}")
            print(f"  format: {item['final_format']}")

    if editorial_payload["watchlist_review_candidates"]:
        print("\n=== Quick Review ===")
        for item in editorial_payload["watchlist_review_candidates"]:
            print(f"- {item['title']}")
            print(f"  reason: {item['promotion_reason']}")
            print(f"  corroboration_count: {item['corroboration_count']}")

    if editorial_payload["hold_items"]:
        print("\n=== Hold ===")
        for item in editorial_payload["hold_items"]:
            print(f"- {item['title']}")
            print(f"  reason: {item['semi_auto_reason']}")

    print("\n4. Evergreen education queue")
    evergreen_path, evergreen_payload = generate_evergreen_queue()
    print(f"Evergreen queue saved: {evergreen_path}")
    print(
        f"recommended topics: {evergreen_payload['recommended_count']} | "
        f"low_news_day={evergreen_payload['low_news_day']}"
    )
    print("\n5. Evergreen drafts")
    evergreen_drafts_path, evergreen_drafts_payload = generate_evergreen_drafts()
    print(f"Evergreen drafts saved: {evergreen_drafts_path}")
    print(f"draft_count: {evergreen_drafts_payload['draft_count']}")

    print("\n6. Author agenda")
    author_agenda_path, author_agenda_payload = make_author_agenda(
        run_results,
        evergreen_payload=evergreen_payload,
    )
    print(f"Author agenda saved: {author_agenda_path}")
    _print_author_agenda(author_agenda_payload)
    author_memory_path, author_memory_payload = save_author_memory()
    print(f"Author memory saved: {author_memory_path}")
    _print_author_memory(author_memory_payload)

    print("\n7. Telegram test send")
    telegram_path, telegram_payload = send_test_channel_publishes(run_results)
    print(f"Telegram test report saved: {telegram_path}")
    print(
        f"status={telegram_payload['status']} "
        f"sent_count={telegram_payload.get('sent_count', 0)} "
        f"error_count={telegram_payload.get('error_count', 0)}"
    )

    _print_daily_summary(
        run_results,
        editorial_payload,
        evergreen_payload,
        evergreen_drafts_payload,
    )


if __name__ == "__main__":
    run_daily_workflow()
