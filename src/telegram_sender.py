import json
import http.client
import os
import time
import traceback
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _load_local_env_file():
    env_path = PROJECT_ROOT / ".env.telegram.local"
    if not env_path.exists():
        return {}

    values = {}
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key] = value

    return values


def _load_latest_run_results():
    latest_path = PROJECT_ROOT / "data" / "runs" / "latest.json"
    if not latest_path.exists():
        return []

    with latest_path.open("r", encoding="utf-8") as file:
        payload = json.load(file)

    return payload.get("results", [])


def _get_telegram_test_config():
    local_env = _load_local_env_file()
    token = os.environ.get("TELEGRAM_BOT_TOKEN", local_env.get("TELEGRAM_BOT_TOKEN", "")).strip()
    chat_id = os.environ.get("TELEGRAM_TEST_CHAT_ID", local_env.get("TELEGRAM_TEST_CHAT_ID", "")).strip()
    enabled_value = os.environ.get(
        "TELEGRAM_ENABLE_TEST_SEND",
        local_env.get("TELEGRAM_ENABLE_TEST_SEND", ""),
    ).strip()
    enabled = enabled_value == "1"
    return {
        "enabled": enabled,
        "token": token,
        "chat_id": chat_id,
    }


def _build_publish_messages(run_results):
    messages = []

    for result in run_results:
        scan_mode = result.get("scan_mode")
        if scan_mode == "idea_radar":
            continue

        source_name = result.get("source_name", "")
        for candidate in result.get("top_candidates", []):
            if candidate.get("decision") != "publish":
                continue

            draft = (candidate.get("draft") or "").strip()
            if not draft:
                continue

            format_name = candidate.get("format") or ""
            header = f"[TEST] {source_name}"
            if format_name:
                header += f" | {format_name}"

            text = f"{header}\n\n{draft}"
            messages.append(
                {
                    "source_name": source_name,
                    "title": candidate.get("title"),
                    "format": format_name,
                    "text": text,
                }
            )

    return messages


def _send_message(token, chat_id, text):
    payload = json.dumps(
        {
            "chat_id": chat_id,
            "text": text,
            "disable_web_page_preview": True,
        },
        ensure_ascii=True,
    ).encode("utf-8")
    connection = http.client.HTTPSConnection("api.telegram.org", timeout=20)
    try:
        connection.request(
            "POST",
            f"/bot{token}/sendMessage",
            body=payload,
            headers={
                "Content-Type": "application/json; charset=utf-8",
                "User-Agent": "Mozilla/5.0",
            },
        )
        response = connection.getresponse()
        body = response.read().decode("utf-8", "ignore")

        if response.status >= 400:
            raise HTTPError(
                url=f"https://api.telegram.org/bot{token}/sendMessage",
                code=response.status,
                msg=body or response.reason,
                hdrs=response.headers,
                fp=None,
            )

        return json.loads(body)
    finally:
        connection.close()


def _save_telegram_report(payload):
    out_dir = PROJECT_ROOT / "data" / "telegram_test"
    out_dir.mkdir(parents=True, exist_ok=True)

    timestamp = payload["run_timestamp"]
    run_path = out_dir / f"telegram_test_{timestamp}.json"
    latest_path = out_dir / "latest.json"

    with run_path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)

    with latest_path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)

    return run_path


def send_test_channel_publishes(run_results):
    config = _get_telegram_test_config()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    if not config["enabled"]:
        payload = {
            "run_timestamp": timestamp,
            "status": "skipped",
            "reason": "TELEGRAM_ENABLE_TEST_SEND is not enabled",
            "sent_count": 0,
            "messages": [],
        }
        run_path = _save_telegram_report(payload)
        return run_path, payload

    if not config["token"] or not config["chat_id"]:
        payload = {
            "run_timestamp": timestamp,
            "status": "skipped",
            "reason": "missing TELEGRAM_BOT_TOKEN or TELEGRAM_TEST_CHAT_ID",
            "sent_count": 0,
            "messages": [],
        }
        run_path = _save_telegram_report(payload)
        return run_path, payload

    messages = _build_publish_messages(run_results)
    sent_messages = []
    errors = []

    for message in messages:
        try:
            response = _send_message(config["token"], config["chat_id"], message["text"])
            sent_messages.append(
                {
                    "source_name": message["source_name"],
                    "title": message["title"],
                    "format": message["format"],
                    "telegram_ok": response.get("ok", False),
                    "telegram_message_id": (response.get("result") or {}).get("message_id"),
                }
            )
            time.sleep(1)
        except HTTPError as error:
            errors.append(
                {
                    "title": message["title"],
                    "error": f"HTTP {error.code}",
                    "error_type": type(error).__name__,
                }
            )
        except URLError as error:
            errors.append(
                {
                    "title": message["title"],
                    "error": str(error),
                    "error_type": type(error).__name__,
                }
            )
        except Exception as error:
            errors.append(
                {
                    "title": message["title"],
                    "error": str(error),
                    "error_type": type(error).__name__,
                    "traceback": traceback.format_exc(),
                }
            )

    payload = {
        "run_timestamp": timestamp,
        "status": "ok" if not errors else "partial_error",
        "reason": "",
        "sent_count": len(sent_messages),
        "error_count": len(errors),
        "messages": sent_messages,
        "errors": errors,
    }
    run_path = _save_telegram_report(payload)
    return run_path, payload


if __name__ == "__main__":
    run_results = _load_latest_run_results()
    run_path, payload = send_test_channel_publishes(run_results)
    print(f"Telegram test report saved: {run_path}")
    print(
        f"status={payload['status']} sent_count={payload.get('sent_count', 0)} "
        f"error_count={payload.get('error_count', 0)}"
    )
