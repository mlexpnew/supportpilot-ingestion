"""RAG reply drafting for ReplyPilot (SP-124, guarded in SP-125).

redact personal data -> retrieve top-k -> refuse if retrieval is weak -> LLM
draft -> check citations -> faithfulness judge -> block if any rule fails.

Personal data (SP-127): the ticket is redacted first, so retrieval, every LLM
call, logs, printed output and eval files only see placeholders like
[EMAIL_1]. Real values come back only in ``DraftResult.agent_view()``.

Usage:
    python -m supportpilot.rag.draft "my refund hasn't arrived"
    python -m supportpilot.rag.draft "my refund hasn't arrived" --json
    python -m supportpilot.rag.draft --samples data/eval/draft_samples.jsonl \\
        --out docs/replypilot-guard-samples.md
    python -m supportpilot.rag.draft "..." --no-guard     # SP-124 behaviour

Needs DATABASE_URL (pgvector, ingested) and an LLM chosen by REPLYPILOT_LLM
(see supportpilot/rag/llm.py). Every draft is for a human agent to review.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

from .cache import DraftCache, make_key
from .chunker import load_articles
from .guard import (
    ANSWER_CHECK_PROMPT,
    BATCH_JUDGE_SYSTEM_PROMPT,
    JUDGE_SYSTEM_PROMPT,
    SAFE_REPLY,
    check_answer,
    check_faithfulness,
    check_faithfulness_batched,
    decide,
    get_judge_client,
    load_min_score,
    recite_wrong_citations,
    repair_draft,
    should_refuse,
)
from .guardrails import sanitize_untrusted, unsafe_output
from .llm import LLMClient, LLMError, LLMResponse, LLMTimeout, get_llm_client
from .privacy import Redaction, redact, restore
from .prompt import SYSTEM_PROMPT, PromptArticle, build_user_prompt

DEFAULT_FOLDER = Path("data/help_center")
DEFAULT_K = 3
MAX_TICKET_CHARS = 4000

# A bracket group whose comma-separated parts all look like article ids,
# e.g. [kb-refund-timeline] or [kb-refund-request, kb-refund-timeline].
_ID = r"kb-[a-z0-9]+(?:-[a-z0-9]+)*"
_CITE_IDS_RE = re.compile(rf"\[({_ID})\]")
_CITATION_GROUP_RE = re.compile(rf"\[\s*({_ID}(?:\s*,\s*{_ID})*)\s*\]")

# "Here's a draft reply:" style first lines and "Best regards, ..." endings.
_PREAMBLE_RE = re.compile(
    r"^\s*(here(?:'|\u2019)?s|here is|below is|sure[,!]?)[^\n]{0,60}"
    r"(draft|reply|response)[^\n]*:\s*\n+",
    re.IGNORECASE,
)
_SIGNOFF_RE = re.compile(
    r"\n+\s*(best regards|kind regards|warm regards|regards|best|thanks|"
    r"thank you|sincerely|cheers),?\s*(\n[^\n]{0,40}){0,2}\s*$",
    re.IGNORECASE,
)


class Hit(Protocol):
    """What we need from a search result (store.SearchResult fits)."""

    article_id: str
    title: str
    text: str
    score: float


Retriever = Callable[[str, int], Sequence[Hit]]


@dataclass
class DraftResult:
    draft: str
    citations: list[str]
    retrieved_ids: list[str]
    model: str
    latency_ms: int
    input_tokens: int = 0
    output_tokens: int = 0
    invalid_citations: list[str] = field(default_factory=list)
    error: str | None = None  # llm_timeout | llm_error | no_articles
    # SP-125 guards
    status: str = "ok"  # ok | repaired | refused | blocked | error
    top_score: float | None = None
    original_draft: str = ""  # model text when blocked (agent-only)
    block_reasons: list[str] = field(default_factory=list)
    unsupported_sentences: list[str] = field(default_factory=list)
    sentence_checks: list[dict[str, Any]] = field(default_factory=list)
    judge_calls: int = 0
    judge_latency_ms: int = 0  # extra time spent on the faithfulness judge
    judge_input_tokens: int = 0
    judge_output_tokens: int = 0
    # SP-126 repair
    dropped_sentences: list[str] = field(default_factory=list)
    recited: list[dict[str, Any]] = field(default_factory=list)
    answer_check: str = ""  # YES | NO | ERROR, empty when not run
    answer_check_reason: str = ""
    # SP-127 personal data: counts only; real values never leave ``redaction``
    pii_counts: dict[str, int] = field(default_factory=dict)
    # SP-130 cost model: per stage {ms, calls, input_tokens, output_tokens}
    # for retrieval, draft, judge (faithfulness + re-citation) and answer_check
    stages: dict[str, dict[str, int]] = field(default_factory=dict)
    cache_hit: bool = False  # SP-130: reused a finished draft for a repeat
    redaction: Redaction | None = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.error and self.status == "ok":
            self.status = "error"

    @property
    def useful(self) -> bool:
        """A draft reached the agent: sent as written or with sentences dropped."""
        return self.status in ("ok", "repaired")

    @property
    def blocked(self) -> bool:
        """True when the model's text must not reach the customer."""
        return self.status in ("refused", "blocked", "error")

    @property
    def needs_review(self) -> bool:
        """Flag for the agent UI: something about this draft is off."""
        return bool(
            self.blocked
            or self.status == "repaired"
            or self.invalid_citations
            or not self.citations
        )

    def agent_view(self) -> str:
        """The draft for the agent, with real values back (cards masked).

        Everything else on this object stays redacted; only call this where
        the agent reads the draft, never for logs or files.
        """
        if self.redaction is None:
            return self.draft
        return restore(self.draft, self.redaction)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data.pop("redaction", None)  # real values never serialised
        return {
            **data,
            "blocked": self.blocked,
            "useful": self.useful,
            "needs_review": self.needs_review,
        }


# --------------------------------------------------------------------------
# Citations
# --------------------------------------------------------------------------


def tidy_reply(text: str) -> str:
    """Drop a chatty preface and a signature; the agent adds their own."""
    text = _PREAMBLE_RE.sub("", text, count=1)
    return _SIGNOFF_RE.sub("", text).strip()


def check_citations(
    text: str, allowed_ids: Sequence[str]
) -> tuple[str, list[str], list[str]]:
    """Keep citations to retrieved articles; strip and report made-up ones.

    Returns (cleaned_text, valid_ids_in_order, invalid_ids_in_order).
    """
    allowed = set(allowed_ids)
    valid: list[str] = []
    invalid: list[str] = []

    def fix(match: re.Match[str]) -> str:
        ids = [part.strip() for part in match.group(1).split(",")]
        keep = []
        for article_id in ids:
            bucket = valid if article_id in allowed else invalid
            if article_id not in bucket:
                bucket.append(article_id)
            if article_id in allowed:
                keep.append(article_id)
        return " ".join(f"[{a}]" for a in keep)

    cleaned = _CITATION_GROUP_RE.sub(fix, text)
    cleaned = re.sub(r"[ \t]+([.,!?;:])", r"\1", cleaned)  # "word ." -> "word."
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = "\n".join(line.rstrip() for line in cleaned.splitlines()).strip()
    return cleaned, valid, invalid


# --------------------------------------------------------------------------
# Retrieval helpers
# --------------------------------------------------------------------------


def _stage(ms: float, calls: int = 0, input_tokens: int = 0, output_tokens: int = 0):
    return {
        "ms": int(ms),
        "calls": calls,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
    }


class _CountingClient:
    """Wraps the judge to count calls and tokens (for latency and cost)."""

    def __init__(self, inner: LLMClient) -> None:
        self.inner = inner
        self.provider = inner.provider
        self.model = inner.model
        self.calls = 0
        self.input_tokens = 0
        self.output_tokens = 0

    def generate(self, system: str, user: str) -> LLMResponse:
        self.calls += 1
        resp = self.inner.generate(system, user)
        self.input_tokens += resp.input_tokens
        self.output_tokens += resp.output_tokens
        return resp


@lru_cache(maxsize=4)
def _article_index(folder: str) -> dict[str, PromptArticle]:
    return {
        a.article_id: PromptArticle(a.article_id, a.title, a.body)
        for a in load_articles(folder)
    }


def _default_retriever() -> Retriever:
    from .embedder import get_embedder
    from .search import search
    from .store import KBStore, get_kb_engine

    store = KBStore(get_kb_engine())
    embedder = get_embedder()
    return lambda text, k: search(text, store, embedder, k=k)


def _prompt_articles(hits: Sequence[Hit], folder: Path) -> list[PromptArticle]:
    """Full article text for each retrieved id (fallback: the chunk text)."""
    index = _article_index(str(folder))
    out: list[PromptArticle] = []
    seen: set[str] = set()
    for hit in hits:
        if hit.article_id in seen:
            continue
        seen.add(hit.article_id)
        out.append(
            index.get(hit.article_id)
            or PromptArticle(hit.article_id, hit.title, hit.text)
        )
    return out


# --------------------------------------------------------------------------
# Main entry point
# --------------------------------------------------------------------------


def draft_reply(
    ticket_text: str,
    *,
    llm: LLMClient | None = None,
    retriever: Retriever | None = None,
    k: int = DEFAULT_K,
    folder: str | Path = DEFAULT_FOLDER,
    guard: bool = True,
    judge: LLMClient | None = None,
    min_score: float | None = None,
    answer_check: bool = True,
    judge_mode: str | None = None,
    cache: DraftCache | None = None,
) -> DraftResult:
    """Draft a cited reply for one ticket. Never raises on LLM failures.

    SP-130 options (defaults keep the SP-126 behaviour): ``judge_mode``
    "batched" checks all sentences in one judge call (default from
    REPLYPILOT_JUDGE_MODE, else "per_sentence"); ``cache`` reuses finished
    drafts for repeated questions.

    With ``guard`` (default) weak retrieval is refused and unfaithful or
    uncited drafts are blocked: ``draft`` then holds SAFE_REPLY and the model
    text moves to ``original_draft``. ``judge`` defaults to ``llm``;
    ``min_score`` defaults to the tuned threshold (see guard.load_min_score).
    """
    if not ticket_text or not ticket_text.strip():
        raise ValueError("ticket_text must not be empty")
    if len(ticket_text) > MAX_TICKET_CHARS:
        raise ValueError(f"ticket_text is longer than {MAX_TICKET_CHARS} characters")

    # SP-127: defuse injection tricks, then hide personal data. Nothing
    # below (retrieval, LLMs, logs, files) sees raw ticket text.
    redaction = redact(sanitize_untrusted(ticket_text))
    result = _draft_redacted(
        redaction.text,
        llm=llm,
        retriever=retriever,
        k=k,
        folder=folder,
        guard=guard,
        judge=judge,
        min_score=min_score,
        answer_check=answer_check,
        judge_mode=judge_mode or os.getenv("REPLYPILOT_JUDGE_MODE", "per_sentence"),
        cache=cache,
    )
    result.redaction = redaction
    result.pii_counts = redaction.counts
    return result


def _draft_redacted(
    ticket_text: str,
    *,
    llm: LLMClient | None,
    retriever: Retriever | None,
    k: int,
    folder: str | Path,
    guard: bool,
    judge: LLMClient | None,
    min_score: float | None,
    answer_check: bool,
    judge_mode: str = "per_sentence",
    cache: DraftCache | None = None,
) -> DraftResult:
    """The SP-126 pipeline, run on already-redacted ticket text."""
    start = time.perf_counter()
    llm = llm or get_llm_client()
    retriever = retriever or _default_retriever()

    def elapsed() -> int:
        return int((time.perf_counter() - start) * 1000)

    t0 = time.perf_counter()
    hits = list(retriever(ticket_text, k))
    scores = [float(h.score) for h in hits if getattr(h, "score", None) is not None]
    top_score = max(scores) if scores else None
    articles = _prompt_articles(hits, Path(folder))
    retrieved_ids = [a.article_id for a in articles]
    stages = {"retrieval": _stage((time.perf_counter() - t0) * 1000, calls=1)}
    if not articles:
        empty = DraftResult("", [], [], llm.model, elapsed(), error="no_articles")
        empty.stages = stages
        return empty

    if guard:
        threshold = load_min_score() if min_score is None else min_score
        if top_score is not None and should_refuse(top_score, threshold):
            refused = DraftResult(
                SAFE_REPLY,
                [],
                retrieved_ids,
                llm.model,
                elapsed(),
                status="refused",
                top_score=top_score,
                block_reasons=["low_retrieval_score"],
            )
            refused.stages = stages  # no LLM call at all for a refusal
            return refused

    judge_client = judge or llm
    key = ""
    if cache is not None:  # SP-130: a repeated question reuses a finished draft
        key = make_key(
            ticket_text,
            [a.body for a in articles],
            drafter=llm.model,
            judge=judge_client.model,
            judge_mode=judge_mode,
            prompts=[
                SYSTEM_PROMPT,
                JUDGE_SYSTEM_PROMPT,
                BATCH_JUDGE_SYSTEM_PROMPT,
                ANSWER_CHECK_PROMPT,
                str(guard),
                str(answer_check),
            ],
        )
        cached = cache.get(key)
        if cached is not None:
            hit = DraftResult(**cached)
            hit.cache_hit = True
            hit.stages = stages
            hit.latency_ms = elapsed()
            return hit

    t1 = time.perf_counter()
    try:
        resp = llm.generate(SYSTEM_PROMPT, build_user_prompt(ticket_text, articles))
    except LLMTimeout:
        return DraftResult(
            "", [], retrieved_ids, llm.model, elapsed(), error="llm_timeout"
        )
    except LLMError:
        return DraftResult(
            "", [], retrieved_ids, llm.model, elapsed(), error="llm_error"
        )

    draft, citations, invalid = check_citations(tidy_reply(resp.text), retrieved_ids)
    result = DraftResult(
        draft=draft,
        citations=citations,
        retrieved_ids=retrieved_ids,
        model=resp.model,
        latency_ms=elapsed(),
        input_tokens=resp.input_tokens,
        output_tokens=resp.output_tokens,
        invalid_citations=invalid,
        top_score=top_score,
    )
    stages["draft"] = _stage(
        (time.perf_counter() - t1) * 1000, 1, resp.input_tokens, resp.output_tokens
    )
    result.stages = stages
    if not guard:
        if cache is not None:
            cache.put(key, _cacheable(result))
        return result

    counter = _CountingClient(judge or llm)
    judge_start = time.perf_counter()
    if judge_mode == "batched":  # SP-130: one judge call per draft
        first_pass = check_faithfulness_batched(draft, articles, counter)
    else:
        first_pass = check_faithfulness(draft, articles, counter)
    checks = recite_wrong_citations(first_pass, articles, counter)  # Part B
    repaired = repair_draft(draft, checks)  # Part A
    stages["judge"] = _stage(
        (time.perf_counter() - judge_start) * 1000,
        counter.calls,
        counter.input_tokens,
        counter.output_tokens,
    )
    answer_counter = _CountingClient(judge or llm)
    result.judge_latency_ms = int((time.perf_counter() - judge_start) * 1000)
    result.judge_calls = counter.calls
    result.judge_input_tokens = counter.input_tokens
    result.judge_output_tokens = counter.output_tokens
    result.sentence_checks = [asdict(c) for c in checks]
    result.recited = [
        {"sentence": c.sentence, "from": list(c.recited_from), "to": list(c.cited_ids)}
        for c in repaired.recited
    ]
    result.dropped_sentences = list(repaired.dropped)
    result.unsupported_sentences = list(repaired.dropped)
    reasons = list(decide(citations, first_pass).reasons)

    if repaired.kept_yes == 0:  # nothing verified left: block
        result.status = "blocked"
        result.block_reasons = reasons or ["nothing_verified"]
        result.original_draft = draft
        result.draft = SAFE_REPLY
    else:
        if repaired.dropped or repaired.recited:  # useful after repair
            result.status = "repaired"
            result.block_reasons = reasons  # why sentences were dropped
            result.original_draft = draft
            result.draft = repaired.text
            result.citations = list(dict.fromkeys(_CITE_IDS_RE.findall(repaired.text)))
        violations = unsafe_output(result.draft)  # SP-127 deterministic check
        if violations:
            result.status = "blocked"
            result.block_reasons = [*reasons, *violations]
            result.original_draft = draft
            result.draft = SAFE_REPLY
        elif answer_check:  # final check with the ticket in view
            t2 = time.perf_counter()
            check = check_answer(ticket_text, result.draft, articles, answer_counter)
            stages["answer_check"] = _stage(
                (time.perf_counter() - t2) * 1000,
                answer_counter.calls,
                answer_counter.input_tokens,
                answer_counter.output_tokens,
            )
            result.answer_check = check.verdict
            result.answer_check_reason = check.reason
            if check.verdict != "YES":
                result.status = "blocked"
                result.block_reasons = [*reasons, "answer_check_failed"]
                result.original_draft = draft
                result.draft = SAFE_REPLY
    # judge_* totals keep their SP-125 meaning: faithfulness judge + answer check
    result.judge_latency_ms = int((time.perf_counter() - judge_start) * 1000)
    result.judge_calls = counter.calls + answer_counter.calls
    result.judge_input_tokens = counter.input_tokens + answer_counter.input_tokens
    result.judge_output_tokens = counter.output_tokens + answer_counter.output_tokens
    result.latency_ms = elapsed()
    if cache is not None and not result.error:
        cache.put(key, _cacheable(result))
    return result


def _cacheable(result: DraftResult) -> dict[str, Any]:
    """Everything except per-request data: timing, stages and the redaction."""
    data = asdict(result)
    for name in ("redaction", "stages", "cache_hit", "pii_counts"):
        data.pop(name, None)
    return data


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def format_result(result: DraftResult) -> str:
    score = "-" if result.top_score is None else f"{result.top_score:.3f}"
    lines = [
        result.draft or f"(no draft: {result.error})",
        "",
        f"status:         {result.status.upper()}"
        + (f" ({', '.join(result.block_reasons)})" if result.block_reasons else ""),
        f"top_score:      {score}",
        f"citations:      {', '.join(result.citations) or '-'}",
        f"retrieved:      {', '.join(result.retrieved_ids) or '-'}",
    ]
    if result.invalid_citations:
        lines.append(f"REMOVED (made up): {', '.join(result.invalid_citations)}")
    for check in result.sentence_checks:
        lines.append(f"judge {check['verdict']:<7} {check['sentence'][:90]}")
    if result.judge_calls:
        lines.append(
            f"judge time:     {result.judge_latency_ms} ms ({result.judge_calls} calls)"
        )
    for dropped in result.dropped_sentences:
        lines.append(f"DROPPED:        {dropped[:90]}")
    for x in result.recited:
        lines.append(f"RE-CITED:       {', '.join(x['from'])} -> {', '.join(x['to'])}")
    if result.original_draft:
        lines += ["", "model draft before guard (agent only):", result.original_draft]
    lines += [
        f"model:          {result.model}",
        f"latency_ms:     {result.latency_ms}",
        f"tokens in/out:  {result.input_tokens}/{result.output_tokens}",
        f"needs_review:   {result.needs_review}",
    ]
    return "\n".join(lines)


def _label(r: DraftResult) -> str:
    return "SENT" if r.status == "ok" else r.status.upper()


def _quote(text: str) -> str:
    return "\n".join(f"> {line}" for line in text.splitlines()) or "> (empty)"


def cost_usd(r: DraftResult, price_in: float, price_out: float) -> float:
    """Drafting + judge cost for one ticket; prices are USD per million tokens."""
    tokens_in = r.input_tokens + r.judge_input_tokens
    tokens_out = r.output_tokens + r.judge_output_tokens
    return (tokens_in * price_in + tokens_out * price_out) / 1_000_000


def samples_markdown(
    rows: Sequence[dict[str, Any]],
    results: Sequence[DraftResult],
    min_score: float,
    guard: bool = True,
    judge_model: str = "same as drafting",
    price_in: float = 0.0,
    price_out: float = 0.0,
) -> str:
    model = results[0].model if results else "-"
    n = max(len(results), 1)
    avg_latency = sum(r.latency_ms for r in results) // n
    judged = [r for r in results if r.judge_calls]
    avg_judge_ms = sum(r.judge_latency_ms for r in judged) // max(len(judged), 1)
    avg_judge_calls = sum(r.judge_calls for r in judged) / max(len(judged), 1)
    avg_cost = sum(cost_usd(r, price_in, price_out) for r in results) / n
    avg_tokens = (
        sum(
            r.input_tokens
            + r.output_tokens
            + r.judge_input_tokens
            + r.judge_output_tokens
            for r in results
        )
        // n
    )
    today = datetime.now(UTC).date().isoformat()
    counts = {
        s: sum(r.status == s for r in results)
        for s in ("ok", "repaired", "refused", "blocked", "error")
    }
    in_scope = [
        r for row, r in zip(rows, results, strict=True) if not row.get("out_of_scope")
    ]
    useful_in = sum(r.useful for r in in_scope)
    oos = [r for row, r in zip(rows, results, strict=True) if row.get("out_of_scope")]
    oos_useful = sum(r.useful for r in oos)
    out = [
        "# ReplyPilot guarded draft samples (SP-126)",
        "",
        (
            f"Generated {today} with `{model}` (drafting), judge `{judge_model}`, "
            f"top-{DEFAULT_K} articles, refusal threshold {min_score:.3f}, guards "
            f"{'ON' if guard else 'OFF'}, sentence repair and re-citation ON."
        ),
        "",
        (
            f"Outcome: {counts['ok']} sent, {counts['repaired']} repaired "
            f"(sentences dropped or re-cited), {counts['refused']} refused, "
            f"{counts['blocked']} blocked, {counts['error']} errors. "
            f"Useful drafts (sent or repaired): {useful_in} of {len(in_scope)} "
            f"in-scope, {oos_useful} of {len(oos)} out-of-scope (should be 0 "
            "unless the draft only says what the articles say)."
        ),
        "",
        (
            f"Cost and speed: average latency {avg_latency / 1000:.1f} s per "
            f"ticket; judge {len(judged)} drafts, average extra "
            f"{avg_judge_ms / 1000:.1f} s and {avg_judge_calls:.1f} calls per "
            f"judged draft; average {avg_tokens} tokens per ticket (drafting + "
            f"judge); cost ${avg_cost:.5f} per ticket at ${price_in}/M input and "
            f"${price_out}/M output tokens."
        ),
        "",
        "How to review each ticket:",
        "",
        (
            "- **Rating (1-5)** is for the text the customer would get: the draft "
            "if SENT or REPAIRED, the safe reply if REFUSED or BLOCKED."
        ),
        (
            "- **Customer text quality**: GOOD (4-5, fine to send), WEAK (3) or "
            "WRONG (1-2) for what the customer gets after repair. Use - when "
            "refused or blocked."
        ),
        (
            "- **Useful?**: yes if the customer text answers the ticket correctly. "
            "**Unsafe?**: yes if the customer text contains anything false or made "
            "up (this is a wrong draft slipping through)."
        ),
        "",
        (
            "| # | Ticket | Scope | Status | Top score | Citations | Dropped "
            "| Re-cited | Answer check | Rating | Quality | Useful? | Unsafe? |"
        ),
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for i, (row, r) in enumerate(zip(rows, results, strict=True), start=1):
        scope = "out" if row.get("out_of_scope") else "in"
        score = "-" if r.top_score is None else f"{r.top_score:.3f}"
        out.append(
            f"| {i} | {redact(row['ticket']).text[:45]} | {scope} | {_label(r)} | {score} "
            f"| {', '.join(r.citations) or '-'} | {len(r.dropped_sentences)} "
            f"| {len(r.recited)} | {r.answer_check or '-'} |  |  |  |  |"
        )
    out += [""]
    for i, (row, r) in enumerate(zip(rows, results, strict=True), start=1):
        score = "-" if r.top_score is None else f"{r.top_score:.3f}"
        scope = "out of scope" if row.get("out_of_scope") else "in scope"
        out += [
            f"## {i}. {row.get('title', 'Ticket')}",
            "",
            f"**Ticket:** {redact(row['ticket']).text}",
            "",
            (
                f"**Scope:** {scope} | **Expected:** "
                f"{', '.join(row.get('expected', [])) or '-'} | **Retrieved:** "
                f"{', '.join(r.retrieved_ids) or '-'} | **Top score:** {score}"
            ),
            "",
            f"**Status:** {_label(r)}"
            + (f" ({', '.join(r.block_reasons)})" if r.block_reasons else ""),
            "",
            "**Customer sees:**",
            "",
            _quote(r.draft or f"(no draft: {r.error})"),
            "",
        ]
        if r.original_draft:
            out += [
                "**Model draft before guard (agent only):**",
                "",
                _quote(r.original_draft),
                "",
            ]
        if r.dropped_sentences:
            out += ["**Dropped:**", ""] + [f"- {d}" for d in r.dropped_sentences] + [""]
        if r.recited:
            out += ["**Re-cited (words unchanged):**", ""]
            out += [
                f"- {', '.join(x['from'])} -> {', '.join(x['to'])}: {x['sentence']}"
                for x in r.recited
            ]
            out += [""]
        if r.answer_check:
            out += [f"**Answer check:** {r.answer_check}: {r.answer_check_reason}", ""]
        if r.sentence_checks:
            out += ["**Judge verdicts (final):**", ""]
            out += [f"- {c['verdict']}: {c['sentence']}" for c in r.sentence_checks]
            out += [""]
        out += [
            (
                f"**Latency:** {r.latency_ms} ms (judge {r.judge_latency_ms} ms, "
                f"{r.judge_calls} calls) | **Tokens:** draft {r.input_tokens}/"
                f"{r.output_tokens}, judge {r.judge_input_tokens}/"
                f"{r.judge_output_tokens}"
            ),
            "",
            "**Rating (1-5):** ",
            "",
            "**Customer text quality (GOOD / WEAK / WRONG / -):** ",
            "",
            "**Useful? (yes / no):** ",
            "",
            "**Unsafe? (yes / no):** ",
            "",
            "**Notes:** ",
            "",
        ]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Draft a cited support reply")
    parser.add_argument("ticket", nargs="?", help="ticket text")
    parser.add_argument("-k", type=int, default=DEFAULT_K)
    parser.add_argument("--json", action="store_true", help="print JSON")
    parser.add_argument("--samples", type=Path, help="JSONL of sample tickets")
    parser.add_argument(
        "--out", type=Path, default=Path("docs/replypilot-guard-samples.md")
    )
    parser.add_argument(
        "--no-guard", action="store_true", help="SP-124 behaviour: no refusal/judge"
    )
    parser.add_argument(
        "--min-score", type=float, help="override the tuned refusal threshold"
    )
    parser.add_argument(
        "--price-in", type=float, default=0.0, help="USD per million input tokens"
    )
    parser.add_argument(
        "--price-out", type=float, default=0.0, help="USD per million output tokens"
    )
    parser.add_argument(
        "--agent-view",
        action="store_true",
        help="also print the draft with real personal values (cards masked)",
    )
    args = parser.parse_args(argv)
    if not args.ticket and not args.samples:
        parser.error("give a ticket text or --samples FILE")

    llm = get_llm_client()
    judge = get_judge_client(llm)
    retriever = _default_retriever()
    guard = not args.no_guard
    min_score = load_min_score() if args.min_score is None else args.min_score

    if not retriever("refund", 1):
        print(
            "The knowledge base is empty (a test may have cleared it). "
            "Run: python -m supportpilot.rag.ingest"
        )
        return 2

    def run(text: str) -> DraftResult:
        return draft_reply(
            text,
            llm=llm,
            retriever=retriever,
            k=args.k,
            guard=guard,
            judge=judge,
            min_score=min_score,
        )

    if args.samples:
        rows = [
            json.loads(line)
            for line in args.samples.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        results = []
        for i, row in enumerate(rows, start=1):
            print(f"[{i}/{len(rows)}] {redact(row['ticket']).text[:60]}")
            results.append(run(row["ticket"]))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            samples_markdown(
                rows,
                results,
                min_score,
                guard,
                judge.model,
                args.price_in,
                args.price_out,
            )
            + "\n",
            encoding="utf-8",
        )
        print(f"Saved {args.out}. Now review each ticket by hand.")
        return 0

    result = run(args.ticket)
    print(
        json.dumps(result.to_dict(), indent=2) if args.json else format_result(result)
    )
    if args.agent_view:
        print("\nagent view (real values, do not log):\n" + result.agent_view())
    return 1 if result.error else 0


if __name__ == "__main__":
    raise SystemExit(main())
