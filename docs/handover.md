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
| SP-131 | #56 (draft) | Agent pilot tools: edit rate, change types, triage shadow, pre-registered go/no-go rule with Amendment 1 | docs/agent-pilot.md (Mon 14 Dec) |
## 3. Key results and honest limits
## 4. How to run it (setup, commands)
## 5. Open risks and next steps
## 6. Who to ask
