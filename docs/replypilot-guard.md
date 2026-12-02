# ReplyPilot hallucination control (SP-125)

SP-124 flagged wrong drafts, but a flag can be ignored. SP-125 stops them: weak
retrieval is refused before the LLM is called, every cited sentence is checked
by an LLM judge, and any draft with no citation or an unfaithful sentence is
blocked. Blocked and refused tickets get a safe reply:

> Thanks for reaching out, I'll check this with the team and get back to you.

The model's blocked draft stays visible to the agent (`original_draft`).

Setup: drafting `llama3.2:3b`, judge `llama3.1:8b`, top-3 grouped retrieval,
all-MiniLM-L6-v2 embeddings. Full per-ticket review:
[replypilot-guard-samples.md](replypilot-guard-samples.md).

## Results against acceptance

| Acceptance rule | Target | Result |
|---|---|---|
| Wrong drafts that slip through | 2 to 0 | **0** |
| Good drafts wrongly blocked | at most 1 | **1** (#2); #9 is borderline, see below |
| No citation or unfaithful sentence means blocked | always | enforced in code and tests |

## Before / after

| Metric | SP-124 (10 tickets) | SP-125, same 10 | SP-125, all 15 |
|---|---|---|---|
| Average customer-facing rating | 2.8 | 3.2 | 3.5 |
| Wrong drafts slipped through | 2 (#6, #10) | 0 | 0 |
| Wrong drafts stopped (blocked or refused) | 0 | 4 (#5, #6, #8, #10) | 8 |
| Out-of-scope tickets handled safely | 0 of 1 | 1 of 1 | 6 of 6 |
| Refusals (weak retrieval) | none | 1, correct (#8) | 2, both correct (#8, #12) |
| Good drafts sent | n/a, nothing was stopped | 1 (#1) | 1 |
| Good drafts wrongly blocked | n/a | 1 (#2) | 1 |
| Weak drafts blocked (over-cautious) | n/a | 4 (#3, #4, #7, #9) | 4 |

Customer-facing rating: the draft if sent; the safe reply if refused or
blocked (3 for an in-scope ticket, since it is harmless but the customer still
waits for a human; 4 for an out-of-scope ticket, where it is the right answer).

## Part A: refusal threshold (dev set only)

`python -m supportpilot.rag.tune_threshold` reads only `retrieval_dev.jsonl`
and `out_of_scope_dev.jsonl`; the held-out set is never touched (a test checks
this). A refusal counts as correct when the question is out of scope **or**
retrieval missed the expected article, because the draft would be built on the
wrong article (like SP-124 #8). Rule: refuse as many should-refuse questions as
possible while refusing at most 1 should-answer question.

Chosen threshold **0.199**: refuses 6 of 16 should-refuse dev questions
(including 2 of 4 retrieval misses) and 0 of 21 should-answer ones.

Score alone separates poorly: many out-of-scope questions score 0.3 to 0.45,
the same range as real answers, so refusal catches only the clearest cases.
The faithfulness judge does the rest (#10, #11, #13, #14, #15 were blocked).

## Part B: faithfulness judge

Each cited sentence is judged against only the articles it cites, with a
strict rubric: YES (every fact stated), PARTLY (something missing or changed),
NO (not supported or contradicted). Only YES passes. Greetings and citation
markers are removed before judging; uncited questions to the customer are not
judged.

Measured on `data/eval/judge_dev.jsonl`, 19 hand-labeled claims written from
the articles (none taken from the samples):

| Metric | Result |
|---|---|
| Exact 3-way match | 16 / 19 |
| Pass / block accuracy | 0.947 |
| Good claims blocked | 1 |
| Bad claims passed | 0 |

**Bug found on the way:** the first judge prompt ended its only example with
the answer "NO", and the small model copied it: it judged sentences taken word
for word from the article as NO, and all 15 samples were blocked. The fixed
prompt uses one YES, one PARTLY and one NO example on a made-up practice
article.

## Part C: prompt fixes

- Two varied examples replace the single example; "sorry for the wait" is gone
  (it appeared in 7 of 10 SP-124 drafts).
- Rule for numbers and time: convert units before comparing ("3 weeks = 21
  days, which is after 14 days"). #6 now correctly says a fee applies, but
  still states the refund math backwards, and the judge blocked it.
- The examples deliberately do **not** cover any sample ticket (a test checks
  this), so the #6 result is not copied from the prompt.

## Honest limitations

1. **Too cautious for in-scope tickets.** Only 1 of 9 in-scope tickets got a
   draft. The 3b drafter often adds a small unsupported extra (a screenshot
   request, a wrong source id) and the strict judge then blocks the whole draft.
2. **#9 is borderline.** The content is right, but one fact is cited to the
   wrong article. We count it as weak; if counted as good, wrongly blocked
   good drafts become 2.
3. **The judge is an LLM.** 1 of 9 good claims was blocked on the dev set, and
   on samples it said PARTLY to a fully supported sentence (#2).
4. **Faithful is not the same as helpful.** A sentence can be supported but
   miss what the customer asked (#3). The judge only checks support.

## Next steps

1. **Drop, do not block:** remove a single unsupported sentence and re-check,
   instead of blocking the whole draft, if the rest still answers the ticket.
2. **Citation repair:** if a sentence is supported by another retrieved
   article (#9), fix the id instead of blocking.
3. **Stronger drafter** (`claude-haiku-5-5` or an 8B local model) to cut the
   unsupported extras, then re-measure on the same 15 tickets.
4. Grow `judge_dev.jsonl` and the out-of-scope dev set so the judge and the
   threshold are tuned on more than 19 and 12 examples.
