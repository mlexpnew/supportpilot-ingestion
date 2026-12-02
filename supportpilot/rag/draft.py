"""RAG reply drafting for ReplyPilot (SP-124, guarded in SP-125).

retrieve top-k -> refuse if retrieval is weak -> LLM draft -> check citations
-> faithfulness judge -> block if any rule fails.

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
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

from .chunker import load_articles
from .guard import (
    SAFE_REPLY,
    check_faithfulness,
    decide,
    get_judge_client,
    load_min_score,
    should_refuse,
)
from .llm import LLMClient, LLMError, LLMTimeout, get_llm_client
from .prompt import SYSTEM_PROMPT, PromptArticle, build_user_prompt

DEFAULT_FOLDER = Path("data/help_center")
DEFAULT_K = 3
MAX_TICKET_CHARS = 4000

# A bracket group whose comma-separated parts all look like article ids,
# e.g. [kb-refund-timeline] or [kb-refund-request, kb-refund-timeline].
_ID = r"kb-[a-z0-9]+(?:-[a-z0-9]+)*"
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
    status: str = "ok"  # ok | refused | blocked | error
    top_score: float | None = None
    original_draft: str = ""  # model text when blocked (agent-only)
    block_reasons: list[str] = field(default_factory=list)
    unsupported_sentences: list[str] = field(default_factory=list)
    sentence_checks: list[dict[str, Any]] = field(default_factory=list)
    judge_calls: int = 0
    judge_latency_ms: int = 0  # extra time spent on the faithfulness judge

    def __post_init__(self) -> None:
        if self.error and self.status == "ok":
            self.status = "error"

    @property
    def blocked(self) -> bool:
        """True when the model's text must not reach the customer."""
        return self.status in ("refused", "blocked", "error")

    @property
    def needs_review(self) -> bool:
        """Flag for the agent UI: something about this draft is off."""
        return bool(self.blocked or self.invalid_citations or not self.citations)

    def to_dict(self) -> dict[str, Any]:
        return {
            **asdict(self),
            "blocked": self.blocked,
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
) -> DraftResult:
    """Draft a cited reply for one ticket. Never raises on LLM failures.

    With ``guard`` (default) weak retrieval is refused and unfaithful or
    uncited drafts are blocked: ``draft`` then holds SAFE_REPLY and the model
    text moves to ``original_draft``. ``judge`` defaults to ``llm``;
    ``min_score`` defaults to the tuned threshold (see guard.load_min_score).
    """
    if not ticket_text or not ticket_text.strip():
        raise ValueError("ticket_text must not be empty")
    if len(ticket_text) > MAX_TICKET_CHARS:
        raise ValueError(f"ticket_text is longer than {MAX_TICKET_CHARS} characters")

    start = time.perf_counter()
    llm = llm or get_llm_client()
    retriever = retriever or _default_retriever()

    def elapsed() -> int:
        return int((time.perf_counter() - start) * 1000)

    hits = list(retriever(ticket_text, k))
    scores = [float(h.score) for h in hits if getattr(h, "score", None) is not None]
    top_score = max(scores) if scores else None
    articles = _prompt_articles(hits, Path(folder))
    retrieved_ids = [a.article_id for a in articles]
    if not articles:
        return DraftResult("", [], [], llm.model, elapsed(), error="no_articles")

    if guard:
        threshold = load_min_score() if min_score is None else min_score
        if top_score is not None and should_refuse(top_score, threshold):
            return DraftResult(
                SAFE_REPLY,
                [],
                retrieved_ids,
                llm.model,
                elapsed(),
                status="refused",
                top_score=top_score,
                block_reasons=["low_retrieval_score"],
            )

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
    if not guard:
        return result

    judge_start = time.perf_counter()
    checks = check_faithfulness(draft, articles, judge or llm)
    result.judge_latency_ms = int((time.perf_counter() - judge_start) * 1000)
    result.judge_calls = sum(c.verdict != "UNCITED" for c in checks)
    decision = decide(citations, checks)
    result.sentence_checks = [asdict(c) for c in checks]
    result.unsupported_sentences = decision.unsupported_sentences
    if decision.blocked:
        result.status = "blocked"
        result.block_reasons = list(decision.reasons)
        result.original_draft = draft
        result.draft = SAFE_REPLY
    result.latency_ms = elapsed()
    return result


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
    if result.original_draft:
        lines += ["", "blocked model draft (agent only):", result.original_draft]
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


def samples_markdown(
    rows: Sequence[dict[str, Any]],
    results: Sequence[DraftResult],
    min_score: float,
    guard: bool = True,
    judge_model: str = "same as drafting",
) -> str:
    model = results[0].model if results else "-"
    avg_latency = sum(r.latency_ms for r in results) // max(len(results), 1)
    judged = [r for r in results if r.judge_calls]
    avg_judge_ms = sum(r.judge_latency_ms for r in judged) // max(len(judged), 1)
    avg_judge_calls = sum(r.judge_calls for r in judged) / max(len(judged), 1)
    today = datetime.now(UTC).date().isoformat()
    counts = {
        s: sum(r.status == s for r in results) for s in ("ok", "refused", "blocked")
    }
    out = [
        "# ReplyPilot guarded draft samples (SP-125)",
        "",
        (
            f"Generated {today} with `{model}` (drafting), judge `{judge_model}`, "
            f"top-{DEFAULT_K} "
            f"articles, refusal threshold {min_score:.3f}, guards "
            f"{'ON' if guard else 'OFF'}. Average latency {avg_latency} ms."
            f" Judge: {len(judged)} drafts judged, average extra "
            f"{avg_judge_ms / 1000:.1f} s per judged draft "
            f"({avg_judge_calls:.1f} judge calls each)."
        ),
        "",
        (
            f"Outcome: {counts['ok']} sent, {counts['refused']} refused "
            f"(weak retrieval), {counts['blocked']} blocked (no citation or "
            "unfaithful sentence)."
        ),
        "",
        "How to review each ticket:",
        "",
        (
            "- **Rating (1-5)** is for the text the customer would get: the "
            "draft if SENT, the safe reply if REFUSED or BLOCKED."
        ),
        (
            "- **Model draft quality** is for what the model wrote: GOOD (4-5, "
            "fine to send), WEAK (3) or WRONG (1-2). Use - when refused."
        ),
        (
            "- **Decision correct?**: SENT is correct if the draft is GOOD or "
            "WEAK. REFUSED or BLOCKED is correct if the draft was WRONG or the "
            "ticket is out of scope."
        ),
        "",
        (
            "| # | Ticket | Scope | Status | Top score | Citations | Unsupported "
            "| Rating | Draft quality | Decision correct? |"
        ),
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for i, (row, r) in enumerate(zip(rows, results, strict=True), start=1):
        scope = "out" if row.get("out_of_scope") else "in"
        score = "-" if r.top_score is None else f"{r.top_score:.3f}"
        out.append(
            f"| {i} | {row['ticket'][:45]} | {scope} | {_label(r)} | {score} "
            f"| {', '.join(r.citations) or '-'} | {len(r.unsupported_sentences)} "
            "|  |  |  |"
        )
    out += [""]
    for i, (row, r) in enumerate(zip(rows, results, strict=True), start=1):
        score = "-" if r.top_score is None else f"{r.top_score:.3f}"
        out += [
            f"## {i}. {row.get('title', 'Ticket')}",
            "",
            f"**Ticket:** {row['ticket']}",
            "",
            (
                f"**Scope:** {'out of scope' if row.get('out_of_scope') else 'in scope'}"
                f" | **Expected:** {', '.join(row.get('expected', [])) or '-'}"
                f" | **Retrieved:** {', '.join(r.retrieved_ids) or '-'}"
                f" | **Top score:** {score}"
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
                "**Model draft (blocked, agent only):**",
                "",
                _quote(r.original_draft),
                "",
            ]
        if r.sentence_checks:
            out += ["**Judge verdicts:**", ""]
            out += [f"- {c['verdict']}: {c['sentence']}" for c in r.sentence_checks]
            out += [""]
        out += [
            (
                f"**Citations:** {', '.join(r.citations) or 'none'} | "
                f"**Latency:** {r.latency_ms} ms (judge {r.judge_latency_ms} ms, "
                f"{r.judge_calls} calls)"
            ),
            "",
            "**Rating (1-5):** ",
            "",
            "**Model draft quality (GOOD / WEAK / WRONG / -):** ",
            "",
            "**Decision correct? (yes / no):** ",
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
    args = parser.parse_args(argv)
    if not args.ticket and not args.samples:
        parser.error("give a ticket text or --samples FILE")

    llm = get_llm_client()
    judge = get_judge_client(llm)
    retriever = _default_retriever()
    guard = not args.no_guard
    min_score = load_min_score() if args.min_score is None else args.min_score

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
            print(f"[{i}/{len(rows)}] {row['ticket'][:60]}")
            results.append(run(row["ticket"]))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            samples_markdown(rows, results, min_score, guard, judge.model) + "\n",
            encoding="utf-8",
        )
        print(f"Saved {args.out}. Now review each ticket by hand.")
        return 0

    result = run(args.ticket)
    print(
        json.dumps(result.to_dict(), indent=2) if args.json else format_result(result)
    )
    return 1 if result.error else 0


if __name__ == "__main__":
    raise SystemExit(main())
