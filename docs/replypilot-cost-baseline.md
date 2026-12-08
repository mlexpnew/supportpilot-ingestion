# ReplyPilot cost per ticket: baseline (SP-130 Part B)

Generated 2026-12-08T12:43:20+00:00. Drafter `qwen2.5:14b`, judge `qwen2.5:14b`, 15 dev tickets. Means per ticket; a stage a ticket skips (for example a refusal) counts as 0.

| Stage | ms | LLM calls | Input tokens | Output tokens |
|---|---|---|---|---|
| retrieval | 601 | - | 0 | 0 |
| draft | 13952 | 0.9 | 1002 | 60 |
| judge | 8915 | 1.7 | 834 | 59 |
| answer_check | 5148 | 0.5 | 468 | 14 |
| **Total** | **28620** | | **2304** | **133** |

| Cost per ticket | USD |
|---|---|
| Local (machine time at 0.08 USD/hour) | 0.00064 |
| claude-haiku-5-5 list price (estimate) | 0.00030 |

| Tickets per day | Local per month | Haiku per month | Local machine load |
|---|---|---|---|
| 200 | 3.82 USD | 1.78 USD | 0.07 (about 1 machine(s)) |
| 1,000 | 19.08 USD | 8.91 USD | 0.33 (about 1 machine(s)) |
| 5,000 | 95.40 USD | 44.55 USD | 1.66 (about 2 machine(s)) |

Quality (script count, hand review decides): 4 of 9 in-scope drafts sent or repaired, 2 refused, 9 blocked.

Haiku price: 0.10 USD input and 0.50 USD output per million tokens (prompts up to 100K tokens), from https://platform.claude.com/docs/en/about-claude/pricing. Local token counts are used, so the Haiku figure is an estimate.
