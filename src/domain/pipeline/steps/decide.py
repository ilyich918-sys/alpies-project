"""Шаг Decide — редакционное решение по баллу.

По порогам из DecideConfig балл превращается в publish / watchlist / digest / skip.
Требует, чтобы Score уже проставил `score`.
"""
from __future__ import annotations

from src.domain.pipeline.config import DecideConfig
from src.domain.pipeline.models import Candidate, StepResult, StepTrace, TraceEntry

STEP_NAME = "decide"


def _decide_one(cand: Candidate, config: DecideConfig) -> Candidate:
    score = cand.score or 0
    if score >= config.publish_threshold:
        decision, rule = "publish", f"score≥{config.publish_threshold}"
    elif score >= config.watchlist_threshold:
        decision, rule = "watchlist", f"score≥{config.watchlist_threshold}"
    elif score >= config.digest_threshold:
        decision, rule = "digest", f"score≥{config.digest_threshold}"
    else:
        decision, rule = "skip", f"score<{config.digest_threshold}"

    trace = StepTrace(
        step=STEP_NAME,
        entries=[TraceEntry(rule=f"decision:{decision}", detail=rule)],
        summary=f"score={score} → {decision}",
    )
    return cand.with_trace(trace, decision=decision)


def decide_step(
    candidates: list[Candidate], config: DecideConfig
) -> StepResult[list[Candidate]]:
    decided = [_decide_one(c, config) for c in candidates]
    counts: dict[str, int] = {}
    for c in decided:
        counts[c.decision or "skip"] = counts.get(c.decision or "skip", 0) + 1
    order = ["publish", "watchlist", "digest", "skip"]
    summary = ", ".join(f"{k}={counts.get(k, 0)}" for k in order)
    return StepResult(output=decided, notes=[summary])
