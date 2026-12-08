"""SP-129 embedding challenger tests. A tiny fake encoder replaces MiniLM, so
no model download, no torch and no network are needed in CI."""

from __future__ import annotations

import json
import zlib
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pytest

from supportpilot.triage import LABELS
from supportpilot.triage.challenger import (
    FrozenEncoder,
    build_challenger,
    train_challenger,
)
from supportpilot.triage.challenger_eval import report_markdown, run, slice_report
from supportpilot.triage.model import TriageClassifier

DIM = 64


def fake_encode(texts: Sequence[str]) -> np.ndarray:
    """Hash character trigrams into a small normalised vector."""
    out = np.zeros((len(texts), DIM), dtype=np.float32)
    for i, text in enumerate(texts):
        t = f"  {text.lower()}  "
        for j in range(len(t) - 2):
            out[i, zlib.crc32(t[j : j + 3].encode()) % DIM] += 1.0
        norm = np.linalg.norm(out[i])
        if norm:
            out[i] /= norm
    return out


WORDS = {
    "delivery": "parcel courier shipment arrive tracking",
    "billing": "charged twice payment deducted invoice",
    "refund": "refund money back returned credited",
    "cancellation": "cancel order subscription stop renewal",
    "account": "login password email account locked",
    "other": "store hours careers size dishwasher",
}


def write_jsonl(path: Path, rows: list[dict]) -> Path:
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def data(tmp_path: Path) -> dict[str, Path]:
    train, ev, sl = [], [], []
    for label, words in WORDS.items():
        w = words.split()
        for k in range(6):
            train.append(
                {
                    "ticket_id": f"T-{label}-{k}",
                    "body": f"{w[k % 5]} {w[(k + 1) % 5]} issue {k}",
                    "label": label,
                }
            )
        for k in range(2):
            ev.append(
                {
                    "ticket_id": f"E-{label}-{k}",
                    "body": f"help with {w[(k + 2) % 5]} please {k}",
                    "label": label,
                }
            )
        sl.append(
            {
                "ticket_id": f"RB-{label}",
                "body": f"pls {w[0][:-1]} now",
                "label": label,
                "kind": "typo",
            }
        )
    return {
        "train": write_jsonl(tmp_path / "train.jsonl", train),
        "eval": write_jsonl(tmp_path / "eval.jsonl", ev),
        "slice": write_jsonl(tmp_path / "slice.jsonl", sl),
        "champion": tmp_path / "missing.joblib",
    }


def test_frozen_encoder_learns_nothing() -> None:
    enc = FrozenEncoder(encode_fn=fake_encode)
    assert enc.fit(["a"], ["b"]) is enc
    assert enc.transform(["hello", "world"]).shape == (2, DIM)


def test_challenger_is_a_triage_classifier_with_the_champions_head() -> None:
    model = build_challenger(fake_encode)
    assert isinstance(model, TriageClassifier)
    clf = model.pipeline.named_steps["clf"]
    assert (clf.C, clf.max_iter, clf.random_state) == (2.0, 1000, 42)


def test_challenger_trains_and_predicts_known_labels(data: dict[str, Path]) -> None:
    model = train_challenger(data["train"], encode_fn=fake_encode)
    out = model.predict_one("parcel courier tracking")
    assert out["label"] in LABELS and 0 <= out["confidence"] <= 1
    assert model.version.startswith("triage-v1.1.0-")


def test_slice_report_counts_by_kind(data: dict[str, Path]) -> None:
    model = train_challenger(data["train"], encode_fn=fake_encode)
    rows = [json.loads(line) for line in data["slice"].read_text().splitlines()]
    rep = slice_report(model, rows)
    assert rep["by_kind"]["typo"]["total"] == len(LABELS)
    assert len(rep["predictions"]) == len(rows)


def test_full_run_and_report(data: dict[str, Path], tmp_path: Path) -> None:
    result = run(
        train=data["train"],
        eval_frozen=data["eval"],
        slice_path=data["slice"],
        champion_path=data["champion"],
        encode_fn=fake_encode,
        measure_packages=False,
    )
    assert "retrained champion recipe" in result["champion_source"]
    assert set(result["promotion"]) >= {"promoted", "f1_improvement", "min_recall_diff"}
    lat = result["cost"]["latency"]["challenger"]
    assert lat["p50_ms"] >= 0 and lat["p95_ms"] >= lat["p50_ms"]
    md = report_markdown(result)
    for heading in ("Part A", "Part B", "Part C", "Promotion rule"):
        assert heading in md
    assert not (tmp_path / "models").exists()  # no production model written


def test_slice_leaking_into_training_is_refused(data: dict[str, Path]) -> None:
    rows = [json.loads(line) for line in data["train"].read_text().splitlines()]
    write_jsonl(data["slice"], [{**rows[0], "kind": "typo"}])
    with pytest.raises(RuntimeError, match="leakage"):
        run(
            train=data["train"],
            eval_frozen=data["eval"],
            slice_path=data["slice"],
            champion_path=data["champion"],
            encode_fn=fake_encode,
            measure_packages=False,
        )


def test_real_robustness_slice_is_well_formed() -> None:
    path = Path("data/eval/robustness_slice.jsonl")
    if not path.exists():
        pytest.skip("slice not in this checkout")
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    assert len(rows) >= 30
    assert {r["label"] for r in rows} == set(LABELS)
    assert {r["kind"] for r in rows} <= {"typo", "hinglish", "paraphrase"}
