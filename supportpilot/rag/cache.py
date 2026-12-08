"""Answer cache for repeated questions (SP-130 Part C).

When the same question arrives again (same redacted wording, same retrieved
articles, same models, prompts and article text), the finished draft is
reused instead of calling the drafter, the judge and the answer check again.

Privacy: keys and stored values hold REDACTED text only. Two customers who
write "where is my refund, my email is [EMAIL_1]" share one cached draft, and
each still gets their own email back in the agent view, because restoring
uses that ticket's own redaction.

Safety: the key includes a fingerprint of every prompt and of the retrieved
articles' text, so a prompt or knowledge-base change can never serve an old
answer. Only finished results are stored (no errors, no timeouts).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import OrderedDict
from collections.abc import Sequence
from pathlib import Path
from typing import Any


def normalise(text: str) -> str:
    """Same question, same key: case, spacing and end punctuation ignored."""
    return re.sub(r"\s+", " ", text.lower()).strip(" .!?")


def make_key(
    ticket_redacted: str,
    article_texts: Sequence[str],
    *,
    drafter: str,
    judge: str,
    judge_mode: str,
    prompts: Sequence[str],
) -> str:
    parts = [
        normalise(ticket_redacted),
        drafter,
        judge,
        judge_mode,
        *[hashlib.sha256(p.encode()).hexdigest() for p in prompts],
        *[hashlib.sha256(t.encode()).hexdigest() for t in article_texts],
    ]
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


class DraftCache:
    """Small LRU cache of finished draft results, optionally saved as JSON."""

    def __init__(self, path: Path | None = None, max_items: int = 10_000) -> None:
        self.path = path
        self.max_items = max_items
        self.hits = 0
        self.misses = 0
        self._data: OrderedDict[str, dict[str, Any]] = OrderedDict()
        if path is not None and path.exists():
            self._data.update(json.loads(path.read_text(encoding="utf-8")))

    def __len__(self) -> int:
        return len(self._data)

    def get(self, key: str) -> dict[str, Any] | None:
        value = self._data.get(key)
        if value is None:
            self.misses += 1
            return None
        self.hits += 1
        self._data.move_to_end(key)
        return dict(value)

    def put(self, key: str, value: dict[str, Any]) -> None:
        self._data[key] = dict(value)
        self._data.move_to_end(key)
        while len(self._data) > self.max_items:
            self._data.popitem(last=False)
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self._data), encoding="utf-8")
