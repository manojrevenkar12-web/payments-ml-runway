"""Rewrites the generated README sections from reports/*.json. Never edit those sections by hand."""

from __future__ import annotations

import json
import math
import re

from runway.core.settings import ROOT
from runway.lab.designs import BY_NAME

ISSUE = {"cents_vs_euros": "Amounts in cents, ours in euros", "window_30d_vs_28d": "30-day failure window, ours is 28 days",
         "category_codes": "Different category codes", "timezone": "Hours in UTC, ours local", "missing_feature": "Input we do not store (bank-account age)",
         "none": "No issue"}


def eur(x: float) -> str:
    sign = "−" if x < 0 else ""
    x = abs(x)
    return f"{sign}€{x / 1e3:,.1f}k" if x >= 1e3 else f"{sign}€{x:,.0f}"


def load() -> dict:
    h = ROOT / "reports" / "heldout.json"
    return json.loads((h if h.exists() else ROOT / "reports" / "dev.json").read_text())


def shadow_line(r: dict) -> str:
    c = r["vs_platform"]["A3_NO_SHADOW_CANARY"]["cost"]
    pf, a3 = r["mean"]["PLATFORM"], r["mean"]["A3_NO_SHADOW_CANARY"]
    stopped = sum(v for k, v in pf["caught_by"].items() if k in ("shadow", "canary"))
    flawed_saved = a3["bad_promoted"] - pf["bad_promoted"]
    if c[0] < 0 and c[2] < 0:
        verdict = (f"Shadow and canary did not pay for themselves here.** Skipping them was {eur(-c[0])} cheaper a period (95% CI {eur(-c[2])} to {eur(-c[1])}): "
                   f"they delay every release by a week during drift, and on these seeds they stopped {stopped:.1f} candidates a period that the contract check had let through. "
                   "They are insurance against flaws this simulation rarely produces (a model that is right offline and wrong on live traffic); the week they cost is the number to beat.")
    else:
        verdict = (f"Shadow and canary cost a week and roughly break even.** Skipping them changes the cost by {eur(-c[0])} a period (95% CI {eur(-c[2])} to {eur(-c[1])}); "
                   f"they stopped {stopped:.1f} candidates a period after the contract check and kept {max(flawed_saved, 0):.1f} flawed models a period off all traffic.")
    return "- **" + verdict


def headline(r: dict) -> str:
    m, sq, pf = r["mean"], r["mean"]["STATUS_QUO"], r["mean"]["PLATFORM"]
    a2 = m["A2_NO_CONTRACTS"]
    split = "held-out" if r["split"] == "heldout" else "dev"
    onb = r["onboarding"]
    shipped = [k for k, v in onb.items() if k != "none"]
    caught = sum(onb[k]["caught"] for k in shipped)
    g = r["gpu"]
    rows = [
        ("Fraud let through + cost of good payments declined, per period", eur(sq["cost"]), eur(pf["cost"]), f"{1 - pf['cost'] / sq['cost']:.0%} lower"),
        ("Fraud caught", f"{sq['recall']:.1%}", f"{pf['recall']:.1%}", f"at a {pf['decline_rate']:.2%} decline rate"),
        ("Flawed models that reached all traffic", f"{sq['bad_promoted']:.1f}", f"{pf['bad_promoted']:.1f}", "per period"),
        ("Days the online feature bug served wrong values", f"{sq['skew_days']:.0f}", f"{pf['skew_days']:.0f}", "found by the skew check on day one"),
        ("Engineer hours on releases", f"{sq['engineer_hours']:.0f}", f"{pf['engineer_hours']:.0f}", ""),
    ]
    return f"""Measured on {len(r['seeds'])} {split} periods of simulated card payments (seeds {', '.join(map(str, r['seeds']))}): 20 weeks each (6 of history, then 14 live), about 15,000 payments a week, card takeovers, a fraud ring that appears in week 11, chargebacks that arrive 10 to 45 days late, a candidate model every two weeks, and one online feature pipeline release with a bug.

| | Notebook to production (today) | Runway | |
|---|---:|---:|---|
{chr(10).join(f"| {a} | {b} | **{c}** | {d} |" for a, b, c, d in rows)}

- **The contract check carries the most weight.** Leaked labels, a shuffled feature order and a model too slow for the 30 ms SLO are all caught before any traffic; without it the cost rises to {eur(a2['cost'])} even with shadow and canary in place.
{shadow_line(r)}
- **Onboarding the acquired models:** replaying {5000:,} historical requests through both stacks caught {caught:.0f} of {len(shipped)} ports that would have changed decisions (units, windows, codes, time zone, a missing input), and passed the one that was right.
- **GPUs for the time-series foundation model:** scale-to-zero batch plus a small online pool on {g['planner_instance']} costs ${g['planner_usd_month']:,.0f} a month against ${g['a100_always_on_usd_month']:,.0f} for an always-on A100, meeting the SLO on {g['slo_met_days']:.0f} of {g['days']:.0f} days (throughput figures are assumptions, see limits)."""


def results(r: dict) -> str:
    m = r["mean"]
    order = ["STATUS_QUO", "PLATFORM", "A1_NO_SKEW_CHECK", "A2_NO_CONTRACTS", "A3_NO_SHADOW_CANARY", "A4_RANDOM_SPLIT"]
    def w2p(x: float) -> str:
        return "—" if math.isnan(x) else f"{x:.1f}"

    def ci(n: str) -> str:
        if n == "PLATFORM":
            return "—"
        c = r["vs_platform"][n]["cost"]
        return f"{'+' if c[0] >= 0 else ''}{eur(c[0])} [{eur(c[1])}, {eur(c[2])}]"
    rows = [f"| {BY_NAME[n].label} | {eur(m[n]['cost'])} | {eur(m[n]['fraud_loss'])} | {eur(m[n]['false_decline'])} | {m[n]['recall']:.1%} | {m[n]['decline_rate']:.2%} | "
            f"{m[n]['promoted']:.1f} | {m[n]['bad_promoted']:.1f} | {m[n]['skew_days']:.0f} | "
            f"{w2p(m[n]['weeks_to_prod'])} | {ci(n)} |" for n in order]
    caught = m["PLATFORM"]["caught_by"]
    onb = "\n".join(f"| {ISSUE.get(k, k)} | {v['agreement']:.1%} | {'held' if v['caught'] >= 0.5 else 'passed'} | {', '.join(v['worst']) or '—'} | {eur(v['harm'])} | {v['fix_days']:g} |"
                    for k, v in r["onboarding"].items())
    ev = "\n".join(f"- {e}" for e in r["events"]["PLATFORM"])
    return f"""### Every release design on the same periods

Cost = fraud let through + 20% of the value of good payments declined (lost margin and friction). Weeks to production
counts from the week a candidate is handed over.

| Design | Cost | Fraud let through | Good payments declined (cost) | Fraud caught | Decline rate | Promoted | Flawed promoted | Skew days | Weeks to production | vs Runway (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
{chr(10).join(rows)}

Where the runway stopped candidates, per period: {', '.join(f'{k} {v:.1f}' for k, v in sorted(caught.items(), key=lambda kv: -kv[1]))}.

One period of the runway (first {'held-out' if r['split'] == 'heldout' else 'dev'} seed):

{ev}

### Onboarding acquired models: parity replay before traffic

Each acquired direct-debit model is replayed on 5,000 historical requests through its original features and through
ours. A port is held until at least 99.5% of decisions match.

| What differed | Decisions matching | Runway | Inputs it pointed at | Harm if shipped, per 5,000 requests | Days to fix |
|---|---:|---|---|---:|---:|
{onb}"""


def write_readme() -> None:
    r = load()
    p = ROOT / "README.md"
    s = p.read_text()
    s = re.sub(r"(<!-- headline:start -->\n).*?(<!-- headline:end -->)", lambda x: x[1] + headline(r) + "\n" + x[2], s, flags=re.S)
    s = re.sub(r"(<!-- results:start -->\n).*?(<!-- results:end -->)", lambda x: x[1] + results(r) + "\n" + x[2], s, flags=re.S)
    p.write_text(s)
