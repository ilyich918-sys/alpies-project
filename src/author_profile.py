from load_author_profile import load_author_profile


def get_author_profile():
    return load_author_profile()


def get_author_operating_model():
    profile = get_author_profile()
    return profile.get("author_operating_model", {})


def get_cognitive_profile():
    profile = get_author_profile()
    return profile.get("cognitive_profile", {})


def get_behavioral_profile():
    profile = get_author_profile()
    return profile.get("behavioral_profile", {})


def get_editorial_triggers():
    profile = get_author_profile()
    return profile.get("editorial_triggers", {})


def get_writing_profile():
    profile = get_author_profile()
    return profile.get("writing_profile", {})


def _render_axes(profile):
    axes = profile.get("worldview_axes", {})
    lines = []

    for axis_name, axis_data in axes.items():
        value = axis_data.get("value", "")
        low_label = axis_data.get("low_label", "")
        high_label = axis_data.get("high_label", "")
        interpretation = axis_data.get("interpretation", "")
        lines.append(
            f"- {axis_name}: {value}/10 ({low_label} -> {high_label})"
        )
        if interpretation:
            lines.append(f"  смысл: {interpretation}")

    return "\n".join(lines)


def _render_list_block(header, items):
    lines = [header]
    lines.extend([f"- {item}" for item in items] or ["- нет"])
    return "\n".join(lines)


def _render_cognitive_profile(profile):
    cognitive_profile = profile.get("cognitive_profile", {})
    identity = cognitive_profile.get("identity", {})
    reasoning_core = cognitive_profile.get("reasoning_core", {})
    economic_convictions = cognitive_profile.get("economic_convictions", {})
    interpretation_biases = cognitive_profile.get("interpretation_biases", [])

    interpretation_order = reasoning_core.get("interpretation_order", [])

    sections = [
        "Author Cognitive Profile:",
        f"- archetype: {cognitive_profile.get('archetype', '')}",
        f"- role: {identity.get('role', '')}",
        f"- mission: {identity.get('mission', '')}",
        f"- primary reasoning mode: {reasoning_core.get('primary_mode', '')}",
        f"- secondary reasoning mode: {reasoning_core.get('secondary_mode', '')}",
        _render_list_block("- interpretation order:", interpretation_order),
        f"- inflation framework: {economic_convictions.get('inflation_framework', '')}",
        f"- central bank view: {economic_convictions.get('central_bank_view', '')}",
        f"- monetary policy view: {economic_convictions.get('monetary_policy_view', '')}",
        f"- QE view: {economic_convictions.get('qe_view', '')}",
        f"- debt view: {economic_convictions.get('debt_view', '')}",
        f"- market efficiency view: {economic_convictions.get('market_efficiency_view', '')}",
        _render_list_block("- interpretation biases:", interpretation_biases),
    ]

    return "\n".join(sections)


def _render_behavioral_profile(profile):
    behavioral_profile = profile.get("behavioral_profile", {})
    preferred_reader_outcome = behavioral_profile.get("preferred_reader_outcome", [])

    sections = [
        "Behavioral Profile:",
        f"- opportunity sensitivity: {behavioral_profile.get('opportunity_sensitivity', '')}",
        f"- loss aversion: {behavioral_profile.get('loss_aversion', '')}",
        f"- action bias: {behavioral_profile.get('action_bias', '')}",
        f"- decision style: {behavioral_profile.get('decision_style', '')}",
        f"- risk posture: {behavioral_profile.get('risk_posture', '')}",
        f"- dominant fear: {behavioral_profile.get('dominant_fear', '')}",
        _render_list_block("- preferred reader outcome:", preferred_reader_outcome),
    ]

    return "\n".join(sections)


def _render_editorial_triggers(profile):
    editorial_triggers = profile.get("editorial_triggers", {})
    reacts_fast_to = editorial_triggers.get("reacts_fast_to", [])
    likes_to_explain = editorial_triggers.get("likes_to_explain", [])
    likely_to_ignore = editorial_triggers.get("likely_to_ignore", [])
    preferred_authorial_moves = editorial_triggers.get("preferred_authorial_moves", [])

    sections = [
        "Editorial Triggers:",
        _render_list_block("- reacts fast to:", reacts_fast_to),
        _render_list_block("- likes to explain:", likes_to_explain),
        _render_list_block("- likely to ignore:", likely_to_ignore),
        _render_list_block("- preferred authorial moves:", preferred_authorial_moves),
    ]

    return "\n".join(sections)


def _render_operating_model(profile):
    operating_model = profile.get("author_operating_model", {})
    core_beats = ", ".join(operating_model.get("core_beats", []))
    serial_themes = operating_model.get("serial_themes", [])
    priority_rules = operating_model.get("priority_rules", [])
    noise_markers = ", ".join(operating_model.get("noise_markers", []))
    editorial_will = operating_model.get("editorial_will", {})

    serial_lines = []
    for theme in serial_themes:
        title = theme.get("title", "")
        beats = ", ".join(theme.get("beats", []))
        serial_lines.append(f"- {title} ({beats})")

    priority_lines = []
    for rule in priority_rules:
        priority_lines.append(f"- {rule}")

    will_lines = []
    for key, value in editorial_will.items():
        will_lines.append(f"- {key}: {value}")

    sections = [
        "Author Operating Model:",
        f"- core beats: {core_beats}",
        "- serial themes:",
    ]
    sections.extend(serial_lines or ["- нет"])
    sections.append("- priority rules:")
    sections.extend(priority_lines or ["- нет"])
    sections.append(f"- noise markers: {noise_markers}")
    sections.append("- editorial will:")
    sections.extend(will_lines or ["- нет"])

    return "\n".join(sections)


def _render_writing_profile(profile):
    writing_profile = profile.get("writing_profile", {})
    preferred_text_goals = writing_profile.get("preferred_text_goals", [])
    forbidden_moves = writing_profile.get("forbidden_moves", [])
    preferred_authorial_moves = writing_profile.get("preferred_authorial_moves", [])
    preferred_opening_modes = writing_profile.get("preferred_opening_modes", [])
    reasoning_signature = writing_profile.get("reasoning_signature", [])
    preferred_argument_moves = writing_profile.get("preferred_argument_moves", [])
    conclusion_style = writing_profile.get("conclusion_style", {})

    sections = [
        "Writing Profile:",
        f"- author presence: {writing_profile.get('author_presence', '')}",
        f"- clarity priority: {writing_profile.get('clarity_priority', '')}",
        f"- abstraction tolerance: {writing_profile.get('abstraction_tolerance', '')}",
        f"- metaphor tolerance: {writing_profile.get('metaphor_tolerance', '')}",
        f"- paragraph shape: {writing_profile.get('paragraph_shape', '')}",
        f"- sentence rhythm: {writing_profile.get('sentence_rhythm', '')}",
        _render_list_block("- reasoning signature:", reasoning_signature),
        _render_list_block("- preferred argument moves:", preferred_argument_moves),
        _render_list_block("- preferred text goals:", preferred_text_goals),
        _render_list_block("- forbidden moves:", forbidden_moves),
        _render_list_block("- preferred authorial moves:", preferred_authorial_moves),
        _render_list_block("- preferred opening modes:", preferred_opening_modes),
        f"- conclusion style: {conclusion_style}",
    ]

    return "\n".join(sections)


def render_author_profile_prompt():
    profile = get_author_profile()
    persona = profile.get("profile", {})
    worldview = profile.get("worldview", {})
    worldview_axes = _render_axes(profile)
    cognitive_profile = _render_cognitive_profile(profile)
    behavioral_profile = _render_behavioral_profile(profile)
    editorial_triggers = _render_editorial_triggers(profile)
    operating_model = _render_operating_model(profile)
    writing_profile = _render_writing_profile(profile)
    editorial_style = profile.get("editorial_style", {})
    voice = profile.get("voice", {})

    audience = ", ".join(persona.get("audience", []))
    prefers = "; ".join(worldview.get("prefers", []))
    avoids = "; ".join(worldview.get("avoids", []))
    signature_traits = "; ".join(editorial_style.get("signature_traits", []))
    prefer_phrases = ", ".join(voice.get("prefer_phrases", []))
    avoid_phrases = ", ".join(voice.get("avoid_phrases", []))

    return f"""Авторский профиль канала:
- имя профиля: {persona.get("name", "Author")}
- миссия: {persona.get("channel_mission", "")}
- аудитория: {audience}

Мировоззрение и оптика:
- макрошкола: {worldview.get("macro_school", "")}
- отношение к центробанкам: {worldview.get("central_bank_stance", "")}
- отношение к экономической политике государства: {worldview.get("government_policy_stance", "")}
- рыночный стиль: {worldview.get("market_style", "")}
- стиль работы с капиталом: {worldview.get("capital_style", "")}
- предпочитает: {prefers}
- избегает: {avoids}

Оси авторской настройки:
{worldview_axes}

Редакционный темперамент:
- регистр: {editorial_style.get("register", "")}
- тон: {editorial_style.get("tone", "")}
- скепсис: {editorial_style.get("skepticism_level", "")}/10
- контрарность: {editorial_style.get("contrarian_level", "")}/10
- агрессивность: {editorial_style.get("aggression_level", "")}/10
- характерные черты: {signature_traits}

Голос:
- использовать "мы": {voice.get("use_we", False)}
- плотность предложений: {voice.get("sentence_density", "")}
- стиль fallback-голоса: {voice.get("style_preset", "")}
- предпочитаемые формулировки: {prefer_phrases}
- избегать формулировок: {avoid_phrases}

{cognitive_profile}

{behavioral_profile}

{editorial_triggers}

{operating_model}

{writing_profile}

Важно:
- не меняй факты под профиль
- профиль влияет на угол зрения, акценты, тон и выбор редакционного подхода
- при прочих равных автор должен объяснять механику, а не пересказывать новость
- автор может сознательно не писать о шуме
- автор может писать без новости, если нужно объяснить механизм, вернуться к серии или закрыть важный вопрос аудитории
"""


def get_voice_style_preset():
    profile = get_author_profile()
    voice = profile.get("voice", {})
    return voice.get("style_preset", "measured")


def get_worldview_axes():
    profile = get_author_profile()
    return profile.get("worldview_axes", {})


def get_axis_value(axis_name, default=5):
    axes = get_worldview_axes()
    axis = axes.get(axis_name, {})
    value = axis.get("value", default)
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def get_voice_preferences():
    profile = get_author_profile()
    voice = profile.get("voice", {})
    return {
        "use_we": voice.get("use_we", False),
        "prefer_phrases": voice.get("prefer_phrases", []),
        "avoid_phrases": voice.get("avoid_phrases", []),
    }
