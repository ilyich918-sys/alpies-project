from copy import deepcopy
from pathlib import Path
import re

import yaml

from make_author_memory import build_author_memory_context
from writing_school import get_writing_blueprint


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_AUTHOR_BUILD_PATH = PROJECT_ROOT / "config" / "authors" / "default.yaml"
REQUIRED_SECTIONS = (
    "identity",
    "worldview",
    "cognitive",
    "human",
    "professional",
    "communication",
    "writing",
    "content_system",
)


def _copy_dict(value):
    if isinstance(value, dict):
        return deepcopy(value)
    return {}


def _copy_list(value):
    if isinstance(value, list):
        return deepcopy(value)
    return []


def load_author_build(path=None):
    config_path = Path(path) if path else DEFAULT_AUTHOR_BUILD_PATH
    with config_path.open("r", encoding="utf-8") as file:
        payload = yaml.safe_load(file) or {}
    return payload


def _issue(level, path, message):
    return {
        "level": level,
        "path": path,
        "message": message,
    }


def _is_empty(value):
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, tuple, set, dict)):
        return len(value) == 0
    return False


def _get_path(payload, dotted_path, default=None):
    cursor = payload
    for part in dotted_path.split("."):
        if not isinstance(cursor, dict):
            return default
        cursor = cursor.get(part)
    return default if cursor is None else cursor


def _validate_required_fields(payload):
    issues = []
    required_paths = [
        "identity.name",
        "identity.role",
        "identity.mission",
        "identity.audience",
        "worldview.macro_school",
        "worldview.axes",
        "cognitive.archetype",
        "cognitive.reasoning_core.primary_mode",
        "human.behavioral_profile",
        "professional.core_beats",
        "professional.editorial_triggers",
        "communication.editorial_style",
        "communication.voice",
        "writing.writing_profile",
        "content_system.serial_themes",
        "content_system.desired_daily_mix",
    ]
    for dotted_path in required_paths:
        value = _get_path(payload, dotted_path)
        if _is_empty(value):
            issues.append(_issue("error", dotted_path, "обязательное поле пустое или отсутствует"))
    return issues


def _validate_sections(payload):
    issues = []
    for section in REQUIRED_SECTIONS:
        if section not in payload:
            issues.append(_issue("error", section, "обязательная секция отсутствует"))
        elif _is_empty(payload.get(section)):
            issues.append(_issue("error", section, "секция пустая"))
    return issues


def _validate_axes(payload):
    issues = []
    axes = _get_path(payload, "worldview.axes", {})
    if not isinstance(axes, dict):
        return [_issue("error", "worldview.axes", "оси должны быть словарем")]

    for axis_name, axis_payload in axes.items():
        axis_path = f"worldview.axes.{axis_name}"
        if not isinstance(axis_payload, dict):
            issues.append(_issue("error", axis_path, "ось должна быть словарем"))
            continue

        value = axis_payload.get("value")
        try:
            numeric_value = int(value)
        except (TypeError, ValueError):
            issues.append(_issue("error", f"{axis_path}.value", "значение оси должно быть числом"))
            continue

        if not 0 <= numeric_value <= 10:
            issues.append(_issue("error", f"{axis_path}.value", "значение оси должно быть в диапазоне 0..10"))

        for key in ("low_label", "high_label", "interpretation"):
            if _is_empty(axis_payload.get(key)):
                issues.append(_issue("warning", f"{axis_path}.{key}", "желательно заполнить описание оси"))

    return issues


def _validate_conflicts(payload):
    issues = []
    voice = _get_path(payload, "communication.voice", {})
    preferred_phrases = voice.get("prefer_phrases") or []
    use_we = bool(voice.get("use_we", False))
    if not use_we and any(
        re.search(r"(^|\W)мы($|\W)", str(phrase).lower()) for phrase in preferred_phrases
    ):
        issues.append(
            _issue(
                "warning",
                "communication.voice",
                'use_we=false конфликтует с preferred phrases, где используется "мы"',
            )
        )

    editorial_style = _get_path(payload, "communication.editorial_style", {})
    writing_profile = _get_path(payload, "writing.writing_profile", {})
    aggression = editorial_style.get("aggression_level", 0)
    try:
        aggression_value = int(aggression)
    except (TypeError, ValueError):
        aggression_value = 0

    author_presence = str(writing_profile.get("author_presence", ""))
    if aggression_value >= 8 and "not_overbearing" in author_presence:
        issues.append(
            _issue(
                "warning",
                "communication.editorial_style.aggression_level",
                "высокая агрессивность может конфликтовать с restrained/clear_but_not_overbearing author_presence",
            )
        )

    daily_mix = _get_path(payload, "content_system.desired_daily_mix", {})
    if isinstance(daily_mix, dict) and daily_mix:
        try:
            total = sum(float(value) for value in daily_mix.values())
        except (TypeError, ValueError):
            issues.append(_issue("error", "content_system.desired_daily_mix", "доли daily mix должны быть числами"))
        else:
            if abs(total - 1.0) > 0.05:
                issues.append(
                    _issue(
                        "warning",
                        "content_system.desired_daily_mix",
                        f"сумма desired_daily_mix равна {total:.2f}, ожидается около 1.0",
                    )
                )

    return issues


def validate_author_build(payload):
    issues = []
    issues.extend(_validate_sections(payload))
    issues.extend(_validate_required_fields(payload))
    issues.extend(_validate_axes(payload))
    issues.extend(_validate_conflicts(payload))
    return issues


def map_author_build_to_author_profile(author_build):
    identity = author_build.get("identity") or {}
    worldview = author_build.get("worldview") or {}
    cognitive = author_build.get("cognitive") or {}
    human = author_build.get("human") or {}
    professional = author_build.get("professional") or {}
    communication = author_build.get("communication") or {}
    writing = author_build.get("writing") or {}
    content_system = author_build.get("content_system") or {}

    return {
        "profile": {
            "name": identity.get("name", "Author"),
            "channel_mission": identity.get("mission", ""),
            "audience": _copy_list(identity.get("audience")),
        },
        "worldview": {
            "macro_school": worldview.get("macro_school", ""),
            "central_bank_stance": worldview.get("central_bank_stance", ""),
            "government_policy_stance": worldview.get("government_policy_stance", ""),
            "market_style": worldview.get("market_style", ""),
            "capital_style": worldview.get("capital_style", ""),
            "bias_to_explain_mechanics_over_headlines": bool(
                (worldview.get("biases") or {}).get("explain_mechanics_over_headlines", False)
            ),
            "bias_to_reader_value_over_neutrality": bool(
                (worldview.get("biases") or {}).get("reader_value_over_neutrality", False)
            ),
            "prefers": _copy_list(worldview.get("prefers")),
            "avoids": _copy_list(worldview.get("avoids")),
        },
        "cognitive_profile": {
            "archetype": cognitive.get("archetype", ""),
            "identity": _copy_dict(cognitive.get("identity")),
            "reasoning_core": _copy_dict(cognitive.get("reasoning_core")),
            "economic_convictions": _copy_dict(cognitive.get("economic_convictions")),
            "interpretation_biases": _copy_list(cognitive.get("interpretation_biases")),
        },
        "behavioral_profile": _copy_dict(human.get("behavioral_profile")),
        "editorial_triggers": _copy_dict(professional.get("editorial_triggers")),
        "author_operating_model": {
            "core_beats": _copy_list(professional.get("core_beats")),
            "serial_themes": _copy_list(content_system.get("serial_themes")),
            "priority_rules": _copy_list(professional.get("priority_rules")),
            "noise_markers": _copy_list(professional.get("noise_markers")),
            "editorial_will": _copy_dict(professional.get("editorial_will")),
            "desired_daily_mix": _copy_dict(content_system.get("desired_daily_mix")),
        },
        "worldview_axes": _copy_dict(worldview.get("axes")),
        "editorial_style": _copy_dict(communication.get("editorial_style")),
        "writing_profile": _copy_dict(writing.get("writing_profile")),
        "voice": _copy_dict(communication.get("voice")),
        "operator_controls": _copy_dict(professional.get("operator_controls")),
    }


def _build_content_runtime(author_candidate_context, format_type):
    context = _copy_dict(author_candidate_context)
    memory_overlay = build_author_memory_context(context) if context else {}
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


def build_author_control_panel_from_build(
    author_build=None,
    author_candidate_context=None,
    format_type=None,
):
    author_build = author_build or load_author_build()
    profile = map_author_build_to_author_profile(author_build)
    writing_blueprint = get_writing_blueprint(format_type or "short_note")

    return {
        "identity": {
            "static": {
                "profile": _copy_dict(profile.get("profile")),
                "name": (profile.get("profile") or {}).get("name", ""),
                "channel_mission": (profile.get("profile") or {}).get("channel_mission", ""),
                "audience": _copy_list((profile.get("profile") or {}).get("audience")),
            },
            "runtime": {},
        },
        "worldview": {
            "static": {
                "worldview": _copy_dict(profile.get("worldview")),
                "worldview_axes": _copy_dict(profile.get("worldview_axes")),
                "editorial_style": _copy_dict(profile.get("editorial_style")),
            },
            "runtime": {},
        },
        "cognitive": {
            "static": {
                "cognitive_profile": _copy_dict(profile.get("cognitive_profile")),
            },
            "runtime": {},
        },
        "human": {
            "static": {
                "behavioral_profile": _copy_dict(profile.get("behavioral_profile")),
            },
            "runtime": build_author_memory_context(author_candidate_context or {}),
        },
        "professional": {
            "static": {
                "author_operating_model": _copy_dict(profile.get("author_operating_model")),
                "editorial_triggers": _copy_dict(profile.get("editorial_triggers")),
                "operator_controls": _copy_dict(profile.get("operator_controls")),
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
                "voice": _copy_dict(profile.get("voice")),
                "voice_preferences": {
                    "use_we": (profile.get("voice") or {}).get("use_we", False),
                    "prefer_phrases": _copy_list((profile.get("voice") or {}).get("prefer_phrases")),
                    "avoid_phrases": _copy_list((profile.get("voice") or {}).get("avoid_phrases")),
                },
                "editorial_style": _copy_dict(profile.get("editorial_style")),
            },
            "runtime": {
                "format_type": format_type or (author_candidate_context or {}).get("format", ""),
            },
        },
        "writing": {
            "static": {
                "writing_profile": _copy_dict(profile.get("writing_profile")),
            },
            "runtime": {
                "format_type": format_type or (author_candidate_context or {}).get("format", ""),
                "writing_blueprint": _copy_dict(writing_blueprint),
            },
        },
        "content_runtime": _build_content_runtime(author_candidate_context, format_type),
    }
