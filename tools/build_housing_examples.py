#!/usr/bin/env python3
"""Recompute the worked examples of pth-independent-financing.html (step S25).

Writes data/housing-examples.json. Usage: build_housing_examples.py [--check]
Pure arithmetic from the inputs printed in the paper's Section 2.2 table: no outside data.
Monthly compounding; each mortgage keeps paying its own payment until it is retired, and the
payments freed by a retired mortgage go to the highest-rate mortgage still open (the avalanche).
"""
import json, math, pathlib, sys

LOANS = [("A", 180000, 0.065, 1400), ("B", 220000, 0.058, 1650), ("C", 150000, 0.072, 1200),
         ("D", 200000, 0.060, 1500), ("E", 160000, 0.068, 1300)]
ROOT = pathlib.Path(__file__).resolve().parents[1]

def own_years(p, r, pay):
    i = r / 12
    return -math.log(1 - p * i / pay) / math.log(1 + i) / 12

def avalanche(pool):
    bal = {n: p for n, p, r, m in LOANS}
    rate = {n: r / 12 for n, p, r, m in LOANS}
    pay = {n: m for n, p, r, m in LOANS}
    order = sorted(bal, key=lambda n: -rate[n])
    done, interest, month = {}, 0.0, 0
    while any(b > 0.005 for b in bal.values()) and month < 1200:
        month += 1
        for n in bal:
            if bal[n] > 0:
                x = bal[n] * rate[n]; bal[n] += x; interest += x
        avail = pool
        for n in bal:                      # every open mortgage first receives its own payment
            if bal[n] > 0:
                q = min(bal[n], pay[n]); bal[n] -= q; avail -= q
        for n in order:                    # the rest goes to the highest rate still open
            if avail > 0 and bal[n] > 0:
                q = min(bal[n], avail); bal[n] -= q; avail -= q
        for n in bal:
            if bal[n] <= 0.005 and n not in done:
                done[n] = month
    return {"months": month, "years": round(month / 12, 2), "interest": round(interest),
            "retired_in_month": done}

def own_with_extra(extra):
    """Each household pays its own payment plus `extra` on its own mortgage; nothing is pooled."""
    res = {}
    interest = 0.0
    for n, p, r, m in LOANS:
        b, i, mo = p, r / 12, 0
        while b > 0.005:
            mo += 1; x = b * i; interest += x; b += x; b -= min(b, m + extra)
        res[n] = round(mo / 12, 2)
    return {"years": res, "interest": round(interest)}

def refinance(rate, pay):
    """All $910,000 refinanced into one loan at `rate`, paid `pay` a month. Closing costs are not included."""
    b, i, mo, tot = sum(p for _, p, _, _ in LOANS), rate / 12, 0, 0.0
    while b > 0.005 and mo < 1200:
        mo += 1; x = b * i; tot += x; b += x; b -= min(b, pay)
    return {"years": round(mo / 12, 2), "interest": round(tot)}

def extra_table():
    """Pooled avalanche with `x` added per household per month (x is the same for each of the five)."""
    pool = sum(m for *_, m in LOANS)
    own_interest = sum(m * own_years(p, r, m) * 12 - p for n, p, r, m in LOANS)
    rows = []
    for x in (0, 100, 200, 300, 400, 500, 640, 800, 1000):
        a = avalanche(pool + 5 * x)
        rows.append({"extra_per_household": x, "years": a["years"], "interest": a["interest"],
                     "interest_saved": round(own_interest) - a["interest"]})
    return rows

def earn_in_table():
    """Months to reach each earn-in milestone at a steady number of credits a month (Section 5.4)."""
    miles = (100, 500, 1000, 2000)
    return {"milestones_credits": miles,
            "rows": [{"credits_per_month": c, "months": [round(m / c, 1) for m in miles]}
                     for c in (25, 50, 100, 300, 500, 1000)]}

def main():
    pool = sum(m for *_, m in LOANS)
    own = {n: round(own_years(p, r, m), 2) for n, p, r, m in LOANS}
    own_interest = sum(m * own_years(p, r, m) * 12 - p for n, p, r, m in LOANS)
    base = avalanche(pool)
    need = next(x for x in range(pool, 20000, 50) if avalanche(x)["months"] <= 120)
    out = {
        "inputs": [dict(homeowner=n, balance=p, rate=r, payment=m) for n, p, r, m in LOANS],
        "pooled_monthly_payment": pool, "pooled_annual_payment": pool * 12,
        "own_payoff_years": own, "own_payoff_mean_years": round(sum(own.values()) / 5, 2),
        "own_payoff_last_years": max(own.values()),
        "own_total_interest": round(own_interest),
        "simple_mean_rate": round(sum(r for _, _, r, _ in LOANS) / 5, 4),
        "pooled_avalanche": base,
        "interest_saved_by_pooling": round(own_interest) - base["interest"],
        "monthly_pool_needed_for_10_years": need,
        "pooled_at_that_pool": avalanche(need),
        "extra_3200_a_month": {**avalanche(pool + 3200), "interest_saved": round(own_interest) - avalanche(pool + 3200)["interest"]},
        "each_household_640_extra_alone": {**own_with_extra(640), "interest_saved": round(own_interest) - own_with_extra(640)["interest"]},
        "extra_per_household_table": extra_table(),
        "earn_in_months_to_milestone": earn_in_table(),
        "refinance_all_into_one_loan": {f"{int(r*100)}%": {"no_extra": refinance(r, pool), "extra_2000": refinance(r, pool + 2000)} for r in (0.03, 0.04, 0.05)},
    }
    text = json.dumps(out, indent=1) + "\n"
    path = ROOT / "data" / "housing-examples.json"
    if "--check" in sys.argv:
        sys.exit(0 if path.exists() and path.read_text() == text else 1)
    path.write_text(text); print(text)

main()
