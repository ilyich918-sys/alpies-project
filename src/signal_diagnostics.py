def build_signal_diagnostic_row(signal, attention, priority):
    typing = signal.get("typing") or {}
    state = signal.get("state") or {}
    content = signal.get("content") or {}
    return {
        "signal_id": signal.get("signal_id", ""),
        "signal_title": content.get("title", ""),
        "signal_type": typing.get("signal_type", "other"),
        "context_subtype": typing.get("context_subtype", "none"),
        "opinion_role": typing.get("opinion_role", "none"),
        "novelty": state.get("novelty", "unknown"),
        "author_name": attention.get("author_name", "Author"),
        "noticed": attention.get("noticed", False),
        "attention_score": attention.get("attention_score", 0),
        "attention_category": attention.get("attention_category", ""),
        "attention_reason": attention.get("attention_reason", ""),
        "priority_score": priority.get("priority_score", 0),
        "priority_band": priority.get("priority_band", ""),
        "trigger_type": priority.get("trigger_type", ""),
        "author_move": priority.get("author_move", ""),
        "fit_to_author_line": priority.get("fit_to_author_line", ""),
        "recommended_next_step": priority.get("recommended_next_step", ""),
        "calibration_note": build_calibration_note(attention, priority),
    }


def build_calibration_note(attention, priority):
    if not attention.get("noticed"):
        return "автор почти не замечает этот сигнал: слабое совпадение с beats/triggers или сильный шум"
    category = attention.get("attention_category")
    move = priority.get("author_move")
    fit = priority.get("fit_to_author_line")
    if category == "core_beat" and fit == "strong":
        return f"сильное попадание в авторскую область; естественное движение автора: {move}"
    if category == "opinion_environment":
        return f"сигнал среды мнений; авторское движение: {move}"
    if category == "recurring_line":
        return f"сигнал можно встроить в текущую линию автора; движение: {move}"
    if category == "background_only":
        return "скорее фон или справка, чем самостоятельный повод"
    return f"пограничный или соседний сигнал; движение: {move}"


def format_signal_diagnostics(signal, rows):
    source = signal.get("source") or {}
    typing = signal.get("typing") or {}
    state = signal.get("state") or {}
    content = signal.get("content") or {}
    lines = [
        "=== SIGNAL ===",
        f"title: {content.get('title', '')}",
        (
            "type: "
            f"{typing.get('signal_type', 'other')} | "
            f"context: {typing.get('context_subtype', 'none')} | "
            f"opinion_role: {typing.get('opinion_role', 'none')} | "
            f"novelty: {state.get('novelty', 'unknown')}"
        ),
        (
            "source: "
            f"{source.get('source_name', '')} / "
            f"{source.get('reliability_tier', 'unknown')} / "
            f"{source.get('source_type', 'other')}"
        ),
        f"summary: {content.get('summary', '')}",
    ]
    for row in rows:
        noticed = "yes" if row["noticed"] else "no"
        lines.extend(
            [
                "",
                f"--- {row['author_name']} ---",
                (
                    f"noticed: {noticed} / score {row['attention_score']} / "
                    f"{row['attention_category']}"
                ),
                f"why noticed: {row['attention_reason']}",
                (
                    f"priority: {row['priority_band']} / score {row['priority_score']} / "
                    f"trigger: {row['trigger_type']}"
                ),
                f"author move: {row['author_move']}",
                f"fit to line: {row['fit_to_author_line']}",
                f"next step: {row['recommended_next_step']}",
                f"calibration: {row['calibration_note']}",
            ]
        )
    return "\n".join(lines)
