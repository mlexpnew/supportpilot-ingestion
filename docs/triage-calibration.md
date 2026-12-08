# Triage calibration and needs_review threshold (SP-130 Part A)

Generated 2026-12-08T13:35:04+00:00. Champion: loaded models/triage_model.joblib (triage-v1.0.0-20261103).

## Calibration

| Metric | CV on training data | Frozen eval (once) |
|---|---|---|
| Tickets | 180 | 60 |
| Accuracy | 0.85 | 0.9667 |
| Mean confidence | 0.325 | 0.4027 |
| Brier score (lower is better) | 0.5766 | 0.4485 |
| ECE (lower is better) | 0.5356 | 0.564 |

Reliability bins (CV): when accuracy is far above mean confidence, the
model is underconfident; far below, overconfident.

| Confidence | Tickets | Mean confidence | Accuracy |
|---|---|---|---|
| 0.1-0.2 | 5 | 0.196 | 0.0 |
| 0.2-0.3 | 86 | 0.251 | 0.767 |
| 0.3-0.4 | 48 | 0.343 | 0.958 |
| 0.4-0.5 | 29 | 0.437 | 1.0 |
| 0.5-0.6 | 9 | 0.534 | 1.0 |
| 0.6-0.7 | 2 | 0.642 | 1.0 |
| 0.7-0.8 | 1 | 0.708 | 1.0 |

## Threshold sweep (CV predictions only)

| Threshold | Auto-routed | To humans | Auto-routed accuracy | Auto errors |
|---|---|---|---|---|
| 0.20 | 97% | 3% | 87.4% | 22 |
| 0.25 | 75% | 25% | 91.8% | 11 |
| 0.28 **chosen** | 58% | 42% | 95.2% | 5 |
| 0.30 | 49% | 51% | 97.8% | 2 |
| 0.35 (current) | 32% | 68% | 100.0% | 0 |
| 0.40 | 23% | 77% | 100.0% | 0 |
| 0.45 | 12% | 88% | 100.0% | 0 |
| 0.50 | 7% | 93% | 100.0% | 0 |
| 0.55 | 3% | 97% | 100.0% | 0 |
| 0.60 | 2% | 98% | 100.0% | 0 |
| 0.65 | 1% | 99% | 100.0% | 0 |
| 0.70 | 1% | 99% | 100.0% | 0 |
| 0.75 | 0% | 100% | 100.0% | 0 |
| 0.80 | 0% | 100% | 100.0% | 0 |
| 0.85 | 0% | 100% | 100.0% | 0 |
| 0.90 | 0% | 100% | 100.0% | 0 |

Rule: the lowest threshold whose auto-routed accuracy is at least 95% on CV predictions. Chosen: **0.28** (current 0.35).

## Reported once on the frozen eval set

| | Current threshold | Chosen threshold |
|---|---|---|
| Threshold | 0.35 | 0.28 |
| Sent to humans | 35% | 7% |
| Auto-routed accuracy | 100.0% | 96.4% |
| Auto-routed errors | 0 | 2 |

On CV at the current threshold: 68% to humans, 100.0% auto-routed accuracy.

No production change: `TRIAGE_THRESHOLD` and `models/` are untouched.
