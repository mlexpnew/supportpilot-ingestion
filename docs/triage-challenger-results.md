# Triage challenger results (SP-129)

Generated 2026-12-08T11:47:37+00:00. Champion: loaded models/triage_model.joblib (triage-v1.0.0-20261103). Challenger: frozen sentence-transformers/all-MiniLM-L6-v2 + LogisticRegression(C=2.0), trained on the same data.

## Part A: frozen eval set (promotion rule)

| Metric | Champion (TF-IDF) | Challenger (MiniLM) |
|---|---|---|
| Macro F1 | 0.9666 | 0.9489 |
| Accuracy | 0.9667 | 0.95 |
| Needs review rate | 0.35 | 0.0167 |
| Recall: delivery | 0.9 | 1.0 |
| Recall: billing | 1.0 | 0.9 |
| Recall: refund | 0.9 | 0.8 |
| Recall: cancellation | 1.0 | 1.0 |
| Recall: account | 1.0 | 1.0 |
| Recall: other | 1.0 | 1.0 |

- Macro F1 change: **-0.0177** (rule: at least +0.02)
- Worst per-label recall change: **-0.1000** (rule: no drop beyond -0.05)
- Promotion rule: **FAIL**

## Part B: robustness slice (written before results)

| Metric | Champion | Challenger |
|---|---|---|
| Accuracy | 0.9333 | 0.7667 |
| Macro F1 | 0.9352 | 0.7547 |
| typo correct | 11/12 | 10/12 |
| hinglish correct | 12/12 | 9/12 |
| paraphrase correct | 5/6 | 4/6 |

| ID | Kind | Gold | Champion | Challenger |
|---|---|---|---|---|
| RB-001 | typo | delivery | delivery | delivery |
| RB-002 | typo | delivery | delivery | delivery |
| RB-003 | hinglish | delivery | delivery | **other** ✗ |
| RB-004 | hinglish | delivery | delivery | delivery |
| RB-005 | paraphrase | delivery | **other** ✗ | **other** ✗ |
| RB-006 | typo | billing | **other** ✗ | **account** ✗ |
| RB-007 | typo | billing | billing | billing |
| RB-008 | hinglish | billing | billing | **other** ✗ |
| RB-009 | hinglish | billing | billing | billing |
| RB-010 | paraphrase | billing | billing | billing |
| RB-011 | typo | refund | refund | refund |
| RB-012 | typo | refund | refund | refund |
| RB-013 | hinglish | refund | refund | refund |
| RB-014 | hinglish | refund | refund | refund |
| RB-015 | paraphrase | refund | refund | refund |
| RB-016 | typo | cancellation | cancellation | **account** ✗ |
| RB-017 | typo | cancellation | cancellation | cancellation |
| RB-018 | hinglish | cancellation | cancellation | cancellation |
| RB-019 | hinglish | cancellation | cancellation | **other** ✗ |
| RB-020 | paraphrase | cancellation | cancellation | **refund** ✗ |
| RB-021 | typo | account | account | account |
| RB-022 | typo | account | account | account |
| RB-023 | hinglish | account | account | account |
| RB-024 | hinglish | account | account | account |
| RB-025 | paraphrase | account | account | account |
| RB-026 | typo | other | other | other |
| RB-027 | typo | other | other | other |
| RB-028 | hinglish | other | other | other |
| RB-029 | hinglish | other | other | other |
| RB-030 | paraphrase | other | other | other |

## Part C: serving cost (this machine)

| Metric | Champion | Challenger |
|---|---|---|
| Latency p50 (ms, one ticket) | 0.24 | 9.78 |
| Latency p95 (ms, one ticket) | 0.27 | 10.8 |
| Batch (ms per ticket) | 0.01 | 1.05 |
| Peak memory added (MB) | 1.0 | 418.2 |
| Model files (MB) | 0.162 | 0.01 head + 87.3 encoder |

Extra Python packages the challenger needs (installed size here; darwin, Python 3.12.4):

| Package | MB |
|---|---|
| sentence-transformers | 5.1 |
| torch | 595.6 |
| transformers | 104.1 |
| tokenizers | 9.6 |
| safetensors | 1.2 |
| huggingface-hub | 6.5 |
| **Total** | **722.1** |
