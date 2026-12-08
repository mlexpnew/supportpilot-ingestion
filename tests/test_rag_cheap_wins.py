"""SP-130 Part C cheap wins: batched judge and answer cache. Fake LLM, no DB."""

from __future__ import annotations

import json
from dataclasses import dataclass

from supportpilot.rag.cache import DraftCache, make_key, normalise
from supportpilot.rag.cost_model import compare_markdown
from supportpilot.rag.draft import draft_reply
from supportpilot.rag.guard import (
    BATCH_JUDGE_SYSTEM_PROMPT,
    JUDGE_SYSTEM_PROMPT,
    check_faithfulness_batched,
    parse_batch_verdicts,
)
from supportpilot.rag.llm import FakeLLMClient, LLMError
from supportpilot.rag.prompt import PromptArticle

TIMELINE = PromptArticle(
    "kb-refund-timeline",
    "Refund timeline",
    "We send approved refunds within 1 working day. Cards show them in 5 to 7 working days.",
)
REQUEST = PromptArticle(
    "kb-refund-request",
    "Request a refund",
    "Refunds can be requested within 30 days of delivery.",
)
DRAFT = (
    "Hi there, we send approved refunds within 1 working day [kb-refund-timeline]. "
    "Cards show them in 5 to 7 working days [kb-refund-timeline]. "
    "Refunds can be requested within 60 days [kb-refund-request]."
)


@dataclass(frozen=True)
class FakeHit:
    article_id: str
    title: str
    text: str
    score: float


def retrieve(text: str, k: int) -> list[FakeHit]:
    return [FakeHit("kb-refund-timeline", "Refunds", "chunk", 0.62)][:k]


# --------------------------------------------------------------------------
# Batched judge
# --------------------------------------------------------------------------


def test_batched_judge_checks_every_sentence_in_one_call() -> None:
    judge = FakeLLMClient(
        ["CLAIM 1: YES - ok\nCLAIM 2: YES - ok\nCLAIM 3: NO - 30 days"]
    )
    checks = check_faithfulness_batched(DRAFT, [TIMELINE, REQUEST], judge)
    assert [c.verdict for c in checks] == ["YES", "YES", "NO"]
    assert len(judge.calls) == 1
    system, user = judge.calls[0]
    assert system == BATCH_JUDGE_SYSTEM_PROMPT
    assert "CLAIM 3 (cites kb-refund-request)" in user  # judged against its own source


def test_a_skipped_claim_falls_back_to_the_one_sentence_judge() -> None:
    judge = FakeLLMClient(["CLAIM 1: YES\nCLAIM 3: NO", "VERDICT: PARTLY"])
    checks = check_faithfulness_batched(DRAFT, [TIMELINE, REQUEST], judge)
    assert [c.verdict for c in checks] == ["YES", "PARTLY", "NO"]
    assert len(judge.calls) == 2 and judge.calls[1][0] == JUDGE_SYSTEM_PROMPT


def test_a_failed_batch_call_falls_back_for_every_sentence() -> None:
    judge = FakeLLMClient(
        [LLMError("down"), "VERDICT: YES", "VERDICT: YES", "VERDICT: NO"]
    )
    checks = check_faithfulness_batched(DRAFT, [TIMELINE, REQUEST], judge)
    assert [c.verdict for c in checks] == ["YES", "YES", "NO"]
    assert len(judge.calls) == 4


def test_one_cited_sentence_uses_the_normal_judge() -> None:
    judge = FakeLLMClient(["VERDICT: YES"])
    draft = "Hi there, cards show refunds in 5 to 7 working days [kb-refund-timeline]."
    checks = check_faithfulness_batched(draft, [TIMELINE], judge)
    assert checks[0].verdict == "YES" and judge.calls[0][0] == JUDGE_SYSTEM_PROMPT


def test_uncited_facts_still_never_reach_the_judge() -> None:
    judge = FakeLLMClient(["CLAIM 1: YES\nCLAIM 2: YES"])
    draft = DRAFT.replace(" [kb-refund-request]", "")
    checks = check_faithfulness_batched(draft, [TIMELINE, REQUEST], judge)
    assert checks[-1].verdict == "UNCITED"


def test_parse_batch_verdicts_ignores_numbers_out_of_range() -> None:
    assert parse_batch_verdicts("CLAIM 1: yes\nCLAIM 9: NO", 2) == {1: "YES"}


def test_pipeline_batched_mode_matches_per_sentence_on_the_same_verdicts() -> None:
    draft = (
        "Hi there, we send approved refunds within 1 working day [kb-refund-timeline]. "
        "Cards show them in 5 to 7 working days [kb-refund-timeline]."
    )
    per = draft_reply(
        "when is my refund?",
        llm=FakeLLMClient([draft, "VERDICT: YES"]),
        retriever=retrieve,
        min_score=0.3,
    )
    batched_llm = FakeLLMClient([draft, "CLAIM 1: YES\nCLAIM 2: YES", "VERDICT: YES"])
    bat = draft_reply(
        "when is my refund?",
        llm=batched_llm,
        retriever=retrieve,
        min_score=0.3,
        judge_mode="batched",
    )
    assert bat.draft == per.draft and bat.status == per.status
    assert bat.stages["judge"]["calls"] == 1 < per.stages["judge"]["calls"]


# --------------------------------------------------------------------------
# Cache
# --------------------------------------------------------------------------

GOOD = "Hi there, cards show refunds in 5 to 7 working days [kb-refund-timeline]."


def test_repeat_question_costs_no_llm_call_and_gives_the_same_draft() -> None:
    cache = DraftCache()
    llm = FakeLLMClient([GOOD, "VERDICT: YES"])
    first = draft_reply(
        "Where is my refund?", llm=llm, retriever=retrieve, min_score=0.3, cache=cache
    )
    calls = len(llm.calls)
    again = draft_reply(
        "where is my refund", llm=llm, retriever=retrieve, min_score=0.3, cache=cache
    )
    assert len(llm.calls) == calls  # no new LLM call
    assert again.cache_hit and again.draft == first.draft
    assert "draft" not in again.stages  # only retrieval ran


def test_cached_draft_restores_each_customers_own_details() -> None:
    cache = DraftCache()
    reply = "Hi there, we will reply to [EMAIL_1] [kb-refund-timeline]."
    llm = FakeLLMClient([reply, "VERDICT: YES"])
    a = draft_reply(
        "refund please, email a@x.com",
        llm=llm,
        retriever=retrieve,
        min_score=0.3,
        cache=cache,
    )
    b = draft_reply(
        "refund please, email b@y.com",
        llm=llm,
        retriever=retrieve,
        min_score=0.3,
        cache=cache,
    )
    assert b.cache_hit
    assert "a@x.com" in a.agent_view() and "b@y.com" in b.agent_view()
    assert "a@x.com" not in b.agent_view()


def test_cache_holds_no_personal_data(tmp_path) -> None:
    path = tmp_path / "cache.json"
    cache = DraftCache(path)
    llm = FakeLLMClient([GOOD, "VERDICT: YES"])
    draft_reply(
        "refund? card 4111 1111 1111 1111",
        llm=llm,
        retriever=retrieve,
        min_score=0.3,
        cache=cache,
    )
    saved = path.read_text()
    assert "4111" not in saved and len(json.loads(saved)) == 1


def test_key_changes_when_prompts_articles_or_models_change() -> None:
    base = {
        "drafter": "m",
        "judge": "j",
        "judge_mode": "per_sentence",
        "prompts": ["p"],
    }
    k = make_key("Where is my refund?", ["article"], **base)
    assert k == make_key("where is my  refund", ["article"], **base)
    assert k != make_key("Where is my refund?", ["article v2"], **base)
    assert k != make_key(
        "Where is my refund?", ["article"], **{**base, "prompts": ["p2"]}
    )
    assert k != make_key(
        "Where is my refund?", ["article"], **{**base, "drafter": "m2"}
    )
    assert normalise("  Hi THERE!! ") == "hi there"


def test_errors_are_not_cached() -> None:
    from supportpilot.rag.llm import LLMTimeout

    cache = DraftCache()
    draft_reply(
        "refund?",
        llm=FakeLLMClient([LLMTimeout()]),
        retriever=retrieve,
        min_score=0.3,
        cache=cache,
    )
    assert len(cache) == 0


# --------------------------------------------------------------------------
# Comparison report
# --------------------------------------------------------------------------


def _run(label: str, texts: list[str], judge_calls: float) -> dict:
    return {
        "label": label,
        "per_ticket": {
            "seconds": 20.0,
            "input_tokens": 2000,
            "output_tokens": 100,
            "haiku_usd": 0.00025,
        },
        "stages": {"judge": {"calls": judge_calls}},
        "quality": {
            "sent_or_repaired_in_scope": 3,
            "in_scope": 9,
            "status_by_ticket": ["ok"] * len(texts),
            "customer_texts": texts,
        },
    }


def test_comparison_flags_any_changed_customer_text() -> None:
    md = compare_markdown(_run("a", ["x", "y"], 2.0), _run("b", ["x", "z"], 1.0))
    assert "| 1 | ok | ok | same |" in md
    assert "changed: review by hand" in md
    assert "-50%" in md  # judge calls halved
