from author_control_panel_config import (
    build_author_control_panel_from_build,
    load_author_build,
    validate_author_build,
)
import sys


def _join(items, limit=5):
    values = [str(item).strip() for item in items or [] if str(item).strip()]
    return ", ".join(values[:limit]) if values else "нет"


def _print_list(title, items, limit=5):
    print(title)
    values = [str(item).strip() for item in items or [] if str(item).strip()]
    for item in values[:limit] or ["нет"]:
        print(f"- {item}")


def show_author_control_panel(path=None):
    author_build = load_author_build(path)
    issues = validate_author_build(author_build)
    panel = build_author_control_panel_from_build(author_build)

    identity = panel["identity"]["static"]
    worldview = panel["worldview"]["static"]
    cognitive = panel["cognitive"]["static"].get("cognitive_profile", {})
    human = panel["human"]["static"].get("behavioral_profile", {})
    professional = panel["professional"]["static"]
    communication = panel["communication"]["static"]
    writing = panel["writing"]["static"].get("writing_profile", {})
    operating_model = professional.get("author_operating_model", {})
    triggers = professional.get("editorial_triggers", {})
    voice = communication.get("voice", {})
    editorial_style = communication.get("editorial_style", {})

    print("=== Author Control Panel ===")
    print(f"name: {identity.get('name', 'Author')}")
    print(f"mission: {identity.get('channel_mission', '')}")
    print(f"audience: {_join(identity.get('audience'), limit=8)}")

    print("\n=== Worldview ===")
    worldview_payload = worldview.get("worldview", {})
    print(f"macro school: {worldview_payload.get('macro_school', '')}")
    print(f"central bank stance: {worldview_payload.get('central_bank_stance', '')}")
    print(f"government policy stance: {worldview_payload.get('government_policy_stance', '')}")
    print(f"market style: {worldview_payload.get('market_style', '')}")
    print("axes:")
    for axis_name, axis in (worldview.get("worldview_axes") or {}).items():
        print(
            f"- {axis_name}: {axis.get('value', '')}/10 "
            f"({axis.get('low_label', '')} -> {axis.get('high_label', '')})"
        )

    print("\n=== Cognitive ===")
    identity_payload = cognitive.get("identity", {})
    reasoning_core = cognitive.get("reasoning_core", {})
    print(f"archetype: {cognitive.get('archetype', '')}")
    print(f"role: {identity_payload.get('role', '')}")
    print(f"primary mode: {reasoning_core.get('primary_mode', '')}")
    print(f"secondary mode: {reasoning_core.get('secondary_mode', '')}")
    _print_list("interpretation order:", reasoning_core.get("interpretation_order"), limit=6)

    print("\n=== Human ===")
    print(f"opportunity sensitivity: {human.get('opportunity_sensitivity', '')}")
    print(f"loss aversion: {human.get('loss_aversion', '')}")
    print(f"action bias: {human.get('action_bias', '')}")
    print(f"risk posture: {human.get('risk_posture', '')}")
    print(f"dominant fear: {human.get('dominant_fear', '')}")
    _print_list("preferred reader outcome:", human.get("preferred_reader_outcome"), limit=5)

    print("\n=== Professional ===")
    print(f"core beats: {_join(operating_model.get('core_beats'), limit=10)}")
    _print_list("reacts fast to:", triggers.get("reacts_fast_to"), limit=6)
    _print_list("likes to explain:", triggers.get("likes_to_explain"), limit=5)
    _print_list("likely to ignore:", triggers.get("likely_to_ignore"), limit=5)

    print("\n=== Communication ===")
    print(f"tone: {editorial_style.get('tone', '')}")
    print(f"register: {editorial_style.get('register', '')}")
    print(
        "skepticism/contrarian/aggression: "
        f"{editorial_style.get('skepticism_level', '')}/"
        f"{editorial_style.get('contrarian_level', '')}/"
        f"{editorial_style.get('aggression_level', '')}"
    )
    print(f"use_we: {voice.get('use_we', False)}")
    print(f"style preset: {voice.get('style_preset', '')}")
    print(f"prefer phrases: {_join(voice.get('prefer_phrases'), limit=6)}")
    print(f"avoid phrases: {_join(voice.get('avoid_phrases'), limit=6)}")

    print("\n=== Writing ===")
    print(f"author presence: {writing.get('author_presence', '')}")
    print(f"paragraph shape: {writing.get('paragraph_shape', '')}")
    print(f"sentence rhythm: {writing.get('sentence_rhythm', '')}")
    _print_list("reasoning signature:", writing.get("reasoning_signature"), limit=6)
    _print_list("forbidden moves:", writing.get("forbidden_moves"), limit=6)

    print("\n=== Content System ===")
    for theme in operating_model.get("serial_themes", []) or []:
        print(f"- {theme.get('title', '')}: {_join(theme.get('beats'), limit=6)}")
    print(f"desired daily mix: {operating_model.get('desired_daily_mix', {})}")

    print("\n=== Validation ===")
    if not issues:
        print("ok: author build is valid")
    else:
        for issue in issues:
            print(f"{issue['level']}: {issue['path']} - {issue['message']}")


if __name__ == "__main__":
    show_author_control_panel(sys.argv[1] if len(sys.argv) > 1 else None)
