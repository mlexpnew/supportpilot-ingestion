"""Answer-check dev set, its eval script and repeatable sampling (SP-126)."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from supportpilot.rag.answer_check_eval import (
    TYPES,
    AnswerCase,
    format_report,
    load_cases,
    run_answer_check,
)
from supportpilot.rag.chunker import load_articles
from supportpilot.rag.llm import (
    FakeLLMClient,
    LLMConfigError,
    OllamaClient,
    sampling_from_env,
)
from supportpilot.rag.prompt import PromptArticle

ROOT = Path(__file__).resolve().parents[1]
ANSWER_DEV = ROOT / "data" / "eval" / "answer_check_dev.jsonl"
SAMPLES = ROOT / "data" / "eval" / "draft_samples.jsonl"


def _articles() -> dict[str, PromptArticle]:
    return {
        a.article_id: PromptArticle(a.article_id, a.title, a.body)
        for a in load_articles(ROOT / "data" / "help_center")
    }


# --------------------------------------------------------------------------
# Dev set quality
# --------------------------------------------------------------------------


def test_answer_dev_set_is_balanced_and_valid() -> None:
    cases = load_cases(ANSWER_DEV)
    assert 15 <= len(cases) <= 25
    types = Counter(c.type for c in cases)
    assert set(types) == set(TYPES)
    assert min(types.values()) >= 4
    assert all(c.label == ("YES" if c.type == "correct" else "NO") for c in cases)
    known = set(_articles())
    for c in cases:
        assert set(c.article_ids) <= known, c.article_ids
        cited = {part.split("]")[0] for part in c.reply.split("[")[1:]}
        assert cited <= set(c.article_ids), (c.ticket, cited)


def test_answer_dev_set_is_not_taken_from_samples() -> None:
    samples = SAMPLES.read_text(encoding="utf-8").lower()
    for c in load_cases(ANSWER_DEV):
        assert c.ticket.lower()[:40] not in samples, c.ticket


# --------------------------------------------------------------------------
# Eval script
# --------------------------------------------------------------------------


def test_report_counts_correct_blocked_and_wrong_passed() -> None:
    arts = {"kb-a": PromptArticle("kb-a", "A", "Refunds take 5 days.")}
    cases = [
        AnswerCase("how long?", "5 days [kb-a].", ("kb-a",), "YES", "correct"),
        AnswerCase("how long?", "Other thing [kb-a].", ("kb-a",), "NO", "partial"),
        AnswerCase("how long?", "Instant [kb-a].", ("kb-a",), "NO", "wrong_condition"),
    ]
    judge = FakeLLMClient(
        [
            "VERDICT: NO\nREASON: too short",
            "VERDICT: YES\nREASON: fine",
            "VERDICT: NO\nREASON: wrong",
        ]
    )
    report = run_answer_check(cases, judge, arts)
    assert [r.verdict for r in report.rows] == ["NO", "YES", "NO"]
    assert len(report.correct_blocked) == 1 and len(report.wrong_passed) == 1
    assert report.accuracy == pytest.approx(1 / 3, abs=1e-3)
    assert report.by_type() == {
        "correct": (0, 1),
        "partial": (0, 1),
        "wrong_condition": (1, 1),
    }
    text = format_report(report, "fake")
    assert "reason: too short" in text
    assert "correct blocked (YES judged NO):   1" in text


def test_eval_sends_ticket_reply_and_only_listed_articles() -> None:
    arts = {
        "kb-a": PromptArticle("kb-a", "A", "alpha text"),
        "kb-b": PromptArticle("kb-b", "B", "beta text"),
    }
    judge = FakeLLMClient(["VERDICT: YES"])
    run_answer_check(
        [AnswerCase("my ticket", "my reply [kb-a].", ("kb-a",), "YES", "correct")],
        judge,
        arts,
    )
    user = judge.calls[0][1]
    assert "<ticket>my ticket</ticket>" in user
    assert "<reply>my reply.</reply>" in user  # citation markers removed
    assert "alpha text" in user and "beta text" not in user


def test_bad_label_or_type_is_rejected(tmp_path: Path) -> None:
    f = tmp_path / "x.jsonl"
    row = {
        "type": "correct",
        "label": "MAYBE",
        "article_ids": ["kb-a"],
        "ticket": "t",
        "reply": "r",
    }
    f.write_text(json.dumps(row) + "\n")
    with pytest.raises(ValueError):
        load_cases(f)


# --------------------------------------------------------------------------
# Repeatable sampling (Rohan's fix)
# --------------------------------------------------------------------------


def test_default_sampling_is_deterministic(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("REPLYPILOT_TEMPERATURE", raising=False)
    monkeypatch.delenv("REPLYPILOT_SEED", raising=False)
    assert sampling_from_env() == (0.0, 42)
    monkeypatch.setenv("REPLYPILOT_TEMPERATURE", "0.3")
    monkeypatch.setenv("REPLYPILOT_SEED", "7")
    assert sampling_from_env() == (0.3, 7)
    monkeypatch.setenv("REPLYPILOT_TEMPERATURE", "2")
    with pytest.raises(LLMConfigError):
        sampling_from_env()


def test_ollama_sends_temperature_and_seed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("REPLYPILOT_TEMPERATURE", raising=False)
    monkeypatch.delenv("REPLYPILOT_SEED", raising=False)
    seen: dict[str, Any] = {}

    def fake_post(url: str, payload: dict[str, Any], *args: Any) -> dict[str, Any]:
        seen.update(payload)
        return {"model": "m", "message": {"content": "hi"}}

    OllamaClient(post=fake_post).generate("sys", "user")
    assert seen["options"]["temperature"] == 0.0
    assert seen["options"]["seed"] == 42
