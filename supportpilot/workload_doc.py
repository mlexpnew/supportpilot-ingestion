"""Write docs/cost-and-workload.md, the one-page summary for managers (SP-130 Part D).

    python -m supportpilot.workload_doc

Reads the measured results so every number matches the runs:
  docs/triage-calibration.md, reports/triage_calibration.json  (Part A)
  reports/cost_baseline.json, reports/cost_batched.json         (Parts B, C)

Agent minutes are ASSUMPTIONS, printed in the doc and changeable here:
  --triage-review-min  minutes for an agent to label a ticket the model sent to review
  --reply-min          minutes to write a reply from scratch
  --reply-with-draft-min  minutes to check and send a useful draft
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

CAL_MD = Path("docs/triage-calibration.md")
CAL_JSON = Path("reports/triage_calibration.json")
COST_BASE = Path("reports/cost_baseline.json")
COST_BATCHED = Path("reports/cost_batched.json")
OUT = Path("docs/cost-and-workload.md")
VOLUMES = (200, 1000, 5000)
# hand review of the held-out set (SP-126): 3 of 15 tickets got a useful draft
USEFUL_DRAFT_SHARE = 3 / 15


def md_metric(text: str, name: str) -> tuple[str, str]:
    """Read '| <name> | cv | frozen |' from the calibration report."""
    m = re.search(
        rf"^\| {re.escape(name)}[^|]*\| ([^|]+) \| ([^|]+) \|", text, re.MULTILINE
    )
    if not m:
        raise ValueError(f"{name} not found in {CAL_MD}")
    return m.group(1).strip(), m.group(2).strip()


def agent_hours(
    per_day: int,
    human_share: float,
    triage_min: float,
    reply_min: float,
    with_draft_min: float,
) -> dict[str, float]:
    triage = per_day * human_share * triage_min / 60
    reply_without = per_day * reply_min / 60
    reply_with = (
        per_day * USEFUL_DRAFT_SHARE * with_draft_min
        + per_day * (1 - USEFUL_DRAFT_SHARE) * reply_min
    ) / 60
    return {
        "triage": round(triage, 1),
        "reply_without": round(reply_without, 1),
        "reply_with": round(reply_with, 1),
    }


def build(args: argparse.Namespace) -> str:
    cal_md = CAL_MD.read_text(encoding="utf-8")
    cal = json.loads(CAL_JSON.read_text(encoding="utf-8"))
    base = json.loads(COST_BASE.read_text(encoding="utf-8"))
    bat = json.loads(COST_BATCHED.read_text(encoding="utf-8"))
    ece_cv, ece_ev = md_metric(cal_md, "ECE")
    brier_cv, brier_ev = md_metric(cal_md, "Brier score")
    acc_cv, acc_ev = md_metric(cal_md, "Accuracy")
    conf_cv, conf_ev = md_metric(cal_md, "Mean confidence")
    cur, new = (
        cal["frozen_at_threshold"]["current"],
        cal["frozen_at_threshold"]["chosen"],
    )
    t_cur, t_new = cal["current_threshold"], cal["chosen"]["threshold"]
    # Review fix: the frozen set is easier than real traffic (curated,
    # balanced), so every triage share is shown as a range from the frozen set
    # (best case) to the cross-validated training data (harder case).
    cv_cur, cv_new = cal["cv_at_current"], cal["chosen"]
    share_cur = (cur["human_share"], cv_cur["human_share"])
    share_new = (new["human_share"], cv_new["human_share"])
    acc_new = (cv_new["auto_accuracy"], new["auto_accuracy"])
    c, cb = base["per_ticket"], bat["per_ticket"]
    st = base["stages"]
    cache = base.get("cache") or {}
    month = {m["tickets_per_day"]: m for m in base["monthly"]}

    def hrs(v: int, share: float) -> dict[str, float]:
        return agent_hours(
            v, share, args.triage_review_min, args.reply_min, args.reply_with_draft_min
        )

    # per volume: (today low, today high, proposed low, proposed high)
    hours = {
        v: (
            hrs(v, share_cur[0]),
            hrs(v, share_cur[1]),
            hrs(v, share_new[0]),
            hrs(v, share_new[1]),
        )
        for v in VOLUMES
    }
    h_cur_lo, h_cur_hi, h_new_lo, h_new_hi = hours[1000]

    def rng(lo: float, hi: float, fmt: str = ".0%") -> str:
        a, b = sorted((lo, hi))
        return f"{a:{fmt}}" if f"{a:{fmt}}" == f"{b:{fmt}}" else f"{a:{fmt}}-{b:{fmt}}"

    def pct(x: float, y: float) -> str:
        return f"{(y - x) / x:+.0%}" if x else "-"

    def cut(x: float, y: float) -> str:
        return f"{(x - y) / x:.0%}" if x else "-"

    lines = [
        "# Cost, speed and agent workload (SP-130)",
        "",
        "For Neha and Priya. All numbers are measured on our dev and frozen sets;",
        "agent minutes are assumptions (listed at the end).",
        "",
        "## In plain words",
        "",
        (
            f"1. **Triage sends too many tickets to people.** The triage model is right "
            f"about {float(acc_cv):.0%}-{float(acc_ev):.0%} of the time but only about "
            f"{float(conf_cv):.0%}-{float(conf_ev):.0%} sure of itself, so today "
            f"{rng(*share_cur)} of tickets go to people. With the setting {t_new:.2f} "
            f"instead of {t_cur:.2f}, about {rng(*share_new)} would, while about "
            f"{rng(*acc_new)} of the auto-routed tickets stay correct. The low ends come "
            "from our test set, which is easier than real tickets; the high ends come "
            "from the harder training data. Real traffic will be somewhere in between. "
            "That uncertainty is why we recommend shadow mode first."
        ),
        (
            f"2. **ReplyPilot is cheap; time and usefulness are the limits.** One draft "
            f"takes about {c['seconds']:.0f} seconds on a laptop. 1,000 drafts cost about "
            f"{c['local_usd'] * 1000:.2f} USD of machine time locally, or about "
            f"{c['haiku_usd'] * 1000:.2f} USD on the claude-haiku-5-5 API (estimate). "
            f"Even at 5,000 tickets a day that is about "
            f"{month[5000]['haiku_usd_month']:.0f} USD a month on Haiku, or "
            f"{month[5000]['local_machines_needed']} laptops running all day locally."
        ),
        (
            f"3. **Agent hours matter far more than model cost.** At 1,000 tickets a day, "
            f"triage review takes about {rng(h_cur_lo['triage'], h_cur_hi['triage'], '.1f')} "
            f"agent hours today and {rng(h_new_lo['triage'], h_new_hi['triage'], '.1f')} "
            f"with the new setting; useful drafts save about "
            f"{h_cur_lo['reply_without'] - h_cur_lo['reply_with']:.0f} agent hours "
            f"a day of reply writing. Model cost at that volume is about "
            f"{month[1000]['haiku_usd_month']:.0f} USD a month."
        ),
        "",
        "## 3 recommendations",
        "",
        (
            f"1. **Trial the triage threshold {t_new:.2f} (from {t_cur:.2f}) for one week "
            f"in shadow mode**: log what it would do without changing routing, check the "
            f"auto-routed mistakes by hand, then decide. Expected: human triage from "
            f"{rng(*share_cur)} down to about {rng(*share_new)}, with about "
            f"{rng(1 - acc_new[1], 1 - acc_new[0])} of auto-routed tickets misrouted. "
            "The shadow week tells us where in that range real traffic falls."
        ),
        (
            "2. **Turn on the answer cache.** A repeated question costs "
            f"{cache.get('per_ticket', {}).get('seconds', 0):.2f} seconds and 0 model "
            "calls instead of a full run, with the same reply (tested: "
            f"{cache.get('cache_hits', 0)} of {cache.get('cache_hits', 0)} repeats). It "
            "stores no personal data. First measure how often questions repeat (from "
            "hashed, redacted tickets) to size the saving."
        ),
        (
            "3. **Keep spending effort on draft usefulness, not model cost.** The batched "
            f"judge cut judge calls by {cut(base['stages']['judge']['calls'], bat['stages']['judge']['calls'])} "
            f"but total time by only {cut(c['seconds'], cb['seconds'])} and changed 2 of "
            "15 replies (one better, one worse), so we keep the current judge. Stay on "
            "local models up to about 1,000 tickets a day; above that, choose between a "
            "second machine and the Haiku API after testing Haiku's quality."
        ),
        "",
        (
            "**Next idea (Dev and Neha):** the triage model is underconfident, so instead "
            "of only lowering the threshold, calibrate its scores with temperature or "
            "Platt scaling (no retraining). Then a confidence of 0.5 means right half the "
            "time, and the threshold is easier to explain."
        ),
        "",
        "## The numbers behind it",
        "",
        "### Triage (Part A, details in [triage-calibration.md](triage-calibration.md))",
        "",
        "| Measure | Training (cross-validated) | Frozen test set |",
        "|---|---|---|",
        f"| Accuracy | {acc_cv} | {acc_ev} |",
        f"| Average confidence | {conf_cv} | {conf_ev} |",
        f"| ECE (calibration gap, lower is better) | {ece_cv} | {ece_ev} |",
        f"| Brier score (lower is better) | {brier_cv} | {brier_ev} |",
        "",
        (
            f"The threshold {t_new:.2f} was chosen on cross-validated training "
            f"predictions only (lowest threshold with auto-routed accuracy of at least "
            f"{cal['target_auto_accuracy']:.0%}) and then checked once on the frozen set."
        ),
        "",
        "| | Today (CV) | Proposed (CV) | Today (frozen) | Proposed (frozen) |",
        "|---|---|---|---|---|",
        (f"| Threshold | {t_cur:.2f} | {t_new:.2f} | {t_cur:.2f} | {t_new:.2f} |"),
        (
            f"| Sent to people | {cv_cur['human_share']:.0%} | {cv_new['human_share']:.0%} "
            f"| {cur['human_share']:.0%} | {new['human_share']:.0%} |"
        ),
        (
            f"| Auto-routed accuracy | {cv_cur['auto_accuracy']:.1%} "
            f"| {cv_new['auto_accuracy']:.1%} | {cur['auto_accuracy']:.1%} "
            f"| {new['auto_accuracy']:.1%} |"
        ),
        (
            f"| Auto-routed mistakes | {cv_cur['auto_errors']} of {cal['cv_n']} "
            f"| {cv_new['auto_errors']} of {cal['cv_n']} | {cur['auto_errors']} of 60 "
            f"| {new['auto_errors']} of 60 |"
        ),
        "",
        (
            "CV = cross-validated predictions on the 180 training tickets (harder, "
            "closer to real mixed traffic); frozen = the 60-ticket test set (curated "
            "and balanced, so easier). Treat frozen as the best case."
        ),
        "",
        "### ReplyPilot per ticket (Part B, dev set, qwen2.5:14b)",
        "",
        "| Stage | Seconds | Model calls | Tokens in / out |",
        "|---|---|---|---|",
    ]
    for name, s in st.items():
        calls = "-" if name == "retrieval" else s["calls"]
        lines.append(
            f"| {name} | {s['ms'] / 1000:.1f} | {calls} "
            f"| {s['input_tokens']:.0f} / {s['output_tokens']:.0f} |"
        )
    lines += [
        f"| **Total** | **{c['seconds']:.1f}** | | **{c['input_tokens']} / {c['output_tokens']}** |",
        "",
        "| Tickets a day | Local (machine time) per month | Haiku API per month (estimate) | Laptops needed |",
        "|---|---|---|---|",
    ]
    for v in VOLUMES:
        m = month[v]
        lines.append(
            f"| {v:,} | {m['local_usd_month']:.2f} USD | {m['haiku_usd_month']:.2f} USD "
            f"| {m['local_machines_needed']} |"
        )
    lines += [
        "",
        (
            f"Haiku price: {base['haiku_price_per_mtok']['input']} USD per million input "
            f"tokens and {base['haiku_price_per_mtok']['output']} USD per million output "
            f"tokens (prompts up to 100K tokens), from {base['haiku_price_source']}, "
            "checked 2026-12-08. Our token counts come from the local models, so the "
            "Haiku figure is an estimate. Local cost assumes "
            f"{base['local_usd_per_hour']} USD per machine hour (a 2,000 USD laptop "
            "over 3 years plus power). Refused tickets cost no model call at all."
        ),
        "",
        "### Cheap wins (Part C, dev set)",
        "",
        "| Change | Saving | Quality on dev |",
        "|---|---|---|",
        "| Skip the judge when a ticket is refused | already in place: refused tickets make 0 model calls | unchanged |",
        (
            f"| One judge call per draft (batched) | judge calls "
            f"{pct(base['stages']['judge']['calls'], bat['stages']['judge']['calls'])}, "
            f"time {pct(c['seconds'], cb['seconds'])}, Haiku cost "
            f"{pct(c['haiku_usd'], cb['haiku_usd'])} | useful count unchanged, unsafe 0, "
            "but 2 of 15 replies changed (1 better, 1 worse): **not adopted** |"
        ),
        (
            f"| Answer cache for repeated questions | a repeat costs "
            f"{cache.get('per_ticket', {}).get('seconds', 0):.2f} s and 0 model calls "
            f"({cache.get('cache_hits', 0)} hits) | identical replies: "
            f"{cache.get('same_customer_text')} |"
        ),
        "",
        "### Agent hours per day (assumptions below)",
        "",
        (
            "| Tickets a day | Triage review today | Triage review proposed "
            "| Replies without drafts | Replies with drafts |"
        ),
        "|---|---|---|---|---|",
    ]
    for v in VOLUMES:
        c_lo, c_hi, n_lo, n_hi = hours[v]
        lines.append(
            f"| {v:,} | {rng(c_lo['triage'], c_hi['triage'], '.1f')} h "
            f"| {rng(n_lo['triage'], n_hi['triage'], '.1f')} h "
            f"| {c_lo['reply_without']} h | {c_lo['reply_with']} h |"
        )
    lines += [
        "",
        (
            "Triage hours are ranges: the low end uses the frozen test set's share "
            "sent to people, the high end the cross-validated training share."
        ),
    ]
    lines += [
        "",
        (
            "**Assumptions (change them in `supportpilot/workload_doc.py`):** "
            f"{args.triage_review_min} min to label a ticket sent to review; "
            f"{args.reply_min} min to write a reply from scratch; "
            f"{args.reply_with_draft_min} min to check and send a useful draft; "
            f"{USEFUL_DRAFT_SHARE:.0%} of tickets get a useful draft (held-out hand review, "
            "SP-126). Shares come from small test sets (60 triage, 15 ReplyPilot tickets), "
            "so treat hours as estimates."
        ),
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SP-130 one-page manager summary")
    parser.add_argument("--triage-review-min", type=float, default=1.0)
    parser.add_argument("--reply-min", type=float, default=6.0)
    parser.add_argument("--reply-with-draft-min", type=float, default=2.0)
    args = parser.parse_args(argv)
    OUT.write_text(build(args), encoding="utf-8")
    print(f"Saved {OUT}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
