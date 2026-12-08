"""Triage calibration and needs_review threshold (SP-130 Part A).

    python -m supportpilot.triage.calibration

"Calibrated" means a confidence of 0.8 is right about 80% of the time. The
champion sends 35% of the frozen eval set to humans at threshold 0.35, so
this checks whether its confidences can be trusted and picks a threshold that
trades the accuracy of auto-routed tickets against the share sent to humans.

Fair process (Rohan's rule):
1. Calibration and the threshold choice use 5-fold cross-validated
   predictions on the training data only (each ticket is scored by a model
   that never saw it).
2. The chosen threshold is then reported ONCE on data/eval_frozen.jsonl.
3. Nothing in production changes (TRIAGE_THRESHOLD and models/ untouched).
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from .model import (
    DEFAULT_CONFIDENCE_THRESHOLD,
    DEFAULT_MODEL_PATH,
    TriageClassifier,
    load_dataset,
    train_model,
)

TRAIN = Path("data/triage_labeled.jsonl")
EVAL_FROZEN = Path("data/eval_frozen.jsonl")
OUT_MD = Path("docs/triage-calibration.md")
OUT_PNG = Path("docs/img/triage-reliability.png")
# every 0.01 from 0.20 to 0.90; the report shows every 0.05 plus the chosen one
THRESHOLDS = tuple(round(float(t), 2) for t in np.arange(0.20, 0.905, 0.01))
DEFAULT_TARGET = 0.95


# --------------------------------------------------------------------------
# Metrics
# --------------------------------------------------------------------------


def brier_score(
    probs: np.ndarray, labels: Sequence[str], classes: Sequence[str]
) -> float:
    """Multiclass Brier score: mean squared gap between probabilities and the
    true answer as a one-hot vector. 0 is perfect; lower is better."""
    onehot = np.array([[1.0 if c == y else 0.0 for c in classes] for y in labels])
    return round(float(np.mean(np.sum((probs - onehot) ** 2, axis=1))), 4)


def reliability_bins(
    conf: np.ndarray, correct: np.ndarray, n_bins: int = 10
) -> list[dict[str, float]]:
    """Group tickets by confidence; compare mean confidence with accuracy."""
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    bins = []
    for i in range(n_bins):
        lo, hi = edges[i], edges[i + 1]
        mask = (conf >= lo) & ((conf < hi) if i < n_bins - 1 else (conf <= hi))
        if mask.any():
            bins.append(
                {
                    "range": f"{lo:.1f}-{hi:.1f}",
                    "count": int(mask.sum()),
                    "mean_confidence": round(float(conf[mask].mean()), 3),
                    "accuracy": round(float(correct[mask].mean()), 3),
                }
            )
    return bins


def expected_calibration_error(
    conf: np.ndarray, correct: np.ndarray, n_bins: int = 10
) -> float:
    """ECE: average |accuracy - confidence| over bins, weighted by bin size."""
    total = len(conf)
    return round(
        sum(
            b["count"] / total * abs(b["accuracy"] - b["mean_confidence"])
            for b in reliability_bins(conf, correct, n_bins)
        ),
        4,
    )


def sweep(
    conf: np.ndarray, correct: np.ndarray, thresholds: Sequence[float] = THRESHOLDS
) -> list[dict[str, float]]:
    """For each threshold: share auto-routed and the accuracy of those tickets."""
    rows = []
    for t in thresholds:
        auto = conf >= t
        rows.append(
            {
                "threshold": float(t),
                "auto_share": round(float(auto.mean()), 4),
                "human_share": round(float(1 - auto.mean()), 4),
                "auto_accuracy": (
                    round(float(correct[auto].mean()), 4) if auto.any() else 1.0
                ),
                "auto_errors": int((auto & ~correct).sum()),
            }
        )
    return rows


def choose_threshold(
    rows: Sequence[dict[str, float]], target: float
) -> dict[str, float]:
    """Lowest threshold whose auto-routed accuracy meets the target: the most
    automation that still keeps auto-routed tickets at least ``target`` right."""
    for row in rows:  # rows are sorted by threshold, low to high
        if row["auto_accuracy"] >= target:
            return row
    return rows[-1]


# --------------------------------------------------------------------------
# Run
# --------------------------------------------------------------------------


def cv_predictions(texts: Sequence[str], labels: Sequence[str], folds: int = 5):
    """Out-of-fold probabilities from the champion's recipe."""
    pipeline = TriageClassifier._build_pipeline()
    cv = StratifiedKFold(n_splits=folds, shuffle=True, random_state=42)
    probs = cross_val_predict(
        pipeline, list(texts), list(labels), cv=cv, method="predict_proba"
    )
    classes = sorted(set(labels))  # cross_val_predict orders columns this way
    return probs, classes


def summarise(probs: np.ndarray, labels: Sequence[str], classes: Sequence[str]) -> dict:
    conf = probs.max(axis=1)
    pred = np.array(classes)[probs.argmax(axis=1)]
    correct = pred == np.array(labels)
    return {
        "n": len(labels),
        "accuracy": round(float(correct.mean()), 4),
        "mean_confidence": round(float(conf.mean()), 4),
        "brier": brier_score(probs, labels, classes),
        "ece": expected_calibration_error(conf, correct),
        "bins": reliability_bins(conf, correct),
        "conf": conf,
        "correct": correct,
    }


def load_champion(path: Path, train: Path) -> tuple[TriageClassifier, str]:
    if path.exists():
        model = TriageClassifier.load(path)
        return model, f"loaded {path} ({model.version})"
    return train_model(train), f"retrained champion recipe on {train}"


def run(
    *,
    train: Path = TRAIN,
    eval_frozen: Path = EVAL_FROZEN,
    champion_path: Path = DEFAULT_MODEL_PATH,
    target: float = DEFAULT_TARGET,
) -> dict[str, Any]:
    _, texts, labels = load_dataset(train)
    probs, classes = cv_predictions(texts, labels)
    cv = summarise(probs, labels, classes)
    rows = sweep(cv["conf"], cv["correct"])
    chosen = choose_threshold(rows, target)

    # the one look at the frozen set, with the threshold already fixed
    champion, source = load_champion(champion_path, train)
    _, ev_texts, ev_labels = load_dataset(eval_frozen)
    ev_classes = [str(c) for c in champion.pipeline.classes_]
    ev = summarise(champion.pipeline.predict_proba(ev_texts), ev_labels, ev_classes)
    current = DEFAULT_CONFIDENCE_THRESHOLD
    frozen = {
        "current": sweep(ev["conf"], ev["correct"], [current])[0],
        "chosen": sweep(ev["conf"], ev["correct"], [chosen["threshold"]])[0],
    }
    return {
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "champion_source": source,
        "target_auto_accuracy": target,
        "cv_n": cv["n"],
        "cv": cv,
        "sweep": rows,
        "current_threshold": current,
        "cv_at_current": sweep(cv["conf"], cv["correct"], [current])[0],
        "chosen": chosen,
        "frozen_eval": ev,
        "frozen_at_threshold": frozen,
    }


def save_plot(result: dict[str, Any], path: Path = OUT_PNG) -> Path | None:
    """Reliability curve: a calibrated model sits on the diagonal."""
    try:
        # pyrefly: ignore[missing-import]
        import matplotlib

        matplotlib.use("Agg")
        # pyrefly: ignore[missing-import]
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    fig, ax = plt.subplots(figsize=(4.5, 4.5))
    ax.plot(
        [0, 1], [0, 1], linestyle="--", color="#888888", label="perfectly calibrated"
    )
    for name, key in (("CV (training)", "cv"), ("Frozen eval", "frozen_eval")):
        bins = result[key]["bins"]
        ax.plot(
            [b["mean_confidence"] for b in bins],
            [b["accuracy"] for b in bins],
            marker="o",
            label=name,
        )
    ax.set_xlabel("Model confidence")
    ax.set_ylabel("Actual accuracy")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.05)
    ax.legend(loc="lower right", fontsize=8)
    ax.set_title("Triage champion reliability")
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def report_markdown(r: dict[str, Any], plot: Path | None) -> str:
    cv, ev, ch = r["cv"], r["frozen_eval"], r["chosen"]
    cur_cv, f = r["cv_at_current"], r["frozen_at_threshold"]
    lines = [
        "# Triage calibration and needs_review threshold (SP-130 Part A)",
        "",
        f"Generated {r['generated']}. Champion: {r['champion_source']}.",
        "",
        "## Calibration",
        "",
        "| Metric | CV on training data | Frozen eval (once) |",
        "|---|---|---|",
        f"| Tickets | {cv['n']} | {ev['n']} |",
        f"| Accuracy | {cv['accuracy']} | {ev['accuracy']} |",
        f"| Mean confidence | {cv['mean_confidence']} | {ev['mean_confidence']} |",
        f"| Brier score (lower is better) | {cv['brier']} | {ev['brier']} |",
        f"| ECE (lower is better) | {cv['ece']} | {ev['ece']} |",
        "",
    ]
    if plot is not None:
        lines += [f"![Reliability curve](img/{plot.name})", ""]
    lines += [
        "Reliability bins (CV): when accuracy is far above mean confidence, the",
        "model is underconfident; far below, overconfident.",
        "",
        "| Confidence | Tickets | Mean confidence | Accuracy |",
        "|---|---|---|---|",
    ]
    for b in cv["bins"]:
        lines.append(
            f"| {b['range']} | {b['count']} | {b['mean_confidence']} | {b['accuracy']} |"
        )
    lines += [
        "",
        "## Threshold sweep (CV predictions only)",
        "",
        "| Threshold | Auto-routed | To humans | Auto-routed accuracy | Auto errors |",
        "|---|---|---|---|---|",
    ]
    for row in r["sweep"]:
        shown = round(row["threshold"] * 100) % 5 == 0
        if not shown and row["threshold"] != ch["threshold"]:
            continue
        mark = " **chosen**" if row["threshold"] == ch["threshold"] else ""
        mark += " (current)" if row["threshold"] == r["current_threshold"] else ""
        lines.append(
            f"| {row['threshold']:.2f}{mark} | {row['auto_share']:.0%} "
            f"| {row['human_share']:.0%} | {row['auto_accuracy']:.1%} "
            f"| {row['auto_errors']} |"
        )
    lines += [
        "",
        (
            "Rule: the lowest threshold whose auto-routed accuracy is at least "
            f"{r['target_auto_accuracy']:.0%} on CV predictions. "
            f"Chosen: **{ch['threshold']:.2f}** (current {r['current_threshold']:.2f})."
        ),
        "",
        "## Reported once on the frozen eval set",
        "",
        "| | Current threshold | Chosen threshold |",
        "|---|---|---|",
        f"| Threshold | {f['current']['threshold']:.2f} | {f['chosen']['threshold']:.2f} |",
        (
            f"| Sent to humans | {f['current']['human_share']:.0%} "
            f"| {f['chosen']['human_share']:.0%} |"
        ),
        (
            f"| Auto-routed accuracy | {f['current']['auto_accuracy']:.1%} "
            f"| {f['chosen']['auto_accuracy']:.1%} |"
        ),
        (
            f"| Auto-routed errors | {f['current']['auto_errors']} "
            f"| {f['chosen']['auto_errors']} |"
        ),
        "",
        (
            f"On CV at the current threshold: {cur_cv['human_share']:.0%} to humans, "
            f"{cur_cv['auto_accuracy']:.1%} auto-routed accuracy."
        ),
        "",
        "No production change: `TRIAGE_THRESHOLD` and `models/` are untouched.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SP-130 triage calibration")
    parser.add_argument("--target", type=float, default=DEFAULT_TARGET)
    parser.add_argument("--champion", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--out", type=Path, default=OUT_MD)
    args = parser.parse_args(argv)
    result = run(champion_path=args.champion, target=args.target)
    plot = save_plot(result)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(report_markdown(result, plot), encoding="utf-8")
    f = result["frozen_at_threshold"]
    print(
        f"Saved {args.out}. CV ECE {result['cv']['ece']}, Brier {result['cv']['brier']}. "
        f"Chosen threshold {result['chosen']['threshold']:.2f}. Frozen eval to humans: "
        f"{f['current']['human_share']:.0%} -> {f['chosen']['human_share']:.0%}, "
        f"auto accuracy {f['current']['auto_accuracy']:.1%} -> "
        f"{f['chosen']['auto_accuracy']:.1%}."
    )
    json_safe = {k: v for k, v in result.items() if k not in ("cv", "frozen_eval")}
    Path("reports").mkdir(exist_ok=True)
    Path("reports/triage_calibration.json").write_text(
        json.dumps(json_safe, indent=2), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
