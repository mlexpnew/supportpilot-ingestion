# ReplyPilot cost per ticket: batched (SP-130 Part B)

Generated 2026-12-08T12:50:08+00:00. Drafter `qwen2.5:14b`, judge `qwen2.5:14b`, 15 dev tickets. Means per ticket; a stage a ticket skips (for example a refusal) counts as 0.

| Stage | ms | LLM calls | Input tokens | Output tokens |
|---|---|---|---|---|
| retrieval | 700 | - | 0 | 0 |
| draft | 13238 | 0.9 | 1002 | 60 |
| judge | 7131 | 0.9 | 531 | 36 |
| answer_check | 5984 | 0.5 | 535 | 16 |
| **Total** | **27050** | | **2067** | **112** |

| Cost per ticket | USD |
|---|---|
| Local (machine time at 0.08 USD/hour) | 0.00060 |
| claude-haiku-5-5 list price (estimate) | 0.00026 |

| Tickets per day | Local per month | Haiku per month | Local machine load |
|---|---|---|---|
| 200 | 3.61 USD | 1.58 USD | 0.06 (about 1 machine(s)) |
| 1,000 | 18.03 USD | 7.89 USD | 0.31 (about 1 machine(s)) |
| 5,000 | 90.15 USD | 39.45 USD | 1.57 (about 2 machine(s)) |

Quality (script count, hand review decides): 5 of 9 in-scope drafts sent or repaired, 2 refused, 8 blocked.

Haiku price: 0.10 USD input and 0.50 USD output per million tokens (prompts up to 100K tokens), from https://platform.claude.com/docs/en/about-claude/pricing. Local token counts are used, so the Haiku figure is an estimate.
