"""Measure the final answer check on a hand-labeled dev set (SP-126).

data/eval/answer_check_dev.jsonl holds ticket + reply pairs written against
the help articles (none taken from the sample tickets), each labeled YES
(send) or NO (block), in four types:

    correct              right and relevant                     -> YES
    faithful_irrelevant  true, but answers a different question -> NO
    partial              answers only part of the question      -> NO
    wrong_condition      applies a rule to the wrong situation  -> NO

The numbers that matter:
    correct blocked  label YES, check said NO  (good replies lost)
    wrong passed     label NO, check said YES  (bad replies sent)

Usage:
    REPLYPILOT_JUDGE_MODEL=qwen2.5:14b python -m supportpilot.rag.answer_check_eval
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from .chunker import load_articles
from .guard import check_answer, get_judge_client
from .llm import LLMClient, get_llm_client
from .prompt import PromptArticle

ANSWER_DEV = Path("data/eval/answer_check_dev.jsonl")
HELP_CENTER = Path("data/help_center")
TYPES = ("correct", "faithful_irrelevant", "partial", "wrong_condition")


@dataclass(frozen=True)
class AnswerCase:
    ticket: str
    reply: str
    article_ids: tuple[str, ...]
    label: str  # YES | NO
    type: str


@dataclass(frozen=True)
class AnswerRow:
    case: AnswerCase
    verdict: str  # YES | NO | ERROR
    reason: str


@dataclass(frozen=True)
class AnswerReport:
    rows: list[AnswerRow]

    @property
    def n(self) -> int:
        return len(self.rows)

    @property
    def correct_blocked(self) -> list[AnswerRow]:
        return [r for r in self.rows if r.case.label == "YES" and r.verdict != "YES"]

    @property
    def wrong_passed(self) -> list[AnswerRow]:
        return [r for r in self.rows if r.case.label == "NO" and r.verdict == "YES"]

    @property
    def accuracy(self) -> float:
        wrong = len(self.correct_blocked) + len(self.wrong_passed)
        return round((self.n - wrong) / self.n, 3) if self.n else 0.0

    def by_type(self) -> dict[str, tuple[int, int]]:
        """type -> (right decisions, total)."""
        out: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for r in self.rows:
            right = (r.verdict == "YES") == (r.case.label == "YES")
            out[r.case.type][0] += int(right)
            out[r.case.type][1] += 1
        return {t: (v[0], v[1]) for t, v in out.items()}


def load_cases(path: Path = ANSWER_DEV) -> list[AnswerCase]:
    cases = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row["label"] not in ("YES", "NO"):
            raise ValueError(f"bad label {row['label']!r}")
        if row["type"] not in TYPES:
            raise ValueError(f"bad type {row['type']!r}")
        cases.append(
            AnswerCase(
                row["ticket"],
                row["reply"],
                tuple(row["article_ids"]),
                row["label"],
                row["type"],
            )
        )
    return cases


def run_answer_check(
    cases: Sequence[AnswerCase],
    judge: LLMClient,
    articles: dict[str, PromptArticle],
) -> AnswerReport:
    rows = []
    for case in cases:
        sources = [articles[a] for a in case.article_ids]
        check = check_answer(case.ticket, case.reply, sources, judge)
        rows.append(AnswerRow(case, check.verdict, check.reason))
    return AnswerReport(rows)


def format_report(report: AnswerReport, model: str) -> str:
    lines = [f"Answer-check eval: {report.n} labeled pairs, judge model {model}", ""]
    for r in report.rows:
        ok = (r.verdict == "YES") == (r.case.label == "YES")
        lines.append(
            f"  {r.case.label:<3} -> {r.verdict:<5} {'OK ' if ok else 'BAD'} "
            f"{r.case.type:<19} {r.case.ticket[:55]}"
        )
        if not ok:
            lines.append(f"        reason: {r.reason[:110]}")
    lines += ["", "by type (right / total):"]
    for t, (right, total) in sorted(report.by_type().items()):
        lines.append(f"  {t:<19} {right}/{total}")
    lines += [
        "",
        f"accuracy:                          {report.accuracy:.3f}",
        f"correct blocked (YES judged NO):   {len(report.correct_blocked)}",
        f"wrong passed (NO judged YES):      {len(report.wrong_passed)}",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate the final answer check")
    parser.add_argument("--cases", type=Path, default=ANSWER_DEV)
    args = parser.parse_args(argv)
    judge = get_judge_client(get_llm_client())
    articles = {
        a.article_id: PromptArticle(a.article_id, a.title, a.body)
        for a in load_articles(HELP_CENTER)
    }
    report = run_answer_check(load_cases(args.cases), judge, articles)
    print(format_report(report, judge.model))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
