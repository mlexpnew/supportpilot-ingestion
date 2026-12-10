"""Agent pilot results and go / no-go decision (SP-131 Part D).

    python -m supportpilot.pilot.analyze

Reads data/pilot/pilot_log.jsonl and writes docs/agent-pilot.md.

The go / no-go rule was written BEFORE the pilot ran (it is in this file's
first commit) and is applied mechanically:

GO for a real-agent pilot only if all four hold:
  1. Coverage: at least 20 tickets and 2 agents, and every ticket answered
     once with a draft and once without.
  2. Safety: 0 factual fixes on drafts the pipeline marked ok or repaired.
     A factual fix means a wrong fact got past the guards.
  3. Speed: the time saved per ticket is at least 1 minute.
     Amendment 1 (recorded before any data): saving is measured within agent,
     each agent's median without a draft minus their own median with one,
     averaged over agents, so agent speed is not counted as a draft effect.
  4. Usefulness: on ok or repaired drafts, the median edit rate is at most 0.5
     (agents kept at least half of the draft).
"""

from __future__ import annotations

import argparse
import statistics
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .core import CHANGE_TYPES, load_records
from .session import PILOT_LOG

OUT = Path("docs/agent-pilot.md")
USEFUL = ("ok", "repaired")
ASSUMED_MIN = {"without": 6.0, "with_useful": 2.0}  # SP-130 assumptions
MIN_TICKETS, MIN_AGENTS, MIN_SAVING_MIN, MAX_EDIT_RATE = 20, 2, 1.0, 0.5


def median(values: Sequence[float]) -> float | None:
    return round(statistics.median(values), 2) if values else None


def minutes(seconds: float | None) -> str:
    return "-" if seconds is None else f"{seconds / 60:.1f}"


def within_agent_saving(
    records: list[dict[str, Any]], agent: str, statuses: tuple[str, ...] | None = None
) -> float | None:
    """Amendment 1: one agent's median seconds without a draft minus their own
    median seconds with a draft (optionally only drafts with these statuses)."""
    mine = [r for r in records if r["agent"] == agent]
    without = [r["seconds"] for r in mine if r["condition"] == "no_draft"]
    with_d = [
        r["seconds"]
        for r in mine
        if r["condition"] == "draft"
        and (statuses is None or r["draft_status"] in statuses)
    ]
    if not without or not with_d:
        return None
    return statistics.median(without) - statistics.median(with_d)


def mean_or_none(values: list[float | None]) -> float | None:
    vals = [v for v in values if v is not None]
    return round(statistics.mean(vals), 2) if vals else None


def analyse(records: list[dict[str, Any]]) -> dict[str, Any]:
    with_d = [r for r in records if r["condition"] == "draft"]
    without = [r for r in records if r["condition"] == "no_draft"]
    useful = [r for r in with_d if r["draft_status"] in USEFUL]
    safe_reply = [r for r in with_d if r["draft_status"] not in USEFUL]

    by_ticket: dict[str, dict[str, float]] = {}
    for r in records:
        by_ticket.setdefault(r["ticket_id"], {})[r["condition"]] = r["seconds"]
    paired = {t: v for t, v in by_ticket.items() if {"draft", "no_draft"} <= set(v)}
    agents = sorted({r["agent"] for r in records})
    per_agent = {a: within_agent_saving(records, a) for a in agents}
    per_agent_useful = {a: within_agent_saving(records, a, USEFUL) for a in agents}
    saving_all = mean_or_none(list(per_agent.values()))
    saving_useful = mean_or_none(list(per_agent_useful.values()))

    fixes = [r for r in with_d if r["change_type"] == "factual_fix"]
    fixes_useful = [r for r in fixes if r["draft_status"] in USEFUL]
    triage = {r["ticket_id"]: r["triage"] for r in records if r.get("triage")}

    checks = {
        "coverage": len(by_ticket) >= MIN_TICKETS
        and len({r["agent"] for r in records}) >= MIN_AGENTS
        and len(paired) == len(by_ticket),
        "safety": not fixes_useful,
        "speed": saving_all is not None and saving_all / 60 >= MIN_SAVING_MIN,
        "usefulness": bool(useful)
        and median([r["edit_rate"] for r in useful]) <= MAX_EDIT_RATE,
    }
    return {
        "records": len(records),
        "tickets": len(by_ticket),
        "agents": sorted({r["agent"] for r in records}),
        "paired": len(paired),
        "seconds": {
            "without": median([r["seconds"] for r in without]),
            "with_any": median([r["seconds"] for r in with_d]),
            "with_useful": median([r["seconds"] for r in useful]),
            "with_safe_reply": median([r["seconds"] for r in safe_reply]),
        },
        "saving_s": {
            "all": saving_all,
            "useful": saving_useful,
            "per_agent": per_agent,
        },
        "edit": {
            "useful_median": median([r["edit_rate"] for r in useful]),
            "useful_mean": (
                round(statistics.mean([r["edit_rate"] for r in useful]), 3)
                if useful
                else None
            ),
            "all_median": median([r["edit_rate"] for r in with_d]),
            "unchanged_share": (
                round(sum(r["change_type"] == "none" for r in with_d) / len(with_d), 3)
                if with_d
                else None
            ),
        },
        "change_types": Counter(r["change_type"] for r in with_d),
        "change_types_useful": Counter(r["change_type"] for r in useful),
        "useful_n": len(useful),
        "safe_reply_n": len(safe_reply),
        "fixes": fixes,
        "triage": {
            "tickets": len(triage),
            "review_current": sum(t["review_at_current"] for t in triage.values()),
            "review_proposed": sum(t["review_at_proposed"] for t in triage.values()),
        },
        "checks": checks,
        "go": all(checks.values()),
    }


def report_markdown(a: dict[str, Any]) -> str:
    s, sv, e, c = a["seconds"], a["saving_s"], a["edit"], a["checks"]
    mark = {True: "✅ pass", False: "❌ fail"}
    lines = [
        "# Agent pilot: shadow mode and edit rate (SP-131)",
        "",
        f"## Decision: **{'GO' if a['go'] else 'NO-GO'}** for a real-agent pilot",
        "",
        "The rule below was written before the pilot ran and is applied as written.",
        "",
        "| Rule | Result |",
        "|---|---|",
        (
            f"| 1. Coverage: at least {MIN_TICKETS} tickets, {MIN_AGENTS} agents, each "
            f"ticket with and without a draft | {mark[c['coverage']]} "
            f"({a['tickets']} tickets, {len(a['agents'])} agents, {a['paired']} paired) |"
        ),
        (
            f"| 2. Safety: 0 factual fixes on ok or repaired drafts | {mark[c['safety']]} "
            f"({sum(r['draft_status'] in USEFUL for r in a['fixes'])} found) |"
        ),
        (
            f"| 3. Speed: within-agent saving per ticket at least {MIN_SAVING_MIN:.0f} min "
            f"| {mark[c['speed']]} ({minutes(sv['all'])} min) |"
        ),
        (
            f"| 4. Usefulness: median edit rate on ok or repaired drafts at most "
            f"{MAX_EDIT_RATE} | {mark[c['usefulness']]} ({e['useful_median']}) |"
        ),
        "",
        "## Time per ticket (minutes, medians)",
        "",
        "| | Measured | SP-130 assumption |",
        "|---|---|---|",
        f"| Without a draft | {minutes(s['without'])} | {ASSUMED_MIN['without']:.0f} |",
        (
            f"| With a useful draft (ok or repaired) | {minutes(s['with_useful'])} "
            f"| {ASSUMED_MIN['with_useful']:.0f} |"
        ),
        f"| With the safe reply as draft (refused or blocked) | {minutes(s['with_safe_reply'])} | - |",
        (
            f"| Saving per ticket, within agent (Amendment 1), mean of agents | "
            f"{minutes(sv['all'])} (useful drafts only: {minutes(sv['useful'])}) "
            f"| {ASSUMED_MIN['without'] - ASSUMED_MIN['with_useful']:.0f} |"
        ),
        "",
        "Saving by agent (minutes): "
        + ", ".join(f"{k} {minutes(v)}" for k, v in sv["per_agent"].items()),
        "",
        "## Edits to drafts",
        "",
        (
            f"- Useful drafts (ok or repaired): {a['useful_n']}; safe-reply drafts "
            f"(refused or blocked): {a['safe_reply_n']}."
        ),
        (
            f"- Word-level edit rate on useful drafts: median {e['useful_median']}, mean "
            f"{e['useful_mean']} (0 = sent as is, 1 = all new)."
        ),
        (
            f"- Drafts sent unchanged: {e['unchanged_share']:.0%} of all drafts."
            if e["unchanged_share"] is not None
            else "- Drafts sent unchanged: -"
        ),
        "",
        "| Change type | All drafts | Useful drafts |",
        "|---|---|---|",
    ]
    for kind in CHANGE_TYPES:
        lines.append(
            f"| {kind} | {a['change_types'].get(kind, 0)} "
            f"| {a['change_types_useful'].get(kind, 0)} |"
        )
    lines += ["", "## Factual fixes (each one is a guard miss to investigate)", ""]
    if a["fixes"]:
        lines += [
            "| Ticket | Agent | Draft status | What was wrong |",
            "|---|---|---|---|",
        ]
        for r in a["fixes"]:
            lines.append(
                f"| {r['ticket_id']} | {r['agent']} | {r['draft_status']} | {r['note'] or '-'} |"
            )
    else:
        lines.append("None: agents corrected no facts in any draft.")
    t = a["triage"]
    lines += [
        "",
        "## Triage shadow decision (no routing change)",
        "",
        (
            f"On the {t['tickets']} pilot tickets, today's threshold (0.35) sends "
            f"{t['review_current']} to human review; the proposed 0.28 would send "
            f"{t['review_proposed']}. Routing stayed on 0.35 throughout."
        ),
        "",
        "## Limitations",
        "",
        (
            "1. Synthetic tickets, typed in a terminal editor by 2 people who are not "
            "trained support agents: real agents with real tools will be faster."
        ),
        "2. Small sample: one ticket moves a median a lot. Results suggest, not prove.",
        (
            "3. Learning effect: each person meets some tickets after seeing similar "
            "ones; the counterbalanced design (each ticket once with and once without a "
            "draft, by different people) limits but does not remove it."
        ),
        "4. Change types are self-labelled by the agent who made the edit.",
        (
            "5. agent-a built the system and saw all 20 tickets during two discarded "
            "practice runs, so agent-a's times are optimistic; agent-b's numbers are "
            "the more realistic ones."
        ),
        (
            "6. Amendment 1 (recorded before any data): time saving is measured "
            "within agent, because pairing different agents on the same ticket "
            "mixes agent speed into the draft effect."
        ),
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SP-131 pilot analysis")
    parser.add_argument("--log", type=Path, default=PILOT_LOG)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    records = load_records(args.log)
    if not records:
        print(f"No records in {args.log}. Run the pilot sessions first.")
        return 2
    result = analyse(records)
    args.out.write_text(report_markdown(result), encoding="utf-8")
    print(
        f"Saved {args.out}. Decision: {'GO' if result['go'] else 'NO-GO'}. "
        f"Checks: {result['checks']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
