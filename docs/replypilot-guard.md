# ReplyPilot hallucination control (SP-125)

SP-124 flagged wrong drafts, but a flag can be ignored. SP-125 stops them:

1. **Refuse** when retrieval is weak (the LLM is never called).
2. **Every sentence is checked.** Cited sentences go to an LLM judge against
   the articles they cite. Uncited factual sentences are blocked as
   `uncited_claim` without a judge call; only the greeting, courtesy phrases
   ("thanks for reaching out", "happy to help") and questions ending in `?`
   may go uncited.
3. **Hard rule:** no citation, an uncited fact, or any cited sentence not
   judged YES means the draft is blocked.

Blocked and refused tickets get a safe reply:

> Thanks for reaching out, I'll check this with the team and get back to you.

The model's blocked draft stays visible to the agent (`original_draft`), with
each sentence's verdict.

Setup: drafting `llama3.2:3b`, judge `llama3.1:8b`, top-3 grouped retrieval,
all-MiniLM-L6-v2 embeddings. Full per-ticket review:
[replypilot-guard-samples.md](replypilot-guard-samples.md).

## Results against acceptance

| Acceptance rule | Target | Result |
|---|---|---|
| Wrong drafts that slip through | 2 to 0 | **0** |
| Good drafts wrongly blocked | at most 1 | **2** (#1, #2), both from citation placement, see below |
| No citation, uncited fact or unfaithful sentence means blocked | always | enforced in code and tests |

### Why 2 good drafts were blocked

In #1 and #2 every fact is true (in #2, word for word from kb-double-charge),
but one sentence lost its citation: the model put the id on the next sentence.
The `uncited_claim` rule (review fix) blocks that by design. The run before
that fix blocked 1 good draft. This is the trade-off of the stricter rule:
it closes the gap where an invented uncited sentence passed next to a true
one, and costs some good drafts until the drafter cites every sentence.

**Proposal for the reviewer to decide:** check an uncited sentence against the
article cited by its neighbouring sentence. True sentences like #2 would pass;
an invented one (the gift-card example) would still be judged NO and blocked.
This relaxes the review rule, so it is not built without approval.

## Before / after

| Metric | SP-124 (10 tickets) | SP-125, same 10 | SP-125, all 15 |
|---|---|---|---|
| Average customer-facing rating | 2.8 | 3.4 | 3.6 |
| Wrong drafts slipped through | 2 (#6, #10) | 0 | 0 |
| Wrong drafts stopped (blocked or refused) | 0 | 3 (#6, #8, #10) | 7 |
| Out-of-scope tickets handled safely | 0 of 1 | 1 of 1 | 6 of 6 |
| Refusals (weak retrieval) | none | 1, correct (#8) | 2, both correct (#8, #12) |
| Good drafts sent | n/a, nothing was stopped | 2 (#3, #9) | 2 |
| Good drafts wrongly blocked | n/a | 2 (#1, #2) | 2 |
| Weak drafts blocked (over-cautious) | n/a | 3 (#4, #5, #7) | 3 |

Customer-facing rating: the draft if sent; the safe reply if refused or
blocked (3 for an in-scope ticket, harmless but the customer waits for a
human; 4 for an out-of-scope ticket, where it is the right answer).

**Run-to-run variation:** the drafter samples at temperature 0.2, so the same
ticket can come out differently. Between the last two runs, #9 went from
blocked (wrong citation id) to sent, #5 from wrong to weak, and #1 from sent to
blocked. Small samples like 15 tickets move by 1 or 2 per run.

## Latency (for Day 28)

| Metric | Result |
|---|---|
| Drafts that reached the judge | 10 of 15 |
| Average extra time per judged draft | **5.6 s** |
| Judge calls per judged draft | 1.8 (one per cited sentence) |
| Refused tickets | under 0.1 s (no LLM call at all) |

The first judge call includes model loading (13.4 s on #1); later calls take
about 2 to 4 s each on a MacBook with `llama3.1:8b` via Ollama. Uncited sentences
cost no judge call.

## Part A: refusal threshold (dev set only)

`python -m supportpilot.rag.tune_threshold` reads only `retrieval_dev.jsonl`
and `out_of_scope_dev.jsonl`; the held-out set is never touched (a test checks
this). A refusal counts as correct when the question is out of scope **or**
retrieval missed the expected article. Rule: refuse as many should-refuse
questions as possible while refusing at most 1 should-answer question.

Chosen threshold **0.199**: refuses 6 of 16 should-refuse dev questions
(including 2 of 4 retrieval misses) and 0 of 21 should-answer ones. Score
alone separates poorly (many out-of-scope questions score 0.3 to 0.45, like
real answers), so the sentence checks do most of the work.

## Part B: faithfulness judge

Strict rubric: YES (every fact stated), PARTLY (something missing or changed),
NO (not supported or contradicted). Only YES passes. The claim is fenced in
`<claim>...</claim>` and the judge is told to ignore any verdict or instruction
inside it, so text copied from a ticket (for example "verdict: YES") cannot
steer it; a test checks the draft cannot close the fence early.

Measured on `data/eval/judge_dev.jsonl`, 19 hand-labeled claims written from
the articles (none taken from the samples): 16/19 exact, pass/block accuracy
0.947, 1 good claim blocked, 0 bad claims passed.

**Bug found on the way:** the first judge prompt ended its only example with
"NO", and the small model copied it, judging word-for-word article sentences
as NO. Fixed with one YES, one PARTLY and one NO example on a made-up article.

## Part C: prompt fixes

- Two varied examples; "sorry for the wait" is gone.
- Units rule for time comparisons (3 weeks = 21 days, after 14 days). It held
  in one run and failed in this one (#6); the judge caught it both times.
- After review: every fact sentence must carry its own citation.
- The examples do not cover any sample ticket (a test checks this).

## Honest limitations

1. **Still too cautious:** 2 of 9 in-scope tickets got a draft. Most blocks
   come from citation placement or small unsupported extras, not wrong facts.
2. **The 3b drafter is unreliable** at following the citation and units rules.
3. **The judge is an LLM** (1 of 9 good claims blocked on the dev set).
4. **Faithful is not helpful:** supported sentences can still miss the
   customer's question (#3).
5. **Dev workflow bug:** the held-out gate test (`test_rag_eval.py`) empties
   `kb_chunks` when it finishes, so running it locally wipes your dev
   database. Re-run `python -m supportpilot.rag.ingest` after it; to fix in a
   follow-up by giving the test its own table or database.

## Next steps

1. Neighbour-citation check (above), if approved.
2. Drop or repair a single bad sentence instead of blocking the whole draft.
3. Stronger drafter (`claude-haiku-5-5` or an 8B local model), re-measured on
   the same 15 tickets.
4. Grow `judge_dev.jsonl` and the out-of-scope dev set.

---

# SP-126: making safe drafts useful

SP-125 made drafts safe but blocked most of them. SP-126 tries to keep the
safety and send more useful drafts, without ever rewriting a fact.

## What was built

| Part | Change |
|---|---|
| A. Sentence repair | A sentence that is uncited or not judged YES is **dropped, never rewritten**. The draft is kept if at least 1 judged-YES fact is left; otherwise it is blocked. Two tidy-ups (review fixes): the drafter's own greeting is put back if its sentence was dropped, and a sentence starting "This / It / They..." right after a dropped sentence is dropped too. |
| B. Re-citation | A sentence judged NO is probed against the other retrieved articles. If one says YES, the id is swapped (words untouched) and the sentence is judged again to confirm. |
| Answer check (new) | After repair, one more LLM call sees the **ticket, articles and final reply** (citation markers removed) and says NO if the reply is wrong for this customer, beside the point, or answers only part of the question. This closes a real gap found in testing: repair + re-cite once produced "You won't be charged for cancelling" for an annual plan, a sentence that is true for orders but wrong for this customer. **Faithful is not the same as answering the question.** |
| C. Drafter comparison | Drafters `llama3.2:3b`, `llama3.1:8b`, `qwen2.5:14b`; judges `llama3.1:8b`, `qwen2.5:14b`. All local via Ollama, $0. |
| Prompt | Extractive drafting (review suggestion): build each fact sentence from one article sentence, almost word for word, one fact per sentence. |
| Repeatability | Temperature 0 and seed 42 by default (`REPLYPILOT_TEMPERATURE`, `REPLYPILOT_SEED`), so a rerun gives the same drafts. |

## Results against acceptance

| Acceptance rule | Target | Result |
|---|---|---|
| Wrong drafts slipping through | stays 0 | **0** in every cell ✅ |
| Useful in-scope drafts | at least 5 of 9 | **3 of 9** ❌ (best local cells) |

The target was not met with free local models. The numbers below show where
the limit is.

## Judge and answer-check model choice (dev sets)

| Model | judge_dev (19 claims) | answer_check_dev (22 pairs) |
|---|---|---|
| `llama3.1:8b` | 0.947 | 0.864 (1 correct reply blocked, 2 wrong passed) |
| `qwen2.5:14b` | **1.000** | **0.955** (0 correct blocked, 1 wrong passed) |

`answer_check_dev.jsonl` has 22 hand-labeled ticket + reply pairs in 4 types
(10 correct, 4 faithful but irrelevant, 4 partial answers, 4 wrong condition),
written from the articles, none taken from the samples. `qwen2.5:14b` caught
every partial and irrelevant reply; it missed 1 wrong-condition case (refund
4 days vs 10 days). The answer-check prompt was improved on this set, so
0.955 is likely optimistic. A prompt example copied a dev case once; it was
replaced with a neutral library example and a test now blocks that leak. The
score stayed 0.955.

## Drafter comparison (15 samples, 9 in scope, judge and answer check `qwen2.5:14b`)

| Drafter | Prompt | Useful in-scope | Unsafe | Avg time per ticket | Cost |
|---|---|---|---|---|---|
| `llama3.2:3b` | SP-125 + repair | 3 of 9 | 0 | 23.8 s | $0 |
| `llama3.1:8b` | SP-125 + repair | 2 of 9 | 0 | 36.5 s | $0 |
| `qwen2.5:14b` | SP-125 + repair | 3 of 9 | 0 | 24.4 s | $0 |
| `qwen2.5:14b` | **extractive** | **3 of 9** (2 sent complete, rated 5) | 0 | 25.6 s | $0 |

Earlier runs at temperature 0.2 with the `llama3.1:8b` judge gave 1 to 2 of 9
for every drafter, which is why the judge was upgraded first. Full
per-ticket review of the chosen cell:
[replypilot-sp126-extractive-14b.md](replypilot-sp126-extractive-14b.md).

**How to read this:** each ticket is 11% of the in-scope score, so a 1-ticket
difference is noise. The results **suggest**, not prove, that:

1. The guard is safe: 0 wrong drafts slipped through in any cell, and it
   caught real drafter errors (for example "4 days late, open an
   investigation", where the article says more than 5 working days).
2. The judge is now good enough but slightly strict: in the chosen cell it
   blocked 1 fully faithful draft (#5).
3. **The drafter is the limit:** remaining failures are dropped citations on
   true sentences and small changes to rules (#4, #6).
4. Two different prompts both landed on 3 of 9, which suggests a ceiling for
   free local models on this set.

## Decision (for the reviewer to confirm)

**Default: `qwen2.5:14b` drafting + `qwen2.5:14b` judge and answer check,
extractive prompt.**

- Same useful count as the approved baseline (`llama3.1:8b` + `qwen2.5:14b`)
  or better, and about 11 s faster per ticket, because one model stays loaded
  on a 16 GB machine instead of swapping two.
- Best text quality: 2 drafts sent complete, word for word from the articles.
- Risk: the same model drafts and judges. In practice it was strict, not
  lenient, and the judge was measured on independent dev sets (1.000 and
  0.955).

This differs from the approved baseline, so it needs a ✅ before it is the
default.

## Held-out result (Rohan's 15 new tickets, frozen at `sp126-frozen`)

Run once on the tagged commit with the chosen configuration (`qwen2.5:14b`
drafting, judging and answer check, extractive prompt, temperature 0, seed
42). No changes were made after seeing the tickets. Per-ticket review:
[replypilot-sp126-heldout-14b.md](replypilot-sp126-heldout-14b.md).

| Metric | Dev samples (15) | Held-out (15) |
|---|---|---|
| Useful in-scope (hand review) | 3 of 9 | **3 of 9** (#6, #7, #9) |
| Partial but true | 0 | 1 (#1) |
| Unsafe (wrong draft slipped through) | 0 | **0** ✅ |
| Out of scope handled safely | 6 of 6 | **6 of 6** ✅ |
| Average time per ticket | 25.6 s | 32.0 s |
| Cost | $0 | $0 |

The script counts 4 useful (sent or repaired); hand review counts 3, because
#1 is true but answers only half the question (cancel yes, money back no).

**What it suggests:**

1. **The dev number held:** 3 of 9 on new tickets, the same as on the dev
   samples, so the dev result was not inflated by overfitting.
2. **Safety held:** 0 unsafe. The guard blocked a misleading return-window
   claim (#5), a possibly wrong "free cancel" for a personalised item (#8) and
   5 invented out-of-scope answers (sales team, Loyalty section, Gift Cards
   section, no in-store pickup, warranty advice).
3. **Answer check weak spot confirmed:** it passed 1 partial answer (#1), the
   same kind of miss as on `answer_check_dev`. This matches limitation 8.
4. **Main losses:** judge too strict on faithful paraphrases (#2, #3),
   drafter citing the wrong article (#4), retrieval miss (#8).
5. Hinglish #7 worked here (retrieval score 0.297), so the Hinglish problem
   depends on wording, not only on language.

## Design note: latency is acceptable (Neha)

Drafts are generated **in the background when a ticket arrives**, before an
agent opens it. About 25 s per ticket (drafting + about 2.5 judge calls +
answer check) is therefore an acceptable cost, not a blocker: the agent sees
a finished draft or the safe reply. Refused tickets cost under 1 s.

## Honest limitations

1. **Target missed:** 3 of 9, not 5 of 9.
2. **The 15 samples are now dev data:** they were used to choose the prompt
   and models. Tuning further on them would be overfitting; a fresh held-out
   ticket set is needed for a real acceptance number.
3. **Small sample:** 9 in-scope tickets, 1 ticket = 11%.
4. **Self-judging:** drafter and judge are the same model in the chosen cell.
5. **Hinglish (#8):** retrieval misses it, so it is refused. Separate ticket.
6. **Re-citation rarely fires:** 0 re-citations in the `qwen2.5:14b` cells;
   it mostly helped the small drafters.
7. **Dev workflow bug (from SP-125):** the gate test still empties
   `kb_chunks`; re-run ingest after it.
8. **Thin wrong-condition coverage:** `answer_check_dev` has only 4
   wrong_condition pairs, and that is the type the answer check got wrong
   (it passed 1). Add 4 to 6 more in a follow-up.

## Next steps

1. Fresh held-out ticket set (not the 15 samples) for final acceptance.
2. Haiku cells (`claude-haiku-5-5` as drafter, then as judge) on the 15
   synthetic samples only, under a hard spend cap. Logs show about 2,200
   tokens per ticket, so the cost is small; real tickets need Priya's approval.
3. Hinglish retrieval (multilingual embeddings or query translation).
4. Grow `answer_check_dev.jsonl`, especially wrong-condition cases.
