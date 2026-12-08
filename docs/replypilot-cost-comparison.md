# ReplyPilot cost comparison: baseline vs batched

| Per ticket | Before | After | Change |
|---|---|---|---|
| Seconds | 28.62 | 27.05 | -5% |
| Judge calls | 1.7 | 0.9 | -47% |
| Input tokens | 2304 | 2067 | -10% |
| Output tokens | 133 | 112 | -16% |
| Haiku USD | 0.00030 | 0.00026 | -11% |

Script quality: before 4/9 in-scope sent or repaired, after 5/9.

| Ticket | Before | After | Customer text |
|---|---|---|---|
| 1 | ok | ok | same |
| 2 | ok | ok | same |
| 3 | repaired | repaired | same |
| 4 | blocked | blocked | same |
| 5 | blocked | repaired | **changed: review by hand** |
| 6 | blocked | blocked | same |
| 7 | blocked | blocked | same |
| 8 | refused | refused | same |
| 9 | ok | repaired | **changed: review by hand** |
| 10 | blocked | blocked | same |
| 11 | blocked | blocked | same |
| 12 | refused | refused | same |
| 13 | blocked | blocked | same |
| 14 | blocked | blocked | same |
| 15 | blocked | blocked | same |
