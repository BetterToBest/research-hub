#!/usr/bin/env python3
"""Why small housing trusts pay late, and what it takes to fix it (us-real-estate-transformation.html, Section 4.9).

Preregistered before any run: BetterToBest/research-update prereg/2027-01-housing-trust-risk.md.
Household engine: tools/portability_sim.py with its switches on. All behaviour is ASSUMED.
Usage: trust_risk_sim.py [--nets N] [--part i/n]   Parts write data/trust-risk-sim.part-i.json; --join merges them into data/trust-risk-sim.json.
"""
import json, math, sys
from multiprocessing import Pool
import numpy as np
import portability_sim as P
import real_estate_ledger as L
import build_real_estate as B

OUT = B.ROOT / "data" / "trust-risk-sim.json"
FULL = dict(forced=.25, deaths=.10, hardship=.64, returns=.10)
ANNUAL = {**B.SH, "repairs": P.REPAIRS, "loan": P.LOAN, "refi_years": ()}

def aid_for(cents, gradual):
    ok = lambda a: not (lambda r: r["breach"] or r["cut"] > 0 or r["reserve_gone"])(L.run(**ANNUAL, cents=cents, aid=a, graduated=gradual))
    return 0.0 if ok(0) else B.bisect(ok, 0, 300)

def smooth_monthly(cents=.07):
    """The yearly ledger's trust in monthly steps, still with shares of a home and no random draws."""
    opening = P.RESERVE; reserve, fund, repair, loan0 = opening, 0.0, 0.0, P.LOAN
    homes = np.zeros(P.MONTHS + 1); cred = np.zeros(P.MONTHS + 1); homes[0] = 1.0; q = []; allowance = paid = asked = intime = 0.0
    x = 1 - .9 ** (1 / 12)
    for m in range(P.MONTHS):
        net = B.PAY * (1 - B.VAC) - B.RUN - P.REPAIRS - P.DEBT
        fund += net; allowance += net / 2
        cred += homes * B.PAY * (1 - B.VAC) * B.CREDIT
        homes = np.roll(homes, 1); cred = np.roll(cred, 1); homes[0] = cred[0] = 0
        due = cred[60:].sum() * x * cents; cred *= 1 - x; homes[0] = homes.sum() * x; homes[1:] *= 1 - x
        if m % 12 == 0 and m: allowance = fund / 2
        if due: q.append([m, due]); asked += due
        while q and min(fund, allowance) > 1e-9:
            k = min(q[0][1], fund, allowance); q[0][1] -= k; fund -= k; allowance -= k; paid += k; intime += k * (m - q[0][0] <= 12)
            if q[0][1] < 1e-9: q.pop(0)
    return dict(paid_over_30_years=round(paid), payout_fund_at_year_30=round(fund), paid_within_12_months_pct=round(100 * intime / asked))

def rows():
    one = dict(trusts=1, want_move=0.0); everything = ("repairs", "arrears", "vacancy"); R = {}
    q1 = [("random departures only", everything, 0), ("+ empty homes", ("repairs", "arrears"), 0), ("+ missed payments", ("repairs",), 0), ("+ lumpy repairs", (), 0), ("+ cost differences", (), .05),
          ("departures and missed payments only", ("repairs", "vacancy"), 0), ("departures and lumpy repairs only", ("arrears", "vacancy"), 0), ("departures and cost differences only", everything, .05)]
    for n, s, sd in q1: R["Q1: " + n] = ({**one, "smooth": s, "cost_sd": sd}, 0.0)
    R["Q2: first charter"] = ({}, 0.0)
    for k, v in FULL.items(): R[f"Q2: {k} only"] = ({k: v}, 0.0)
    aid = {(c, g): aid_for(c, g) for c in (.07, .15) for g in (False, True)}
    for c in (.07, .15):
        for g in (False, True):
            name = f"{round(100 * c)} cents, {'a fifth a year' if g else 'five-year wait'}"
            for s in ("none", "local", "shared"): R[f"Q3-4: {name}, downturns {s}"] = ({**FULL, "cents": c, "gradual": g, "shock": s}, aid[c, g])
            for s in ("none", "shared"):
                for a in (50, 75, 100, 150, 200, 300): R[f"Q5: {name}, downturns {s}, +${a}"] = ({**FULL, "cents": c, "gradual": g, "shock": s, "extra_aid": float(a)}, aid[c, g])
    R["one change: repairs half as often, twice as large"] = ({**FULL, "lump": 2}, 0.0)
    R["one change: 21% leave yearly at first, then 8%"] = ({**FULL, "tenure": "early"}, 0.0)
    R["one change: departures double in the year after vesting"] = ({**FULL, "tenure": "peak"}, 0.0)
    unit = B.PAY * B.CREDIT * (1 - B.VAC)
    for c in (.07, .15):
        for s in ("none", "shared"):
            a = aid[c, False]; R[f"Q6: rental network, aid as at {round(100 * c)} cents, downturns {s}"] = ({**FULL, "cents": 0.0, "savings": (P.NET - P.DEBT + a) / unit, "shock": s}, a)
    return {k: ({**P.BASE, **v}, a) for k, (v, a) in R.items()}, {f"{round(100 * c)} cents, {'a fifth a year' if g else 'five-year wait'}": round(v, 1) for (c, g), v in aid.items()}

def est(x, y):
    """Ratio of sums with a 95% interval; networks are the independent units."""
    x, y = np.array(x, float), np.array(y, float)
    if not y.sum(): return None
    q = x.sum() / y.sum(); se = math.sqrt(((x - q * y) ** 2).sum() / max(1, len(x) - 1) / len(x)) / y.mean()
    return [round(100 * v, 1) for v in (q, max(0, q - 1.96 * se), min(1, q + 1.96 * se))]

def summary(rs):
    col = lambda f: [f(r) for r in rs]; late = [x for r in rs for x in r["late"]]; first = [x / 12 for r in rs for x in r["first"]]; kinds = ("leaver", "move", "hardship")
    get = lambda r, k: r["hard"] if k == "hardship" else r[k]; n = len(rs)
    cash = np.array(col(lambda r: r["cashed"] / max(1, r["leavers"])))
    return {"trusts_failing_pct": est(col(lambda r: r["trusts_missed"]), col(lambda r: r["trusts"])), "networks_with_a_failing_trust_pct": est(col(lambda r: r["trusts_missed"] > 0), [1] * n),
            "vested_leavers_late_or_short_pct": est(col(lambda r: r["leaver"][0] - r["leaver"][1]), col(lambda r: r["leaver"][0])), "transfers_settled_12_months_pct": est(col(lambda r: r["move"][1]), col(lambda r: r["move"][0])),
            "hardship_draws_late_or_short_pct": est(col(lambda r: r["hard"][0] - r["hard"][1]), col(lambda r: r["hard"][0])),
            "claims_cut_pct": est(col(lambda r: sum(get(r, k)[4] for k in kinds)), col(lambda r: sum(get(r, k)[0] for k in kinds))), "trusts_failing_by_year_10_pct": est(col(lambda r: sum(x <= 120 for x in r["first"])), col(lambda r: r["trusts"])),
            "year_of_first_failure_median": round(float(np.median(first)), 1) if first else None, "late_claims_delay_months_median_and_95th": [round(float(np.percentile(late, p))) for p in (50, 95)] if late else None,
            "leavers_with_no_claim_pct": est(col(lambda r: r["nothing"]), col(lambda r: r["leavers"])), "reserve_gone_pct": est(col(lambda r: r["reserve_gone"]), col(lambda r: r["trusts"])), "moves_met_pct": est(col(lambda r: r["met"]), col(lambda r: r["requests"])),
            "cash_per_leaver": [round(float(cash.mean())), round(1.96 * float(cash.std(ddof=1)) / math.sqrt(n))], "income_lost_pct": est(col(lambda r: r["lost"]), col(lambda r: r["home_months"])),
            "paid_per_home_30_years": round(float(np.mean(col(lambda r: r["cashed"] / (r["home_months"] / P.MONTHS))))), "payout_fund_per_home_year_30": round(float(np.mean(col(lambda r: r["fund"])))),
            "per_network_failing": [r["trusts_missed"] / r["trusts"] for r in rs]}

def main():
    n = int(sys.argv[sys.argv.index("--nets") + 1]) if "--nets" in sys.argv else 200
    todo, aid = rows(); names = list(todo)
    if "--join" in sys.argv:
        got = {}
        for f in sorted(OUT.parent.glob("trust-risk-sim.part-*.json")): got |= json.loads(f.read_text()); f.unlink()
        assert set(got) == set(names), "a part is missing"
        pair = lambda a, b: (lambda d: [round(100 * float(v), 1) for v in (d.mean(), d.mean() - 1.96 * d.std(ddof=1) / math.sqrt(len(d)), d.mean() + 1.96 * d.std(ddof=1) / math.sqrt(len(d)))])(np.array(got[a]["per_network_failing"]) - np.array(got[b]["per_network_failing"]))
        V = ("five-year wait", "a fifth a year"); S = ("none", "local", "shared"); diff = {}
        for c in (7, 15):
            for s in S: diff[f"{c} cents, downturns {s}: a fifth a year minus five-year wait"] = pair(f"Q3-4: {c} cents, {V[1]}, downturns {s}", f"Q3-4: {c} cents, {V[0]}, downturns {s}")
            for v in V:
                for s in ("local", "shared"): diff[f"{c} cents, {v}: downturns {s} minus none"] = pair(f"Q3-4: {c} cents, {v}, downturns {s}", f"Q3-4: {c} cents, {v}, downturns none")
        need = {}
        for c in (7, 15):
            for v in V:
                for s in ("none", "shared"): need[f"{c} cents, {v}, downturns {s}"] = next((a for a in (0, 50, 75, 100, 150, 200, 300) if got[f"Q5: {c} cents, {v}, downturns {s}, +${a}" if a else f"Q3-4: {c} cents, {v}, downturns {s}"]["trusts_failing_pct"][2] <= 10), None)
        y = L.run(**ANNUAL, cents=.07); last = y["rows"][-1]
        for r in got.values(): r.pop("per_network_failing")
        res = {"prereg": "research-update prereg/2027-01-housing-trust-risk.md", "command": "python3 tools/trust_risk_sim.py --part i/4 for i = 0 to 3, then --join", "numpy": np.__version__, "networks": n, "seeds": [1, n], "aid_a_month_from_the_yearly_ledger": aid,
               "Q1 yearly ledger": dict(paid_over_30_years=round(y["paid_total"]), payout_fund_at_year_30=round(last["payout_fund"]), paid_within_12_months_pct=y["within_12_months_pct"]), "Q1 monthly ledger, smooth": smooth_monthly(),
               "paired_differences_in_failing_trusts_points": diff, "support_needed_a_month": need, "rows": {k: got[k] for k in names}}
        OUT.write_text(json.dumps(res, indent=1) + "\n"); return
    i, k = map(int, sys.argv[sys.argv.index("--part") + 1].split("/")) if "--part" in sys.argv else (0, 1)
    got = {}
    with Pool(4 if k == 1 else 1) as pool:
        for name in names[i::k]: c, a = todo[name]; got[name] = summary(pool.map(P.job, [(s, c, a) for s in range(1, n + 1)], chunksize=4))
    (OUT.parent / f"trust-risk-sim.part-{i}.json").write_text(json.dumps(got))

if __name__ == "__main__": main()
