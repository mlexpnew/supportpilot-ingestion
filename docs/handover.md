# SupportPilot: final report and handover

## 1. What the system does
## 2. Tickets delivered (SP-123 to SP-131)

| Ticket | PR | What was built | Where to read more |
|---|---|---|---|
| SP-118 to SP-121 | #36 to #43 | Key management, go-live readiness, quality monitoring with drift baseline, game-day drill | docs/ |
| SP-122 | #46 | Knowledge-base vector search (pgvector) | supportpilot/rag/ |
| SP-123 | #47 | Retrieval golden set, eval script, group-by-article search, recall@3 gate | data/eval/ |
| SP-124 | #49 | RAG reply drafting (Ollama or Anthropic client), cited drafts, held-out retrieval gate | supportpilot/rag/draft.py |
| SP-125 | #50 | Hallucination control: refusal threshold (0.199), LLM faithfulness judge, hard block on unfaithful or uncited drafts | supportpilot/rag/guard.py |
| SP-126 | #51 | Useful drafts: repair and re-citation, tested on held-out tickets | docs/replypilot-*.md |
| SP-127 | #52 | Guardrails: untrusted-input sanitising, unsafe-output guard, prompt-injection attack eval, PII redaction | docs/replypilot-guardrails.md |
| SP-128 | #53 | Redaction for OTP and Aadhaar (Verhoeff check), cards and Aadhaar masked for agents | supportpilot/rag/privacy.py |
| SP-129 | #54 | Embedding challenger vs TF-IDF triage champion, robustness slice | docs/triage-challenger.md |
| SP-130 | #55 | Triage calibration, per-stage cost model, draft cache, batched judge, workload estimate (human review 35-68% to 7-42%, shadow only) | docs/cost-and-workload.md |
| SP-131 | #56 | Agent pilot tools: edit rate, change types, triage shadow, pre-registered go/no-go rule with Amendment 1 | docs/agent-pilot.md (NO-GO on coverage) |
## 3. Key results and honest limits

### Results
- Drafting is guarded end to end: refusal below retrieval score 0.199, per-sentence faithfulness judge, repair and re-citation, and a hard block on uncited or unfaithful sentences.
- Untrusted ticket text is sanitised before the model sees it, and outputs pass an unsafe-output guard (attack results: docs/replypilot-guardrails.md).
- PII is redacted before logging: email, UPI, card (Luhn), phone, OTP, Aadhaar (Verhoeff). Agents see cards and Aadhaar masked, and OTPs never.
- Triage champion: TF-IDF + logistic regression (triage-v1.0.0). A proposed threshold of 0.28 would cut human review from 35% to 7% on the frozen set and from 68% to 42% in cross-validation. It is logged in shadow mode only; routing stays on 0.35.
- Everything runs free and locally (Ollama qwen2.5:14b, temperature 0, seed 42).

### Honest limits
1. Triage confidence is poorly calibrated (CV ECE 0.54, Brier 0.58): treat confidence as a ranking, not a probability.
2. Test sets are small and partly synthetic, so results suggest rather than prove.
3. Redaction is pattern-based: names and street addresses are not caught.
4. Minutes saved by drafts is still an assumption (6 vs 2 min): the SP-131 pilot ended NO-GO on coverage because only one agent ran, so it could not test it.
5. Only one local model was tested in depth; a hosted model would change cost and latency.

## 4. How to run it (setup, commands)

```bash
docker compose up -d                      # Postgres + pgvector on port 5434
source .venv/bin/activate
export DATABASE_URL="postgresql://sp:sp@localhost:5434/supportpilot"
export REPLYPILOT_LLM=ollama REPLYPILOT_MODEL=qwen2.5:14b REPLYPILOT_JUDGE_MODEL=qwen2.5:14b
python -m supportpilot.rag.ingest         # load the knowledge base
pytest -q                                 # full test suite
python -m supportpilot.rag.cost_model --compare
python -m supportpilot.pilot.session prepare
python -m supportpilot.pilot.analyze
```

## 5. Open risks and next steps

| # | Risk or next step | Why it matters | Suggested owner |
|---|---|---|---|
| 1 | Rerun the SP-131 pilot with two people who have not seen the tickets | Minutes saved is still an assumption | Chandini |
| 2 | Keep triage on 0.35; consider 0.28 only after a shadow period on live traffic | The 35% to 7% cut comes from a small frozen set | Triage owner |
| 3 | Recalibrate triage confidence (for example isotonic or Platt scaling) | ECE 0.54 means confidence scores mislead | ML |
| 4 | Add name and address detection to redaction | Pattern rules miss free-text PII | Privacy |
| 5 | Investigate every factual fix from the pilot as a guard miss | Each one is a wrong fact the guards let through | RAG |
| 6 | Re-run the cost model before moving to a hosted model | Prices and latency change the go/no-go maths | Infra |

## 6. Who to ask

| Area | Person |
|---|---|
| Infrastructure, Docker, deployment | Dev |
| Code review, guardrails | Sana |
| Retrieval, held-out evaluation, freeze tags | Arjun |
| Held-out ticket set | Rohan |
| Triage calibration, cost model, agent pilot | Neha and Priya |
| Everything above, first contact | Chandini |

