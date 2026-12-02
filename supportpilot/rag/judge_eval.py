"""Measure the faithfulness judge on a hand-labeled dev set (SP-125).

data/eval/judge_dev.jsonl holds claims written against the help articles
(none taken from the sample tickets), each labeled YES, PARTLY or NO.

The guard blocks anything that is not YES, so the numbers that matter are:
    good blocked  label YES, judge said PARTLY/NO  (over-blocking)
    bad passed    label PARTLY/NO, judge said YES  (hallucination slips through)

Usage:
    python -m supportpilot.rag.judge_eval
    REPLYPILOT_JUDGE_MODEL=llama3.1:8b python -m supportpilot.rag.judge_eval
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from .chunker import load_articles
from .guard import (
    JUDGE_SYSTEM_PROMPT,
    build_judge_prompt,
    get_judge_client,
    parse_verdict,
)
from .llm import LLMClient, LLMError, get_llm_client
from .prompt import PromptArticle

JUDGE_DEV = Path("data/eval/judge_dev.jsonl")
HELP_CENTER = Path("data/help_center")


@dataclass(frozen=True)
class JudgeCase:
    claim: str
    article_ids: tuple[str, ...]
    label: str


@dataclass(frozen=True)
class JudgeReport:
    n: int
    exact: int
    good_blocked: list[str]
    bad_passed: list[str]
    rows: list[tuple[str, str, str]]  # (label, verdict, claim)

    @property
    def binary_accuracy(self) -> float:
        wrong = len(self.good_blocked) + len(self.bad_passed)
        return round((self.n - wrong) / self.n, 3) if self.n else 0.0


def load_cases(path: Path = JUDGE_DEV) -> list[JudgeCase]:
    cases = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            if row["label"] not in ("YES", "PARTLY", "NO"):
                raise ValueError(f"bad label {row['label']!r}")
            cases.append(
                JudgeCase(row["claim"], tuple(row["article_ids"]), row["label"])
            )
    return cases


def run_judge(
    cases: Sequence[JudgeCase],
    judge: LLMClient,
    articles: dict[str, PromptArticle],
) -> JudgeReport:
    rows: list[tuple[str, str, str]] = []
    for case in cases:
        sources = [articles[a] for a in case.article_ids]
        try:
            resp = judge.generate(
                JUDGE_SYSTEM_PROMPT, build_judge_prompt(case.claim, sources)
            )
            verdict = parse_verdict(resp.text)
        except LLMError:
            verdict = "ERROR"
        rows.append((case.label, verdict, case.claim))
    return JudgeReport(
        n=len(rows),
        exact=sum(label == verdict for label, verdict, _ in rows),
        good_blocked=[c for label, v, c in rows if label == "YES" and v != "YES"],
        bad_passed=[c for label, v, c in rows if label != "YES" and v == "YES"],
        rows=rows,
    )


def format_report(report: JudgeReport, model: str) -> str:
    lines = [f"Judge eval: {report.n} labeled claims, judge model {model}", ""]
    lines += [
        f"  {label:<6} -> {v:<6} {'OK ' if (label == 'YES') == (v == 'YES') else 'BAD'} {c[:70]}"
        for label, v, c in report.rows
    ]
    lines += [
        "",
        f"exact match (3-way):   {report.exact}/{report.n}",
        f"pass/block accuracy:   {report.binary_accuracy:.3f}",
        f"good blocked (YES judged not YES): {len(report.good_blocked)}",
        f"bad passed (NO/PARTLY judged YES): {len(report.bad_passed)}",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate the faithfulness judge")
    parser.add_argument("--cases", type=Path, default=JUDGE_DEV)
    args = parser.parse_args(argv)
    judge = get_judge_client(get_llm_client())
    articles = {
        a.article_id: PromptArticle(a.article_id, a.title, a.body)
        for a in load_articles(HELP_CENTER)
    }
    report = run_judge(load_cases(args.cases), judge, articles)
    print(format_report(report, judge.model))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
