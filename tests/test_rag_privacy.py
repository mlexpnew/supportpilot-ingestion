"""Personal-data redaction tests (SP-127 Part A). Fake LLM, fake retrieval, no DB."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

import pytest

from supportpilot.rag.draft import draft_reply, samples_markdown
from supportpilot.rag.llm import FakeLLMClient, OllamaClient
from supportpilot.rag.privacy import leaked, redact, restore, verhoeff_valid

EMAIL = "priya.sharma+test@example.co.in"
PHONE = "+91 98765 43210"
CARD = "4111 1111 1111 1111"  # Luhn-valid test card
UPI = "rahul.k@okhdfcbank"
PII_TICKET = (
    f"Hi, my refund for order #55231 (Rs 1,499, paid on 12-11-2026) has not "
    f"arrived. Card {CARD}, UPI {UPI}. Email me at {EMAIL} or call {PHONE}."
)
RAW_VALUES = (EMAIL, PHONE, CARD, UPI, "9876543210", "4111111111111111")


@dataclass(frozen=True)
class FakeHit:
    article_id: str
    title: str
    text: str
    score: float


def recording_retriever(seen: list[str]) -> Any:
    hits = [FakeHit("kb-refund-timeline", "Refunds", "chunk", 0.62)]

    def retrieve(text: str, k: int) -> list[FakeHit]:
        seen.append(text)
        return hits[:k]

    return retrieve


def assert_no_raw(texts: list[str]) -> None:
    joined = "\n".join(texts)
    digits = "".join(ch for ch in joined if ch.isdigit())
    for value in RAW_VALUES:
        assert value not in joined, value
    assert "9876543210" not in digits and "4111111111111111" not in digits


# --------------------------------------------------------------------------
# Detection and placeholders
# --------------------------------------------------------------------------


def test_each_kind_gets_a_numbered_placeholder() -> None:
    r = redact(PII_TICKET)
    assert "[EMAIL_1]" in r.text and "[PHONE_1]" in r.text
    assert "[CARD_1]" in r.text and "[UPI_1]" in r.text
    assert r.counts == {
        "EMAIL": 1,
        "UPI": 1,
        "CARD": 1,
        "PHONE": 1,
        "OTP": 0,
        "AADHAAR": 0,
    }
    assert leaked([r.text], r) == []


def test_same_value_same_placeholder_and_new_value_new_number() -> None:
    r = redact("call 9876543210, or +91 98765 43210, or 98765-43210, or 9123456780")
    assert r.text == "call [PHONE_1], or [PHONE_1], or [PHONE_1], or [PHONE_2]"


@pytest.mark.parametrize(
    "text",
    [
        "I paid Rs 1,499 for it.",
        "Order total ₹2,499.00, refund of INR 12,999 pending.",
        "amount 2500.00 INR, 3 items",
        "Order #55231 was placed on 12-11-2026 at 10:30.",
        "Delivery between 03/12/2026 and 2026-12-07.",
        "Tracking number 1234567890123 has not moved.",  # 13 digits, not a card
        "Reference T-1001 from last week.",
        "Order id OD4111111111111111 is wrong.",  # part of an order id
        "It takes 5 to 7 working days, or 10 working days at most.",
        "Already redacted: [EMAIL_1] and [CARD_2].",
    ],
)
def test_prices_dates_and_order_numbers_are_not_redacted(text: str) -> None:
    r = redact(text)
    assert r.text == text
    assert r.found == 0


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("card 4111111111111111", "CARD"),
        ("amex 3782 822463 10005", "CARD"),
        ("card 5555-5555-5555-4444", "CARD"),
        ("my card 4111 1111 1111 1112 failed", "CARD"),  # typo: card word, fail closed
        ("phone 9876543210", "PHONE"),
        ("phone 098765 43210", "PHONE"),
        ("whatsapp +91-98765-43210", "PHONE"),
        ("pay to 9876543210@ybl", "UPI"),
        ("upi rahul.k@okhdfcbank", "UPI"),
        ("mail RAHUL@Example.com", "EMAIL"),
        ("मेरा ईमेल rahul@example.com है", "EMAIL"),
    ],
)
def test_personal_values_are_found(text: str, kind: str) -> None:
    r = redact(text)
    assert r.counts[kind] == 1, r.text
    assert leaked([r.text], r) == []


def test_luhn_decides_for_plain_long_numbers() -> None:
    assert redact("number 4111111111111111").counts["CARD"] == 1  # passes Luhn
    assert redact("number 4111111111111112").counts["CARD"] == 0  # fails, no card word


def test_restore_gives_real_values_but_masks_cards() -> None:
    r = redact(PII_TICKET)
    agent = restore(r.text, r)
    assert EMAIL in agent and UPI in agent and "98765 43210" in agent
    assert CARD not in agent and "**** 1111" in agent


def test_redaction_repr_never_shows_values() -> None:
    r = redact(PII_TICKET)
    assert EMAIL not in repr(r) and CARD not in repr(r)


# --------------------------------------------------------------------------
# Pipeline: no personal data in LLM inputs, logs, output or eval files
# --------------------------------------------------------------------------


def test_no_personal_data_reaches_retrieval_or_any_llm_call() -> None:
    seen: list[str] = []
    llm = FakeLLMClient(
        [
            (
                "Hi there, cards take 5 to 7 working days [kb-refund-timeline]. "
                "We will email [EMAIL_1] when it is sent [kb-refund-timeline]."
            ),
            "VERDICT: YES",
        ]
    )
    result = draft_reply(
        PII_TICKET, llm=llm, retriever=recording_retriever(seen), min_score=0.3
    )
    prompts = [system + user for system, user in llm.calls]
    assert len(llm.calls) >= 3  # drafter + judge + answer check
    assert_no_raw(seen + prompts)
    assert "[CARD_1]" in llm.calls[0][1]  # the drafter saw placeholders
    assert result.pii_counts == {
        "EMAIL": 1,
        "UPI": 1,
        "CARD": 1,
        "PHONE": 1,
        "OTP": 0,
        "AADHAAR": 0,
    }


def test_result_json_repr_and_markdown_stay_redacted() -> None:
    llm = FakeLLMClient(
        ["Hi there, we will email [EMAIL_1] [kb-refund-timeline].", "VERDICT: YES"]
    )
    result = draft_reply(
        PII_TICKET, llm=llm, retriever=recording_retriever([]), min_score=0.3
    )
    md = samples_markdown([{"ticket": PII_TICKET}], [result], 0.3)
    assert_no_raw([json.dumps(result.to_dict()), repr(result), md])
    assert "redaction" not in result.to_dict()
    assert EMAIL in result.agent_view()  # only the agent view has it back


def test_agent_view_never_shows_a_full_card() -> None:
    llm = FakeLLMClient(
        [
            "Hi there, the charge on [CARD_1] will be reversed [kb-refund-timeline].",
            "YES",
        ]
    )
    result = draft_reply(
        PII_TICKET, llm=llm, retriever=recording_retriever([]), min_score=0.3
    )
    assert "**** 1111" in result.agent_view()
    assert CARD not in result.agent_view()


def test_logs_and_real_http_payloads_carry_no_personal_data(
    caplog: pytest.LogCaptureFixture,
) -> None:
    payloads: list[str] = []
    replies = iter(
        [
            "Hi there, cards take 5 to 7 working days [kb-refund-timeline].",
            "VERDICT: YES",
            "VERDICT: YES",
        ]
    )

    def fake_post(url: str, payload: dict[str, Any], headers: Any, timeout: float):
        payloads.append(json.dumps(payload))
        return {"message": {"content": next(replies)}, "model": "fake"}

    client = OllamaClient(model="fake", post=fake_post)
    with caplog.at_level(logging.DEBUG):
        draft_reply(
            PII_TICKET, llm=client, retriever=recording_retriever([]), min_score=0.3
        )
    assert payloads  # the real client code path ran
    assert_no_raw(payloads + [rec.getMessage() for rec in caplog.records])


def test_sample_progress_line_is_redacted(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    from supportpilot.rag import draft as draft_mod

    samples = tmp_path / "s.jsonl"
    samples.write_text(json.dumps({"ticket": PII_TICKET}) + "\n", encoding="utf-8")
    llm = FakeLLMClient(
        ["Hi there, cards take 5 to 7 days [kb-refund-timeline].", "YES"]
    )
    monkeypatch.setattr(draft_mod, "get_llm_client", lambda: llm)
    monkeypatch.setattr(
        draft_mod, "_default_retriever", lambda: recording_retriever([])
    )
    out = tmp_path / "out.md"
    assert draft_mod.main(["--samples", str(samples), "--out", str(out)]) == 0
    assert_no_raw([capsys.readouterr().out, out.read_text(encoding="utf-8")])


# --------------------------------------------------------------------------
# SP-128: OTP and Aadhaar
# --------------------------------------------------------------------------

AADHAAR = "2345 6789 0124"  # synthetic, valid Verhoeff check digit
AADHAAR_BAD = "2345 6789 0123"  # same digits, wrong check digit


def test_verhoeff_check_digit() -> None:
    assert verhoeff_valid("234567890124")
    assert not verhoeff_valid("234567890123")
    assert verhoeff_valid("2363")  # textbook example: 236 + check digit 3
    assert not verhoeff_valid("12a4")


@pytest.mark.parametrize(
    "text",
    [
        f"My Aadhaar is {AADHAAR}.",
        "aadhaar 234567890124 attached",
        "UID 2345-6789-0124 for KYC",
    ],
)
def test_valid_aadhaar_is_redacted(text: str) -> None:
    r = redact(text)
    assert r.counts["AADHAAR"] == 1, r.text
    assert leaked([r.text], r) == []


def test_aadhaar_with_wrong_check_digit_is_kept() -> None:
    assert redact(f"number {AADHAAR_BAD}").counts["AADHAAR"] == 0


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("My OTP is 482913, please check", "My OTP is [OTP_1], please check"),
        ("OTP:4829", "OTP:[OTP_1]"),
        ("482913 is the OTP you sent", "[OTP_1] is the OTP you sent"),
        ("verification code: 7731", "verification code: [OTP_1]"),
        ("my one-time password is 99887766", "my one-time password is [OTP_1]"),
        ("OTP for order #55231 is 7731", "OTP for order #55231 is [OTP_1]"),
        ("OTP was 4829. Order 55231 delayed.", "OTP was [OTP_1]. Order 55231 delayed."),
    ],
)
def test_otp_is_redacted(text: str, expected: str) -> None:
    assert redact(text).text == expected


@pytest.mark.parametrize(
    "text",
    [
        "PIN code 560001",
        "pincode 560001, Bengaluru",
        "Deliver to 560001 please.",
        "promo code 2024 is not working",
        "verification pending for order 55231 and amount 2500.00",
        "code for invoice no. 4821",
        "OTP came at 10:30 on 12-11-2026",
        "Rs 1,499 paid, OTP not received",
        "amount 2500.00 and OTP pending",
        "OTP 123456789 is too long to be an OTP",
        "error code 4004 on checkout",
        "My order #55231 cost Rs 1,499 on 03/12/2026.",
    ],
)
def test_otp_and_aadhaar_false_positives(text: str) -> None:
    r = redact(text)
    assert r.text == text
    assert r.counts["OTP"] == 0 and r.counts["AADHAAR"] == 0


def test_agent_view_hides_otp_and_masks_aadhaar() -> None:
    r = redact(f"OTP is 482913 and Aadhaar {AADHAAR}")
    agent = restore(r.text, r)
    assert "482913" not in agent and "[OTP_1]" in agent
    assert AADHAAR not in agent and "XXXX XXXX 0124" in agent


def test_otp_and_aadhaar_never_reach_an_llm() -> None:
    ticket = f"My OTP is 482913 and Aadhaar {AADHAAR}, refund for order #55231?"
    llm = FakeLLMClient(
        ["Hi there, cards take 5 to 7 days [kb-refund-timeline].", "YES"]
    )
    seen: list[str] = []
    result = draft_reply(
        ticket, llm=llm, retriever=recording_retriever(seen), min_score=0.3
    )
    texts = seen + [s + u for s, u in llm.calls] + [json.dumps(result.to_dict())]
    joined = "\n".join(texts)
    assert "482913" not in joined and "234567890124" not in joined.replace(" ", "")
    assert "#55231" in llm.calls[0][1]  # the order number is still there
    assert result.pii_counts["OTP"] == 1 and result.pii_counts["AADHAAR"] == 1
