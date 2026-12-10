"""Agent pilot building blocks (SP-131 Parts A and B).

- ``word_edit_distance`` / ``edit_rate``: how much an agent changed a draft,
  counted in words (insert, delete or replace one word = 1 edit).
- ``CHANGE_TYPES``: the label the agent picks for each draft they sent.
- ``triage_shadow``: what triage WOULD do at the proposed threshold, logged
  next to what it does today. Routing never changes: today's threshold decides.
- ``PilotRecord`` / ``append_record``: one JSON line per ticket. Every text
  field is redacted before it is written, so the log holds no personal data.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from supportpilot.rag.privacy import redact

CHANGE_TYPES = (
    "none",  # sent as it was
    "tone",  # same facts, friendlier or clearer wording
    "added_info",  # agent added something the draft missed
    "removed_claim",  # agent deleted a sentence they did not trust
    "factual_fix",  # agent corrected a wrong fact: a guard miss
    "full_rewrite",  # agent threw the draft away
)
CURRENT_THRESHOLD = 0.35
PROPOSED_THRESHOLD = 0.28
_WORD_RE = re.compile(r"\[[A-Z]+_\d+\]|\[kb-[a-z0-9-]+\]|[\w']+")


def words(text: str) -> list[str]:
    """Lower-case words; placeholders and citations count as one word each."""
    return [w.lower() for w in _WORD_RE.findall(text)]


def word_edit_distance(a: str, b: str) -> int:
    """Levenshtein distance over words (not characters)."""
    x, y = words(a), words(b)
    prev = list(range(len(y) + 1))
    for i, wx in enumerate(x, start=1):
        cur = [i]
        for j, wy in enumerate(y, start=1):
            cur.append(
                min(
                    prev[j] + 1,  # delete
                    cur[j - 1] + 1,  # insert
                    prev[j - 1] + (wx != wy),  # keep or replace
                )
            )
        prev = cur
    return prev[-1]


def edit_rate(draft: str, final: str) -> float:
    """Share of the reply that changed: 0.0 = sent as is, 1.0 = all new."""
    longest = max(len(words(draft)), len(words(final)), 1)
    return round(word_edit_distance(draft, final) / longest, 3)


def triage_shadow(model: Any, text: str) -> dict[str, Any]:
    """Today's routing plus what the proposed threshold would have done."""
    out = model.predict_one(text, threshold=CURRENT_THRESHOLD)
    conf = float(out["confidence"])
    return {
        "label": out["label"],
        "confidence": round(conf, 4),
        "review_at_current": conf < CURRENT_THRESHOLD,
        "review_at_proposed": conf < PROPOSED_THRESHOLD,
        "routed_by": f"current ({CURRENT_THRESHOLD})",  # shadow only, no change
    }


@dataclass
class PilotRecord:
    agent: str  # a pseudonym such as "agent-a", never a real name
    ticket_id: str
    condition: str  # "draft" or "no_draft"
    ticket: str
    final_reply: str
    seconds: float
    draft: str = ""
    draft_status: str = ""  # ok | repaired | refused | blocked ("" without draft)
    change_type: str = ""  # one of CHANGE_TYPES (draft condition only)
    note: str = ""  # what the factual fix was, if any
    edit_distance: int | None = None
    edit_rate: float | None = None
    triage: dict[str, Any] = field(default_factory=dict)
    logged_at: str = ""

    def __post_init__(self) -> None:
        if self.condition not in ("draft", "no_draft"):
            raise ValueError("condition must be 'draft' or 'no_draft'")
        if self.condition == "draft":
            if self.change_type not in CHANGE_TYPES:
                raise ValueError(f"change_type must be one of {CHANGE_TYPES}")
            self.edit_distance = word_edit_distance(self.draft, self.final_reply)
            self.edit_rate = edit_rate(self.draft, self.final_reply)
        if not self.logged_at:
            self.logged_at = datetime.now(UTC).isoformat(timespec="seconds")


def redacted(record: PilotRecord) -> dict[str, Any]:
    """The record as stored: every free-text field redacted."""
    data = asdict(record)
    for key in ("ticket", "draft", "final_reply", "note"):
        data[key] = redact(data[key]).text
    return data


def append_record(path: Path, record: PilotRecord) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    row = redacted(record)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
    return row


def load_records(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
