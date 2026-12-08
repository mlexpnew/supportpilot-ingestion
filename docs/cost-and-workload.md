# Cost, speed and agent workload (SP-130)

For Neha and Priya. All numbers are measured on our dev and frozen sets;
agent minutes are assumptions (listed at the end).

## In plain words

1. **Triage sends too many tickets to people.** The triage model is right about 97% of the time but only about 40% sure of itself, so at today's setting 35% of tickets wait for a human. A setting of 0.28 instead of 0.35 would send 7% to people, while 96% of the auto-routed tickets stay correct (2 wrong out of 60 on the test set, versus 0 today).
2. **ReplyPilot is cheap; time and usefulness are the limits.** One draft takes about 29 seconds on a laptop. 1,000 drafts cost about 0.64 USD of machine time locally, or about 0.30 USD on the claude-haiku-5-5 API (estimate). Even at 5,000 tickets a day that is about 45 USD a month on Haiku, or 2 laptops running all day locally.
3. **Agent hours matter far more than model cost.** At 1,000 tickets a day, triage review takes about 5.8 agent hours today and 1.1 with the new setting; useful drafts save about 13 agent hours a day of reply writing. Model cost at that volume is about 9 USD a month.

## 3 recommendations

1. **Trial the triage threshold 0.28 (from 0.35) for one week in shadow mode**: log what it would do without changing routing, check the auto-routed mistakes by hand, then decide. It cuts human triage from 35% to 7% on the test set, at the price of 2 misrouted tickets in 60.
2. **Turn on the answer cache.** A repeated question costs 0.05 seconds and 0 model calls instead of a full run, with the same reply (tested: 13 of 13 repeats). It stores no personal data. First measure how often questions repeat (from hashed, redacted tickets) to size the saving.
3. **Keep spending effort on draft usefulness, not model cost.** The batched judge changed judge calls by -47% but total time by only -5% and changed 2 of 15 replies (one better, one worse), so we keep the current judge. Stay on local models up to about 1,000 tickets a day; above that, choose between a second machine and the Haiku API after testing Haiku's quality.

## The numbers behind it

### Triage (Part A, details in [triage-calibration.md](triage-calibration.md))

| Measure | Training (cross-validated) | Frozen test set |
|---|---|---|
| Accuracy | 0.85 | 0.9667 |
| Average confidence | 0.325 | 0.4027 |
| ECE (calibration gap, lower is better) | 0.5356 | 0.564 |
| Brier score (lower is better) | 0.5766 | 0.4485 |

The threshold 0.28 was chosen on cross-validated training predictions only (lowest threshold with auto-routed accuracy of at least 95%) and then checked once on the frozen set.

| Frozen test set | Today | Proposed |
|---|---|---|
| Threshold | 0.35 | 0.28 |
| Sent to people | 35% | 7% |
| Auto-routed accuracy | 100.0% | 96.4% |
| Auto-routed mistakes | 0 | 2 |

### ReplyPilot per ticket (Part B, dev set, qwen2.5:14b)

| Stage | Seconds | Model calls | Tokens in / out |
|---|---|---|---|
| retrieval | 0.6 | - | 0 / 0 |
| draft | 14.0 | 0.9 | 1002 / 60 |
| judge | 8.9 | 1.7 | 834 / 59 |
| answer_check | 5.1 | 0.5 | 468 / 14 |
| **Total** | **28.6** | | **2304 / 133** |

| Tickets a day | Local (machine time) per month | Haiku API per month (estimate) | Laptops needed |
|---|---|---|---|
| 200 | 3.82 USD | 1.78 USD | 1 |
| 1,000 | 19.08 USD | 8.91 USD | 1 |
| 5,000 | 95.40 USD | 44.55 USD | 2 |

Haiku price: 0.1 USD per million input tokens and 0.5 USD per million output tokens (prompts up to 100K tokens), from https://platform.claude.com/docs/en/about-claude/pricing, checked 2026-12-08. Our token counts come from the local models, so the Haiku figure is an estimate. Local cost assumes 0.08 USD per machine hour (a 2,000 USD laptop over 3 years plus power). Refused tickets cost no model call at all.

### Cheap wins (Part C, dev set)

| Change | Saving | Quality on dev |
|---|---|---|
| Skip the judge when a ticket is refused | already in place: refused tickets make 0 model calls | unchanged |
| One judge call per draft (batched) | judge calls -47%, time -5%, Haiku cost -11% | useful count unchanged, unsafe 0, but 2 of 15 replies changed (1 better, 1 worse): **not adopted** |
| Answer cache for repeated questions | a repeat costs 0.05 s and 0 model calls (13 hits) | identical replies: True |

### Agent hours per day (assumptions below)

| Tickets a day | Triage review today | Triage review proposed | Replies without drafts | Replies with drafts |
|---|---|---|---|---|
| 200 | 1.2 h | 0.2 h | 20.0 h | 17.3 h |
| 1,000 | 5.8 h | 1.1 h | 100.0 h | 86.7 h |
| 5,000 | 29.2 h | 5.6 h | 500.0 h | 433.3 h |

**Assumptions (change them in `supportpilot/workload_doc.py`):** 1.0 min to label a ticket sent to review; 6.0 min to write a reply from scratch; 2.0 min to check and send a useful draft; 20% of tickets get a useful draft (held-out hand review, SP-126). Shares come from small test sets (60 triage, 15 ReplyPilot tickets), so treat hours as estimates.
