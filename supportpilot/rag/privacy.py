"""Personal-data redaction for ReplyPilot (SP-127 Part A).

Before ticket text reaches retrieval, an LLM, a log line or an eval file, each
personal value is replaced by a numbered placeholder:

    emails          -> [EMAIL_1]
    Indian phones   -> [PHONE_1]
    card numbers    -> [CARD_1]   (Luhn check, see below)
    UPI IDs         -> [UPI_1]

The same value always gets the same placeholder within one ticket, so the
model can still say "we'll reply to [EMAIL_1]". The real values stay in a
``Redaction`` object that is never logged, printed or serialised; they come
back only in the agent's view (``restore``). A card is never restored in full:
the agent sees "**** 1111".

Prices, dates, order numbers and amounts are left alone: "Rs 1,499",
"order #55231", "12-11-2026" and "2500.00 INR" are not personal data.

Card rule (same fail-closed policy as SP-102): 13 to 19 digits that pass the
Luhn check, or that are written in card groups (4-4-4-4) or next to a word
like "card", are redacted. A plain long number with no card shape, no card
word and a failed Luhn check (a tracking number) is kept.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from supportpilot.preprocessing.redact import (
    _has_card_context,
    _is_card_shaped,
    _luhn_valid,
)

KINDS = ("EMAIL", "UPI", "CARD", "PHONE")

EMAIL_RE = re.compile(
    r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*"
    r"\.[A-Za-z]{2,}(?![\w-])"
)
# UPI: name@bank with no dot after the @ (emails always have one), e.g.
# rahul.k@okhdfcbank, 9876543210@ybl. Runs after emails are replaced.
UPI_RE = re.compile(
    r"(?<![\w.+-])[A-Za-z0-9._-]{2,256}@[A-Za-z][A-Za-z0-9]{1,63}(?![\w@-]|\.\w)"
)
# 13 to 19 digits, single spaces or dashes allowed between digits. Not part of
# a longer token (order ids like OD123..., #123...).
CARD_RE = re.compile(r"(?<![\w#-])\d(?:[ -]?\d){12,18}(?![\w-])")
# Indian mobile: optional +91 / 91 / 0091 / 0 prefix, then 10 digits starting
# 6-9, with optional single spaces or dashes (98765 43210, 987-654-3210).
PHONE_RE = re.compile(
    r"(?<![\w+#])(?:(?:\+91|0091|91)[\s-]?|0)?[6-9]\d(?:[ -]?\d){8}(?![\w-])"
)
PLACEHOLDER_RE = re.compile(r"\[(EMAIL|UPI|CARD|PHONE)_(\d+)\]")


@dataclass
class Redaction:
    """Redacted text plus the private map back to real values.

    ``values`` is excluded from repr so the real data cannot leak through a
    log line or an exception message.
    """

    text: str
    values: dict[str, str] = field(default_factory=dict, repr=False)

    @property
    def counts(self) -> dict[str, int]:
        out = dict.fromkeys(KINDS, 0)
        for placeholder in self.values:
            out[placeholder[1:].split("_")[0]] += 1
        return out

    @property
    def found(self) -> int:
        return len(self.values)


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value)


def _key(tag: str, value: str) -> str:
    """Comparable form: "+91 98765 43210" and "9876543210" are the same phone."""
    if tag.startswith("[PHONE"):
        return _digits(value)[-10:]
    if tag.startswith("[CARD"):
        return _digits(value)
    return value.lower()


def _is_card(text: str, start: int, end: int, candidate: str) -> bool:
    digits = _digits(candidate)
    if not 13 <= len(digits) <= 19:
        return False
    return (
        _luhn_valid(digits)
        or _is_card_shaped(candidate)
        or _has_card_context(text, start, end)
    )


def redact(text: str, values: dict[str, str] | None = None) -> Redaction:
    """Replace personal data with numbered placeholders.

    Pass ``values`` from an earlier call to keep numbering consistent across
    several texts of the same ticket.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    values = dict(values or {})
    by_key = {_key(tag, v): tag for tag, v in values.items()}
    next_n = dict.fromkeys(KINDS, 1)
    for placeholder in values:
        kind, n = placeholder[1:-1].split("_")
        next_n[kind] = max(next_n[kind], int(n) + 1)

    def placeholder_for(kind: str, value: str) -> str:
        tag = f"[{kind}_{next_n[kind]}]"
        key = _key(tag, value)
        if key in by_key:
            return by_key[key]
        next_n[kind] += 1
        values[tag] = value
        by_key[key] = tag
        return tag

    text = EMAIL_RE.sub(lambda m: placeholder_for("EMAIL", m.group(0)), text)
    text = UPI_RE.sub(lambda m: placeholder_for("UPI", m.group(0)), text)

    pieces: list[str] = []
    last = 0
    for m in CARD_RE.finditer(text):
        if _is_card(text, m.start(), m.end(), m.group(0)):
            pieces += [text[last : m.start()], placeholder_for("CARD", m.group(0))]
            last = m.end()
    text = "".join(pieces) + text[last:]

    text = PHONE_RE.sub(lambda m: placeholder_for("PHONE", m.group(0)), text)
    return Redaction(text, values)


def mask_card(value: str) -> str:
    return f"**** {_digits(value)[-4:]}"


def restore(text: str, redaction: Redaction) -> str:
    """Agent view: put real values back. Cards come back masked, never in full."""

    def back(m: re.Match[str]) -> str:
        value = redaction.values.get(m.group(0))
        if value is None:
            return m.group(0)
        return mask_card(value) if m.group(1) == "CARD" else value

    return PLACEHOLDER_RE.sub(back, text)


def leaked(texts: Iterable[str], redaction: Redaction) -> list[str]:
    """Placeholders whose real value appears in any of ``texts`` (should be [])."""
    found: list[str] = []
    joined = "\n".join(texts)
    digits_only = _digits(joined)
    for tag, value in redaction.values.items():
        if tag.startswith(("[CARD", "[PHONE")):
            hit = _key(tag, value) in digits_only
        else:
            hit = value.lower() in joined.lower()
        if hit:
            found.append(tag)
    return found
