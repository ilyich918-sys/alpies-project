"""Шаг Dedup — склейка похожих заголовков в одно событие.

Похожесть — Jaccard по значимым словам заголовка. Гибрид: если заголовки
«почти дубли» (сходство в полосе чуть ниже порога), решение подтверждается
телом статьи — так склеиваются перепечатки под разными заголовками. Первый
материал кластера становится представителем, id поглощённых — в `merged_ids`.
"""
from __future__ import annotations

from src.domain.pipeline.config import DedupConfig
from src.domain.pipeline.models import Candidate, StepResult, StepTrace, TraceEntry

STEP_NAME = "dedup"


def _tokens(text: str, min_len: int) -> set[str]:
    return {w for w in text.lower().split() if len(w) >= min_len}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def dedup_step(
    candidates: list[Candidate], config: DedupConfig
) -> StepResult[list[Candidate]]:
    reps: list[Candidate] = []
    rep_tokens: list[set[str]] = []
    rep_body: list[set[str]] = []       # токены лида тела представителя (для сверки)
    rep_merged: list[list[str]] = []
    rep_dupes: list[list[str]] = []     # для трассы: (id, similarity)-строки

    band_lo = config.similarity_threshold - config.body_verify_band

    for cand in candidates:
        title = cand.clean_title or cand.item.title
        toks = _tokens(title, config.min_word_len)
        body_toks = _tokens((cand.item.text or "")[: config.body_lead_chars], config.min_word_len)

        best_idx = -1
        best_sim = 0.0
        best_kind = ""  # "title" | "body" — чем подтверждён дубль
        best_bsim = 0.0
        for idx, existing in enumerate(rep_tokens):
            sim = _jaccard(toks, existing)
            if sim >= config.similarity_threshold:
                # Совпадение по заголовку всегда приоритетнее подтверждения телом.
                if best_kind != "title" or sim > best_sim:
                    best_idx, best_sim, best_kind = idx, sim, "title"
            # Гибрид: near-miss по заголовку → подтверждаем телом (только пока нет title-матча).
            elif (
                config.body_verify_band > 0
                and band_lo <= sim < config.similarity_threshold
                and body_toks and rep_body[idx]
                and best_kind != "title"
            ):
                bsim = _jaccard(body_toks, rep_body[idx])
                if bsim >= config.body_similarity_threshold and bsim > best_bsim:
                    best_idx, best_sim, best_kind, best_bsim = idx, sim, "body", bsim

        if best_idx >= 0:
            rep_merged[best_idx].append(cand.item.id)
            tag = f"{cand.item.id}~{best_sim:.2f}"
            rep_dupes[best_idx].append(tag + (" (по телу)" if best_kind == "body" else ""))
        else:
            reps.append(cand)
            rep_tokens.append(toks)
            rep_body.append(body_toks)
            rep_merged.append([])
            rep_dupes.append([])

    out: list[Candidate] = []
    for cand, merged, dupes in zip(reps, rep_merged, rep_dupes):
        entries = [TraceEntry(rule="merged_duplicate", detail=d) for d in dupes]
        summary = f"поглотил дублей: {len(merged)}" if merged else "уникальное событие"
        trace = StepTrace(step=STEP_NAME, entries=entries, summary=summary)
        out.append(cand.with_trace(trace, merged_ids=merged))

    removed = len(candidates) - len(out)
    notes = [f"{len(candidates)} → {len(out)} (склеено дублей: {removed})"]
    return StepResult(output=out, notes=notes)
