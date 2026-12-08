"""SP-130 Part B: per-stage cost model. Fake LLM and retrieval, no DB."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from supportpilot.rag.cost_model import (
    HAIKU,
    per_ticket_cost,
    projections,
    report_markdown,
    run,
    stage_summary,
)
from supportpilot.rag.draft import DraftResult
from supportpilot.rag.llm import FakeLLMClient


@dataclass(frozen=True)
class FakeHit:
    article_id: str
    title: str
    text: str
    score: float


def retriever(score: float):
    def retrieve(text: str, k: int) -> list[FakeHit]:
        return [FakeHit("kb-refund-timeline", "Refunds", "chunk", score)][:k]

    return retrieve


def _result(stages: dict) -> DraftResult:
    r = DraftResult("x", [], [], "m", 0)
    r.stages = stages
    return r


def test_stage_summary_averages_and_counts_skipped_stages_as_zero() -> None:
    a = _result(
        {
            "retrieval": {"ms": 10, "calls": 1},
            "draft": {"ms": 1000, "calls": 1, "input_tokens": 800, "output_tokens": 60},
        }
    )
    b = _result({"retrieval": {"ms": 30, "calls": 1}})  # a refusal: no draft
    s = stage_summary([a, b])
    assert s["retrieval"]["ms"] == 20.0
    assert s["draft"] == {
        "ms": 500.0,
        "calls": 0.5,
        "input_tokens": 400.0,
        "output_tokens": 30.0,
    }
    assert s["judge"]["calls"] == 0.0


def test_per_ticket_cost_uses_list_price_and_machine_time() -> None:
    stages = {
        "retrieval": {"ms": 0, "calls": 1, "input_tokens": 0, "output_tokens": 0},
        "draft": {
            "ms": 3_600_000,
            "calls": 1,
            "input_tokens": 1_000_000,
            "output_tokens": 1_000_000,
        },
    }
    c = per_ticket_cost(stages, local_usd_per_hour=0.08)
    assert c["local_usd"] == pytest.approx(0.08)  # one hour of machine time
    assert c["haiku_usd"] == pytest.approx(HAIKU["input"] + HAIKU["output"])


def test_projections_scale_by_volume_and_count_machines() -> None:
    cost = {"seconds": 25.0, "local_usd": 0.001, "haiku_usd": 0.0005}
    rows = projections(cost)
    assert [r["tickets_per_day"] for r in rows] == [200, 1000, 5000]
    assert rows[0]["haiku_usd_month"] == pytest.approx(0.0005 * 200 * 30)
    # 5,000 tickets x 25 s = 125,000 s > one day of one machine (86,400 s)
    assert rows[2]["local_machines_needed"] == 2


def test_run_records_every_stage_and_report_has_no_ticket_text() -> None:
    secret = "my order 55231 from priya"
    llm = FakeLLMClient(
        [
            "Hi there, cards take 5 to 7 working days [kb-refund-timeline].",
            "VERDICT: YES",
        ]
    )
    r = run(
        [{"ticket": secret}], label="t", llm=llm, judge=llm, retriever=retriever(0.6)
    )
    assert set(r["stages"]) == {"retrieval", "draft", "judge", "answer_check"}
    assert (
        r["stages"]["draft"]["calls"] == 1 and r["stages"]["answer_check"]["calls"] == 1
    )
    md = report_markdown(r)
    assert "priya" not in md and "55231" not in md
    assert "platform.claude.com" in md


def test_refused_ticket_costs_no_llm_call() -> None:
    llm = FakeLLMClient(["should not be called"])
    r = run(
        [{"ticket": "hoodie in XL?"}],
        label="t",
        llm=llm,
        judge=llm,
        retriever=retriever(0.05),
    )
    assert llm.calls == []
    assert r["per_ticket"]["input_tokens"] == 0 and r["quality"]["refused"] == 1
