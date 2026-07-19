import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from author_profile import (
    _render_axes,
    _render_behavioral_profile,
    _render_cognitive_profile,
    _render_editorial_triggers,
    _render_operating_model,
    _render_writing_profile,
    get_author_profile,
    get_writing_profile,
    render_author_profile_prompt,
)
from writing_school import get_writing_blueprint, render_writing_school_prompt

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REAL_CODEX_HOME = Path.home() / ".codex"
RUNTIME_HOME = PROJECT_ROOT / ".codex_runtime_home"
RUNTIME_CODEX_HOME = RUNTIME_HOME / ".codex"
_editor_cache = {}
CLASSIFIER_TIMEOUT_SECONDS = 12
ANALYTICAL_TIMEOUT_SECONDS = 20
EDITOR_TIMEOUT_SECONDS = 20
POST_THESIS_TIMEOUT_SECONDS = 60
DRAFT_TIMEOUT_SECONDS = 45
TRANSPORT_PROBE_TIMEOUT_SECONDS = 8
TRANSPORT_PROBE_TTL_SECONDS = 20
RETRYABLE_TRANSPORT_ERRORS = {
    "dns/connect",
    "websocket_connect_fail",
    "websocket_stream_disconnect",
    "http_fallback_fail",
}
_transport_probe_cache = {
    "checked_at": 0.0,
    "ok": None,
    "error_type": None,
    "diagnostics": None,
}


def _read_optional_text(relative_path):
    path = PROJECT_ROOT / relative_path
    if not path.exists():
        return ""

    return path.read_text(encoding="utf-8")


def _extract_json(text):
    cleaned = text.strip()

    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("No JSON object found in Codex output")

    return json.loads(cleaned[start : end + 1])


def _ensure_runtime_codex_home():
    RUNTIME_CODEX_HOME.mkdir(parents=True, exist_ok=True)
    (RUNTIME_CODEX_HOME / "sessions").mkdir(exist_ok=True)
    (RUNTIME_CODEX_HOME / "shell_snapshots").mkdir(exist_ok=True)
    (RUNTIME_CODEX_HOME / "tmp").mkdir(exist_ok=True)

    for name in ("auth.json", "config.toml", "installation_id"):
        source = REAL_CODEX_HOME / name
        target = RUNTIME_CODEX_HOME / name
        if source.exists() and not target.exists():
            shutil.copy2(source, target)

    return RUNTIME_HOME


def _classify_transport_error(stderr_text="", timed_out=False, returncode=None):
    stderr_lower = (stderr_text or "").lower()

    if timed_out:
        return "local_timeout"
    if (
        "failed to connect to websocket" in stderr_lower
        or ("websocket" in stderr_lower and "connect" in stderr_lower)
    ):
        return "websocket_connect_fail"
    if (
        "stream disconnected before completion" in stderr_lower
        or "stream disconnected - retrying sampling request" in stderr_lower
    ):
        return "websocket_stream_disconnect"
    if (
        "falling back to http" in stderr_lower
        and "error sending request for url" in stderr_lower
    ):
        return "http_fallback_fail"
    if (
        "failed to lookup address information" in stderr_lower
        or "dns error" in stderr_lower
        or "could not resolve host" in stderr_lower
        or "connecterror" in stderr_lower
    ):
        return "dns/connect"
    if (
        "unauthorized" in stderr_lower
        or "authentication" in stderr_lower
        or "invalid api key" in stderr_lower
    ):
        return "auth"
    if "tls" in stderr_lower or "ssl" in stderr_lower or "certificate" in stderr_lower:
        return "tls"
    if (
        "429" in stderr_lower
        or "rate limit" in stderr_lower
        or "too many requests" in stderr_lower
    ):
        return "rate_limit"
    if "504" in stderr_lower or "gateway timeout" in stderr_lower or "upstream timeout" in stderr_lower:
        return "upstream_timeout"
    if any(code in stderr_lower for code in (" 500 ", " 502 ", " 503 ", "internal server error", "bad gateway", "service unavailable")):
        return "http_5xx"
    if any(code in stderr_lower for code in (" 400 ", " 401 ", " 403 ", " 404 ", "client error")):
        return "http_4xx"
    if returncode not in (None, 0):
        return "subprocess_nonzero_exit"
    return None


def _build_codex_command(prompt, output_path):
    return [
        "codex",
        "exec",
        "--ephemeral",
        "--skip-git-repo-check",
        "--sandbox",
        "read-only",
        "--color",
        "never",
        "-C",
        str(PROJECT_ROOT),
        "-o",
        str(output_path),
        prompt,
    ]


def _run_codex_exec_once(prompt, timeout_seconds):
    output_path = None
    runtime_home = _ensure_runtime_codex_home()
    env = os.environ.copy()
    env["HOME"] = str(runtime_home)
    diagnostics = {
        "exit_code": None,
        "stdout": "",
        "stderr": "",
        "stdout_len": 0,
        "stderr_len": 0,
        "raw_response": "",
        "raw_response_len": 0,
        "raw_response_received": False,
        "timed_out": False,
        "wall_time_seconds": 0.0,
        "completed": False,
        "transport_error_type": None,
    }

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".txt",
            delete=False,
            dir="/tmp",
        ) as temp_file:
            output_path = Path(temp_file.name)
        command = _build_codex_command(prompt, output_path)
        started = time.monotonic()
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout_seconds,
            env=env,
        )
        diagnostics["wall_time_seconds"] = time.monotonic() - started
        diagnostics["completed"] = True
        diagnostics["exit_code"] = completed.returncode
        diagnostics["stdout"] = completed.stdout or ""
        diagnostics["stderr"] = completed.stderr or ""
        diagnostics["stdout_len"] = len(diagnostics["stdout"])
        diagnostics["stderr_len"] = len(diagnostics["stderr"])

        if output_path.exists():
            raw = output_path.read_text(encoding="utf-8")
            diagnostics["raw_response"] = raw
            diagnostics["raw_response_len"] = len(raw)
            diagnostics["raw_response_received"] = bool(raw.strip())

        if completed.returncode != 0:
            diagnostics["transport_error_type"] = _classify_transport_error(
                diagnostics["stderr"],
                timed_out=False,
                returncode=completed.returncode,
            )
        return diagnostics
    except subprocess.TimeoutExpired as exc:
        diagnostics["timed_out"] = True
        diagnostics["wall_time_seconds"] = timeout_seconds
        diagnostics["stdout"] = exc.stdout if isinstance(exc.stdout, str) else ""
        diagnostics["stderr"] = exc.stderr if isinstance(exc.stderr, str) else ""
        diagnostics["stdout_len"] = len(diagnostics["stdout"])
        diagnostics["stderr_len"] = len(diagnostics["stderr"])
        diagnostics["transport_error_type"] = _classify_transport_error(
            diagnostics["stderr"],
            timed_out=True,
        )
        if output_path and output_path.exists():
            raw = output_path.read_text(encoding="utf-8")
            diagnostics["raw_response"] = raw
            diagnostics["raw_response_len"] = len(raw)
            diagnostics["raw_response_received"] = bool(raw.strip())
        return diagnostics
    except FileNotFoundError as exc:
        diagnostics["exception_type"] = type(exc).__name__
        diagnostics["exception_message"] = str(exc)
        diagnostics["transport_error_type"] = "subprocess_nonzero_exit"
        return diagnostics
    finally:
        if output_path and output_path.exists():
            output_path.unlink(missing_ok=True)


def _run_transport_probe():
    now = time.monotonic()
    last_checked = _transport_probe_cache.get("checked_at", 0.0)
    if now - last_checked < TRANSPORT_PROBE_TTL_SECONDS and _transport_probe_cache.get("diagnostics") is not None:
        return _transport_probe_cache["diagnostics"]

    probe_prompt = 'Верни только JSON {"ok": true}'
    diagnostics = _run_codex_exec_once(
        probe_prompt,
        timeout_seconds=TRANSPORT_PROBE_TIMEOUT_SECONDS,
    )
    ok = diagnostics.get("exit_code") == 0 and diagnostics.get("raw_response_received")
    _transport_probe_cache.update(
        {
            "checked_at": now,
            "ok": ok,
            "error_type": diagnostics.get("transport_error_type"),
            "diagnostics": diagnostics,
        }
    )
    return diagnostics


def _run_codex_json_with_diagnostics(
    prompt,
    timeout_seconds=EDITOR_TIMEOUT_SECONDS,
    enable_preflight=False,
    max_attempts=3,
):
    diagnostics = {
        "prompt_chars": len(prompt or ""),
        "prompt_lines": len((prompt or "").splitlines()),
        "raw_response_received": False,
        "raw_response": "",
        "raw_response_len": 0,
        "json_parse_success": False,
        "parse_error": None,
        "exception_type": None,
        "exception_message": None,
        "timed_out": False,
        "exit_code": None,
        "transport_error_type": None,
        "retry_count": 0,
        "attempts": [],
        "wall_time_seconds": 0.0,
        "completed": False,
        "preflight_checked": False,
        "preflight_ok": None,
        "preflight_error_type": None,
    }

    if enable_preflight:
        probe = _run_transport_probe()
        probe_error = probe.get("transport_error_type")
        probe_ok = probe.get("exit_code") == 0 and probe.get("raw_response_received")
        diagnostics["preflight_checked"] = True
        diagnostics["preflight_ok"] = probe_ok
        diagnostics["preflight_error_type"] = probe_error
        if not probe_ok and probe_error in RETRYABLE_TRANSPORT_ERRORS:
            diagnostics["transport_error_type"] = probe_error
            diagnostics["exception_type"] = "TransportPreflightFailed"
            diagnostics["exception_message"] = probe.get("stderr", "")[:500]
            diagnostics["attempts"].append(
                {
                    "attempt": 0,
                    "error_type": probe_error,
                    "wall_time_seconds": probe.get("wall_time_seconds", 0.0),
                    "completed": probe.get("completed", False),
                    "timed_out": probe.get("timed_out", False),
                    "exit_code": probe.get("exit_code"),
                    "raw_response_len": probe.get("raw_response_len", 0),
                }
            )
            return None, diagnostics

    started = time.monotonic()
    backoff_seconds = 0.5
    for attempt in range(1, max_attempts + 1):
        attempt_diag = _run_codex_exec_once(prompt, timeout_seconds=timeout_seconds)
        diagnostics["attempts"].append(
            {
                "attempt": attempt,
                "error_type": attempt_diag.get("transport_error_type"),
                "wall_time_seconds": attempt_diag.get("wall_time_seconds", 0.0),
                "completed": attempt_diag.get("completed", False),
                "timed_out": attempt_diag.get("timed_out", False),
                "exit_code": attempt_diag.get("exit_code"),
                "raw_response_len": attempt_diag.get("raw_response_len", 0),
            }
        )
        diagnostics["raw_response"] = attempt_diag.get("raw_response", "")
        diagnostics["raw_response_len"] = attempt_diag.get("raw_response_len", 0)
        diagnostics["raw_response_received"] = attempt_diag.get("raw_response_received", False)
        diagnostics["timed_out"] = attempt_diag.get("timed_out", False)
        diagnostics["exit_code"] = attempt_diag.get("exit_code")
        diagnostics["transport_error_type"] = attempt_diag.get("transport_error_type")
        diagnostics["completed"] = attempt_diag.get("completed", False)
        diagnostics["wall_time_seconds"] = time.monotonic() - started

        if attempt_diag.get("stderr"):
            diagnostics["stderr"] = attempt_diag.get("stderr")
            diagnostics["stderr_len"] = attempt_diag.get("stderr_len", 0)
        if attempt_diag.get("stdout"):
            diagnostics["stdout"] = attempt_diag.get("stdout")
            diagnostics["stdout_len"] = attempt_diag.get("stdout_len", 0)

        if attempt_diag.get("exit_code") == 0:
            response_text = (attempt_diag.get("raw_response") or "").strip()
            if not response_text:
                diagnostics["exception_type"] = "EmptyResponse"
                diagnostics["exception_message"] = "codex returned empty response text"
                return None, diagnostics
            try:
                parsed = _extract_json(response_text)
                diagnostics["json_parse_success"] = True
                diagnostics["retry_count"] = attempt - 1
                return parsed, diagnostics
            except (json.JSONDecodeError, ValueError) as exc:
                diagnostics["exception_type"] = type(exc).__name__
                diagnostics["exception_message"] = str(exc)
                diagnostics["parse_error"] = f"{type(exc).__name__}: {exc}"
                return None, diagnostics

        diagnostics["exception_type"] = "CodexExecFailed"
        diagnostics["exception_message"] = attempt_diag.get("stderr", "")[:1000]
        if diagnostics["transport_error_type"] in RETRYABLE_TRANSPORT_ERRORS and attempt < max_attempts:
            time.sleep(backoff_seconds)
            backoff_seconds *= 2
            continue

        diagnostics["retry_count"] = attempt - 1
        return None, diagnostics

    diagnostics["retry_count"] = max_attempts - 1
    return None, diagnostics


def run_codex_json(prompt, timeout_seconds=EDITOR_TIMEOUT_SECONDS):
    parsed, _diagnostics = _run_codex_json_with_diagnostics(
        prompt,
        timeout_seconds=timeout_seconds,
    )
    return parsed


def classify_item_with_codex(item):
    prompt = f"""Ты работаешь как классификатор новостного пайплайна для финансового Telegram-канала.

Задача: по одному item определить content_type.

Допустимые значения:
- event
- weak_event
- reference

Правила:
- event: явное событие, решение, изменение, публикация важного результата
- weak_event: рыночный сигнал, статистика, выпуск данных, обзор или публикация, которая может быть важна, но еще требует интерпретации
- reference: справочная, служебная, архивная, навигационная или не-новостная страница

Верни только JSON:
{{
  "content_type": "event|weak_event|reference"
}}

Item:
{json.dumps(item, ensure_ascii=False, indent=2)}
"""

    result = run_codex_json(prompt, timeout_seconds=CLASSIFIER_TIMEOUT_SECONDS)
    if not result:
        return None

    content_type = result.get("content_type")
    if content_type in {"event", "weak_event", "reference"}:
        return content_type

    return None


def build_analytical_brief_with_codex(factual_brief):
    author_profile_prompt = render_author_profile_prompt()
    writing_school_prompt = render_writing_school_prompt("short_note")
    prompt = f"""Ты помогаешь готовить краткий analytical brief для финансового Telegram-канала.

Нужно по factual_brief вернуть только JSON со структурой:
{{
  "event": "...",
  "context": "...",
  "mechanics": "...",
  "watchpoints": "..."
}}

Требования:
- писать сразу на русском
- коротко и по делу
- без RSS-стиля
- без перевода
- ничего не придумывать сверх того, что разумно следует из brief
- если сигнал слабый, формулировки должны быть осторожными, но не пустыми
- brief должен быть не новостным, а рыночным
- context должен отвечать на вопрос: почему это вообще может быть важно для рынка
- mechanics должен прямо называть канал влияния: ставки, доходности, рубль, нефть, ликвидность, банки, бюджет, долговой рынок, акции или экспортные потоки
- если событие связано с нефтью, валютой, ставками, ипотекой, банками, Минфином, ЦБ, санкциями или внешней торговлей, не ограничивайся общими словами вроде "может повлиять на рынок"
- если в событии есть понятный рыночный канал, опиши его прямо и предметно
- watchpoints должны быть конкретными: какие данные, сигналы, активы или решения нужно отслеживать дальше

Правила по полям:
- event: короткая живая формулировка самого события, без канцелярита
- context: 1-2 предложения, почему тема сейчас попадает в поле зрения рынка
- mechanics: 1-2 предложения, как именно это может передаваться в рынки или ожидания
- watchpoints: конкретный список того, за чем смотреть дальше

Особое правило:
- если factual_brief уже выглядит как рыночное событие или слабый, но осмысленный рыночный сигнал, не превращай его в пустой "сигнал ради сигнала"
- если в factual_brief есть rss_summary или source_excerpt, опирайся на них как на содержание материала, а не только на заголовок
- не игнорируй конкретные детали, цифры и формулировки из source_excerpt, если они есть
- если есть material_highlights, считай их самыми важными опорными фрагментами из материала
- если есть key_facts и factual_anchor, используй их как краткую фактическую основу сюжета
- если есть numeric_signals, учитывай их в context, mechanics или watchpoints как конкретные цифры и масштабы

Авторский профиль:
{author_profile_prompt}

Школа письма:
{writing_school_prompt}

Factual brief:
{json.dumps(factual_brief, ensure_ascii=False, indent=2)}
"""

    result = run_codex_json(prompt, timeout_seconds=ANALYTICAL_TIMEOUT_SECONDS)
    if not result:
        return None

    required_fields = {"event", "context", "mechanics", "watchpoints"}
    if not required_fields.issubset(result):
        return None

    return {
        "event": str(result.get("event", "")).strip(),
        "context": str(result.get("context", "")).strip(),
        "mechanics": str(result.get("mechanics", "")).strip(),
        "watchpoints": str(result.get("watchpoints", "")).strip(),
    }


def run_codex_editor(analytical_brief, factual_brief=None):
    author_profile_prompt = render_author_profile_prompt()
    writing_school_prompt = render_writing_school_prompt(
        analytical_brief.get("recommended_format", "short_note")
    )
    editorial_rules = _read_optional_text("config/editorial_rules.yaml")
    cache_key = json.dumps(
        {
            "analytical_brief": analytical_brief,
            "factual_brief": factual_brief or {},
            "editorial_rules": editorial_rules,
            "author_profile": author_profile_prompt,
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    if cache_key in _editor_cache:
        return _editor_cache[cache_key]

    prompt = f"""Ты работаешь как редактор и автор для финансового Telegram-канала.

Твоя задача:
1. решить, что делать с материалом
2. если материал достоин публикации, написать короткий русский draft

Верни только JSON:
{{
  "decision": "publish|watchlist|skip",
  "reason": "...",
  "draft": "..."
}}

Правила:
- если аналитики достаточно и есть понятная рыночная механика: publish
- если тема потенциально важная, но пока слишком сырая или не до конца ясная: watchlist
- если это не событие или нет ценности для читателя: skip
- если decision не publish, draft можно вернуть пустой строкой
- писать сразу на русском
- не писать как RSS
- не писать как перевод
- текст должен звучать как живой короткий Telegram draft
- если в mechanics уже есть конкретный канал влияния на нефть, валюту, ставки, ипотеку, банки, бюджет, ликвидность, облигации или экспортные потоки, это сильный аргумент в пользу publish
- не отправляй в watchlist только из общей осторожности, если тема уже выглядит рыночно значимой и у нее есть понятный канал передачи в активы или ожидания
- watchlist выбирай в основном тогда, когда сигнал реально сырой, слишком общий или пока неясно, как он передается в рынок
- если есть factual_brief, опирайся на него при написании draft: сначала коротко зафиксируй, что именно произошло по материалу, а уже потом переходи к рыночному смыслу
- если в factual_brief есть factual_anchor, key_facts или numeric_signals, используй их как опору для первых 1-2 фраз draft

Редакционные правила проекта:
{editorial_rules}

Авторский профиль:
{author_profile_prompt}

Школа письма:
{writing_school_prompt}

Analytical brief:
{json.dumps(analytical_brief, ensure_ascii=False, indent=2)}

Factual brief:
{json.dumps(factual_brief or {}, ensure_ascii=False, indent=2)}
"""

    result = run_codex_json(prompt, timeout_seconds=EDITOR_TIMEOUT_SECONDS)
    if not result:
        return None

    decision = result.get("decision")
    reason = str(result.get("reason", "")).strip()
    draft = str(result.get("draft", "")).strip()

    if decision not in {"publish", "watchlist", "skip"}:
        return None

    parsed = {
        "decision": decision,
        "reason": reason or "codex editor decision",
        "draft": draft,
        "source": "codex",
    }
    _editor_cache[cache_key] = parsed
    return parsed


def _slim_post_thesis_factual_brief(factual_brief):
    factual_brief = factual_brief or {}
    material_digest = factual_brief.get("material_digest") or {}
    core = material_digest.get("core") or {}
    optional_blocks = material_digest.get("optional_blocks") or {}

    return {
        "title": factual_brief.get("title", ""),
        "source_name": factual_brief.get("source_name", ""),
        "reading_status": factual_brief.get("reading_status", ""),
        "content_type": factual_brief.get("content_type", ""),
        "factual_anchor": factual_brief.get("factual_anchor", ""),
        "factual_takeaway": factual_brief.get("factual_takeaway", ""),
        "key_facts": (factual_brief.get("key_facts") or [])[:3],
        "numeric_signals": (factual_brief.get("numeric_signals") or [])[:3],
        "material_highlights": (factual_brief.get("material_highlights") or [])[:3],
        "material_digest": {
            "summary": material_digest.get("summary", ""),
            "source_density": material_digest.get("source_density", ""),
            "main_points": (material_digest.get("main_points") or core.get("main_points") or [])[:3],
            "key_numbers": (material_digest.get("key_numbers") or core.get("key_numbers") or [])[:3],
            "base_scenario": material_digest.get("base_scenario", ""),
            "risk_scenario": material_digest.get("risk_scenario", ""),
            "evidence_points": (material_digest.get("evidence_points") or [])[:3],
            "market_channels": (material_digest.get("market_channels") or core.get("market_channels") or [])[:5],
            "reader_value": material_digest.get("reader_value", "") or optional_blocks.get("reader_value", ""),
        },
    }


def _acp_section_payload(author_control_panel, section_name, bucket_name="static"):
    if not isinstance(author_control_panel, dict):
        return {}

    section = author_control_panel.get(section_name) or {}
    payload = section.get(bucket_name) or {}
    if isinstance(payload, dict):
        return payload
    return {}


def _build_profile_like_from_acp(author_control_panel):
    if not isinstance(author_control_panel, dict):
        return {}

    identity_static = _acp_section_payload(author_control_panel, "identity", "static")
    worldview_static = _acp_section_payload(author_control_panel, "worldview", "static")
    cognitive_static = _acp_section_payload(author_control_panel, "cognitive", "static")
    human_static = _acp_section_payload(author_control_panel, "human", "static")
    professional_static = _acp_section_payload(author_control_panel, "professional", "static")
    communication_static = _acp_section_payload(author_control_panel, "communication", "static")
    writing_static = _acp_section_payload(author_control_panel, "writing", "static")

    if not any(
        (
            identity_static,
            worldview_static,
            cognitive_static,
            human_static,
            professional_static,
            communication_static,
            writing_static,
        )
    ):
        return {}

    return {
        "profile": identity_static.get("profile", {}),
        "worldview": worldview_static.get("worldview", {}),
        "worldview_axes": worldview_static.get("worldview_axes", {}),
        "editorial_style": (
            worldview_static.get("editorial_style")
            or communication_static.get("editorial_style")
            or {}
        ),
        "voice": communication_static.get("voice", {}),
        "cognitive_profile": cognitive_static.get("cognitive_profile", {}),
        "behavioral_profile": human_static.get("behavioral_profile", {}),
        "editorial_triggers": professional_static.get("editorial_triggers", {}),
        "author_operating_model": professional_static.get("author_operating_model", {}),
        "writing_profile": writing_static.get("writing_profile", {}),
        "operator_controls": professional_static.get("operator_controls", {}),
    }


def _build_author_candidate_context_from_acp(author_control_panel):
    if not isinstance(author_control_panel, dict):
        return {}

    professional_runtime = _acp_section_payload(author_control_panel, "professional", "runtime")
    content_runtime = _acp_section_payload(author_control_panel, "content_runtime", "runtime")
    human_runtime = _acp_section_payload(author_control_panel, "human", "runtime")
    communication_runtime = _acp_section_payload(author_control_panel, "communication", "runtime")
    writing_runtime = _acp_section_payload(author_control_panel, "writing", "runtime")

    return {
        "author_fit_score": professional_runtime.get("author_fit_score", 0),
        "author_fit_band": professional_runtime.get("author_fit_band", ""),
        "author_fit_reason": professional_runtime.get("author_fit_reason", ""),
        "theme": professional_runtime.get("theme", ""),
        "series_theme": professional_runtime.get("series_theme", ""),
        "post_intent": professional_runtime.get("post_intent", ""),
        "decision": professional_runtime.get("decision", ""),
        "format": content_runtime.get("format", communication_runtime.get("format_type", "")),
        "reading_status": content_runtime.get("reading_status", ""),
        "factual_takeaway": content_runtime.get("factual_takeaway", ""),
        "bottom_line": content_runtime.get("bottom_line", ""),
        "draft_available": content_runtime.get("draft_available", False),
        "source_id": content_runtime.get("source_id", ""),
        "source_name": content_runtime.get("source_name", ""),
        "scan_mode": content_runtime.get("scan_mode", ""),
        "title": content_runtime.get("title", ""),
        "matched_markers": content_runtime.get("matched_markers", []),
        "authorial_mode": content_runtime.get("authorial_mode", ""),
        "continuity_mode": human_runtime.get("continuity_mode", ""),
        "continuity_reason": human_runtime.get("continuity_reason", ""),
        "recent_theme_count": human_runtime.get("recent_theme_count", 0),
        "recent_series_count": human_runtime.get("recent_series_count", 0),
        "recent_theme_titles": human_runtime.get("recent_theme_titles", []),
        "recent_series_titles": human_runtime.get("recent_series_titles", []),
        "format_type": writing_runtime.get("format_type", ""),
    }


def _render_author_profile_prompt_from_acp(author_control_panel):
    profile = _build_profile_like_from_acp(author_control_panel)
    if not profile:
        return render_author_profile_prompt()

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


def _render_author_profile_prompt_slim(author_control_panel=None):
    profile = _build_profile_like_from_acp(author_control_panel) or get_author_profile()
    persona = profile.get("profile", {})
    worldview = profile.get("worldview", {})
    editorial_style = profile.get("editorial_style", {})
    voice = profile.get("voice", {})
    writing_profile = profile.get("writing_profile", {}) or get_writing_profile()
    operating_model = profile.get("author_operating_model", {})

    audience = ", ".join(persona.get("audience", [])[:5])
    core_beats = ", ".join((operating_model.get("core_beats") or [])[:6])
    serial_titles = "; ".join(
        [theme.get("title", "") for theme in (operating_model.get("serial_themes") or [])[:3]]
    )
    preferred_moves = "; ".join((writing_profile.get("preferred_authorial_moves") or [])[:4])
    forbidden_moves = "; ".join((writing_profile.get("forbidden_moves") or [])[:4])
    prefer_phrases = ", ".join((voice.get("prefer_phrases") or [])[:5])
    avoid_phrases = ", ".join((voice.get("avoid_phrases") or [])[:5])

    return f"""Авторский профиль канала:
- имя профиля: {persona.get("name", "Author")}
- миссия: {persona.get("channel_mission", "")}
- аудитория: {audience}
- макрошкола: {worldview.get("macro_school", "")}
- рыночный стиль: {worldview.get("market_style", "")}
- регистр: {editorial_style.get("register", "")}
- тон: {editorial_style.get("tone", "")}
- core beats: {core_beats}
- serial themes: {serial_titles}
- authorial moves: {preferred_moves}
- forbidden moves: {forbidden_moves}
- prefer phrases: {prefer_phrases}
- avoid phrases: {avoid_phrases}
"""


def _render_writing_school_prompt_slim(format_type):
    blueprint = get_writing_blueprint(format_type)
    writing_profile = get_writing_profile()
    must_do = "; ".join((blueprint.get("must_do") or [])[:3])
    must_avoid = "; ".join((blueprint.get("must_avoid") or [])[:3])
    reasoning_signature = "; ".join((writing_profile.get("reasoning_signature") or [])[:3])
    preferred_argument_moves = "; ".join(
        (writing_profile.get("preferred_argument_moves") or [])[:3]
    )

    return f"""Школа письма:
- формат: {format_type}
- задача текста: {blueprint.get("goal", "")}
- режим открытия: {blueprint.get("opening_mode", "")}
- обязательно делать: {must_do}
- обязательно избегать: {must_avoid}
- reasoning signature: {reasoning_signature}
- preferred argument moves: {preferred_argument_moves}
- писать по-русски, предметно и без пересказа заголовка
"""


def _build_post_thesis_prompt(
    factual_brief,
    analytical_brief,
    economic_reasoning_brief,
    author_candidate_context,
    author_control_panel=None,
    format_type="short_note",
    prompt_mode="slim",
):
    author_context_payload = (
        _build_author_candidate_context_from_acp(author_control_panel)
        if author_control_panel
        else (author_candidate_context or {})
    )

    if prompt_mode == "full":
        author_profile_prompt = (
            _render_author_profile_prompt_from_acp(author_control_panel)
            if author_control_panel
            else render_author_profile_prompt()
        )
        writing_school_prompt = render_writing_school_prompt(format_type or "short_note")
        factual_payload = factual_brief or {}
    else:
        author_profile_prompt = _render_author_profile_prompt_slim(author_control_panel)
        writing_school_prompt = _render_writing_school_prompt_slim(format_type or "short_note")
        factual_payload = _slim_post_thesis_factual_brief(factual_brief)

    block_sizes = {
        "factual_json": len(json.dumps(factual_payload or {}, ensure_ascii=False, indent=2)),
        "author_profile": len(author_profile_prompt),
        "writing_school": len(writing_school_prompt),
        "economic_json": len(json.dumps(economic_reasoning_brief or {}, ensure_ascii=False, indent=2)),
        "analytical_json": len(json.dumps(analytical_brief or {}, ensure_ascii=False, indent=2)),
        "author_context_json": len(json.dumps(author_context_payload, ensure_ascii=False, indent=2)),
    }

    prompt = f"""Ты работаешь как автор-композитор для финансового Telegram-канала.

Твоя задача: не пересказать анализ, а выбрать авторский замысел поста.

Верни только JSON ровно такой структуры:
{{
  "core_thesis": "",
  "author_angle": "",
  "why_now": "",
  "opening_move": "direct_thesis|contrast|signal_first|fact_then_turn",
  "must_include": [],
  "what_to_leave_out": [],
  "tone_mode": "",
  "post_shape": "",
  "source": "llm"
}}

Правила:
- писать только по-русски
- не вставлять английские фразы, кроме неизбежных тикеров или общеупотребимых аббревиатур вроде FOMC, CPI, Brent, WTI
- это не еще один analytical brief
- core_thesis: одна главная мысль поста, 1-2 предложения максимум
- author_angle: под каким углом автор читает тему, а не пересказ события
- why_now: почему эта тема заслуживает поста именно сейчас
- opening_move: выбрать только одно значение из schema
- must_include: 2-4 конкретные опоры, без длинных списков
- what_to_leave_out: 2-4 вещи, которые не надо тащить в пост
- tone_mode: короткий режим вроде firm_explainer / restrained / compact_signal
- post_shape: короткая композиционная формула вроде thesis -> support -> implication -> close
- не дублировать одно и то же поле разными словами
- не возвращать пустые обязательные поля

Авторский профиль:
{author_profile_prompt}

Школа письма:
{writing_school_prompt}

Format:
{format_type}

Factual brief:
{json.dumps(factual_payload or {}, ensure_ascii=False, indent=2)}

Analytical brief:
{json.dumps(analytical_brief or {}, ensure_ascii=False, indent=2)}

Economic reasoning brief:
{json.dumps(economic_reasoning_brief or {}, ensure_ascii=False, indent=2)}

Author candidate context:
{json.dumps(author_context_payload, ensure_ascii=False, indent=2)}
"""
    return prompt, block_sizes


def _parse_post_thesis_payload(result):
    if not result:
        return None, "empty_response"

    required_fields = {
        "core_thesis",
        "author_angle",
        "why_now",
        "opening_move",
        "must_include",
        "what_to_leave_out",
        "tone_mode",
        "post_shape",
        "source",
    }
    if not required_fields.issubset(result):
        missing = sorted(required_fields - set(result.keys()))
        return None, f"schema_mismatch: missing {missing}"

    opening_move = str(result.get("opening_move", "")).strip()
    if opening_move not in {"direct_thesis", "contrast", "signal_first", "fact_then_turn"}:
        return None, f"schema_mismatch: bad opening_move={opening_move!r}"

    must_include = result.get("must_include")
    what_to_leave_out = result.get("what_to_leave_out")
    if not isinstance(must_include, list) or not isinstance(what_to_leave_out, list):
        return None, "schema_mismatch: list fields invalid"

    parsed = {
        "core_thesis": str(result.get("core_thesis", "")).strip(),
        "author_angle": str(result.get("author_angle", "")).strip(),
        "why_now": str(result.get("why_now", "")).strip(),
        "opening_move": opening_move,
        "must_include": [str(item).strip() for item in must_include if str(item).strip()],
        "what_to_leave_out": [
            str(item).strip() for item in what_to_leave_out if str(item).strip()
        ],
        "tone_mode": str(result.get("tone_mode", "")).strip(),
        "post_shape": str(result.get("post_shape", "")).strip(),
        "source": "llm",
    }
    return parsed, "success"


def _print_post_thesis_debug(title, diagnostics):
    block_sizes = diagnostics.get("block_sizes", {})
    print(
        f"thesis llm: {title[:80]} | prompt={diagnostics.get('prompt_chars', 0)} chars / "
        f"{diagnostics.get('prompt_lines', 0)} lines"
    )
    print(
        "  blocks: "
        f"factual={block_sizes.get('factual_json', 0)} "
        f"author_profile={block_sizes.get('author_profile', 0)} "
        f"writing_school={block_sizes.get('writing_school', 0)} "
        f"economic={block_sizes.get('economic_json', 0)}"
    )
    print(
        "  llm: "
        f"started=yes raw={'yes' if diagnostics.get('raw_response_received') else 'no'} "
        f"parse={'ok' if diagnostics.get('json_parse_success') else 'fail'} "
        f"schema={'ok' if diagnostics.get('schema_validation_success') else 'fail'} "
        f"quality={'ok' if diagnostics.get('quality_validation_success') else 'fail'} "
        f"latency={diagnostics.get('latency_seconds', 0):.1f}s "
        f"result={diagnostics.get('final_result', '')}"
    )


def diagnose_post_thesis_with_llm(
    factual_brief,
    analytical_brief,
    economic_reasoning_brief,
    author_candidate_context,
    author_control_panel=None,
    format_type="short_note",
    prompt_mode="slim",
    timeout_seconds=POST_THESIS_TIMEOUT_SECONDS,
):
    prompt, block_sizes = _build_post_thesis_prompt(
        factual_brief=factual_brief,
        analytical_brief=analytical_brief,
        economic_reasoning_brief=economic_reasoning_brief,
        author_candidate_context=author_candidate_context,
        author_control_panel=author_control_panel,
        format_type=format_type,
        prompt_mode=prompt_mode,
    )
    started = time.monotonic()
    result, runner_diag = _run_codex_json_with_diagnostics(
        prompt,
        timeout_seconds=timeout_seconds,
        enable_preflight=True,
    )
    latency = time.monotonic() - started

    parsed = None
    final_result = "success"
    schema_validation_success = False
    quality_validation_success = False
    final_reason = ""

    if runner_diag.get("timed_out"):
        final_result = "timeout"
        final_reason = "timeout"
    elif runner_diag.get("transport_error_type"):
        final_result = "transport_error"
        final_reason = runner_diag.get("transport_error_type")
    elif not runner_diag.get("raw_response_received"):
        final_result = "empty_response"
        final_reason = "empty_response"
    elif not runner_diag.get("json_parse_success"):
        final_result = "invalid_json"
        final_reason = runner_diag.get("parse_error") or "invalid_json"
    else:
        parsed, parse_reason = _parse_post_thesis_payload(result)
        schema_validation_success = parsed is not None
        if parsed is None:
            final_result = "schema_fail"
            final_reason = parse_reason
        else:
            quality_validation_success = True
            final_reason = "success"

    diagnostics = {
        **runner_diag,
        "prompt_mode": prompt_mode,
        "timeout_seconds": timeout_seconds,
        "block_sizes": block_sizes,
        "latency_seconds": latency,
        "schema_validation_success": schema_validation_success,
        "quality_validation_success": quality_validation_success,
        "final_result": final_result,
        "final_reason": final_reason,
        "parsed": parsed,
    }
    return diagnostics


def build_post_thesis_with_llm(
    factual_brief,
    analytical_brief,
    economic_reasoning_brief,
    author_candidate_context,
    author_control_panel=None,
    format_type="short_note",
    prompt_mode="slim",
):
    diagnostics = diagnose_post_thesis_with_llm(
        factual_brief=factual_brief,
        analytical_brief=analytical_brief,
        economic_reasoning_brief=economic_reasoning_brief,
        author_candidate_context=author_candidate_context,
        author_control_panel=author_control_panel,
        format_type=format_type,
        prompt_mode=prompt_mode,
        timeout_seconds=POST_THESIS_TIMEOUT_SECONDS,
    )
    _print_post_thesis_debug(
        (factual_brief or {}).get("title", ""),
        diagnostics,
    )
    return diagnostics.get("parsed")


def build_draft_with_llm(
    format_type,
    post_thesis,
    factual_brief=None,
    analytical_brief=None,
    economic_reasoning_brief=None,
    author_control_panel=None,
    prompt_mode="slim",
):
    diagnostics = diagnose_draft_with_llm(
        format_type=format_type,
        post_thesis=post_thesis,
        factual_brief=factual_brief,
        analytical_brief=analytical_brief,
        economic_reasoning_brief=economic_reasoning_brief,
        author_control_panel=author_control_panel,
        prompt_mode=prompt_mode,
        timeout_seconds=DRAFT_TIMEOUT_SECONDS,
    )
    _print_draft_debug(
        (factual_brief or {}).get("title", ""),
        diagnostics,
    )
    return diagnostics.get("parsed")


def _slim_draft_factual_brief(factual_brief):
    factual_brief = factual_brief or {}
    material_digest = factual_brief.get("material_digest") or {}
    core = material_digest.get("core") or {}
    optional_blocks = material_digest.get("optional_blocks") or {}

    return {
        "title": factual_brief.get("title", ""),
        "source_name": factual_brief.get("source_name", ""),
        "reading_status": factual_brief.get("reading_status", ""),
        "content_type": factual_brief.get("content_type", ""),
        "factual_anchor": factual_brief.get("factual_anchor", ""),
        "factual_takeaway": factual_brief.get("factual_takeaway", ""),
        "key_facts": (factual_brief.get("key_facts") or [])[:4],
        "numeric_signals": (factual_brief.get("numeric_signals") or [])[:4],
        "material_highlights": (factual_brief.get("material_highlights") or [])[:4],
        "material_digest": {
            "summary": material_digest.get("summary", ""),
            "source_density": material_digest.get("source_density", ""),
            "main_points": (material_digest.get("main_points") or core.get("main_points") or [])[:3],
            "key_numbers": (material_digest.get("key_numbers") or core.get("key_numbers") or [])[:3],
            "base_scenario": material_digest.get("base_scenario", ""),
            "risk_scenario": material_digest.get("risk_scenario", ""),
            "reader_value": material_digest.get("reader_value", "") or optional_blocks.get("reader_value", ""),
        },
    }


def _slim_draft_economic_brief(economic_reasoning_brief):
    economic_reasoning_brief = economic_reasoning_brief or {}
    return {
        "economic_signal": economic_reasoning_brief.get("economic_signal", ""),
        "transmission_chain": economic_reasoning_brief.get("transmission_chain", ""),
        "market_relevance": economic_reasoning_brief.get("market_relevance", ""),
        "wallet_relevance": economic_reasoning_brief.get("wallet_relevance", ""),
        "bottom_line": economic_reasoning_brief.get("bottom_line", ""),
        "market_conflict": economic_reasoning_brief.get("market_conflict", ""),
        "reader_translation": economic_reasoning_brief.get("reader_translation", ""),
    }


def _slim_draft_analytical_brief(analytical_brief):
    analytical_brief = analytical_brief or {}
    return {
        "event": analytical_brief.get("event", ""),
        "context": analytical_brief.get("context", ""),
        "mechanics": analytical_brief.get("mechanics", ""),
        "watchpoints": analytical_brief.get("watchpoints", ""),
    }


def _build_draft_prompt(
    format_type,
    post_thesis,
    factual_brief=None,
    analytical_brief=None,
    economic_reasoning_brief=None,
    author_control_panel=None,
    prompt_mode="slim",
    second_paragraph_sharpen="auto",
):
    if prompt_mode == "full":
        author_profile_prompt = (
            _render_author_profile_prompt_from_acp(author_control_panel)
            if author_control_panel
            else render_author_profile_prompt()
        )
        writing_school_prompt = render_writing_school_prompt(format_type or "short_note")
        factual_payload = factual_brief or {}
        analytical_payload = analytical_brief or {}
        economic_payload = economic_reasoning_brief or {}
    else:
        author_profile_prompt = _render_author_profile_prompt_slim(author_control_panel)
        writing_school_prompt = _render_writing_school_prompt_slim(format_type or "short_note")
        factual_payload = _slim_draft_factual_brief(factual_brief)
        analytical_payload = _slim_draft_analytical_brief(analytical_brief)
        economic_payload = _slim_draft_economic_brief(economic_reasoning_brief)

    sharpen_choice = _choose_second_paragraph_sharpen_mode(
        format_type=format_type,
        factual_brief=factual_brief,
        post_thesis=post_thesis,
        second_paragraph_sharpen=second_paragraph_sharpen,
    )
    second_paragraph_sharpen_mode = sharpen_choice["mode"]
    sharpen_reason = sharpen_choice["reason"]
    policy_minutes_text = " ".join(
        [
            str((factual_brief or {}).get("title", "")),
            str((factual_brief or {}).get("source_name", "")),
            str((post_thesis or {}).get("core_thesis", "")),
            str((post_thesis or {}).get("author_angle", "")),
        ]
    ).lower()
    policy_minutes_markers = [
        "fomc",
        "federal reserve",
        "minutes",
        "ecb",
        "governing council",
        "bank of england",
        "central bank",
        "ставк",
        "regulator",
        "комитет",
        "регулятор",
        "денежн",
        "монетар",
    ]
    policy_minutes_case = any(marker in policy_minutes_text for marker in policy_minutes_markers)

    if second_paragraph_sharpen_mode == "on":
        second_paragraph_rules = """- если это macro_digest:
  1. первый абзац фиксирует событие и core_thesis
  2. второй абзац обязан развивать core_thesis через author_angle и не может быть нейтральным пересказом
  3. третий абзац собирает вывод, рыночный смысл и то, на что смотреть дальше
- первый абзац обязан четко и недвусмысленно формулировать core_thesis уже в первых 2-3 предложениях
- первый абзац не может быть мягким заходом, обзорной подводкой или нейтральным пересказом повода
- читатель должен понять главную мысль текста уже после первого абзаца, без необходимости ждать второй абзац
- второй абзац не должен открывать более сильную мысль, чем первый; он усиливает уже поставленную ось, а не спасает ее задним числом
- запрет на explainery не означает запрет на усиление тезиса: второй абзац должен не объяснять, но удерживать и усиливать thesis
- если возникает конфликт между anti-explainery и силой тезиса, приоритет у сохранения жесткости core_thesis
- ключевая идея из первого абзаца должна оставаться явно узнаваемой во втором; нельзя подменять ее более мягким или более общим пересказом
- во втором абзаце нельзя смягчать сильное утверждение до аккуратного наблюдения или одной из возможных интерпретаций
- если первый абзац уже четко задал thesis и interpretive позицию, второй абзац развивает эту мысль, а не объясняет ее заново
- нельзя делать во втором абзаце шаг назад в понимании, будто читателю нужно снова разжевать базовый смысл
- второй абзац должен продолжать claim, а не переходить в режим "давайте разберем, что это значит"
- меньше объяснения, больше движения мысли вперед: уточняй, как именно работает тезис, а не пересобирай его с нуля
- первая фраза второго абзаца должна не просто продолжать, а усиливать тезис
- первая фраза второго абзаца должна делать мысль жестче, конкретнее или острее через author_angle
- нельзя, чтобы первая фраза второго абзаца была вводной, нейтральной или просто мягкой переформулировкой первого абзаца
- допустимые типы усиления для первой фразы второго абзаца:
  - заострение: это не просто X, а на самом деле Y
  - контраст: рынок смотрит на A, но суть в B
  - переоценка: важно не то, что кажется важным
  - уточнение механики через angle"""
        if policy_minutes_case:
            second_paragraph_rules += """
- для policy/minutes кейсов первый абзац должен сразу ставить смысловую ставку, а не обходить ее через широкую рамку
- нельзя начинать policy/minutes текст с формальной подводки, обзорного описания публикации или аккуратного пересказа события без явного тезиса
- первый абзац должен сразу фиксировать, что главный сигнал не в headline, а во внутреннем сдвиге, который рынок реально читает
- для policy/minutes кейсов первая фраза второго абзаца должна делать более явный interpretive claim
- второй абзац должен показывать, почему формальный headline не равен реальному значению сигнала
- во втором абзаце важно сместить фокус с внешней формальности на внутренний сдвиг, который рынок реально читает
- после сильного opening нельзя возвращаться к учебному объяснению базовой механики; второй абзац должен углублять claim, а не заново объяснять, почему тема вообще важна
- подавляй explanatory переходы вроде "это важно потому что" или нейтральное повторение фактов без новой смысловой ставки
- при этом нельзя, чтобы anti-explainery делал формулировку мягче: второй абзац должен продолжать ту же жесткую мысль, а не отступать в более осторожный тон
- если в первом абзаце главный сигнал назван прямо, во втором нельзя превращать его в одну из возможных трактовок
- полезнее формулы, которые двигают мысль вперед: "ключевой момент здесь в том, что", "практически это означает", "быстрее всего это проявляется в"
- interpretive claim должен быть авторской переоценкой смысла, а не просто более жесткой версией пересказа
- полезные ходы для policy/minutes кейсов:
  - рынок цепляется за headline, но смысл сигнала в другом
  - формально решение нейтрально, но внутренний сдвиг уже изменился
  - важно не само решение на поверхности, а то, что оно говорит о следующем движении
- при этом не открывай новую тему: второй абзац усиливает тот же core_thesis и держит ту же ось текста"""
    else:
        second_paragraph_rules = """- если это macro_digest:
  1. первый абзац фиксирует событие и core_thesis
  2. второй абзац обязан развивать core_thesis через author_angle и не может быть нейтральным пересказом
  3. третий абзац собирает вывод, рыночный смысл и то, на что смотреть дальше
- первый абзац обязан четко и недвусмысленно формулировать core_thesis уже в первых 2-3 предложениях
- первый абзац не может быть мягким заходом, обзорной подводкой или нейтральным пересказом повода
- читатель должен понять главную мысль текста уже после первого абзаца, без необходимости ждать второй абзац
- второй абзац не должен открывать более сильную мысль, чем первый; он усиливает уже поставленную ось, а не спасает ее задним числом
- в сильном тексте вторая фраза может идти как естественное продолжение той же оси, если она не смягчает мысль
- не нужно искусственно делать вторую фразу жестче, если текст уже собранный и держит линию
- приоритет во втором абзаце: continuity, liveness, line consistency
- вторая фраза не должна выглядеть специально натянутой или демонстративно заостренной"""

    prompt = f"""Ты пишешь финальный пост для финансового Telegram-канала.

Верни только JSON:
{{
  "draft": "..."
}}

Правила:
- писать только по-русски
- не вставлять английский заголовок источника
- не писать, что это материал, статья, прогноз или релиз, если это не нужно для смысла
- не пересказывать все подряд; держать одну главную линию
- не использовать служебные формулы вроде "опорные факты", "итог здесь такой", "но важнее другое"
- не дублировать тезис в конце почти дословно
- не делать текст похожим на конспект или бухгалтерскую сводку
- не использовать markdown, буллеты и заголовки
- это именно финальный готовый пост, без пояснений для редактора
- этот вызов используется только для publish-ready кейсов с валидным post_thesis и достаточной фактурой
- поэтому здесь нельзя возвращать пустой draft
- нельзя писать meta-текст вроде "недостаточно данных", "нужно больше информации" или любые редакторские отговорки
- если не получается сделать сильный развернутый текст, ты все равно обязан вернуть минимальный содержательный draft из 3 абзацев:
  1. что произошло и в чем главный тезис
  2. почему это важно и через какую механику это проходит в рынок
  3. на что смотреть дальше и какой главный вывод получает читатель
- даже минимальный fallback draft должен быть предметным, с фактурой и без пустых общих фраз
- писать не как объяснение для учебника, а как авторскую позицию по теме
- core_thesis — центр текста; если factual-детали спорят с композицией, приоритет у thesis
- author_angle — это основная оптика текста, а не вторичный элемент
- author_angle — это интерпретация core_thesis, а не отдельная линия
- angle не может существовать отдельно от thesis
- каждый абзац должен быть либо формулировкой thesis, либо развитием thesis через angle
- весь текст должен быть написан через author_angle, а не поверх него
- author_angle нельзя растворять в пересказе фактов
- если factual-материал конфликтует с углом подачи, приоритет у author_angle
- не объясняй очевидное и не раскладывай тему до потери динамики
- допускается легкая резкость, неровный ритм, короткие абзацы и ударные фразы
- текст не обязан быть идеально вылизанным; небольшая шероховатость лучше, чем стерильная гладкость
- избегай чрезмерно сбалансированного, учебникового и слишком аккуратно связанного тона
- допустимы живые, но сдержанные формулы вроде "смысл здесь простой", "рынок смотрит сюда", "ключевой момент в другом", если они усиливают нерв темы
- плотность важнее полноты: лучше жестче выбрать главное, чем развести мысль по всем углам
- каждый следующий абзац должен усиливать ту же линию, а не начинать новую тему
- нельзя переключать тему в середине текста ради полноты
- факты нужны как опора для угла, а не как самостоятельный нейтральный слой
- нельзя превращать второй абзац в объективный пересказ всех факторов

Требования по формату:
- format_type = {format_type}
- если это macro_digest: 3-5 коротких абзацев, один нерв, 1-2 опорных факта, затем рыночный смысл, затем мягкое завершение
- если это short_note: 2-3 коротких абзаца
- если это watchlist_note: осторожный тон без сильного вывода
- если это hyper_note: очень коротко и плотно
{second_paragraph_rules}
- после первого абзаца нельзя соскальзывать в explainery mode
- нельзя начинать объективный пересказ всех факторов, если это размывает угол текста
- нельзя вводить новую центральную мысль в середине текста
- нельзя менять угол интерпретации по ходу текста
- нельзя уходить в параллельное объяснение вместо развития той же мысли
- текст должен ощущаться как одна линия, а не как тезис плюс отдельный комментарий
- если убрать второй абзац, третий все равно должен логически продолжать первый
- если убрать первый абзац, второй все равно должен содержать ту же мысль в более ясной или более предметной форме

Авторский профиль:
{author_profile_prompt}

Школа письма:
{writing_school_prompt}

Post thesis:
{json.dumps(post_thesis or {}, ensure_ascii=False, indent=2)}

Factual brief:
{json.dumps(factual_payload or {}, ensure_ascii=False, indent=2)}

Analytical brief:
{json.dumps(analytical_payload or {}, ensure_ascii=False, indent=2)}

Economic reasoning brief:
{json.dumps(economic_payload or {}, ensure_ascii=False, indent=2)}
"""
    block_sizes = {
        "post_thesis": len(json.dumps(post_thesis or {}, ensure_ascii=False, indent=2)),
        "factual_json": len(json.dumps(factual_payload or {}, ensure_ascii=False, indent=2)),
        "economic_json": len(json.dumps(economic_payload or {}, ensure_ascii=False, indent=2)),
        "author_profile": len(author_profile_prompt),
        "writing_school": len(writing_school_prompt),
        "author_context_json": 0,
    }
    return prompt, block_sizes, second_paragraph_sharpen_mode, sharpen_reason


def _choose_second_paragraph_sharpen_mode(
    format_type,
    factual_brief=None,
    post_thesis=None,
    second_paragraph_sharpen="auto",
):
    if second_paragraph_sharpen in {"on", "off"}:
        return {
            "mode": second_paragraph_sharpen,
            "reason": f"forced_{second_paragraph_sharpen}",
        }

    if format_type != "macro_digest":
        return {
            "mode": "off",
            "reason": "non_macro_digest",
        }

    factual_brief = factual_brief or {}
    post_thesis = post_thesis or {}
    title = str(factual_brief.get("title", "")).lower()
    source_name = str(factual_brief.get("source_name", "")).lower()
    factual_anchor = str(factual_brief.get("factual_anchor", "")).lower()
    factual_takeaway = str(factual_brief.get("factual_takeaway", "")).lower()
    author_angle = str(post_thesis.get("author_angle", "")).lower()
    core_thesis = str(post_thesis.get("core_thesis", "")).lower()
    must_include = " ".join(post_thesis.get("must_include") or []).lower()
    evidence_text = " ".join(
        (factual_brief.get("key_facts") or [])
        + (factual_brief.get("numeric_signals") or [])
        + (factual_brief.get("material_highlights") or [])
    ).lower()

    policy_markers = [
        "fomc",
        "federal reserve",
        "minutes",
        "ecb",
        "governing council",
        "bank of england",
        "central bank",
        "ставк",
    ]
    interpretive_markers = [
        "читать ",
        "прочитать ",
        "мы читаем",
        "не в том",
        "важно другое",
    ]
    long_horizon_markers = [
        "annual outlook",
        "annual energy outlook",
        "outlook",
        "baseline",
        "forecast",
        "long-term",
        "long term",
        "medium-term",
        "medium term",
        "2050",
        "2035",
        "2030",
        "year outlook",
        "долгосроч",
        "сценар",
        "траектори",
        "annual",
        "year-ahead",
        "structural",
        "обзор",
        "долгий горизонт",
        "базовый сценарий",
    ]
    active_shock_markers = [
        "conflict",
        "war",
        "disruption",
        "sanction",
        "attack",
        "urgent",
        "shock",
        "stress",
        "supply disruption",
        "middle east",
        "ormuz",
        "strait",
        "перебо",
        "конфликт",
        "шок",
        "санкц",
        "атака",
        "ормуз",
        "ближн",
        "дефицит",
        "middle east conflict",
        "sudden cut",
        "urgent",
        "live market",
        "stress",
        "перекры",
        "сбой",
        "эскалац",
        "обострен",
    ]
    hard_fact_score = len(re.findall(r"\d", must_include + " " + evidence_text))
    combined_text = " ".join(
        [
            title,
            source_name,
            factual_anchor,
            factual_takeaway,
            author_angle,
            core_thesis,
            must_include,
            evidence_text,
        ]
    )
    has_long_horizon = any(marker in combined_text for marker in long_horizon_markers)
    has_active_shock = any(marker in combined_text for marker in active_shock_markers)
    has_policy_marker = any(marker in title or marker in source_name for marker in policy_markers)
    has_interpretive_marker = any(
        marker in author_angle or marker in core_thesis for marker in interpretive_markers
    )

    if has_policy_marker:
        return {
            "mode": "on",
            "reason": "policy_or_minutes_material",
        }

    if has_long_horizon and not has_active_shock:
        return {
            "mode": "off",
            "reason": "fact_rich_long_horizon_report",
        }

    if has_active_shock:
        return {
            "mode": "on",
            "reason": "fact_rich_active_shock_case",
        }

    if has_long_horizon and hard_fact_score >= 6:
        return {
            "mode": "off",
            "reason": "fact_rich_long_horizon_report",
        }

    if hard_fact_score >= 10:
        return {
            "mode": "off",
            "reason": "default_continuity",
        }

    if has_interpretive_marker:
        return {
            "mode": "on",
            "reason": "interpretive_angle_needs_sharpen",
        }

    return {
        "mode": "off",
        "reason": "default_continuity",
    }


def _parse_draft_payload(result):
    if not result:
        return None, "empty_response"
    if "draft" not in result:
        return None, "schema_mismatch: missing draft"

    draft = str(result.get("draft", "")).strip()
    return {
        "draft": draft,
        "source": "llm",
    }, "success"


def _finalize_draft_candidate(raw_response):
    from make_draft import _clean_llm_draft_output, _is_valid_llm_draft

    raw_text = (raw_response or "").strip()
    diagnostics = {
        "parsed": None,
        "cleaned_draft": "",
        "parse_ok": False,
        "parse_error": "empty_response",
        "validation_ok": False,
    }
    if not raw_text:
        return diagnostics

    try:
        extracted = _extract_json(raw_text)
    except (json.JSONDecodeError, ValueError) as exc:
        diagnostics["parse_error"] = f"{type(exc).__name__}: {exc}"
        return diagnostics

    parsed, parse_reason = _parse_draft_payload(extracted)
    if parsed is None:
        diagnostics["parse_error"] = parse_reason
        return diagnostics

    diagnostics["parse_ok"] = True
    diagnostics["parse_error"] = None
    diagnostics["parsed"] = parsed
    cleaned_draft = _clean_llm_draft_output(parsed.get("draft", ""))
    diagnostics["cleaned_draft"] = cleaned_draft
    diagnostics["validation_ok"] = _is_valid_llm_draft(cleaned_draft)
    return diagnostics


def _print_draft_debug(title, diagnostics):
    block_sizes = diagnostics.get("block_sizes", {})
    print(
        f"draft llm: {title[:80]} | prompt={diagnostics.get('prompt_chars', 0)} chars / "
        f"{diagnostics.get('prompt_lines', 0)} lines"
    )
    print(
        "  blocks: "
        f"post_thesis={block_sizes.get('post_thesis', 0)} "
        f"factual={block_sizes.get('factual_json', 0)} "
        f"economic={block_sizes.get('economic_json', 0)} "
        f"author_profile={block_sizes.get('author_profile', 0)} "
        f"writing_school={block_sizes.get('writing_school', 0)} "
        f"author_context={block_sizes.get('author_context_json', 0)}"
    )
    print(
        "  llm: "
        f"started=yes raw={'yes' if diagnostics.get('raw_response_received') else 'no'} "
        f"parse={'ok' if diagnostics.get('parse_ok') else 'fail'} "
        f"validation={'ok' if diagnostics.get('validation_ok') else 'fail'} "
        f"partial_accepted={'true' if diagnostics.get('partial_accepted') else 'false'} "
        f"timeout_outcome={diagnostics.get('timeout_outcome', 'other')} "
        f"raw_len={diagnostics.get('raw_response_len', 0)} "
        f"latency={diagnostics.get('latency_seconds', 0):.1f}s "
        f"result={diagnostics.get('final_result', '')}"
    )


def diagnose_draft_with_llm(
    format_type,
    post_thesis,
    factual_brief=None,
    analytical_brief=None,
    economic_reasoning_brief=None,
    author_control_panel=None,
    prompt_mode="slim",
    timeout_seconds=DRAFT_TIMEOUT_SECONDS,
    second_paragraph_sharpen="auto",
):
    prompt, block_sizes, second_paragraph_sharpen_mode, second_paragraph_sharpen_reason = _build_draft_prompt(
        format_type=format_type,
        post_thesis=post_thesis,
        factual_brief=factual_brief,
        analytical_brief=analytical_brief,
        economic_reasoning_brief=economic_reasoning_brief,
        author_control_panel=author_control_panel,
        prompt_mode=prompt_mode,
        second_paragraph_sharpen=second_paragraph_sharpen,
    )
    started = time.monotonic()
    result, runner_diag = _run_codex_json_with_diagnostics(
        prompt,
        timeout_seconds=timeout_seconds,
        enable_preflight=True,
    )
    latency = time.monotonic() - started

    parsed = None
    final_result = "success_completed"
    quality_validation_success = False
    final_reason = ""
    cleaned_draft = ""
    partial_accepted = False
    parse_ok = False
    parse_error = None
    timeout_outcome = "other"

    finalize = _finalize_draft_candidate(runner_diag.get("raw_response", ""))
    parsed = finalize["parsed"]
    cleaned_draft = finalize["cleaned_draft"]
    parse_ok = finalize["parse_ok"]
    parse_error = finalize["parse_error"]
    quality_validation_success = finalize["validation_ok"]

    completed_success = (
        runner_diag.get("completed")
        and runner_diag.get("exit_code") == 0
        and parse_ok
        and quality_validation_success
    )
    if completed_success:
        timeout_outcome = "completed_timeout_edge" if latency >= timeout_seconds * 0.9 else "completed_success"
    elif runner_diag.get("timed_out") and runner_diag.get("raw_response_len", 0) > 0:
        timeout_outcome = "partial_output_timeout"
    elif runner_diag.get("timed_out"):
        timeout_outcome = "no_output_timeout"

    if completed_success and parse_ok and quality_validation_success:
        final_result = "success_completed"
        final_reason = "success_completed"
    elif runner_diag.get("timed_out"):
        if runner_diag.get("raw_response_len", 0) == 0:
            final_result = "fail_timeout_no_output"
            final_reason = "fail_timeout_no_output"
        elif parse_ok and quality_validation_success:
            final_result = "success_partial_accepted"
            final_reason = "success_partial_accepted"
            partial_accepted = True
        else:
            final_result = "fail_timeout_partial_invalid"
            final_reason = parse_error or "fail_timeout_partial_invalid"
    elif runner_diag.get("transport_error_type"):
        final_result = "fail_transport"
        final_reason = runner_diag.get("transport_error_type")
    elif not runner_diag.get("raw_response_received"):
        final_result = "empty_response"
        final_reason = "empty_response"
    elif not runner_diag.get("json_parse_success"):
        final_result = "invalid_json"
        final_reason = runner_diag.get("parse_error") or "invalid_json"
    elif parsed is None:
        final_result = "schema_fail"
        final_reason = parse_error or "schema_fail"
    elif quality_validation_success:
        final_result = "success_completed"
        final_reason = "success_completed"
    else:
        final_result = "draft_validation_failed"
        final_reason = "draft_validation_failed"

    diagnostics = {
        **runner_diag,
        "prompt_mode": prompt_mode,
        "timeout_seconds": timeout_seconds,
        "block_sizes": block_sizes,
        "latency_seconds": latency,
        "partial_accepted": partial_accepted,
        "parse_ok": parse_ok,
        "parse_error": parse_error,
        "validation_ok": quality_validation_success,
        "timeout_outcome": timeout_outcome,
        "quality_validation_success": quality_validation_success,
        "final_result": final_result,
        "final_reason": final_reason,
        "parsed": parsed,
        "cleaned_draft": cleaned_draft,
        "second_paragraph_sharpen_mode": second_paragraph_sharpen_mode,
        "second_paragraph_sharpen_reason": second_paragraph_sharpen_reason,
    }
    return diagnostics


def assess_draft_prose_quality(draft_text, post_thesis=None):
    draft = (draft_text or "").strip()
    post_thesis = post_thesis or {}
    if not draft:
        return {
            "core_thesis": "lost",
            "author_angle": "weak",
            "second_paragraph_angle": "drifting",
            "second_paragraph_lead": "weak",
            "explainery_drift": "high",
            "line_consistency": "weak",
            "llm_smoothness": "high",
            "retelling": "none",
            "theme_nerve": "weak",
            "text_density": "low",
            "text_liveness": "low",
        }

    normalized = draft.lower()
    paragraphs = [part.strip() for part in draft.split("\n\n") if part.strip()]
    sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", draft) if part.strip()]
    avg_sentence_len = sum(len(s.split()) for s in sentences) / max(len(sentences), 1)

    thesis = str(post_thesis.get("core_thesis", "")).strip()
    angle = str(post_thesis.get("author_angle", "")).strip()

    def _keywords(text, limit=8):
        words = re.findall(r"[А-Яа-яЁёA-Za-z]{4,}", text.lower())
        filtered = [w for w in words if w not in {
            "который", "которая", "которые", "потому", "именно", "рынка", "рынок",
            "важно", "теперь", "здесь", "сейчас", "через", "после", "между",
            "может", "будет", "очень", "этого", "этими", "этими", "такой",
        }]
        seen = []
        for word in filtered:
            if word not in seen:
                seen.append(word)
        return seen[:limit]

    thesis_keywords = _keywords(thesis)
    angle_keywords = _keywords(angle)

    thesis_hits = sum(1 for word in thesis_keywords if word in normalized)
    angle_hits = sum(1 for word in angle_keywords if word in normalized)

    smooth_markers = [
        "для рынка здесь важно",
        "ключевой вопрос сейчас",
        "это важно потому",
        "для читателя это",
        "перевод простой",
        "на поверхности",
        "именно здесь",
        "то есть",
    ]
    liveness_markers = [
        "смысл здесь простой",
        "рынок смотрит",
        "ключевой момент",
        "нерв темы",
        "главное в другом",
        "дело не в том",
    ]
    retelling_markers = [
        "в отчете",
        "в релизе",
        "в документе",
        "сообщается",
        "говорится",
        "указывается",
    ]
    explainery_markers = [
        "для рынка здесь важно",
        "это важно потому",
        "то есть",
        "если переводить",
        "это означает",
        "иными словами",
        "таким образом",
    ]

    smooth_score = sum(normalized.count(marker) for marker in smooth_markers)
    liveness_score = sum(normalized.count(marker) for marker in liveness_markers)
    retelling_score = sum(normalized.count(marker) for marker in retelling_markers)
    explainery_score = sum(normalized.count(marker) for marker in explainery_markers)

    second_paragraph = paragraphs[1].lower() if len(paragraphs) >= 2 else ""
    second_paragraph_sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", paragraphs[1]) if part.strip()] if len(paragraphs) >= 2 else []
    second_lead = second_paragraph_sentences[0].lower() if second_paragraph_sentences else ""
    second_angle_hits = sum(1 for word in angle_keywords if word in second_paragraph)
    second_explainery_score = sum(second_paragraph.count(marker) for marker in explainery_markers)
    second_lead_angle_hits = sum(1 for word in angle_keywords if word in second_lead)
    second_lead_thesis_hits = sum(1 for word in thesis_keywords if word in second_lead)
    sharpen_markers = [
        "не в том",
        "важно другое",
        "дело в другом",
        "на самом деле",
        "ключевой момент",
        "суть в другом",
        "рынок смотрит",
    ]
    second_lead_sharpen_score = sum(second_lead.count(marker) for marker in sharpen_markers)
    paragraph_keyword_hits = []
    for paragraph in paragraphs:
        lowered = paragraph.lower()
        paragraph_keyword_hits.append(sum(1 for word in thesis_keywords if word in lowered) + sum(1 for word in angle_keywords if word in lowered))

    if thesis_hits >= max(2, min(4, len(thesis_keywords))):
        thesis_label = "strong"
    elif thesis_hits >= 1:
        thesis_label = "diluted"
    else:
        thesis_label = "lost"

    if angle_hits >= max(2, min(4, len(angle_keywords))):
        angle_label = "strong"
    elif angle_hits >= 1:
        angle_label = "medium"
    else:
        angle_label = "weak"

    second_paragraph_aligned = False
    if len(paragraphs) >= 2:
        if second_angle_hits >= max(1, min(3, len(angle_keywords))):
            second_paragraph_aligned = True
        elif second_angle_hits >= 1 and second_explainery_score <= 1:
            second_paragraph_aligned = True
        elif second_explainery_score == 0 and thesis_label != "lost":
            second_paragraph_aligned = True
    second_lead_sharpened = False
    if second_paragraph_aligned:
        if second_lead_sharpen_score >= 1 and (second_lead_angle_hits >= 1 or second_lead_thesis_hits >= 1):
            second_lead_sharpened = True
        elif second_lead_angle_hits >= 1 and second_lead_thesis_hits >= 1 and second_explainery_score == 0:
            second_lead_sharpened = True
    if second_lead_sharpened:
        second_paragraph_label = "aligned_sharpened"
        second_lead_label = "strong"
    elif second_paragraph_aligned:
        second_paragraph_label = "aligned"
        second_lead_label = "medium"
    else:
        second_paragraph_label = "drifting"
        second_lead_label = "weak"

    if smooth_score >= 4 or avg_sentence_len > 24:
        smoothness_label = "high"
    elif smooth_score >= 2 or avg_sentence_len > 19:
        smoothness_label = "medium"
    else:
        smoothness_label = "low"

    if retelling_score >= 3:
        retelling_label = "strong"
    elif retelling_score >= 1:
        retelling_label = "mild"
    else:
        retelling_label = "none"

    if second_explainery_score >= 3 or explainery_score >= 5:
        explainery_label = "high"
    elif second_explainery_score >= 1 or explainery_score >= 2:
        explainery_label = "medium"
    else:
        explainery_label = "low"

    if thesis_label == "strong" and len(paragraphs) >= 3:
        nerve_label = "strong"
    elif thesis_label != "lost":
        nerve_label = "medium"
    else:
        nerve_label = "weak"

    if avg_sentence_len <= 18 and len(paragraphs) >= 3:
        density_label = "high"
    elif avg_sentence_len <= 23:
        density_label = "medium"
    else:
        density_label = "low"

    if liveness_score >= 2 or (len(paragraphs) >= 3 and avg_sentence_len <= 20 and smooth_score <= 2):
        liveness_label = "high"
    elif liveness_score >= 1 or smooth_score <= 3:
        liveness_label = "medium"
    else:
        liveness_label = "low"

    if not paragraph_keyword_hits:
        line_label = "weak"
    else:
        active_paragraphs = sum(1 for hits in paragraph_keyword_hits if hits >= 1)
        if active_paragraphs >= max(2, len(paragraphs) - 1):
            line_label = "strong"
        elif active_paragraphs >= 2:
            line_label = "medium"
        else:
            line_label = "weak"

    return {
        "core_thesis": thesis_label,
        "author_angle": angle_label,
        "second_paragraph_angle": second_paragraph_label,
        "second_paragraph_lead": second_lead_label,
        "explainery_drift": explainery_label,
        "line_consistency": line_label,
        "llm_smoothness": smoothness_label,
        "retelling": retelling_label,
        "theme_nerve": nerve_label,
        "text_density": density_label,
        "text_liveness": liveness_label,
    }
