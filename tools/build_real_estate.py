#!/usr/bin/env python3
"""Recompute the figures of us-real-estate-transformation.html (steps S25, S137, S166).

Writes data/real-estate-transformation.json. Usage: build_real_estate.py [--check]
One budget runs through everything: the pay-in home of pth-government-integration.html (tools/build_pay_in_model.py).
Worked arithmetic, not a forecast and not a study: no random numbers, no figure fitted to a result.
Constant dollars with no growth, unless a case says otherwise. SOURCED values name their source; ASSUMED values are
labelled so in the paper, and the ones that matter are varied.
"""
import csv, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import charter_model

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "real-estate-transformation.json"
SHARED = json.loads((ROOT / "data" / "pay-in-model.json").read_text())
CITIES = ROOT / "data" / "pay-in" / "acs-2025-large-cities.csv"     # Census ACS 2025 1-year, B25077, B25064, B25119
RENTS = ROOT / "data" / "pay-in" / "acs-2025-matched-rents.csv"     # Census ACS 2025 1-year, B25031, B25113, B25088

SOURCED = {
    "rented_homes": 44_600_000,             # Census, ACS 2019-2023 5-year release
    "capital_needs_year": 3155,             # Abt Associates for HUD, Capital Needs in the Public Housing Program (2010), opened; 2010 dollars
    "renters_moved_last_year_pct": 21.1,    # Census ACS 2025 1-year, B07013: people in rented homes not in the same house a year ago
}
ASSUMED = {
    "payment": [800, 1400], "credit_share": [0.70, 0.80], "months": 240,
    "exit_rate": 0.10, "wait_years": 5, "payout_cap_share_of_fund": 0.5, "buffer_months": 18, "homes": 50,
    "cash_per_credit": 0.15, "old_cash_per_credit": 0.40, "discount": [0.03, 0.07],
    "routine_repairs_month": 75, "management_month": 100,
}
I = SHARED["inputs"]
PRICE, RUN, RES, VAC, RATE, COVER = I["price"], 8950 / 12, I["reserve_month"], I["vacancy"], I["rate"], I["cover"]
CREDIT = I["credit_share"]
PAY = I["us"]["median_renter_income"] * .30 / 12

def pmt(p, r=RATE, n=360):
    i = r / 12
    return p * i / (1 - (1 + i) ** -n)

def bal(p, k, r=RATE, n=360):
    i = r / 12
    return p * (1 + i) ** k - pmt(p, r, n) * ((1 + i) ** k - 1) / i

def size(price, payment, run=RUN, res=RES, vac=VAC, rate=RATE):
    net = payment * (1 - vac) - run - res
    loan = min(price, max(0, net / COVER) / pmt(1, rate))
    return loan, net

LOAN, NET = size(PRICE, PAY)
DEBT = pmt(LOAN); GRANT = PRICE - LOAN; BUFFER = (RUN + RES + DEBT) * ASSUMED["buffer_months"]
assert round(LOAN) == SHARED["national_example"]["budget"]["loan"] and round(NET - DEBT) == SHARED["national_example"]["budget"]["left_over"]

def trust(cash=.15, exits=.10, wait=5, refi=True, vac=VAC, run=1.0, repairs_year=0, repair_shock=None, value_drop=0, run_on=None,
          no_entry=(), growth=0.0, cap=.5, hardship=0.0, years=30):
    """One home's share of a trust, year by year: cash, loan, reserve, payouts and claims.
    exits: share of households leaving each year; run_on=(year, share) adds a wave of leavers; no_entry: years with no new households."""
    living = [1.0] + [0.0] * years            # living[t]: households with t full years of residence, per home
    credit_year = PAY * CREDIT * 12
    held = [0.0] * (years + 1)                # credits held by the cohort with t years
    fund, buffer, loan, age, loan0, queue = 0.0, BUFFER, LOAN, 0, LOAN, []
    empty = 0.0; rows = []; paid = asked = 0.0; waits = []; short_year = None; written_down = 0.0
    left_early = left_all = 0.0
    for y in range(1, years + 1):
        g = (1 + growth) ** (y - 1)
        occupied = sum(living)
        income = PAY * g * 12 * (1 - vac) * occupied
        cost = (RUN * run * g + RES * g) * 12 + repairs_year + (repair_shock[1] if repair_shock and y == repair_shock[0] else 0)
        surplus = income - cost - pmt(loan0) * 12
        age += 12
        loan = max(0, bal(loan0, age))
        # the 18-month reserve covers shortfalls in running costs and loan payments only, and is refilled before leavers are paid
        if surplus < 0:
            buffer += surplus
        else:
            refill = min(surplus, max(0, BUFFER - buffer)); buffer += refill; fund += surplus - refill
        if buffer < 0 and short_year is None: short_year = y
        if refi and y in (10, 20):
            new = min(size(PRICE * g, PAY * g, RUN * run * g, RES * g, vac)[0], PRICE * (1 - value_drop) * g * .8)
            if new > loan:
                fund += new - loan; loan0, loan, age = new, new, 0
        # a year of residence, then leavers
        held = [0.0] + [h + n * credit_year * g for h, n in zip(held[:-1], living[:-1])]
        living = [0.0] + living[:-1]
        rate = exits + (run_on[1] if run_on and y == run_on[0] else 0)
        due = sum(h * rate for t, h in enumerate(held) if t >= wait) * cash
        left_early += sum(n * rate for t, n in enumerate(living) if t < wait); left_all += sum(living) * rate
        held = [h * (1 - rate) for h in held]; gone = sum(living) * rate; living = [n * (1 - rate) for n in living]
        if hardship:
            d = sum(h for t, h in enumerate(held) if t >= wait) * .25 * hardship
            due += d * cash; held = [h * (1 - .25 * hardship) if t >= wait else h for t, h in enumerate(held)]
        if due: queue.append([y, due]); asked += due
        pay_now = min(sum(q[1] for q in queue), fund * cap); fund -= pay_now; paid += pay_now
        while queue and pay_now > 1e-9:
            take = min(queue[0][1], pay_now); queue[0][1] -= take; pay_now -= take
            waits.append((y - queue[0][0], take))
            if queue[0][1] < 1e-9: queue.pop(0)
        empty += gone
        if y not in no_entry: living[0] += empty; empty = 0.0
        value = PRICE * (1 - (value_drop if y >= 5 else 0)) * g
        owed = sum(q[1] for q in queue); claims = sum(held) * cash
        before = value + fund + buffer - loan        # a negative reserve is unpaid bills, a debt
        rows.append({"year": y, "surplus": round(surplus), "fund": round(fund), "reserve": round(buffer), "loan": round(loan), "home": round(value),
                     "waiting_to_be_paid": round(owed), "residents_claims": round(claims), "net_assets_before_claims": round(before),
                     "community_stake_after_claims": round(before - owed - claims)})
    longest = max([w for w, a in waits] + [years - q[0] for q in queue] + [0])
    return {"break_even_surplus_year_1": rows[0]["surplus"], "paid_of_asked_pct": round(100 * paid / asked) if asked else None,
            "paid_within_1_year_pct": round(100 * sum(a for w, a in waits if w <= 1) / asked) if asked else None,
            "longest_wait_years": longest, "still_waiting_year_30": rows[-1]["waiting_to_be_paid"],
            "reserve_runs_out_year": short_year, "lowest_reserve": min(r["reserve"] for r in rows),
            "lowest_stake_after_claims": min(r["community_stake_after_claims"] for r in rows),
            "claims_exceed_assets_year": next((r["year"] for r in rows if r["community_stake_after_claims"] < 0), None),
            "left_before_wait_pct": round(100 * left_early / left_all), "rows": {str(y): rows[y - 1] for y in (5, 10, 15, 20, 30) if y <= years}}

def highest_rate(**kw):
    """Highest cash value per credit (whole cents) at which every leaver is paid within a year for 30 years."""
    best = 0
    for c in range(1, 61):
        r = trust(cash=c / 100, **kw)
        if r["longest_wait_years"] <= 1 and r["still_waiting_year_30"] <= r["rows"]["30"]["fund"] and r["reserve_runs_out_year"] is None and r["claims_exceed_assets_year"] is None: best = c
        else: break
    return best

def annuity(months, r):
    i = r / 12
    return months if r == 0 else (1 - (1 + i) ** -months) / i

def household(payment, rent, years, cash, r, delay=0, extra_year=0):
    """Gain against renting: rent not paid, plus cash on leaving, in today's money at discount rate r."""
    m = years * 12
    saved = (rent - payment) * annuity(m, r)
    out = payment * CREDIT * m * cash / (1 + r) ** (years + delay)
    return {"saved_on_rent": round(saved), "cash_on_leaving": round(out), "gain": round(saved + out)}

def votes():
    """Who holds the votes after 20 years with 10% of households leaving a year, half paying $800 at 70% and half $1,400 at 80%."""
    x, T = ASSUMED["exit_rate"], 20
    tenure = [(t, x * (1 - x) ** t) for t in range(T)] + [(T, (1 - x) ** T)]
    bonus = lambda t: min(t, 5) + 1.5 * max(0, min(t, 10) - 5) + 2 * max(0, t - 10)
    people = [(n / 2, (t + .5) * c * 12, (bonus(t) + .5) * c * 12) for t, n in tenure for c in (560, 1120)]
    def top(weight, share=.2):
        ppl = sorted(((weight(p), p[0]) for p in people), reverse=True); total = sum(w * n for w, n in ppl)
        left, got = share, 0
        for w, n in ppl:
            k = min(n, left); got += w * k; left -= k
            if left <= 1e-12: break
        return round(100 * got / total)
    med = sorted(people, key=lambda p: p[1]); acc = 0
    for p in med:
        acc += p[0]
        if acc >= .5: median = p[1]; break
    return {"top_fifth_share_of_votes_pct": {"one_household_one_vote": 20, "votes_by_credits": top(lambda p: p[1]),
            "votes_by_credits_with_residence_bonus": top(lambda p: p[2]), "credits_capped_at_twice_the_median": top(lambda p: min(p[1], 2 * median))},
            "share_of_homes_with_under_2_years_pct": round(100 * sum(n for t, n in tenure if t < 2)),
            "their_share_of_votes_by_credits_pct": round(100 * sum(n * (t + .5) for t, n in tenure if t < 2) / sum(n * (t + .5) for t, n in tenure))}

def pathways():
    """The registered pass mark, and other pass marks and weights tried afterwards on the same grid."""
    runs = {k: v["summary"]["choices"] for k, v in charter_model.run().items()}
    out = {}
    for k, ch in runs.items():
        W = charter_model.WEIGHTS
        out[k] = {"settings": len(ch), "registered_pass": sum(c["balanced"] for c in ch),
                  "stricter_mean_0.6_worst_0.4": sum(c["mean_equal"] >= .6 and c["min_equal"] >= .4 for c in ch),
                  "no_score_below_0.5": sum(min(c["mean_access"], c["mean_fairness"], c["mean_solvency"]) >= .5 for c in ch),
                  "weighted_mean_at_least_0.5": {w: sum(c["weighted"][w] >= .5 for c in ch) for w in W},
                  "without_fairness_mean_0.5": sum((c["mean_access"] + c["mean_solvency"]) / 2 >= .5 for c in ch),
                  "score_ranges": {s: [round(min(c["mean_" + s] for c in ch), 2), round(max(c["mean_" + s] for c in ch), 2)] for s in ("access", "fairness", "solvency")}}
    return out

def cities():
    rents = {r["geo_id"]: r for r in csv.DictReader(RENTS.open())}
    rows = []
    for r in csv.DictReader(CITIES.open()):
        x = rents[r["geo_id"]]
        if r["geo_id"] == "0100000US": continue
        price, inc = int(r["median_home_value"]), int(r["median_renter_income"])
        rent3 = int(x["median_gross_rent_3br"] or 0); own = int(x["median_owner_cost_no_mortgage"])
        run = own + ASSUMED["routine_repairs_month"] + ASSUMED["management_month"]; res = SOURCED["capital_needs_year"] / 12
        def at(payment):
            loan, net = size(price, payment, run, res)
            return {"payment": round(payment), "net_for_loan": round(net), "loan": round(loan), "public_or_gift": round(price - loan),
                    "public_share_pct": round(100 * (price - loan) / price), "left_over": round(net - (pmt(loan) if loan else 0)),
                    "payout_cents_from_surplus": round(100 * max(0, net - (pmt(loan) if loan else 0)) / (payment * CREDIT), 1)}
        loan_s, _ = size(price, inc * .3 / 12)
        rows.append({"name": r["name"], "price": price, "renter_income": inc, "rent_3br": rent3, "rent_moved_2023_on": int(x["median_gross_rent_moved_2023_or_later"]),
                     "rent_moved_2010_2019": int(x["median_gross_rent_moved_2010_2019"]), "owner_cost_no_mortgage": own, "running_with_utilities": round(run + res),
                     "at_30pct_of_income": at(inc * .3 / 12), "at_3br_rent": at(rent3), "shared_budget_public_share_pct": round(100 * (price - loan_s) / price)})
    rows.sort(key=lambda r: r["price"])
    return rows

def main():
    A, S = ASSUMED, SOURCED
    m = A["months"]
    lo, hi = A["payment"][0] * A["credit_share"][0], A["payment"][1] * A["credit_share"][1]
    credits = [lo * m, hi * m]
    bonus = (5 * 1 + 5 * 1.5 + 10 * 2) / 20
    month_credit = PAY * CREDIT
    cash_cents = (NET - DEBT) / month_credit * 100

    stress = {"base": {}, "no refinancing": {"refi": False}, "payout cap 25% of the fund a year": {"cap": .25}, "no payout cap": {"cap": 1.0},
              "5% leave a year": {"exits": .05}, "20% leave a year": {"exits": .20}, "no waiting period": {"wait": 0},
              "5% of households draw a quarter of their credits each year": {"hardship": .05},
              "a third leave at once in year 8": {"run_on": (8, .33)}, "no new households in years 8 and 9": {"no_entry": (8, 9)},
              "vacancy and missed payments 10%": {"vac": .10}, "running costs 10% higher": {"run": 1.1},
              "a $10,000 repair in year 8": {"repair_shock": (8, 10_000)},
              "big repairs at the public housing rate ($3,155 a year)": {"repairs_year": S["capital_needs_year"] - RES * 12},
              "home values 20% lower from year 5": {"value_drop": .2},
              "all together: values down 20%, 10% vacancy, a third leave in year 8, none enter in years 8 and 9, no refinancing":
                  {"value_drop": .2, "vac": .10, "run_on": (8, .33), "no_entry": (8, 9), "refi": False},
              "payments, costs and home values all rise 2.5% a year": {"growth": .025}}
    tests = {c: {k: trust(cash=v, **kw) for k, kw in stress.items()} for c, v in (("at_15_cents", .15), ("at_40_cents", .40))}
    tests["at_7_cents"] = {k: trust(cash=.07, **stress[k]) for k in ("base", "no refinancing", "20% leave a year")}

    gr = highest_rate(growth=.025, refi=False) / 100
    grown = sum(month_credit * 12 * 1.025 ** k for k in range(20))
    growth_value = {"cents": round(100 * gr), "credits": round(grown), "cash_then": round(grown * gr), "cash_in_todays_dollars": round(grown * gr / 1.025 ** 20)}

    C = cities(); by = {c["name"]: c for c in C}
    cle = by["Cleveland city, Ohio"]
    def fund_15(c, k):
        b = c[k]; need = b["payment"] * CREDIT * .15 - b["left_over"]
        return {"a_month": round(need), "a_year": round(need * 12)}
    def compare(c, payment):
        out = {}
        for who, rent in (("three_bedroom_median", c["rent_3br"]), ("moved_2023_or_later", c["rent_moved_2023_on"]), ("moved_2010_2019", c["rent_moved_2010_2019"])):
            out[who] = {"rent": rent, "monthly_difference": round(rent - payment),
                        **{f"{y}_years": {"undiscounted": household(payment, rent, y, .15, 0), "at_3pct": household(payment, rent, y, .15, .03),
                                          "at_7pct": household(payment, rent, y, .15, .07), "no_cash_paid_at_3pct": household(payment, rent, y, 0, .03)} for y in (10, 20)}}
        return out

    # the same public money, four ways, on the shared $125,000 home
    left = NET - DEBT; k10, k20 = 120, 240
    down = .05 * LOAN; clt_loan = LOAN - down; clt_pay = pmt(clt_loan) + RUN + RES
    same_money = {"public_money": round(GRANT), "start_reserve_each_trust_model": round(BUFFER),
        "nonprofit_rental_with_savings": {"payment": round(PAY), "after_10": round(left * k10), "after_20": round(left * k20)},
        "pth_15_cents": {"payment": round(PAY), "after_10": round(month_credit * k10 * .15), "after_20": round(month_credit * k20 * .15)},
        "pth_7_cents": {"payment": round(PAY), "after_10": round(month_credit * k10 * .07), "after_20": round(month_credit * k20 * .07)},
        "shared_equity_owner": {"cash_needed_first": round(down), "payment": round(clt_pay),
            "after_10": round(down + clt_loan - bal(clt_loan, k10)), "after_20": round(down + clt_loan - bal(clt_loan, k20)),
            "extra_per_10000_of_price_gain_at_25pct": 2500},
        "limited_equity_coop_share_5000_at_2pct": {"after_10": round(5000 * 1.02 ** 10), "after_20": round(5000 * 1.02 ** 20), "payment": round(PAY)}}

    res = {
        "sourced": S, "assumed": A, "shared_budget": {"payment": round(PAY), "credited": round(month_credit), "loan": round(LOAN), "loan_payment": round(DEBT),
            "grant": round(GRANT), "grant_pct": round(100 * GRANT / PRICE), "left_over": round(left), "left_over_year": round(left * 12),
            "start_reserve": round(BUFFER), "start_reserve_50_homes": round(BUFFER * 50), "public_money_with_start_reserve": round(GRANT + BUFFER),
            "surplus_cents_per_credit": round(cash_cents, 1), "credits_10_20": [round(month_credit * k10), round(month_credit * k20)],
            "value_10_at_7_15_40": [round(month_credit * k10 * c) for c in (.07, .15, .40)], "value_20_at_7_15_40": [round(month_credit * k20 * c) for c in (.07, .15, .40)]},
        "credits": {"per_month": [lo, hi], "per_year": [lo * 12, hi * 12], "twenty_years": credits,
                    "cash_at_7": [round(c * .07) for c in credits], "cash_at_15": [round(c * .15) for c in credits], "cash_at_40_old": [round(c * .4) for c in credits],
                    "tenure_bonus_multiplier": bonus, "twenty_years_with_tenure_bonus": [c * bonus for c in credits],
                    "bonus_cents_per_credit_if_money_unchanged": round(15 / bonus, 1)},
        "seventy_thousand": {"payment_at_40_cents": round(70000 / .40 / m / .75), "payment_at_15_cents": round(70000 / .15 / m / .75)},
        "old_draft_example": {"payment_1121_75pct_20y_at_40": round(1121 * .75 * 240 * .4)},
        "trust_model": {"highest_rate_paid_within_a_year": {"base": highest_rate(), "no_refinancing": highest_rate(refi=False),
                            "no_refinancing_5pct_exits": highest_rate(refi=False, exits=.05), "no_refinancing_20pct_exits": highest_rate(refi=False, exits=.20), "no_waiting_period_no_refinancing": highest_rate(refi=False, wait=0),
                            "growth_2.5pct": highest_rate(growth=.025), "growth_2.5pct_no_refinancing": highest_rate(growth=.025, refi=False),
                            "growth_2.5pct_no_refinancing_costs_10pct_higher": highest_rate(growth=.025, refi=False, run=1.1),
                            "growth_2.5pct_no_refinancing_10pct_vacancy": highest_rate(growth=.025, refi=False, vac=.10)},
                        "growth_case_20_years": growth_value, **tests},
        "left_before_five_years_pct": {"10pct_exits": round(100 * (1 - .9 ** 5)), "at_renter_mobility": round(100 * (1 - (1 - S["renters_moved_last_year_pct"] / 100) ** 5))},
        "pilot_market": {"cleveland": cle, "household_at_30pct_of_income": compare(cle, cle["at_30pct_of_income"]["payment"]),
                         "household_at_90pct_of_3br_rent": compare(cle, .9 * cle["rent_3br"]),
                         "price_rank": [c["name"] for c in C].index(cle["name"]) + 1,
                         "10th_50th_90th_by_price": [C[9], C[49], C[89]],
                         "cities": len(C), "payment_below_3br_rent": sum(c["at_30pct_of_income"]["payment"] < c["rent_3br"] for c in C),
                         "payment_covers_running_costs": sum(c["at_30pct_of_income"]["net_for_loan"] > 0 for c in C),
                         "payment_below_long_tenants_rent": sum(c["at_30pct_of_income"]["payment"] < c["rent_moved_2010_2019"] for c in C)},
        "extra_support_to_fund_15_cents": {k: fund_15(cle, k) for k in ("at_30pct_of_income", "at_3br_rent")},
        "national_local_style_budget": round(703 + ASSUMED["routine_repairs_month"] + ASSUMED["management_month"] + S["capital_needs_year"] / 12),
        "national_median_1406": [{"payment": p, "rent_less": round((1406 - p) * m), "cash_at_15": round(p * s * m * .15), "gain": round((1406 - p) * m + p * s * m * .15)}
                                 for p, s in zip(A["payment"], A["credit_share"])],
        "pilot_detectable_gap_points": {str(n): round(100 * 2.8 * (2 * .8 * .2 / n) ** .5) for n in (50, 100, 400)},
        "start_reserve_40_60_homes": [round(BUFFER * n) for n in (40, 60)],
        "hardship_draw_example": {"credits": 90000, "quarter": 22500, "cash_at_15": 3375},
        "same_public_money": same_money,
        "votes_after_20_years": votes(), "pathways": pathways(),
        "rollout": {"examples_total_at_70000": [70000 * n for n in (200e3, 400e3)],
                    "gross_homes_billion": [PRICE * n / 1e9 for n in (200e3, 400e3)],
                    "resident_claims_year_10_at_15_cents_billion": [round(month_credit * k10 * .15 * n / 1e9, 1) for n in (200e3, 400e3)],
                    "loans_billion": [round(LOAN * n / 1e9, 1) for n in (200e3, 400e3)], "grants_and_reserves_billion": [round((GRANT + BUFFER) * n / 1e9, 1) for n in (200e3, 400e3)],
                    "pct_of_rented_homes": [round(100 * n / S["rented_homes"], 1) for n in (200e3, 400e3)],
                    "market_implied_by_8_12pct": [round(200e3 / .08), round(400e3 / .12)], "market_implied_by_2_3pct": [round(25e3 / .02), round(50e3 / .03)],
                    "growth_pct_year_3_to_7": [round(100 * (25 ** .25 - 1))], "growth_pct_year_7_to_12": [round(100 * (8 ** .2 - 1))],
                    "seed_per_household": [5e6 / 100, 10e6 / 100]},
    }
    text = json.dumps(res, indent=1) + "\n"
    if "--check" in sys.argv:
        ok = OUT.exists() and OUT.read_text() == text
        print("up to date" if ok else "OUT OF DATE"); sys.exit(0 if ok else 1)
    OUT.write_text(text)

if __name__ == "__main__":
    main()
