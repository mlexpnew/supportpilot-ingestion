# Triage challenger: frozen MiniLM embeddings vs TF-IDF (SP-129)

**Decision: do not promote. Keep the TF-IDF champion (`triage-v1.0.0`).**
No production model changes in this PR. Full numbers:
[triage-challenger-results.md](triage-challenger-results.md).

## Question (Rohan)

TF-IDF only matches exact words. Real tickets have typos, Hinglish and
paraphrases. Do sentence embeddings classify them better, and can production
afford them?

## Setup: a fair fight

| | Champion | Challenger |
|---|---|---|
| Features | TF-IDF (1-2 grams) | frozen `all-MiniLM-L6-v2` embeddings (384 numbers, not trained) |
| Head | LogisticRegression(C=2.0, seed 42) | same settings |
| Training data | `data/triage_labeled.jsonl` | same |
| Model | released artifact `triage-v1.0.0-20261103` | trained here |

Only the features differ, so any gap comes from the features. Both are scored
with the existing promotion rule in `retrain.py`. The frozen set and the slice
are checked for leakage into training before scoring.

## Part A: frozen eval set (60 tickets)

| Metric | Champion | Challenger |
|---|---|---|
| Macro F1 | 0.9666 | 0.9489 |
| Accuracy | 0.9667 | 0.9500 |
| Recall: billing | 1.0 | 0.9 |
| Recall: refund | 0.9 | 0.8 |
| Recall: delivery | 0.9 | 1.0 |
| Needs review rate (confidence < 0.35) | 0.35 | 0.017 |

Promotion rule: **FAIL** on both conditions. Macro F1 changed by -0.018
(needs +0.02), and recall dropped 0.10 on billing and on refund (limit 0.05).

## Part B: robustness slice (30 tickets, written before any results)

`data/eval/robustness_slice.jsonl`: 5 tickets per label, 12 typo, 12
Hinglish, 6 paraphrase. Committed (`23b192e`) before either model was run.
Drafted with AI help and label-reviewed by me.

| Kind | Champion | Challenger |
|---|---|---|
| Typo | 11/12 | 10/12 |
| Hinglish | 12/12 | 9/12 |
| Paraphrase | 5/6 | 4/6 |
| **Total** | **28/30 (0.93)** | **23/30 (0.77)** |

The challenger did not win on the cases it was meant for.

**Why, as far as the data shows:**

1. `all-MiniLM-L6-v2` is an English model. Hindi words such as "kat gaye"
   (deducted), "band karna" (stop) and "saman" (goods) carry little meaning
   for it, so three of its five extra errors are Hinglish (RB-003, RB-008,
   RB-019).
2. The champion already learned Hinglish words from the training data, which
   contains Hinglish tickets.
3. Several slice Hinglish tickets kept an English keyword ("order cancel",
   "refund approve"), which TF-IDF matches exactly. This makes the slice
   easier for TF-IDF than real traffic may be (see limitations).
4. Both models missed RB-005 (a delivery paraphrase with no delivery words),
   so pure paraphrases are hard for both.

## Part C: serving cost (MacBook, Python 3.12)

| Metric | Champion | Challenger |
|---|---|---|
| Latency per ticket, p50 / p95 | 0.24 / 0.27 ms | 9.8 / 10.8 ms |
| Batch latency per ticket | 0.01 ms | 1.05 ms |
| Peak memory added | 1 MB | 418 MB |
| Model files | 0.16 MB | 0.01 MB head + 87 MB encoder |
| Extra Python packages | none | 722 MB (torch 596, transformers 104, others 22) |

The latency (~10 ms) would be fine for the API. **Size is the blocker:** the
extra packages alone are almost twice the API image's 400 MB limit, before the
87 MB encoder. Sizes are macOS wheels; the Linux CPU build of torch is also
several hundred MB, so the conclusion holds.

## Deployable options

| Option | Fits 400 MB? | Notes |
|---|---|---|
| **Keep TF-IDF (chosen)** | yes, no change | wins on accuracy, robustness and cost here |
| Export MiniLM to ONNX, int8-quantised, run with `onnxruntime` | very likely (not measured: onnxruntime and a ~23 MB quantised model replace torch) | only worth doing for a challenger that wins on quality |
| Multilingual encoder (for example `paraphrase-multilingual-MiniLM-L12-v2`) | needs ONNX too | the obvious next experiment for Hinglish, on a fresh slice |

## Limitations (results suggest, not prove)

1. **Small sets:** on the frozen set 1 ticket = 0.10 recall for its label; on
   the slice 1 ticket = 3.3 percent. Every signal points the same way, but
   the margins are a few tickets.
2. **Slice wording:** many Hinglish tickets kept an English keyword, which
   favours TF-IDF. Real Hinglish traffic may contain fewer exact keywords.
3. **One encoder, one head:** an English-only encoder with the champion's C
   was tested. No tuning was done after seeing results, on purpose.
4. **Cost measured on a Mac**, not inside the Linux image.

## Next steps

1. Write a fresh Hinglish slice from real wording (with Priya's approval for
   real tickets), with fewer English keywords.
2. Try a multilingual encoder exported to ONNX int8, and measure the image size
   for real.
3. Promote only if it passes the same rule on `eval_frozen.jsonl` and wins on
   the new slice.