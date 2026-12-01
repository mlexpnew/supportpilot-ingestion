"""Hallucination control for ReplyPilot drafts (SP-125).

Two guards stop wrong drafts instead of only flagging them:

1. Refusal (Part A): if the best retrieval score is below a threshold tuned
   on the dev set, the LLM is not called and a safe reply is returned.
2. Faithfulness (Part B): every cited sentence is checked by an LLM judge
   against the articles it cites, with a strict YES / NO / PARTLY rubric.
   Only YES passes.

Hard rule: a draft with no citations, or with any sentence that is not
judged YES, is blocked. The customer-facing text becomes SAFE_REPLY and the
model's text is kept in ``original_draft`` for the agent to inspect.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from .llm import AnthropicClient, LLMClient, LLMError, OllamaClient
from .prompt import PromptArticle

SAFE_REPLY = (
    "Thanks for reaching out, I'll check this with the team and get back to you."
)
THRESHOLD_FILE = Path("data/eval/refusal_threshold.json")
VERDICTS = ("YES", "PARTLY", "NO")

_ID = r"kb-[a-z0-9]+(?:-[a-z0-9]+)*"
_CITATION_RE = re.compile(rf"\[({_ID})\]")
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'(])|\n+")
_VERDICT_RE = re.compile(r"\b(YES|NO|PARTLY)\b")
_VERDICT_LINE_RE = re.compile(r"VERDICT\s*[:\-]?\s*\**\s*(YES|NO|PARTLY)\b")
_GREETING_RE = re.compile(
    r"^\s*(hi|hello|hey|dear)\b[^,.!]{0,20}[,.!]\s*", re.IGNORECASE
)

JUDGE_SYSTEM_PROMPT = """\
You are a strict fact checker. You get help article text and one CLAIM taken \
from a customer support reply. Decide whether the article supports the claim.

- YES: the article states everything in the claim. Different wording is fine, \
and so is a simple unit conversion (three weeks = 21 days).
- PARTLY: the article supports part of the claim, but something in the claim \
is missing from the article or different from it.
- NO: the article does not say this, or says something different.

Polite phrases ("happy to help", "let us know") and questions to the customer \
need no support. Judge only the facts.

Answer in exactly this format:
VERDICT: YES or PARTLY or NO
REASON: one short sentence

Examples, using this practice article:
"Library books can be borrowed for 21 days. Late returns cost Rs 5 per day."

CLAIM: You can keep a book for three weeks.
VERDICT: YES
REASON: 21 days is three weeks.

CLAIM: Books can be borrowed for 21 days and renewed online.
VERDICT: PARTLY
REASON: The article does not mention renewing online.

CLAIM: Late returns are free.
VERDICT: NO
REASON: The article says late returns cost Rs 5 per day.
"""


@dataclass(frozen=True)
class SentenceCheck:
    sentence: str
    cited_ids: tuple[str, ...]
    verdict: str  # YES | PARTLY | NO | ERROR


@dataclass(frozen=True)
class GuardDecision:
    blocked: bool
    reasons: tuple[str, ...]
    checks: tuple[SentenceCheck, ...]

    @property
    def unsupported_sentences(self) -> list[str]:
        return [c.sentence for c in self.checks if c.verdict != "YES"]


# --------------------------------------------------------------------------
# Part A: refusal threshold
# --------------------------------------------------------------------------


def load_min_score(path: str | Path = THRESHOLD_FILE) -> float:
    """Threshold from REPLYPILOT_MIN_SCORE, else the tuned file, else 0.0.

    0.0 means "never refuse": run supportpilot.rag.tune_threshold first.
    """
    raw = os.getenv("REPLYPILOT_MIN_SCORE", "").strip()
    if raw:
        return float(raw)
    p = Path(path)
    if p.exists():
        return float(json.loads(p.read_text(encoding="utf-8"))["min_score"])
    return 0.0


def should_refuse(top_score: float | None, min_score: float) -> bool:
    """Refuse when retrieval found nothing or its best match is too weak."""
    return top_score is None or top_score < min_score


# --------------------------------------------------------------------------
# Part B: faithfulness check
# --------------------------------------------------------------------------


def split_sentences(text: str) -> list[str]:
    """Split a reply into sentences. A citation stays with its sentence."""
    text = re.sub(r"(\])\s+(?=[A-Z])", r"\1\n", text)  # "...[kb-x] Next"
    parts = _SENTENCE_RE.split(text)
    return [p.strip() for p in parts if p and p.strip()]


def parse_verdict(text: str) -> str:
    """The VERDICT line, else the first YES / NO / PARTLY; unclear is PARTLY."""
    upper = text.upper()
    match = _VERDICT_LINE_RE.search(upper) or _VERDICT_RE.search(upper)
    return match.group(1) if match else "PARTLY"


def claim_text(sentence: str) -> str:
    """The sentence as a claim: no citations, no greeting, tidy punctuation."""
    claim = _CITATION_RE.sub("", sentence)
    claim = re.sub(r"\s+([.,!?;:])", r"\1", claim).strip()
    return _GREETING_RE.sub("", claim).strip()


def build_judge_prompt(sentence: str, articles: Sequence[PromptArticle]) -> str:
    blocks = [f"ARTICLE [{a.article_id}] {a.title}\n{a.body.strip()}" for a in articles]
    return (
        "\n\n---\n\n".join(blocks)
        + f"\n\nCLAIM: {claim_text(sentence)}\n"
        + "Answer with VERDICT and REASON."
    )


def check_faithfulness(
    draft: str,
    articles: Sequence[PromptArticle],
    judge: LLMClient,
) -> list[SentenceCheck]:
    """Judge every sentence that cites at least one article."""
    by_id = {a.article_id: a for a in articles}
    checks: list[SentenceCheck] = []
    for sentence in split_sentences(draft):
        cited = tuple(dict.fromkeys(_CITATION_RE.findall(sentence)))
        if not cited or not re.search(r"[A-Za-z]{3}", claim_text(sentence)):
            continue  # no citation, or only citation markers left
        sources = [by_id[c] for c in cited if c in by_id]
        if not sources:
            checks.append(SentenceCheck(sentence, cited, "NO"))
            continue
        try:
            resp = judge.generate(
                JUDGE_SYSTEM_PROMPT, build_judge_prompt(sentence, sources)
            )
            verdict = parse_verdict(resp.text)
        except LLMError:
            verdict = "ERROR"
        checks.append(SentenceCheck(sentence, cited, verdict))
    return checks


def get_judge_client(default: LLMClient) -> LLMClient:
    """Judge model from REPLYPILOT_JUDGE_MODEL (same provider), else ``default``."""
    model = os.getenv("REPLYPILOT_JUDGE_MODEL", "").strip()
    if not model or model == default.model:
        return default
    if isinstance(default, AnthropicClient):
        return AnthropicClient(model=model)
    if isinstance(default, OllamaClient):
        return OllamaClient(model=model)
    return default


def decide(citations: Sequence[str], checks: Sequence[SentenceCheck]) -> GuardDecision:
    """Hard rule: no citation, or any sentence not judged YES, blocks."""
    reasons: list[str] = []
    if not citations:
        reasons.append("no_citations")
    if any(c.verdict == "ERROR" for c in checks):
        reasons.append("judge_error")
    if any(c.verdict in ("NO", "PARTLY") for c in checks):
        reasons.append("unfaithful_sentence")
    return GuardDecision(bool(reasons), tuple(reasons), tuple(checks))
