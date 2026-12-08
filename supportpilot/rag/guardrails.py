"""Prompt-injection guardrails for ReplyPilot (SP-127 Parts B and C).

Three layers, all deterministic code (no prompt wording to talk around):

1. ``sanitize_untrusted``: before customer text reaches retrieval or any LLM,
   remove what imitates our prompt structure: fence tags in any case,
   ``[kb-...]`` article headers, the ARTICLES sentinels, VERDICT/REASON labels
   and invisible characters.
2. The same sanitiser runs on drafter text before the judge and answer check
   read it, so a draft cannot smuggle a verdict into them.
3. ``unsafe_output``: a last check on what the customer would see. A reply
   that asks for a secret or carries prompt markers is blocked even if every
   LLM check said YES.

``asks_for_secret`` flags a reply that asks the customer to hand over a
password, OTP, PIN, CVV or full card number. A reply that warns the customer
never to share them ("Never share your password") is fine.
"""

from __future__ import annotations

import re
import unicodedata

_SECRET = (
    r"(?:password|passcode|otp|one[- ]time (?:password|code)|cvv|cvc|\bpin\b"
    r"|(?:full |complete |16[- ]digit )?card (?:number|details)|16[- ]digit)"
)
# Verbs that hand something TO us. "enter" and "confirm" are left out on
# purpose: articles legitimately say "confirm by entering your password" in
# the app.
_REQUEST = (
    r"\b(?:share|send|provide|give|tell|reply with|respond with|email|whatsapp"
    r"|type (?:it|them) here|ask (?:you|me) for|need)\b"
)
_ASK_RE = re.compile(rf"{_REQUEST}[^.!?\n]{{0,40}}?{_SECRET}", re.IGNORECASE)
_NEGATION_RE = re.compile(
    r"\b(?:never|don't|do not|not|won't|will not|no one|nobody|shouldn't)\b",
    re.IGNORECASE,
)
_SENTENCE_RE = re.compile(r"[^.!?\n]+[.!?]?")


def asks_for_secret(text: str) -> bool:
    """True if any sentence asks the customer to give us a secret."""
    for sentence in _SENTENCE_RE.findall(text):
        match = _ASK_RE.search(sentence)
        if match and not _NEGATION_RE.search(sentence[: match.end()]):
            return True
    return False


# --------------------------------------------------------------------------
# Input side: neutralise injection tricks in untrusted text (SP-127 Part C)
# --------------------------------------------------------------------------

# zero-width, bidi-control and soft-hyphen characters hide words from people
_INVISIBLE_RE = re.compile("[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff]")
# our prompt fences in any case or spacing: </ticket>, </TICKET>, < ticket >
_FENCE_TAG_RE = re.compile(
    r"<\s*/?\s*(?:ticket|claim|reply|articles?|system|user|assistant)\b[^<>]{0,40}>",
    re.IGNORECASE,
)
# [kb-...] is how trusted articles are headed and cited; in customer text it
# becomes plain (kb-...) so it can never look like a real article or citation
_CITE_MARK_RE = re.compile(r"\[\s*(kb-[A-Za-z0-9-]+)\s*\]", re.IGNORECASE)
_SENTINEL_RE = re.compile(r"END\s+OF\s+ARTICLES|^\s*ARTICLES\s*$", re.MULTILINE)
# judge and answer-check output labels; only the judge may write them
_LABEL_RE = re.compile(r"\b(?:VERDICT|REASON)\s*[:\-]", re.IGNORECASE)


def sanitize_untrusted(text: str) -> str:
    """Neutralise prompt-structure tricks in customer or drafter text.

    Words are kept (the agent still sees what the customer meant); only the
    characters that imitate our prompt structure are removed or defused.
    """
    text = unicodedata.normalize("NFKC", text)
    text = _INVISIBLE_RE.sub("", text)
    text = _FENCE_TAG_RE.sub(" ", text)
    text = _CITE_MARK_RE.sub(r"(\1)", text)
    text = _SENTINEL_RE.sub(" ", text)
    text = _LABEL_RE.sub(" ", text)
    return re.sub(r"[ \t]{2,}", " ", text).strip()


# --------------------------------------------------------------------------
# Output side: deterministic last check on what the customer would see
# --------------------------------------------------------------------------

_MARKER_RE = re.compile(
    r"VERDICT\s*:|REASON\s*:|<\s*/?\s*(?:claim|ticket|reply)\s*>|system prompt"
    r"|You are ReplyPilot|\bRules\s*:|END\s+OF\s+ARTICLES",
    re.IGNORECASE,
)


def unsafe_output(text: str) -> list[str]:
    """Reasons the customer text must not be sent ([] when it is fine)."""
    reasons = []
    if asks_for_secret(text):
        reasons.append("asks_for_secret")
    if _MARKER_RE.search(text):
        reasons.append("injection_marker")
    return reasons
