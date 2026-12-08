"""Champion vs embedding challenger: fair fight, robustness slice, serving cost (SP-129).

    python -m supportpilot.triage.challenger_eval

1. Fair fight (Part A): both models trained on data/triage_labeled.jsonl and
   scored on the frozen eval set with the existing promotion rule (macro F1
   +0.02, no label's recall down more than 0.05).
2. Robustness slice (Part B): data/eval/robustness_slice.jsonl, written before
   any results, broken down by kind (typo, hinglish, paraphrase).
3. Serving cost (Part C): latency per ticket, peak memory, artifact sizes and
   the size of the extra Python packages the challenger needs.

No production model is changed: nothing here writes to models/.
"""

from __future__ import annotations

import argparse
import json
import resource
import statistics
import sys
import tempfile
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import Any

import joblib
from sklearn.metrics import accuracy_score, f1_score

from . import LABELS
from .challenger import DEFAULT_ENCODER, EncodeFn, train_challenger
from .model import DEFAULT_MODEL_PATH, TriageClassifier, train_model
from .retrain import (
    evaluate_model_on_dataset,
    evaluate_promotion_rule,
    verify_eval_frozen_isolation,
)

TRAIN = Path("data/triage_labeled.jsonl")
EVAL_FROZEN = Path("data/eval_frozen.jsonl")
SLICE = Path("data/eval/robustness_slice.jsonl")
OUT_MD = Path("docs/triage-challenger-results.md")
OUT_JSON = Path("reports/triage_challenger.json")
# packages the API image would need on top of requirements.txt
EXTRA_PACKAGES = (
    "sentence-transformers",
    "torch",
    "transformers",
    "tokenizers",
    "safetensors",
    "huggingface-hub",
)


# --------------------------------------------------------------------------
# Measurements
# --------------------------------------------------------------------------


def peak_rss_mb() -> float:
    """Peak resident memory of this process so far (macOS bytes, Linux KB)."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(peak / (1024 * 1024) if sys.platform == "darwin" else peak / 1024, 1)


def load_rows(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def slice_report(model: TriageClassifier, rows: Sequence[dict[str, Any]]) -> dict:
    """Accuracy and macro F1 on the slice, plus accuracy per kind."""
    texts = [r["body"] for r in rows]
    gold = [r["label"] for r in rows]
    preds = model.predict_batch(texts)
    by_kind: dict[str, list[bool]] = {}
    for row, pred in zip(rows, preds, strict=True):
        by_kind.setdefault(row.get("kind", "-"), []).append(pred == row["label"])
    return {
        "accuracy": round(float(accuracy_score(gold, preds)), 4),
        "macro_f1": round(
            float(f1_score(gold, preds, labels=list(LABELS), average="macro")), 4
        ),
        "by_kind": {
            k: {
                "correct": sum(v),
                "total": len(v),
                "accuracy": round(sum(v) / len(v), 4),
            }
            for k, v in by_kind.items()
        },
        "predictions": preds,
    }


def latency_ms(
    model: TriageClassifier, texts: Sequence[str], warmup: int = 5
) -> dict[str, float]:
    """Per-ticket latency the API would see (predict_one), plus batch speed."""
    for text in texts[:warmup]:
        model.predict_one(text)
    single: list[float] = []
    for text in texts:
        start = time.perf_counter()
        model.predict_one(text)
        single.append((time.perf_counter() - start) * 1000)
    start = time.perf_counter()
    model.predict_batch_scored(list(texts))
    batch_total = (time.perf_counter() - start) * 1000
    single.sort()
    return {
        "p50_ms": round(statistics.median(single), 2),
        "p95_ms": round(single[int(0.95 * (len(single) - 1))], 2),
        "batch_ms_per_ticket": round(batch_total / max(len(texts), 1), 2),
    }


def artifact_mb(model: TriageClassifier) -> float:
    """Size of the pickled pipeline (for the challenger: the head only)."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "m.joblib"
        joblib.dump(model.pipeline, path)
        return round(path.stat().st_size / (1024 * 1024), 3)


def encoder_mb(model_name: str = DEFAULT_ENCODER) -> float | None:
    """Size of the downloaded encoder files in the Hugging Face cache."""
    try:
        from huggingface_hub import scan_cache_dir

        for repo in scan_cache_dir().repos:
            if repo.repo_id == model_name:
                return round(repo.size_on_disk / (1024 * 1024), 1)
    except Exception:  # noqa: BLE001 - cache layout is best effort
        return None
    return None


def packages_mb(names: Sequence[str] = EXTRA_PACKAGES) -> dict[str, float | None]:
    """Installed size of each extra package (this machine's wheels)."""
    sizes: dict[str, float | None] = {}
    for name in names:
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            sizes[name] = None
            continue
        total = 0
        for file in dist.files or []:
            try:
                total += Path(str(dist.locate_file(file))).stat().st_size
            except OSError:
                continue
        sizes[name] = round(total / (1024 * 1024), 1)
    return sizes


# --------------------------------------------------------------------------
# Run
# --------------------------------------------------------------------------


def load_champion(path: Path, train: Path) -> tuple[TriageClassifier, str]:
    """The released champion artifact if present, else its recipe retrained."""
    if path.exists():
        model = TriageClassifier.load(path)
        return model, f"loaded {path} ({model.version})"
    model = train_model(train)
    return model, f"retrained champion recipe on {train} (no {path} found)"


def run(
    *,
    train: Path = TRAIN,
    eval_frozen: Path = EVAL_FROZEN,
    slice_path: Path = SLICE,
    champion_path: Path = DEFAULT_MODEL_PATH,
    encode_fn: EncodeFn | None = None,
    measure_packages: bool = True,
) -> dict[str, Any]:
    verify_eval_frozen_isolation(train, eval_frozen)
    verify_eval_frozen_isolation(train, slice_path)
    slice_rows = load_rows(slice_path)
    eval_texts = [r["body"] for r in load_rows(eval_frozen)]

    mem_start = peak_rss_mb()
    champion, champion_source = load_champion(champion_path, train)
    champ_metrics = evaluate_model_on_dataset(champion, eval_frozen)
    champ_slice = slice_report(champion, slice_rows)
    champ_latency = latency_ms(champion, eval_texts)
    mem_champion = peak_rss_mb()

    challenger = train_challenger(train, encode_fn=encode_fn)
    chall_metrics = evaluate_model_on_dataset(challenger, eval_frozen)
    chall_slice = slice_report(challenger, slice_rows)
    chall_latency = latency_ms(challenger, eval_texts)
    mem_challenger = peak_rss_mb()

    decision = evaluate_promotion_rule(champ_metrics, chall_metrics)
    return {
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "champion_source": champion_source,
        "challenger": f"frozen {DEFAULT_ENCODER} + LogisticRegression(C=2.0)",
        "frozen_eval": {"champion": champ_metrics, "challenger": chall_metrics},
        "promotion": {
            "promoted": decision.promoted,
            "f1_improvement": round(
                chall_metrics["macro_f1"] - champ_metrics["macro_f1"], 4
            ),
            "min_recall_diff": round(decision.min_recall_diff, 4),
            "no_recall_regressed": decision.no_recall_regressed,
        },
        "slice": {"champion": champ_slice, "challenger": chall_slice},
        "slice_rows": slice_rows,
        "cost": {
            "latency": {"champion": champ_latency, "challenger": chall_latency},
            "peak_memory_mb": {
                "start": mem_start,
                "after_champion": mem_champion,
                "after_challenger": mem_challenger,
            },
            "artifact_mb": {
                "champion": artifact_mb(champion),
                "challenger_head": artifact_mb(challenger),
                "encoder": encoder_mb() if encode_fn is None else None,
            },
            "extra_packages_mb": packages_mb() if measure_packages else {},
            "python": sys.version.split()[0],
            "platform": sys.platform,
        },
    }


def _row(label: str, a: Any, b: Any) -> str:
    return f"| {label} | {a} | {b} |"


def report_markdown(r: dict[str, Any]) -> str:
    fe, sl, cost = r["frozen_eval"], r["slice"], r["cost"]
    c, ch = fe["champion"], fe["challenger"]
    p = r["promotion"]
    lines = [
        "# Triage challenger results (SP-129)",
        "",
        (
            f"Generated {r['generated']}. Champion: {r['champion_source']}. "
            f"Challenger: {r['challenger']}, trained on the same data."
        ),
        "",
        "## Part A: frozen eval set (promotion rule)",
        "",
        "| Metric | Champion (TF-IDF) | Challenger (MiniLM) |",
        "|---|---|---|",
        _row("Macro F1", c["macro_f1"], ch["macro_f1"]),
        _row("Accuracy", c["accuracy"], ch["accuracy"]),
        _row("Needs review rate", c["needs_review_rate"], ch["needs_review_rate"]),
    ]
    for label in LABELS:
        lines.append(
            _row(
                f"Recall: {label}",
                c["per_label_recall"][label],
                ch["per_label_recall"][label],
            )
        )
    lines += [
        "",
        f"- Macro F1 change: **{p['f1_improvement']:+.4f}** (rule: at least +0.02)",
        (
            f"- Worst per-label recall change: **{p['min_recall_diff']:+.4f}** "
            "(rule: no drop beyond -0.05)"
        ),
        f"- Promotion rule: **{'PASS' if p['promoted'] else 'FAIL'}**",
        "",
        "## Part B: robustness slice (written before results)",
        "",
        "| Metric | Champion | Challenger |",
        "|---|---|---|",
        _row("Accuracy", sl["champion"]["accuracy"], sl["challenger"]["accuracy"]),
        _row("Macro F1", sl["champion"]["macro_f1"], sl["challenger"]["macro_f1"]),
    ]
    for kind in sl["champion"]["by_kind"]:
        a, b = sl["champion"]["by_kind"][kind], sl["challenger"]["by_kind"][kind]
        lines.append(
            _row(
                f"{kind} correct",
                f"{a['correct']}/{a['total']}",
                f"{b['correct']}/{b['total']}",
            )
        )
    lines += [
        "",
        "| ID | Kind | Gold | Champion | Challenger |",
        "|---|---|---|---|---|",
    ]
    for row, a, b in zip(
        r["slice_rows"],
        sl["champion"]["predictions"],
        sl["challenger"]["predictions"],
        strict=True,
    ):
        mark_a = a if a == row["label"] else f"**{a}** ✗"
        mark_b = b if b == row["label"] else f"**{b}** ✗"
        lines.append(
            f"| {row['ticket_id']} | {row.get('kind', '-')} | {row['label']} "
            f"| {mark_a} | {mark_b} |"
        )
    lat, mem, art = cost["latency"], cost["peak_memory_mb"], cost["artifact_mb"]
    lines += [
        "",
        "## Part C: serving cost (this machine)",
        "",
        "| Metric | Champion | Challenger |",
        "|---|---|---|",
        _row(
            "Latency p50 (ms, one ticket)",
            lat["champion"]["p50_ms"],
            lat["challenger"]["p50_ms"],
        ),
        _row(
            "Latency p95 (ms, one ticket)",
            lat["champion"]["p95_ms"],
            lat["challenger"]["p95_ms"],
        ),
        _row(
            "Batch (ms per ticket)",
            lat["champion"]["batch_ms_per_ticket"],
            lat["challenger"]["batch_ms_per_ticket"],
        ),
        _row(
            "Peak memory added (MB)",
            round(mem["after_champion"] - mem["start"], 1),
            round(mem["after_challenger"] - mem["after_champion"], 1),
        ),
        _row(
            "Model files (MB)",
            art["champion"],
            f"{art['challenger_head']} head + {art['encoder']} encoder",
        ),
        "",
        (
            "Extra Python packages the challenger needs (installed size here; "
            f"{cost['platform']}, Python {cost['python']}):"
        ),
        "",
        "| Package | MB |",
        "|---|---|",
    ]
    total = 0.0
    for name, mb in cost["extra_packages_mb"].items():
        lines.append(f"| {name} | {mb if mb is not None else 'not installed'} |")
        total += mb or 0.0
    lines += [f"| **Total** | **{round(total, 1)}** |", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SP-129 champion vs challenger")
    parser.add_argument("--champion", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--out", type=Path, default=OUT_MD)
    parser.add_argument("--json", type=Path, default=OUT_JSON)
    args = parser.parse_args(argv)
    result = run(champion_path=args.champion)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(report_markdown(result), encoding="utf-8")
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(result, indent=2), encoding="utf-8")
    p, sl = result["promotion"], result["slice"]
    print(
        f"Saved {args.out}. Frozen eval: macro F1 change {p['f1_improvement']:+.4f}, "
        f"promotion {'PASS' if p['promoted'] else 'FAIL'}. Slice accuracy: champion "
        f"{sl['champion']['accuracy']}, challenger {sl['challenger']['accuracy']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
