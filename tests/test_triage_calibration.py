"""SP-130 Part A: calibration metrics and threshold choice."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from supportpilot.triage.calibration import (
    brier_score,
    choose_threshold,
    expected_calibration_error,
    reliability_bins,
    report_markdown,
    run,
    sweep,
)

CLASSES = ["a", "b"]


def test_brier_is_zero_for_perfect_and_two_for_confidently_wrong() -> None:
    perfect = np.array([[1.0, 0.0], [0.0, 1.0]])
    assert brier_score(perfect, ["a", "b"], CLASSES) == 0.0
    wrong = np.array([[0.0, 1.0], [1.0, 0.0]])
    assert brier_score(wrong, ["a", "b"], CLASSES) == 2.0


def test_ece_is_zero_when_confidence_matches_accuracy() -> None:
    conf = np.array([0.75] * 4)
    correct = np.array([True, True, True, False])  # 75% right at 0.75
    assert expected_calibration_error(conf, correct) == 0.0


def test_ece_shows_underconfidence() -> None:
    conf = np.array([0.3] * 10)
    correct = np.array([True] * 9 + [False])  # 90% right at 0.3
    assert expected_calibration_error(conf, correct) == pytest.approx(0.6, abs=1e-6)
    (b,) = reliability_bins(conf, correct)
    assert b["accuracy"] > b["mean_confidence"]


def test_sweep_trades_automation_for_accuracy() -> None:
    conf = np.array([0.2, 0.3, 0.4, 0.5])
    correct = np.array([False, True, True, True])
    rows = sweep(conf, correct, [0.1, 0.35])
    assert rows[0] == {
        "threshold": 0.1,
        "auto_share": 1.0,
        "human_share": 0.0,
        "auto_accuracy": 0.75,
        "auto_errors": 1,
    }
    assert rows[1]["auto_share"] == 0.5 and rows[1]["auto_accuracy"] == 1.0


def test_choose_threshold_takes_the_lowest_that_meets_the_target() -> None:
    rows = [
        {"threshold": 0.2, "auto_accuracy": 0.90},
        {"threshold": 0.3, "auto_accuracy": 0.96},
        {"threshold": 0.4, "auto_accuracy": 1.00},
    ]
    assert choose_threshold(rows, 0.95)["threshold"] == 0.3
    assert choose_threshold(rows, 0.99)["threshold"] == 0.4
    assert choose_threshold(rows, 1.01)["threshold"] == 0.4  # nothing meets it


def _write(path: Path, rows: list[dict]) -> Path:
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


def test_run_uses_cv_for_choice_and_reports_frozen_once(tmp_path: Path) -> None:
    words = {
        "delivery": "parcel courier late",
        "billing": "charged twice payment",
        "refund": "refund money back",
        "cancellation": "cancel order stop",
        "account": "login password locked",
        "other": "store hours careers",
    }
    train, ev = [], []
    for label, w in words.items():
        for k in range(6):
            train.append(
                {
                    "ticket_id": f"T-{label}-{k}",
                    "body": f"{w} issue {k}",
                    "label": label,
                }
            )
        ev.append({"ticket_id": f"E-{label}", "body": f"help {w} now", "label": label})
    result = run(
        train=_write(tmp_path / "t.jsonl", train),
        eval_frozen=_write(tmp_path / "e.jsonl", ev),
        champion_path=tmp_path / "missing.joblib",
        target=0.9,
    )
    assert result["cv"]["n"] == 36 and result["frozen_eval"]["n"] == 6
    assert result["chosen"]["threshold"] in [r["threshold"] for r in result["sweep"]]
    md = report_markdown(result, None)
    for heading in ("Calibration", "Threshold sweep", "Reported once on the frozen"):
        assert heading in md
    assert "No production change" in md
    assert not (tmp_path / "models").exists()
