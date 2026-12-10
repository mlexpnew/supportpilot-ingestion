"""Agent pilot sessions (SP-131 Part C).

Step 1, once, before anyone starts (drafts are made in advance so agents
never wait for the model):

    python -m supportpilot.pilot.session prepare

Step 2, each agent on their own (slot 0 for you, slot 1 for your colleague):

    python -m supportpilot.pilot.session run --agent agent-a --slot 0
    python -m supportpilot.pilot.session run --agent agent-b --slot 1

Fair design: both agents get the same tickets in their own shuffled order.
Slot 0 gets a draft on even-numbered tickets, slot 1 on odd-numbered ones,
so every ticket is answered once WITH a draft and once WITHOUT, by different
people. The clock starts when the ticket appears and stops when the reply is
saved. Replies are written in a text editor ($EDITOR, default nano): with a
draft the file starts with the draft, without one it starts empty.

A session can be stopped with Ctrl+C and resumed: finished tickets are
skipped. Use pseudonyms (agent-a, agent-b), never real names.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from .core import CHANGE_TYPES, PilotRecord, append_record, load_records, triage_shadow

TICKET_SOURCES = (
    Path("data/eval/draft_samples.jsonl"),
    Path("data/eval/heldout_sp126.jsonl"),
)
PILOT_TICKETS = Path("data/pilot/pilot_tickets.jsonl")
PILOT_LOG = Path("data/pilot/pilot_log.jsonl")
DEFAULT_N = 20


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def choose_tickets(n: int = DEFAULT_N, seed: int = 131) -> list[dict[str, Any]]:
    """A fixed, seeded pick of synthetic tickets, in-scope and out-of-scope."""
    rows: list[dict[str, Any]] = []
    for source in TICKET_SOURCES:
        for i, row in enumerate(read_jsonl(source), start=1):
            rows.append(
                {
                    "ticket_id": f"{source.stem}-{i:02d}",
                    "ticket": row["ticket"],
                    "out_of_scope": bool(row.get("out_of_scope")),
                }
            )
    random.Random(seed).shuffle(rows)
    return rows[:n]


def prepare(n: int, out: Path = PILOT_TICKETS) -> list[dict[str, Any]]:
    """Make every draft and triage shadow decision in advance (redacted)."""
    from supportpilot.rag.draft import draft_reply  # needs Ollama + database
    from supportpilot.rag.privacy import redact
    from supportpilot.triage.model import DEFAULT_MODEL_PATH, TriageClassifier

    triage = TriageClassifier.load(DEFAULT_MODEL_PATH)
    rows = choose_tickets(n)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as f:
        for i, row in enumerate(rows, start=1):
            print(f"[{i}/{len(rows)}] {row['ticket_id']}")
            result = draft_reply(row["ticket"])
            row["ticket"] = redact(row["ticket"]).text
            row["draft"] = result.draft  # redacted: placeholders only
            row["draft_status"] = result.status
            row["triage"] = triage_shadow(triage, row["ticket"])
            f.write(json.dumps(row) + "\n")
    return rows


def assignment(rows: list[dict[str, Any]], agent: str, slot: int) -> list[dict]:
    """This agent's order and conditions (deterministic, counterbalanced)."""
    plan = [
        {**row, "condition": "draft" if (i + slot) % 2 == 0 else "no_draft"}
        for i, row in enumerate(rows)
    ]
    random.Random(f"{agent}-{slot}").shuffle(plan)
    return plan


def edit_in_editor(initial: str) -> str:
    editor = os.environ.get("EDITOR", "nano")
    with tempfile.NamedTemporaryFile("w+", suffix=".txt", delete=False) as f:
        f.write(initial)
        path = f.name
    try:
        subprocess.call([*editor.split(), path])
        return Path(path).read_text(encoding="utf-8").strip()
    finally:
        os.unlink(path)


def ask_change_type() -> tuple[str, str]:
    print("\nWhat did you change in the draft?")
    for n, name in enumerate(CHANGE_TYPES):
        print(f"  {n} = {name}")
    while True:
        choice = input("Type 0-5 and press Enter: ").strip()
        if choice.isdigit() and int(choice) < len(CHANGE_TYPES):
            kind = CHANGE_TYPES[int(choice)]
            break
    note = ""
    if kind == "factual_fix":
        note = input("Which fact was wrong, and what is right? ").strip()
    return kind, note


def run(agent: str, slot: int, tickets: Path = PILOT_TICKETS, log: Path = PILOT_LOG):
    rows = read_jsonl(tickets)
    done = {(r["agent"], r["ticket_id"]) for r in load_records(log)}
    plan = [
        p for p in assignment(rows, agent, slot) if (agent, p["ticket_id"]) not in done
    ]
    print(f"{agent}: {len(plan)} tickets left. Ctrl+C stops; you can resume later.")
    for n, item in enumerate(plan, start=1):
        input(
            f"\n--- Ticket {n}/{len(plan)}: press Enter when ready (clock starts) ---"
        )
        print(f"\nCUSTOMER:\n{item['ticket']}\n")
        start = time.perf_counter()
        if item["condition"] == "draft":
            print(
                "A draft opens in the editor. Edit it until you would send it, save, exit."
            )
            final = edit_in_editor(item["draft"])
        else:
            print("No draft. Write your reply in the editor, save, exit.")
            final = edit_in_editor("")
        seconds = round(time.perf_counter() - start, 1)  # clock stops at save
        kind, note = ask_change_type() if item["condition"] == "draft" else ("", "")
        append_record(
            log,
            PilotRecord(
                agent=agent,
                ticket_id=item["ticket_id"],
                condition=item["condition"],
                ticket=item["ticket"],
                final_reply=final,
                seconds=seconds,
                draft=item["draft"] if item["condition"] == "draft" else "",
                draft_status=(
                    item["draft_status"] if item["condition"] == "draft" else ""
                ),
                change_type=kind,
                note=note,
                triage=item["triage"],
            ),
        )
        print(f"Saved ({seconds} s).")
    print("Session complete. Thank you!")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SP-131 agent pilot")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare", help="make drafts and shadow decisions in advance")
    p.add_argument("-n", type=int, default=DEFAULT_N)
    r = sub.add_parser("run", help="one agent's timed session")
    r.add_argument("--agent", required=True, help="a pseudonym, e.g. agent-a")
    r.add_argument("--slot", type=int, choices=(0, 1), required=True)
    args = parser.parse_args(argv)
    if args.cmd == "prepare":
        rows = prepare(args.n)
        print(f"Saved {PILOT_TICKETS} ({len(rows)} tickets).")
    else:
        run(args.agent, args.slot)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
