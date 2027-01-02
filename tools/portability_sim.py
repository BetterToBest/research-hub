#!/usr/bin/env python3
"""Moves between housing trusts, and the risk of a small trust, household by household and month by month.

Preregistered before any run: BetterToBest/research-update prereg/2027-01-housing-portability.md.
Budget: tools/build_real_estate.py. Charter rules: us-real-estate-transformation.html, Section 2.4.
Moving behaviour, repairs, arrears and re-letting are ASSUMED. This tests whether rules can work, not what residents do.
Usage: portability_sim.py [--nets N] [--check]   (writes data/portability-sim.json; --check reruns 3 networks and the cash tests only)
"""
import json, math, pathlib, sys
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import real_estate_ledger as L
import build_real_estate as B

OUT = B.ROOT / "data" / "portability-sim.json"
REPAIRS = B.SOURCED["capital_needs_year"] / 12
YEARS, MONTHS = 30, 360
LOAN, NET = B.size(B.PRICE, B.PAY, res=REPAIRS)
DEBT = B.pmt(LOAN)
RESERVE = (B.RUN + REPAIRS + DEBT) * 18
BASE = dict(trusts=3, homes=50, cents=.07, want_move=.30, suit=.5, cost_sd=.05, sick_months=4.0, fill=.5, extra_aid=0.0, start_fund=0.0,
            # switches used by trust_risk_sim.py; all off here
            smooth=(), gradual=False, forced=0.0, deaths=0.0, hardship=0.0, returns=0.0, shock="none", lump=1, tenure="", savings=0.0)

def best_aid(cents):
    """Aid a month per home that the yearly ledger needs to pay every leaver within 12 months with no refinancing. Fixed before the runs."""
    ok = lambda a: not (lambda r: r["breach"] or r["cut"] > 0 or r["reserve_gone"])(L.run(**{**B.SH, "repairs": REPAIRS, "loan": LOAN, "cents": cents, "refi_years": (), "aid": a}))
    return 0.0 if ok(0) else B.bisect(ok, 0, 300)

class Claim:
    __slots__ = ("month", "asked", "left", "cut", "kind", "dest", "house", "done")
    def __init__(s, month, amount, kind, dest=None, house=None):
        s.month, s.asked, s.left, s.cut, s.kind, s.dest, s.house, s.done = month, amount, amount, False, kind, dest, house, None

def network(seed, c, aid):
    T, H = c["trusts"], c["homes"]; plan_aid = aid; aid = aid + c["extra_aid"]
    # each trust has its own stream, so the first trust is the same in networks of every size
    U = np.stack([np.random.default_rng([seed, t, 1]).random((MONTHS, H, 6)) for t in range(T)], 1)
    extra = np.random.default_rng([seed, 999])
    W = np.stack([np.random.default_rng([seed, t, 3]).random((MONTHS, H, 5)) for t in range(T)], 1)
    down_now = np.zeros((MONTHS, T), bool)
    if c["shock"] != "none":
        for t in range(T):
            r = np.random.default_rng([seed, 777] if c["shock"] == "shared" else [seed, t, 777]).random(MONTHS); m = 0
            while m < MONTHS:
                if r[m] < 1 / 96: down_now[m:m + 24, t] = True; m += 24
                else: m += 1
    flat = {k: k in c["smooth"] for k in ("repairs", "arrears", "vacancy")}; keep = 1 - .025 * flat["arrears"] - .025 * flat["vacancy"]
    held = np.zeros(T); acct = np.zeros((T, H)); drew = np.full((T, H), -99); dormant = []; cashed = 0.0; first_bad = {}
    factor = np.array([1 + c["cost_sd"] * np.random.default_rng([seed, t, 2]).standard_normal() for t in range(T)])
    leave = 1 - .9 ** (1 / 12); recover = 1 / c["sick_months"]
    run = B.RUN * factor * H; repair_in = REPAIRS * H; debt = DEBT * H
    opening = RESERVE * H; reserve = np.full(T, opening); fund = np.full(T, c["start_fund"] * H); repair = np.zeros(T)
    restricted = np.maximum(0, (B.PAY * (1 - B.VAC) + plan_aid - B.RUN * factor - REPAIRS) * 12 / .072) * H
    cred = np.zeros((T, H)); months = np.zeros((T, H), int); ill = np.zeros((T, H), bool); occ = np.ones((T, H), bool)
    empty = np.zeros((T, H), int); house = np.arange(T * H).reshape(T, H); next_house = T * H; offered = {}
    seek = {}                                   # household: [trust, home, month asked]
    queue = [[] for _ in range(T)]; claims = []; value = np.full(T, c["cents"]); allowance = .5 * fund; lost = 0
    low = value.copy(); gone = np.zeros(T, bool); requests = met = leavers = nothing = 0; gaps = []; flow = np.zeros((T, MONTHS))
    cash_in = np.zeros(T); cash_out = np.zeros(T)
    def depart(t, h, m, sure=False):
        nonlocal leavers, nothing, cashed, next_house
        leavers += 1
        share = 1.0 if sure else min(1.0, (months[t, h] // 12) / 5) if c["gradual"] else float(months[t, h] >= 60)
        if c["savings"]: cashed += acct[t, h]
        elif share == 0: nothing += 1
        if share and cred[t, h] * value[t] > 0:
            k = Claim(m, cred[t, h] * value[t] * share, "leaver"); queue[t].append(k); claims.append((t, k)); flow[t, m] += k.asked
        if share < 1 and W[m, t, h, 2] < c["returns"]: dormant.append((m + 1 + int(W[m, t, h, 3] * 59), m + 60, t, cred[t, h] * (1 - share), months[t, h]))
        clear(t, h)
        if flat["vacancy"]: enter(t, h, next_house); next_house += 1
    def clear(t, h):
        cred[t, h] = 0; months[t, h] = 0; occ[t, h] = False; ill[t, h] = False; empty[t, h] = 0; house[t, h] = -1; acct[t, h] = 0; drew[t, h] = -99
    def enter(t, h, who):
        occ[t, h] = True; house[t, h] = who; empty[t, h] = 0
    for m in range(MONTHS):
        u = U[m]
        paying = occ & ~ill
        rent = paying.sum(1) * B.PAY * keep; lost += T * H - paying.sum()
        cred += paying * (B.PAY * B.CREDIT * keep); months += occ
        got = np.full(T, aid * H) if c["shock"] == "none" else np.where(down_now[m], 0, aid * H + held); held = np.where(down_now[m], held + aid * H, 0)
        surplus = rent + got - run - repair_in - debt; cash_in += rent + got
        if c["savings"]:
            put = paying * (B.PAY * B.CREDIT * keep * c["savings"]); acct += put; surplus = surplus - put.sum(1); cash_out += put.sum(1)
        cost = np.full(T, repair_in) if flat["repairs"] else np.where(u[:, :, 0] < 1 / (36 * c["lump"]), -np.log(1 - u[:, :, 1]) * REPAIRS * 36 * c["lump"], 0).sum(1)
        cash_out += run + debt + cost
        repair += repair_in - cost
        short = np.minimum(repair, 0); repair -= short; surplus = surplus + short
        down = np.minimum(surplus, 0); up = np.maximum(surplus, 0)
        reserve += down; top = np.minimum(up, np.maximum(0, opening - reserve)); reserve += top; fund += up - top; allowance += .5 * (up - top)
        gone |= reserve < 0
        # losing and regaining the ability to pay
        sick = occ & ~ill & (u[:, :, 2] < (0 if flat["arrears"] else .0065 * (1 + 2 * down_now[m])[:, None])); well = ill & (u[:, :, 3] < recover); ill = (ill | sick) & ~well & occ
        if c["hardship"]:
            for t, h in np.argwhere(sick & (W[m, :, :, 1] < c["hardship"]) & (drew <= m - 12)):
                x = .25 * cred[t, h] * value[t]
                if x > 0:
                    k = Claim(m, x, "hardship"); queue[t].insert(sum(q.kind == "hardship" for q in queue[t]), k); claims.append((t, k)); flow[t, m] += x; cred[t, h] *= .75; drew[t, h] = m
        # homes that can be let: seekers from other trusts first, then outside applicants
        empty += ~occ
        ready = np.argwhere(~occ & (empty >= 2))
        for t, h in ready:
            taken = False
            for who, (st, sh, asked) in list(seek.items()):
                if st == t or (who, t, h, m - empty[t, h]) in offered: continue
                offered[(who, t, h, m - empty[t, h])] = 1
                if extra.random() < c["suit"]:
                    met += 1; del seek[who]
                    amount = cred[st, sh] * value[st]; stay = months[st, sh]; was_ill = ill[st, sh]; bank = acct[st, sh]; clear(st, sh); enter(t, h, who); acct[t, h] = bank; months[t, h] = stay; ill[t, h] = was_ill
                    if amount > 0:
                        k = Claim(m, amount, "move", t, who); queue[st].append(k); claims.append((st, k)); flow[st, m] += amount
                    taken = True; break
            if not taken and u[t, h, 4] < c["fill"] * (1 - .5 * down_now[m, t]):
                enter(t, h, next_house); next_house += 1
                back = next((d for d in dormant if d[2] == t and d[0] <= m < d[1]), None)
                if back: dormant.remove(back); cred[t, h] = back[3]; months[t, h] = back[4]
        # decisions to leave
        rate = leave * np.where(ill, 3, 1)
        if c["tenure"] == "early": rate = np.where(months < 36, 1 - .79 ** (1 / 12), 1 - .92 ** (1 / 12)) * np.where(ill, 3, 1)
        if c["tenure"] == "peak": rate = rate * np.where((months >= 60) & (months < 72), 2, 1)
        out = np.argwhere(occ & (u[:, :, 5] < rate * (1 + .5 * down_now[m])[:, None]))
        for t, h in out:
            who = house[t, h]
            if who in seek or months[t, h] == 0: continue
            if c["deaths"] and W[m, t, h, 0] < c["deaths"]: depart(t, h, m, True); continue
            if c["forced"] and W[m, t, h, 0] < c["deaths"] + c["forced"]: depart(t, h, m, True); continue
            if extra.random() < c["want_move"]:
                requests += 1
                if T > 1: seek[who] = [t, h, m]; continue
            depart(t, h, m)
        for who, (t, h, asked) in list(seek.items()):
            if m - asked >= 3: del seek[who]; depart(t, h, m)
        # January: one pool, every claim cut by the same share if assets fall short, then the new value
        if m % 12 == 0 and m:
            for t in range(T):
                owed = sum(k.left for k in queue[t]); want = cred[t].sum() * c["cents"] + owed
                have = restricted[t] + fund[t] + repair[t] - max(0, L.bal(LOAN, m, B.RATE)) * H + min(0, reserve[t])
                f = 1.0 if have >= want or want <= 0 else max(0, have) / want
                if f < 1:
                    for k in queue[t]: k.left *= f; k.cut = True; first_bad.setdefault(t, m)
                value[t] = c["cents"] * f
            low = np.minimum(low, value); allowance = .5 * fund; gaps.append(float(value.max() - value.min()))
        for t in range(T):
            while queue[t] and min(fund[t], allowance[t]) > .005:
                k = queue[t][0]; x = min(k.left, fund[t], allowance[t]); k.left -= x; fund[t] -= x; allowance[t] -= x
                if k.kind == "move" and (at := np.argwhere(house[k.dest] == k.house)).size:
                    h = at[0][0]; fund[k.dest] += x; allowance[k.dest] += .5 * x
                    if value[k.dest] > 0: cred[k.dest, h] += x / value[k.dest]
                else: cash_out[t] += x; cashed += x                 # the household left before settlement: the cash goes to it
                if k.left < .005:
                    k.done = m; queue[t].pop(0)
                    if m - k.month > 12: first_bad[t] = min(first_bad.get(t, m), m)
            for k in queue[t]:
                if m - k.month > 12: first_bad[t] = min(first_bad.get(t, m), m)
    assert abs((cash_in - cash_out).sum() + opening * T + c["start_fund"] * H * T - (reserve + fund + repair).sum()) < 1, "cash does not reconcile"
    old = [(t, k) for t, k in claims if k.month < MONTHS - 12]
    good = lambda k: k.done is not None and k.done - k.month <= 12 and not k.cut
    late = [k.done - k.month for _, k in old if k.done is not None and k.done - k.month > 12]
    bad = {t for t, k in old if not good(k)} | {t for t, k in claims if k.cut}
    roll = np.array([[flow[t, i:i + 12].sum() for i in range(0, MONTHS - 11)] for t in range(T)]).max(1) / H
    wait = [((k.done if k.done is not None else MONTHS) - k.month) for _, k in old]
    def group(kind):
        K = [k for _, k in old if k.kind == kind]; return [len(K), sum(map(good, K)), sum(k.asked for k in K), sum(k.asked for k in K if good(k)), sum(k.cut for k in K)]
    return dict(requests=requests, met=met, move=group("move"), leaver=group("leaver"), trusts_missed=len(bad), trusts=T, reserve_gone=int(gone.sum()), below_target=int((low < c["cents"] - 1e-9).sum()),
                low=float(low.min()), leavers=leavers, nothing=nothing, wait=max(wait, default=0), roll=roll.tolist(), gap=max(gaps) if T > 1 else 0.0, lost=int(lost), home_months=T * H * MONTHS, first=sorted(first_bad.get(t, MONTHS) for t in bad), late=late, hard=group("hardship"), cashed=cashed,
                fund=float(fund.mean() / H), shocks=int(down_now.sum()))

def job(a): return network(*a)

def summary(rs):
    def ratio(f, g):
        x, y = np.array([f(r) for r in rs], float), np.array([g(r) for r in rs], float)
        if y.sum() == 0: return None
        q = x.sum() / y.sum(); se = math.sqrt(((x - q * y) ** 2).sum() / max(1, len(rs) - 1) / len(rs)) / y.mean()
        return [round(100 * q, 1), round(100 * max(0, q - 1.96 * se), 1), round(100 * min(1, q + 1.96 * se), 1)]
    allof = lambda r, i: r["move"][i] + r["leaver"][i]
    return {"P1_move_requests_met_pct": ratio(lambda r: r["met"], lambda r: r["requests"]), "P2_transfers_paid_uncut_12_months_pct": ratio(lambda r: r["move"][1], lambda r: r["move"][0]),
            "P3_vested_leavers_paid_uncut_12_months_pct": ratio(lambda r: r["leaver"][1], lambda r: r["leaver"][0]), "P4_trusts_missing_target_pct": ratio(lambda r: r["trusts_missed"], lambda r: r["trusts"]),
            "claim_dollars_paid_12_months_pct": ratio(lambda r: allof(r, 3), lambda r: allof(r, 2)), "claims_cut_pct": ratio(lambda r: allof(r, 4), lambda r: allof(r, 0)),
            "leavers_with_no_vested_claim_pct": ratio(lambda r: r["nothing"], lambda r: r["leavers"]), "income_lost_to_empty_homes_and_missed_payments_pct": ratio(lambda r: r["lost"], lambda r: r["home_months"]), "reserve_gone_pct": ratio(lambda r: r["reserve_gone"], lambda r: r["trusts"]), "value_below_target_pct": ratio(lambda r: r["below_target"], lambda r: r["trusts"]),
            "longest_wait_months_median_and_95th": [round(float(np.percentile([r["wait"] for r in rs], p))) for p in (50, 95)], "most_claims_in_12_months_per_home_95th": round(float(np.percentile([x for r in rs for x in r["roll"]], 95))),
            "largest_gap_in_cents_95th": round(100 * float(np.percentile([r["gap"] for r in rs], 95)), 1), "move_requests_per_network": round(float(np.mean([r["requests"] for r in rs])), 1)}

def rows():
    aid = {.07: 0.0, .15: best_aid(.15)}
    R = {f"{round(100 * v)} cents, {t} trust{'s' * (t > 1)}": dict(cents=v, trusts=t) for v in (.07, .15) for t in (1, 3, 10)}
    R |= {"10% of leavers want to move within": dict(want_move=.1), "50% of leavers want to move within": dict(want_move=.5), "every vacancy suits": dict(suit=1.0), "no cost differences between trusts": dict(cost_sd=0.0),
          "cost differences twice as wide": dict(cost_sd=.10), "inability to pay lasts 2 months": dict(sick_months=2.0), "inability to pay lasts 8 months": dict(sick_months=8.0), "homes filled at 25% a month": dict(fill=.25),
          "25 homes a trust": dict(homes=25), "100 homes a trust": dict(homes=100), "200 homes a trust": dict(homes=200)}
    R |= {f"exploratory: ${a} a month of extra aid": dict(extra_aid=float(a)) for a in (25, 50, 75, 100, 150)} | {f"exploratory: payout fund of ${a:,} a home raised at the start": dict(start_fund=float(a)) for a in (1000, 2000, 4000)}
    return {k: ({**BASE, **v}, aid[{**BASE, **v}["cents"]]) for k, v in R.items()}

def main():
    n = int(sys.argv[sys.argv.index("--nets") + 1]) if "--nets" in sys.argv else 200
    if "--check" in sys.argv: n = 3
    res = {"prereg": "research-update prereg/2027-01-housing-portability.md", "command": f"python3 tools/portability_sim.py --nets {n}", "numpy": np.__version__, "networks": n, "seeds": [1, n],
           "budget": {"loan": round(LOAN), "grant": round(B.PRICE - LOAN), "opening_reserve": round(RESERVE), "surplus_a_month": round(NET - DEBT), "aid_a_month_at_15_cents": round(best_aid(.15), 1)}, "rows": {}}
    with Pool(4) as pool:
        for k, (c, aid) in rows().items():
            res["rows"][k] = summary(pool.map(job, [(s, c, aid) for s in range(1, n + 1)], chunksize=1)); print(k, flush=True)
    if "--check" in sys.argv: print("cash reconciles in every month-by-month run"); return
    OUT.write_text(json.dumps(res, indent=1) + "\n")

if __name__ == "__main__": main()
