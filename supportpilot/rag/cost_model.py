"""ReplyPilot cost model: latency, tokens and money per ticket (SP-130 Part B).

    python -m supportpilot.rag.cost_model --label baseline

Runs the dev samples through the full pipeline with the current settings and
records each stage: retrieval, draft, judge (faithfulness + re-citation) and
answer check. Then it prices one ticket two ways:

- Local: machine time per ticket x an hourly hardware cost (an assumption,
  passed with --local-usd-per-hour; default 0.08 USD/hour = a 2,000 USD Mac
  over 3 years plus electricity).
- claude-haiku-5-5 at the list price (USD per million tokens, prompts up to
  100K tokens): 0.10 input, 0.50 output. Source: Anthropic pricing page,
  https://platform.claude.com/docs/en/about-claude/pricing (checked
  2026-12-08). Token counts come from the local models' tokenizers, so the
  Haiku figure is an estimate: Claude's tokenizer counts differently.

Monthly projections use 30 days at 200, 1,000 and 5,000 tickets per day.
Ticket text is never written to the output: only numbers.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .cache import DraftCache
from .draft import DraftResult, draft_reply
from .guard import get_judge_client
from .llm import get_llm_client

SAMPLES = Path("data/eval/draft_samples.jsonl")
OUT_DIR = Path("reports")
STAGES = ("retrieval", "draft", "judge", "answer_check")
HAIKU = {"input": 0.10, "output": 0.50}  # USD per million tokens, <=100K prompt
HAIKU_SOURCE = "https://platform.claude.com/docs/en/about-claude/pricing"
DEFAULT_LOCAL_USD_PER_HOUR = 0.08
VOLUMES = (200, 1000, 5000)
SECONDS_PER_DAY = 24 * 3600


def stage_summary(results: Sequence[DraftResult]) -> dict[str, dict[str, float]]:
    """Mean per ticket for each stage (tickets that skip a stage count as 0)."""
    n = max(len(results), 1)
    out: dict[str, dict[str, float]] = {}
    for stage in STAGES:
        rows = [r.stages.get(stage, {}) for r in results]
        out[stage] = {
            key: round(sum(row.get(key, 0) for row in rows) / n, 1)
            for key in ("ms", "calls", "input_tokens", "output_tokens")
        }
    return out


def per_ticket_cost(
    stages: dict[str, dict[str, float]], local_usd_per_hour: float
) -> dict[str, float]:
    total_ms = sum(s["ms"] for s in stages.values())
    tokens_in = sum(s["input_tokens"] for s in stages.values())
    tokens_out = sum(s["output_tokens"] for s in stages.values())
    return {
        "seconds": round(total_ms / 1000, 2),
        "input_tokens": round(tokens_in),
        "output_tokens": round(tokens_out),
        "local_usd": round(total_ms / 1000 / 3600 * local_usd_per_hour, 6),
        "haiku_usd": round(
            (tokens_in * HAIKU["input"] + tokens_out * HAIKU["output"]) / 1e6, 6
        ),
    }


def projections(cost: dict[str, float]) -> list[dict[str, float]]:
    """Monthly cost and how many local machines (one ticket at a time) are needed."""
    rows = []
    for per_day in VOLUMES:
        busy = per_day * cost["seconds"] / SECONDS_PER_DAY  # machine-days per day
        rows.append(
            {
                "tickets_per_day": per_day,
                "local_usd_month": round(cost["local_usd"] * per_day * 30, 2),
                "haiku_usd_month": round(cost["haiku_usd"] * per_day * 30, 2),
                "local_machine_load": round(busy, 2),
                "local_machines_needed": max(1, math.ceil(busy)),
            }
        )
    return rows


def quality(results: Sequence[DraftResult], rows: Sequence[dict[str, Any]]) -> dict:
    """Script-level counts (hand review still decides useful/unsafe)."""
    in_scope = [
        r for r, row in zip(results, rows, strict=True) if not row.get("out_of_scope")
    ]
    return {
        "tickets": len(results),
        "sent_or_repaired_in_scope": sum(r.useful for r in in_scope),
        "in_scope": len(in_scope),
        "refused": sum(r.status == "refused" for r in results),
        "blocked": sum(r.status == "blocked" for r in results),
        "status_by_ticket": [r.status for r in results],
        # redacted customer text per ticket, to prove quality is unchanged
        "customer_texts": [r.draft for r in results],
    }


def run(
    rows: Sequence[dict[str, Any]],
    *,
    label: str,
    local_usd_per_hour: float = DEFAULT_LOCAL_USD_PER_HOUR,
    llm: Any = None,
    judge: Any = None,
    retriever: Any = None,
    judge_mode: str = "per_sentence",
    use_cache: bool = False,
) -> dict[str, Any]:
    llm = llm or get_llm_client()
    judge = judge or get_judge_client(llm)
    cache = DraftCache() if use_cache else None

    def one_pass(name: str) -> list[DraftResult]:
        out = []
        for i, row in enumerate(rows, start=1):
            print(f"[{name} {i}/{len(rows)}]")  # no ticket text in output
            out.append(
                draft_reply(
                    row["ticket"],
                    llm=llm,
                    judge=judge,
                    retriever=retriever,
                    judge_mode=judge_mode,
                    cache=cache,
                )
            )
        return out

    results = one_pass("first")
    stages = stage_summary(results)
    cost = per_ticket_cost(stages, local_usd_per_hour)
    repeat = None
    if cache is not None:  # the same tickets again: every one should be a hit
        again = one_pass("repeat")
        repeat = {
            "cache_hits": sum(r.cache_hit for r in again),
            "per_ticket": per_ticket_cost(stage_summary(again), local_usd_per_hour),
            "same_customer_text": [a.draft for a in again]
            == [r.draft for r in results],
        }
    return {
        "label": label,
        "judge_mode": judge_mode,
        "cache": repeat,
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "drafter": llm.model,
        "judge": judge.model,
        "local_usd_per_hour": local_usd_per_hour,
        "haiku_price_per_mtok": HAIKU,
        "haiku_price_source": HAIKU_SOURCE,
        "stages": stages,
        "per_ticket": cost,
        "monthly": projections(cost),
        "quality": quality(results, rows),
        "latency_p50_s": round(
            statistics.median(r.latency_ms for r in results) / 1000, 2
        ),
    }


def report_markdown(r: dict[str, Any]) -> str:
    c = r["per_ticket"]
    lines = [
        f"# ReplyPilot cost per ticket: {r['label']} (SP-130 Part B)",
        "",
        (
            f"Generated {r['generated']}. Drafter `{r['drafter']}`, judge `{r['judge']}`, "
            f"{r['quality']['tickets']} dev tickets. Means per ticket; a stage a ticket "
            "skips (for example a refusal) counts as 0."
        ),
        "",
        "| Stage | ms | LLM calls | Input tokens | Output tokens |",
        "|---|---|---|---|---|",
    ]
    for stage, s in r["stages"].items():
        calls = "-" if stage == "retrieval" else s["calls"]
        lines.append(
            f"| {stage} | {s['ms']:.0f} | {calls} | {s['input_tokens']:.0f} "
            f"| {s['output_tokens']:.0f} |"
        )
    lines += [
        (
            f"| **Total** | **{c['seconds'] * 1000:.0f}** | | **{c['input_tokens']}** "
            f"| **{c['output_tokens']}** |"
        ),
        "",
        "| Cost per ticket | USD |",
        "|---|---|",
        (
            f"| Local (machine time at {r['local_usd_per_hour']} USD/hour) | "
            f"{c['local_usd']:.5f} |"
        ),
        f"| claude-haiku-5-5 list price (estimate) | {c['haiku_usd']:.5f} |",
        "",
        "| Tickets per day | Local per month | Haiku per month | Local machine load |",
        "|---|---|---|---|",
    ]
    for m in r["monthly"]:
        lines.append(
            f"| {m['tickets_per_day']:,} | {m['local_usd_month']:.2f} USD "
            f"| {m['haiku_usd_month']:.2f} USD | {m['local_machine_load']:.2f} "
            f"(about {m['local_machines_needed']} machine(s)) |"
        )
    q = r["quality"]
    lines += [
        "",
        (
            f"Quality (script count, hand review decides): {q['sent_or_repaired_in_scope']} "
            f"of {q['in_scope']} in-scope drafts sent or repaired, {q['refused']} refused, "
            f"{q['blocked']} blocked."
        ),
        "",
        (
            f"Haiku price: 0.10 USD input and 0.50 USD output per million tokens "
            f"(prompts up to 100K tokens), from {r['haiku_price_source']}. Local token "
            "counts are used, so the Haiku figure is an estimate."
        ),
        "",
    ]
    return "\n".join(lines)


def compare_markdown(before: dict[str, Any], after: dict[str, Any]) -> str:
    """Cost saved and whether the customer text changed, ticket by ticket."""
    b, a = before["per_ticket"], after["per_ticket"]
    qb, qa = before["quality"], after["quality"]

    def pct(x: float, y: float) -> str:
        return f"{(y - x) / x:+.0%}" if x else "-"

    lines = [
        f"# ReplyPilot cost comparison: {before['label']} vs {after['label']}",
        "",
        "| Per ticket | Before | After | Change |",
        "|---|---|---|---|",
        f"| Seconds | {b['seconds']} | {a['seconds']} | {pct(b['seconds'], a['seconds'])} |",
        (
            f"| Judge calls | {before['stages']['judge']['calls']} "
            f"| {after['stages']['judge']['calls']} | "
            f"{pct(before['stages']['judge']['calls'], after['stages']['judge']['calls'])} |"
        ),
        (
            f"| Input tokens | {b['input_tokens']} | {a['input_tokens']} "
            f"| {pct(b['input_tokens'], a['input_tokens'])} |"
        ),
        (
            f"| Output tokens | {b['output_tokens']} | {a['output_tokens']} "
            f"| {pct(b['output_tokens'], a['output_tokens'])} |"
        ),
        (
            f"| Haiku USD | {b['haiku_usd']:.5f} | {a['haiku_usd']:.5f} "
            f"| {pct(b['haiku_usd'], a['haiku_usd'])} |"
        ),
        "",
        (
            f"Script quality: before {qb['sent_or_repaired_in_scope']}/{qb['in_scope']} "
            f"in-scope sent or repaired, after {qa['sent_or_repaired_in_scope']}/"
            f"{qa['in_scope']}."
        ),
        "",
        "| Ticket | Before | After | Customer text |",
        "|---|---|---|---|",
    ]
    texts_b = qb.get("customer_texts") or [None] * len(qb["status_by_ticket"])
    texts_a = qa.get("customer_texts") or [None] * len(qa["status_by_ticket"])
    for i, (sb, sa, tb, ta) in enumerate(
        zip(
            qb["status_by_ticket"],
            qa["status_by_ticket"],
            texts_b,
            texts_a,
            strict=True,
        ),
        start=1,
    ):
        same = "same" if tb == ta else "**changed: review by hand**"
        lines.append(f"| {i} | {sb} | {sa} | {same} |")
    if after.get("cache"):
        c = after["cache"]
        lines += [
            "",
            (
                f"Cache (same tickets sent again): {c['cache_hits']} hits, "
                f"{c['per_ticket']['seconds']} s and {c['per_ticket']['input_tokens']} "
                f"input tokens per repeated ticket; same customer text: "
                f"{c['same_customer_text']}."
            ),
        ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SP-130 ReplyPilot cost model")
    parser.add_argument("--label", default="baseline")
    parser.add_argument("--samples", type=Path, default=SAMPLES)
    parser.add_argument(
        "--local-usd-per-hour", type=float, default=DEFAULT_LOCAL_USD_PER_HOUR
    )
    parser.add_argument(
        "--judge-mode", choices=("per_sentence", "batched"), default="per_sentence"
    )
    parser.add_argument(
        "--cache", action="store_true", help="run twice; the second pass is repeats"
    )
    parser.add_argument(
        "--compare",
        nargs=2,
        metavar=("BEFORE_JSON", "AFTER_JSON"),
        help="compare two saved runs instead of running",
    )
    args = parser.parse_args(argv)
    if args.compare:
        before, after = (json.loads(Path(f).read_text()) for f in args.compare)
        out = Path("docs/replypilot-cost-comparison.md")
        out.write_text(compare_markdown(before, after), encoding="utf-8")
        print(f"Saved {out}.")
        print(compare_markdown(before, after))
        return 0
    rows = [
        json.loads(line)
        for line in args.samples.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    result = run(
        rows,
        label=args.label,
        local_usd_per_hour=args.local_usd_per_hour,
        judge_mode=args.judge_mode,
        use_cache=args.cache,
    )
    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / f"cost_{args.label}.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    out_md = Path("docs") / f"replypilot-cost-{args.label}.md"
    out_md.write_text(report_markdown(result), encoding="utf-8")
    c = result["per_ticket"]
    print(
        f"Saved {out_md}. Per ticket: {c['seconds']} s, {c['input_tokens']} in / "
        f"{c['output_tokens']} out tokens, local {c['local_usd']:.5f} USD, "
        f"Haiku {c['haiku_usd']:.5f} USD."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
