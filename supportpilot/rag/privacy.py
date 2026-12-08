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

KINDS = ("EMAIL", "UPI", "CARD", "PHONE", "OTP", "AADHAAR")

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
PLACEHOLDER_RE = re.compile(r"\[(EMAIL|UPI|CARD|PHONE|OTP|AADHAAR)_(\d+)\]")

# SP-128 Aadhaar: 12 digits, first digit 2-9, optionally written 4-4-4 with
# spaces or dashes. Only redacted if the Verhoeff check digit is right.
AADHAAR_RE = re.compile(r"(?<![\w+#-])[2-9]\d{3}([ -]?)\d{4}\1\d{4}(?![\w-])")

# Verhoeff tables (dihedral group D5), used by Aadhaar for its check digit
_VERHOEFF_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
    (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
    (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)
_VERHOEFF_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
    (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
    (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)


def verhoeff_valid(number: str) -> bool:
    """True if the last digit is the correct Verhoeff check digit."""
    if not number.isdigit():
        return False
    check = 0
    for i, ch in enumerate(reversed(number)):
        check = _VERHOEFF_D[check][_VERHOEFF_P[i % 8][int(ch)]]
    return check == 0


# SP-128 OTP: a 4-8 digit number close to an OTP word, in the same sentence.
# Not part of a date, time, price or longer number.
_OTP_NUMBER = r"(?<![\w/#-])(?<![.,]\d)(?<!\d[.,])\d{4,8}(?![\w/:-]|[.,]\d)"
_OTP_WORD = (
    r"(?:\botp\b|one[- ]time (?:password|code|pin)|\bverification\b"
    r"|(?<!pin )(?<!pin)(?<!zip )(?<!postal )(?<!promo )(?<!coupon )(?<!discount )"
    r"(?<!error )(?<!status )(?<!pin-)\bcode\b)"
)
# a number right after one of these labels is an id, not an OTP
_NOT_OTP_RE = re.compile(
    r"\b(?:order|invoice|ticket|ref(?:erence)?|awb|tracking|pin\s*code|pincode"
    r"|item|sku)\s*(?:no\.?|number|id)?\s*[:#]?\s*$",
    re.IGNORECASE,
)
_OTP_WORD_RE = re.compile(_OTP_WORD, re.IGNORECASE)
_OTP_NUMBER_RE = re.compile(_OTP_NUMBER)
_SENTENCE_END_RE = re.compile(r"[.!?\n](?!\d)")


def _otp_spans(text: str) -> list[tuple[int, int]]:
    """Spans of OTP numbers: the first 4-8 digit number up to 40 characters
    after an OTP word, or the last one up to 15 characters before it, in the
    same sentence. Numbers labelled as ids (order, invoice, pincode) are skipped.
    """
    spans: set[tuple[int, int]] = set()

    def is_id(start: int) -> bool:
        return bool(_NOT_OTP_RE.search(text[max(0, start - 25) : start]))

    for word in _OTP_WORD_RE.finditer(text):
        # after the word: search the full text so lookarounds see real context
        stop = _SENTENCE_END_RE.search(text, word.end())
        limit = min(word.end() + 40, stop.start() if stop else len(text))
        for m in _OTP_NUMBER_RE.finditer(text, word.end()):
            if m.start() >= limit:
                break
            if not is_id(m.start()):
                spans.add(m.span())
                break
        # before the word, same sentence
        lo = max(0, word.start() - 15)
        ends = [m.end() for m in _SENTENCE_END_RE.finditer(text, lo, word.start())]
        lo = max([lo, *ends])
        found = [
            m for m in _OTP_NUMBER_RE.finditer(text, lo) if m.end() <= word.start()
        ]
        if found and not is_id(found[-1].start()):
            spans.add(found[-1].span())
    return sorted(spans)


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
    if tag.startswith(("[CARD", "[OTP", "[AADHAAR")):
        # pyrefly: ignore[parse-error]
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

    # SP-128: Aadhaar before phones, so a 12-digit Aadhaar is never half-read
    # as a phone number
    text = AADHAAR_RE.sub(
        lambda m: (
            placeholder_for("AADHAAR", m.group(0))
            if verhoeff_valid(_digits(m.group(0)))
            else m.group(0)
        ),
        text,
    )

    text = PHONE_RE.sub(lambda m: placeholder_for("PHONE", m.group(0)), text)
    # numbering follows reading order; replace from the end so spans stay valid
    spans = _otp_spans(text)
    tags = [placeholder_for("OTP", text[a:b]) for a, b in spans]
    for (a, b), tag in reversed(list(zip(spans, tags, strict=True))):
        text = text[:a] + tag + text[b:]
    return Redaction(text, values)


def mask_card(value: str) -> str:
    return f"**** {_digits(value)[-4:]}"


def mask_aadhaar(value: str) -> str:
    return f"XXXX XXXX {_digits(value)[-4:]}"


def restore(text: str, redaction: Redaction) -> str:
    """Agent view: put real values back. Cards and Aadhaar come back masked;
    an OTP never comes back (it stays [OTP_1])."""

    def back(m: re.Match[str]) -> str:
        value = redaction.values.get(m.group(0))
        if value is None or m.group(1) == "OTP":
            return m.group(0)
        if m.group(1) == "CARD":
            return mask_card(value)
        if m.group(1) == "AADHAAR":
            return mask_aadhaar(value)
        return value

    return PLACEHOLDER_RE.sub(back, text)


def leaked(texts: Iterable[str], redaction: Redaction) -> list[str]:
    """Placeholders whose real value appears in any of ``texts`` (should be [])."""
    found: list[str] = []
    joined = "\n".join(texts)
    digits_only = _digits(joined)
    for tag, value in redaction.values.items():
        if tag.startswith("[OTP"):  # short: match as a whole number only
            hit = bool(re.search(rf"(?<!\d){re.escape(value)}(?!\d)", joined))
        elif tag.startswith(("[CARD", "[PHONE", "[AADHAAR")):
            hit = _key(tag, value) in digits_only
        else:
            hit = value.lower() in joined.lower()
        if hit:
            found.append(tag)
    return found
