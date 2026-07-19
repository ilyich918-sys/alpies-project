from author_control_panel import build_author_control_panel, get_author_profile_from_panel


def show_author_profile():
    author_control_panel = build_author_control_panel(format_type="")
    profile = get_author_profile_from_panel(author_control_panel)
    persona = profile.get("profile", {})
    worldview = profile.get("worldview", {})
    editorial_style = profile.get("editorial_style", {})
    voice = profile.get("voice", {})
    axes = profile.get("worldview_axes", {})
    cognitive_profile = profile.get("cognitive_profile", {})
    behavioral_profile = profile.get("behavioral_profile", {})
    editorial_triggers = profile.get("editorial_triggers", {})
    operating_model = profile.get("author_operating_model", {})
    writing_profile = profile.get("writing_profile", {})

    print("=== Author Profile ===")
    print(f"name: {persona.get('name', 'Author')}")
    print(f"mission: {persona.get('channel_mission', '')}")
    audience = ", ".join(persona.get("audience", []))
    print(f"audience: {audience}")

    print("\nWorldview")
    print(f"- macro_school: {worldview.get('macro_school', '')}")
    print(f"- central_bank_stance: {worldview.get('central_bank_stance', '')}")
    print(
        f"- government_policy_stance: {worldview.get('government_policy_stance', '')}"
    )
    print(f"- market_style: {worldview.get('market_style', '')}")
    print(f"- capital_style: {worldview.get('capital_style', '')}")

    print("\nEditorial style")
    print(f"- tone: {editorial_style.get('tone', '')}")
    print(f"- register: {editorial_style.get('register', '')}")
    print(
        f"- skepticism/contrarian/aggression: "
        f"{editorial_style.get('skepticism_level', '')}/"
        f"{editorial_style.get('contrarian_level', '')}/"
        f"{editorial_style.get('aggression_level', '')}"
    )

    print("\nVoice")
    print(f"- style_preset: {voice.get('style_preset', '')}")
    print(f"- use_we: {voice.get('use_we', False)}")

    print("\nCognitive profile")
    identity = cognitive_profile.get("identity", {})
    reasoning_core = cognitive_profile.get("reasoning_core", {})
    economic_convictions = cognitive_profile.get("economic_convictions", {})
    print(f"- archetype: {cognitive_profile.get('archetype', '')}")
    print(f"- role: {identity.get('role', '')}")
    print(f"- mission: {identity.get('mission', '')}")
    print(f"- primary_mode: {reasoning_core.get('primary_mode', '')}")
    print(f"- secondary_mode: {reasoning_core.get('secondary_mode', '')}")
    print(f"- inflation_framework: {economic_convictions.get('inflation_framework', '')}")
    print(f"- central_bank_view: {economic_convictions.get('central_bank_view', '')}")
    print(f"- market_efficiency_view: {economic_convictions.get('market_efficiency_view', '')}")
    for bias in cognitive_profile.get("interpretation_biases", []):
        print(f"- interpretation_bias: {bias}")

    print("\nBehavioral profile")
    print(f"- opportunity_sensitivity: {behavioral_profile.get('opportunity_sensitivity', '')}")
    print(f"- loss_aversion: {behavioral_profile.get('loss_aversion', '')}")
    print(f"- action_bias: {behavioral_profile.get('action_bias', '')}")
    print(f"- risk_posture: {behavioral_profile.get('risk_posture', '')}")
    print(f"- dominant_fear: {behavioral_profile.get('dominant_fear', '')}")
    for item in behavioral_profile.get("preferred_reader_outcome", []):
        print(f"- preferred_reader_outcome: {item}")

    print("\nEditorial triggers")
    for item in editorial_triggers.get("reacts_fast_to", []):
        print(f"- reacts_fast_to: {item}")
    for item in editorial_triggers.get("likes_to_explain", []):
        print(f"- likes_to_explain: {item}")
    for item in editorial_triggers.get("likely_to_ignore", []):
        print(f"- likely_to_ignore: {item}")
    for item in editorial_triggers.get("preferred_authorial_moves", []):
        print(f"- preferred_authorial_move: {item}")

    print("\nOperating model")
    core_beats = ", ".join(operating_model.get("core_beats", []))
    print(f"- core_beats: {core_beats}")
    for theme in operating_model.get("serial_themes", []):
        beats = ", ".join(theme.get("beats", []))
        print(f"- series: {theme.get('title', '')} ({beats})")
    for rule in operating_model.get("priority_rules", []):
        print(f"- priority: {rule}")

    print("\nWriting profile")
    print(f"- author_presence: {writing_profile.get('author_presence', '')}")
    print(f"- clarity_priority: {writing_profile.get('clarity_priority', '')}")
    print(f"- abstraction_tolerance: {writing_profile.get('abstraction_tolerance', '')}")
    print(f"- metaphor_tolerance: {writing_profile.get('metaphor_tolerance', '')}")
    print(f"- paragraph_shape: {writing_profile.get('paragraph_shape', '')}")
    print(f"- sentence_rhythm: {writing_profile.get('sentence_rhythm', '')}")
    for item in writing_profile.get("preferred_text_goals", []):
        print(f"- preferred_text_goal: {item}")
    for item in writing_profile.get("forbidden_moves", []):
        print(f"- forbidden_move: {item}")
    for item in writing_profile.get("preferred_authorial_moves", []):
        print(f"- preferred_writing_move: {item}")

    print("\nAxes")
    for axis_name, axis_data in axes.items():
        print(
            f"- {axis_name}: {axis_data.get('value', '')}/10 "
            f"({axis_data.get('low_label', '')} -> {axis_data.get('high_label', '')})"
        )
        interpretation = axis_data.get("interpretation")
        if interpretation:
            print(f"  meaning: {interpretation}")


if __name__ == "__main__":
    show_author_profile()
