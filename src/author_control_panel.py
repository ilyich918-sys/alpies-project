from copy import deepcopy

from author_profile import (
    get_author_operating_model,
    get_author_profile,
    get_behavioral_profile,
    get_cognitive_profile,
    get_editorial_triggers,
    get_voice_preferences,
    get_worldview_axes,
    get_writing_profile,
)
from make_author_memory import build_author_memory_context
from writing_school import get_writing_blueprint


def _copy_dict(value):
    if isinstance(value, dict):
        return deepcopy(value)
    return {}


def _copy_list(value):
    if isinstance(value, list):
        return deepcopy(value)
    return []


def _clean_runtime_context(author_candidate_context):
    if not isinstance(author_candidate_context, dict):
        return {}
    return deepcopy(author_candidate_context)


def _build_memory_overlay(author_candidate_context):
    context = _clean_runtime_context(author_candidate_context)
    if not context:
        return {}

    if any(
        key in context
        for key in (
            "continuity_mode",
            "continuity_reason",
            "recent_theme_count",
            "recent_series_count",
            "recent_theme_titles",
            "recent_series_titles",
        )
    ):
        return {
            "continuity_mode": context.get("continuity_mode", ""),
            "continuity_reason": context.get("continuity_reason", ""),
            "recent_theme_count": context.get("recent_theme_count", 0),
            "recent_series_count": context.get("recent_series_count", 0),
            "recent_theme_titles": _copy_list(context.get("recent_theme_titles")),
            "recent_series_titles": _copy_list(context.get("recent_series_titles")),
        }

    return build_author_memory_context(context)


def _build_content_runtime(author_candidate_context, format_type):
    context = _clean_runtime_context(author_candidate_context)
    memory_overlay = _build_memory_overlay(context)

    return {
        "static": {},
        "runtime": {
            "format_type": format_type or context.get("format", ""),
            "source_id": context.get("source_id", ""),
            "source_name": context.get("source_name", ""),
            "scan_mode": context.get("scan_mode", ""),
            "title": context.get("title", ""),
            "decision": context.get("decision", ""),
            "format": context.get("format", ""),
            "theme": context.get("theme", ""),
            "matched_markers": _copy_list(context.get("matched_markers")),
            "series_theme": context.get("series_theme", ""),
            "post_intent": context.get("post_intent", ""),
            "reading_status": context.get("reading_status", ""),
            "factual_takeaway": context.get("factual_takeaway", ""),
            "bottom_line": context.get("bottom_line", ""),
            "draft_available": bool(context.get("draft_available", False)),
            "author_fit_score": context.get("author_fit_score", 0),
            "author_fit_band": context.get("author_fit_band", ""),
            "author_fit_reason": context.get("author_fit_reason", ""),
            "authorial_mode": context.get("authorial_mode", ""),
            **memory_overlay,
        },
    }


def build_author_control_panel(author_candidate_context=None, format_type=None):
    profile = get_author_profile()
    persona = _copy_dict(profile.get("profile"))
    worldview = _copy_dict(profile.get("worldview"))
    editorial_style = _copy_dict(profile.get("editorial_style"))
    voice = _copy_dict(profile.get("voice"))
    operator_controls = _copy_dict(profile.get("operator_controls"))

    writing_blueprint = get_writing_blueprint(format_type or "short_note")
    voice_preferences = get_voice_preferences()

    return {
        "identity": {
            "static": {
                "profile": persona,
                "name": persona.get("name", ""),
                "channel_mission": persona.get("channel_mission", ""),
                "audience": _copy_list(persona.get("audience")),
            },
            "runtime": {},
        },
        "worldview": {
            "static": {
                "worldview": worldview,
                "worldview_axes": _copy_dict(get_worldview_axes()),
                "editorial_style": editorial_style,
            },
            "runtime": {},
        },
        "cognitive": {
            "static": {
                "cognitive_profile": _copy_dict(get_cognitive_profile()),
            },
            "runtime": {},
        },
        "human": {
            "static": {
                "behavioral_profile": _copy_dict(get_behavioral_profile()),
            },
            "runtime": _build_memory_overlay(author_candidate_context),
        },
        "professional": {
            "static": {
                "author_operating_model": _copy_dict(get_author_operating_model()),
                "editorial_triggers": _copy_dict(get_editorial_triggers()),
                "operator_controls": operator_controls,
            },
            "runtime": {
                "author_fit_score": (author_candidate_context or {}).get("author_fit_score", 0),
                "author_fit_band": (author_candidate_context or {}).get("author_fit_band", ""),
                "author_fit_reason": (author_candidate_context or {}).get("author_fit_reason", ""),
                "theme": (author_candidate_context or {}).get("theme", ""),
                "series_theme": (author_candidate_context or {}).get("series_theme", ""),
                "post_intent": (author_candidate_context or {}).get("post_intent", ""),
                "decision": (author_candidate_context or {}).get("decision", ""),
            },
        },
        "communication": {
            "static": {
                "voice": voice,
                "voice_preferences": _copy_dict(voice_preferences),
                "editorial_style": editorial_style,
            },
            "runtime": {
                "format_type": format_type or (author_candidate_context or {}).get("format", ""),
            },
        },
        "writing": {
            "static": {
                "writing_profile": _copy_dict(get_writing_profile()),
            },
            "runtime": {
                "format_type": format_type or (author_candidate_context or {}).get("format", ""),
                "writing_blueprint": _copy_dict(writing_blueprint),
            },
        },
        "content_runtime": _build_content_runtime(author_candidate_context, format_type),
    }


def get_author_profile_from_panel(author_control_panel=None):
    if not isinstance(author_control_panel, dict):
        return get_author_profile()

    identity_static = (author_control_panel.get("identity") or {}).get("static") or {}
    worldview_static = (author_control_panel.get("worldview") or {}).get("static") or {}
    cognitive_static = (author_control_panel.get("cognitive") or {}).get("static") or {}
    human_static = (author_control_panel.get("human") or {}).get("static") or {}
    professional_static = (author_control_panel.get("professional") or {}).get("static") or {}
    communication_static = (author_control_panel.get("communication") or {}).get("static") or {}
    writing_static = (author_control_panel.get("writing") or {}).get("static") or {}

    profile = {
        "profile": _copy_dict(identity_static.get("profile")),
        "worldview": _copy_dict(worldview_static.get("worldview")),
        "worldview_axes": _copy_dict(worldview_static.get("worldview_axes")),
        "editorial_style": _copy_dict(
            worldview_static.get("editorial_style")
            or communication_static.get("editorial_style")
        ),
        "voice": _copy_dict(communication_static.get("voice")),
        "cognitive_profile": _copy_dict(cognitive_static.get("cognitive_profile")),
        "behavioral_profile": _copy_dict(human_static.get("behavioral_profile")),
        "editorial_triggers": _copy_dict(professional_static.get("editorial_triggers")),
        "author_operating_model": _copy_dict(
            professional_static.get("author_operating_model")
        ),
        "writing_profile": _copy_dict(writing_static.get("writing_profile")),
        "operator_controls": _copy_dict(professional_static.get("operator_controls")),
    }

    if any(profile.values()):
        return profile
    return get_author_profile()


def get_author_axis_value(author_control_panel, axis_name, default=5):
    profile = get_author_profile_from_panel(author_control_panel)
    axes = profile.get("worldview_axes") or {}
    axis = axes.get(axis_name, {})
    value = axis.get("value", default)
    try:
        return int(value)
    except (TypeError, ValueError):
        return default
