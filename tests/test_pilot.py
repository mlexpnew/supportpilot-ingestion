"""SP-131 agent pilot: edit metrics, redacted logging, assignment, analysis."""

from __future__ import annotations

from pathlib import Path

import pytest

from supportpilot.pilot.analyze import analyse, report_markdown
from supportpilot.pilot.core import (
    PilotRecord,
    append_record,
    edit_rate,
    load_records,
    triage_shadow,
    word_edit_distance,
)
from supportpilot.pilot.session import assignment

DRAFT = "Hi there, cards show refunds in 5 to 7 working days [kb-refund-timeline]."


def test_word_edit_distance_counts_words_not_letters() -> None:
    assert word_edit_distance("a b c", "a b c") == 0
    assert word_edit_distance("a b c", "a x c") == 1
    assert word_edit_distance("a b c", "a b c d") == 1
    assert word_edit_distance("", "a b") == 2


def test_edit_rate_is_zero_unchanged_and_one_for_a_full_rewrite() -> None:
    assert edit_rate(DRAFT, DRAFT) == 0.0
    assert edit_rate(DRAFT, "totally different words here") == 1.0
    assert 0 < edit_rate(DRAFT, DRAFT.replace("5 to 7", "7 to 10")) < 0.3


def test_record_computes_edit_metrics_and_validates_labels() -> None:
    r = PilotRecord(
        "agent-a", "t1", "draft", "q", DRAFT, 30.0, draft=DRAFT, change_type="none"
    )
    assert r.edit_distance == 0 and r.edit_rate == 0.0
    with pytest.raises(ValueError):
        PilotRecord(
            "agent-a", "t1", "draft", "q", DRAFT, 30.0, draft=DRAFT, change_type="oops"
        )
    with pytest.raises(ValueError):
        PilotRecord("agent-a", "t1", "maybe", "q", DRAFT, 30.0)


def test_log_is_redacted(tmp_path: Path) -> None:
    log = tmp_path / "log.jsonl"
    append_record(
        log,
        PilotRecord(
            "agent-a",
            "t1",
            "no_draft",
            "my email is priya@example.com",
            "We will write to priya@example.com, card 4111 1111 1111 1111",
            40.0,
        ),
    )
    text = log.read_text()
    assert "priya@example.com" not in text and "4111" not in text
    assert load_records(log)[0]["final_reply"].startswith("We will write to [EMAIL_1]")


class FakeTriage:
    def __init__(self, conf: float) -> None:
        self.conf = conf

    def predict_one(self, text: str, threshold: float | None = None) -> dict:
        return {
            "label": "refund",
            "confidence": self.conf,
            "needs_review": self.conf < threshold,
        }


def test_triage_shadow_logs_both_thresholds_but_routes_on_today() -> None:
    s = triage_shadow(FakeTriage(0.30), "refund?")
    assert s["review_at_current"] is True and s["review_at_proposed"] is False
    assert s["routed_by"].startswith("current")


def test_assignment_is_counterbalanced_across_the_two_slots() -> None:
    rows = [
        {
            "ticket_id": f"t{i}",
            "ticket": "q",
            "draft": "d",
            "draft_status": "ok",
            "triage": {},
        }
        for i in range(20)
    ]
    a = {p["ticket_id"]: p["condition"] for p in assignment(rows, "agent-a", 0)}
    b = {p["ticket_id"]: p["condition"] for p in assignment(rows, "agent-b", 1)}
    assert all(a[t] != b[t] for t in a)
    assert sum(v == "draft" for v in a.values()) == 10


def _records(saving_s: float, fix: bool = False) -> list[dict]:
    out = []
    for i in range(20):
        tid = f"t{i}"
        tri = {"review_at_current": i < 7, "review_at_proposed": i < 2}
        out.append(
            {
                "agent": "agent-a" if i % 2 else "agent-b",
                "ticket_id": tid,
                "condition": "no_draft",
                "seconds": 300.0,
                "draft_status": "",
                "change_type": "",
                "edit_rate": None,
                "note": "",
                "triage": tri,
            }
        )
        out.append(
            {
                "agent": "agent-b" if i % 2 else "agent-a",
                "ticket_id": tid,
                "condition": "draft",
                "seconds": 300.0 - saving_s,
                "draft_status": "ok",
                "change_type": "factual_fix" if fix and i == 0 else "tone",
                "edit_rate": 0.2,
                "note": "said 3 days, article says 5 to 7" if fix and i == 0 else "",
                "triage": tri,
            }
        )
    return out


def test_go_when_every_rule_passes() -> None:
    a = analyse(_records(saving_s=120))
    assert a["go"] and a["paired"] == 20
    md = report_markdown(a)
    assert "**GO**" in md and "None: agents corrected no facts" in md


def test_one_factual_fix_on_a_useful_draft_means_no_go() -> None:
    a = analyse(_records(saving_s=120, fix=True))
    assert not a["go"] and not a["checks"]["safety"]
    assert "said 3 days" in report_markdown(a)


def test_too_little_time_saved_means_no_go() -> None:
    a = analyse(_records(saving_s=30))
    assert not a["checks"]["speed"] and not a["go"]


def test_saving_is_within_agent_so_agent_speed_is_not_a_draft_effect() -> None:
    recs = _records(saving_s=120)
    for r in recs:
        if r["agent"] == "agent-b":
            r["seconds"] -= 150  # agent-b is simply faster at everything
    a = analyse(recs)
    assert a["saving_s"]["per_agent"] == {"agent-a": 120.0, "agent-b": 120.0}
    assert a["saving_s"]["all"] == 120.0


def test_skipped_ticket_does_not_turn_agent_speed_into_a_draft_effect() -> None:
    recs = [r for r in _records(saving_s=90) if r["ticket_id"] != "t0"]
    for r in recs:
        if r["agent"] == "agent-b":
            r["seconds"] += 300  # agent-b is much slower at everything
    a = analyse(recs)
    assert a["saving_s"]["per_agent"] == {"agent-a": 90.0, "agent-b": 90.0}
    assert a["saving_s"]["all"] == 90.0 and a["checks"]["speed"]
