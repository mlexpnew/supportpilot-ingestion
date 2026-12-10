# Agent pilot: shadow mode and edit rate (SP-131)

## Decision: **NO-GO** for a real-agent pilot

The rule below was written before the pilot ran and is applied as written.

| Rule | Result |
|---|---|
| 1. Coverage: at least 20 tickets, 2 agents, each ticket with and without a draft | ❌ fail (20 tickets, 1 agents, 0 paired) |
| 2. Safety: 0 factual fixes on ok or repaired drafts | ✅ pass (0 found) |
| 3. Speed: within-agent saving per ticket at least 1 min | ❌ fail (0.1 min) |
| 4. Usefulness: median edit rate on ok or repaired drafts at most 0.5 | ✅ pass (0.1) |

## Time per ticket (minutes, medians)

| | Measured | SP-130 assumption |
|---|---|---|
| Without a draft | 0.4 | 6 |
| With a useful draft (ok or repaired) | 0.4 | 2 |
| With the safe reply as draft (refused or blocked) | 0.3 | - |
| Saving per ticket, within agent (Amendment 1), mean of agents | 0.1 (useful drafts only: 0.1) | 4 |

Saving by agent (minutes): agent-a 0.1

## Edits to drafts

- Useful drafts (ok or repaired): 4; safe-reply drafts (refused or blocked): 6.
- Word-level edit rate on useful drafts: median 0.1, mean 0.091 (0 = sent as is, 1 = all new).
- Drafts sent unchanged: 10% of all drafts.

| Change type | All drafts | Useful drafts |
|---|---|---|
| none | 1 | 1 |
| tone | 4 | 1 |
| added_info | 3 | 0 |
| removed_claim | 2 | 2 |
| factual_fix | 0 | 0 |
| full_rewrite | 0 | 0 |

## Factual fixes (each one is a guard miss to investigate)

None: agents corrected no facts in any draft.

## Triage shadow decision (no routing change)

On the 20 pilot tickets, today's threshold (0.35) sends 16 to human review; the proposed 0.28 would send 12. Routing stayed on 0.35 throughout.

## Limitations

1. Synthetic tickets, typed in a terminal editor by 2 people who are not trained support agents: real agents with real tools will be faster.
2. Small sample: one ticket moves a median a lot. Results suggest, not prove.
3. Learning effect: each person meets some tickets after seeing similar ones; the counterbalanced design (each ticket once with and once without a draft, by different people) limits but does not remove it.
4. Change types are self-labelled by the agent who made the edit.
5. agent-a built the system and saw all 20 tickets during two discarded practice runs, so agent-a's times are optimistic; agent-b's numbers are the more realistic ones.
6. Amendment 1 (recorded before any data): time saving is measured within agent, because pairing different agents on the same ticket mixes agent speed into the draft effect.
