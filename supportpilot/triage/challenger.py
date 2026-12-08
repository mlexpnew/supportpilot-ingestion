"""Embedding challenger for SupportPilot triage (SP-129).

The champion (triage-v1.0.0) is TF-IDF + logistic regression: it only matches
exact words. The challenger keeps the same logistic regression head but feeds
it frozen ``all-MiniLM-L6-v2`` sentence embeddings, which place typos,
Hinglish and paraphrases closer to the words they mean.

"Frozen" means the encoder's weights are never trained here: only the
logistic regression on top learns from ``data/triage_labeled.jsonl``.

The challenger is a normal ``TriageClassifier`` (same predict, predict_one
and threshold logic), so the existing evaluation and promotion code in
``retrain.py`` scores it exactly like the champion.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from .model import TriageClassifier, load_dataset

DEFAULT_ENCODER = "sentence-transformers/all-MiniLM-L6-v2"
CHALLENGER_VERSION = "1.1.0"
EncodeFn = Callable[[Sequence[str]], Any]


@lru_cache(maxsize=2)
def _load_encoder(model_name: str) -> Any:
    """Load the sentence-transformers model once per process, on CPU."""
    from sentence_transformers import SentenceTransformer  # heavy: import late

    return SentenceTransformer(model_name, device="cpu")


class FrozenEncoder(BaseEstimator, TransformerMixin):
    """Pipeline step: text -> L2-normalised sentence embedding (384 numbers).

    ``encode_fn`` lets tests swap in a tiny fake encoder (no model download).
    """

    def __init__(
        self,
        model_name: str = DEFAULT_ENCODER,
        batch_size: int = 32,
        encode_fn: EncodeFn | None = None,
    ) -> None:
        self.model_name = model_name
        self.batch_size = batch_size
        self.encode_fn = encode_fn

    def fit(self, texts: Sequence[str], y: Any = None) -> FrozenEncoder:
        return self  # frozen: nothing to learn

    def transform(self, texts: Sequence[str]) -> np.ndarray:
        items = [str(t) for t in texts]
        if self.encode_fn is not None:
            vectors = self.encode_fn(items)
        else:
            vectors = _load_encoder(self.model_name).encode(
                items,
                batch_size=self.batch_size,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        return np.asarray(vectors, dtype=np.float32)


def build_challenger(encode_fn: EncodeFn | None = None) -> TriageClassifier:
    """Frozen MiniLM embeddings + the champion's logistic regression settings.

    C, max_iter and random_state match the champion's head, so the only
    difference in the fight is the features.
    """
    pipeline = Pipeline(
        [
            ("embed", FrozenEncoder(encode_fn=encode_fn)),
            ("clf", LogisticRegression(C=2.0, max_iter=1000, random_state=42)),
        ]
    )
    return TriageClassifier(pipeline=pipeline, version=CHALLENGER_VERSION)


def train_challenger(
    data_path: Path | str = "data/triage_labeled.jsonl",
    encode_fn: EncodeFn | None = None,
) -> TriageClassifier:
    """Train the challenger on the same data as the champion."""
    _, texts, labels = load_dataset(data_path)
    model = build_challenger(encode_fn)
    model.fit(texts, labels, version=CHALLENGER_VERSION)
    model.metadata["features"] = f"frozen {DEFAULT_ENCODER} embeddings"
    return model
