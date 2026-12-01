"""Tune the refusal threshold on the DEV set only (SP-125).

Should ANSWER: dev questions (data/eval/retrieval_dev.jsonl) whose expected
article is in the top 3, so a good draft is possible.
Should REFUSE: out-of-scope dev questions (data/eval/out_of_scope_dev.jsonl)
and dev questions where retrieval missed the expected article (the draft
would be built on the wrong article, like SP-124 sample #8).
The held-out set is never read here.

Rule: refuse as many should-refuse questions as possible while refusing at
most MAX_ANSWERABLE_REFUSED should-answer ones; place the cut halfway between
neighbouring scores so small score wobbles do not flip results.

Usage:
    python -m supportpilot.rag.tune_threshold            # print + save
    python -m supportpilot.rag.tune_threshold --dry-run  # print only
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

from .guard import THRESHOLD_FILE

DEV_ANSWERABLE = Path("data/eval/retrieval_dev.jsonl")
DEV_OUT_OF_SCOPE = Path("data/eval/out_of_scope_dev.jsonl")
MAX_ANSWERABLE_REFUSED = 1

Retrieve = Callable[[str], tuple[float, list[str]]]  # -> (top score, top-3 ids)


@dataclass(frozen=True)
class ScoredQuestion:
    question: str
    top_score: float
    answerable: bool  # True = should answer (retrieval found the right article)
    kind: str = ""  # answerable | retrieval_miss | out_of_scope


@dataclass(frozen=True)
class ThresholdChoice:
    min_score: float
    answerable_refused: int
    out_of_scope_refused: int  # all should-refuse questions refused
    n_answerable: int
    n_out_of_scope: int


def _rows(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def count_refused(scored: Sequence[ScoredQuestion], t: float) -> tuple[int, int]:
    """(should-answer refused, should-refuse refused) at threshold t."""
    ans = sum(q.answerable and q.top_score < t for q in scored)
    oos = sum((not q.answerable) and q.top_score < t for q in scored)
    return ans, oos


def choose_threshold(
    scored: Sequence[ScoredQuestion],
    max_answerable_refused: int = MAX_ANSWERABLE_REFUSED,
) -> ThresholdChoice:
    """Most should-refuse refusals with <= max should-answer refusals."""
    values = sorted({round(q.top_score, 4) for q in scored})
    cuts = [values[0] - 0.01]
    cuts += [round((a + b) / 2, 4) for a, b in pairwise(values)]
    cuts += [values[-1] + 0.01]

    best: tuple[int, int, float] | None = None  # (oos, -ans, -t)
    for t in cuts:
        ans, oos = count_refused(scored, t)
        if ans > max_answerable_refused:
            continue
        key = (oos, -ans, -t)  # most refused, then fewest wrong, then lowest t
        if best is None or key > best:
            best = key
    assert best is not None  # the lowest cut always qualifies
    t = -best[2]
    ans, oos = count_refused(scored, t)
    return ThresholdChoice(
        min_score=t,
        answerable_refused=ans,
        out_of_scope_refused=oos,
        n_answerable=sum(q.answerable for q in scored),
        n_out_of_scope=sum(not q.answerable for q in scored),
    )


def score_dev_set(retrieve: Retrieve) -> list[ScoredQuestion]:
    scored: list[ScoredQuestion] = []
    for row in _rows(DEV_ANSWERABLE):
        q = str(row["question"])
        score, ids = retrieve(q)
        found = bool(set(ids) & set(row["expected_article_ids"]))
        kind = "answerable" if found else "retrieval_miss"
        scored.append(ScoredQuestion(q, score, found, kind))
    for row in _rows(DEV_OUT_OF_SCOPE):
        q = str(row["question"])
        score, _ = retrieve(q)
        scored.append(ScoredQuestion(q, score, False, "out_of_scope"))
    return scored


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Tune refusal threshold (dev only)")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--out", type=Path, default=THRESHOLD_FILE)
    args = parser.parse_args(argv)

    from .embedder import get_embedder
    from .search import search
    from .store import KBStore, get_kb_engine

    store = KBStore(get_kb_engine())
    embedder = get_embedder()

    def retrieve(text: str) -> tuple[float, list[str]]:
        hits = search(text, store, embedder, k=3)
        return (hits[0].score if hits else 0.0), [h.article_id for h in hits]

    scored = score_dev_set(retrieve)
    print(f"{'score':>6}  {'type':<15} question")
    for q in sorted(scored, key=lambda q: q.top_score):
        print(f"{q.top_score:6.3f}  {q.kind.upper():<15} {q.question}")

    choice = choose_threshold(scored)
    misses = [q for q in scored if q.kind == "retrieval_miss"]
    miss_refused = sum(q.top_score < choice.min_score for q in misses)
    print(
        f"\nChosen threshold {choice.min_score:.3f}: refuses "
        f"{choice.out_of_scope_refused}/{choice.n_out_of_scope} should-refuse "
        f"(incl. {miss_refused}/{len(misses)} retrieval misses) and "
        f"{choice.answerable_refused}/{choice.n_answerable} should-answer "
        "dev questions."
    )
    if not args.dry_run:
        payload = {
            "min_score": choice.min_score,
            "model_name": embedder.model_name,
            "tuned_on": "dev only: retrieval_dev.jsonl + out_of_scope_dev.jsonl",
            "rule": (
                "max should-refuse refused (out of scope or retrieval miss), "
                f"should-answer refused <= {MAX_ANSWERABLE_REFUSED}"
            ),
            "should_answer_refused": choice.answerable_refused,
            "should_refuse_refused": choice.out_of_scope_refused,
            "retrieval_misses_refused": miss_refused,
            "n_should_answer": choice.n_answerable,
            "n_should_refuse": choice.n_out_of_scope,
        }
        args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(f"Saved {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
