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
import real_estate_ledger as L

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "real-estate-transformation.json"
SHARED = json.loads((ROOT / "data" / "pay-in-model.json").read_text())
CITIES = ROOT / "data" / "pay-in" / "acs-2025-large-cities.csv"     # Census ACS 2025 1-year, B25077, B25064, B25119
RENTS = ROOT / "data" / "pay-in" / "acs-2025-matched-rents.csv"     # Census ACS 2025 1-year, B25031, B25113, B25088

SOURCED = {
    "rented_homes": 44_600_000,             # Census, ACS 2019-2023 5-year release
    "cleveland_median_sale_price": 145_000,  # Redfin, Cleveland housing market page, three months to Nov 2026 ($144,895), all home types
    "cleveland_vacant_for_sale": 1452,      # Census ACS 2025 1-year, B25004 (margin of error 704)
    "cleveland_lower_quartile_value": 77_000, # Census ACS 2025 1-year, B25076
    "rhfs_operating_cost_one_unit_year": 8670, # Census, Rental Housing Finance Survey 2024 infographic, 2023 mean (margin 1,109)
    "capital_needs_year": 3155,             # Abt Associates for HUD, Capital Needs in the Public Housing Program (2010), opened; 2010 dollars
    "renters_moved_last_year_pct": 21.1,    # Census ACS 2025 1-year, B07013: people in rented homes not in the same house a year ago
}
ASSUMED = {
    "payment": [800, 1400], "credit_share": [0.70, 0.80], "months": 240,
    "exit_rate": 0.10, "wait_years": 5, "payout_cap_share_of_fund": 0.5, "buffer_months": 18, "homes": 50,
    "cash_per_credit": 0.15, "old_cash_per_credit": 0.40, "discount": [0.03, 0.07],
    "renter_net_worth": 10_400, "routine_repairs_month": 75, "management_month": 100,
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

SH = dict(price=PRICE, payment=PAY, credit=CREDIT, run=RUN, repairs=RES, vac=VAC, rate=RATE, cover=COVER)     # the first money rules: still used by portability_sim.py and trust_risk_sim.py
# The baseline charter's money rules since Jan 2, 2027 (Sections 2.4 and 4.10): of 18 months of costs raised, 9 cut the loan, 3 start the repair fund and 6 are the operating reserve.
LATE_15 = (0.042, 39)       # 15 cents, no aid, level prices, no downturns: share of vested leavers late, median delay in months (research-update audits/s174/results.json, row "1|C9|level|calm|15c")
REAL = .02                                                          # assumed interest on the trust's funds and on savings, above inflation (above income growth in the growth cases)
RULES = dict(paydown_months=9, repair_months=3, fund_rate=REAL, target_grows=True)
MONTH = RUN + RES + DEBT; PAYDOWN = 9 * MONTH; KEPT = 9 * MONTH; NEWLOAN = LOAN - PAYDOWN; NEWDEBT = pmt(NEWLOAN); EARNED = KEPT * REAL / 12
LEFT = NET - NEWDEBT                                                # cash left from payments each month; EARNED comes on top
def honest_surplus():
    """Monthly surplus with interest when big repairs are budgeted in full."""
    r = SOURCED["capital_needs_year"] / 12; loan, net = size(PRICE, PAY, res=r); m = RUN + r + pmt(loan)
    return net - pmt(loan - 9 * m) + 9 * m * REAL / 12
def charter(**kw):
    """One run under the baseline charter. loan= is the loan before the paydown."""
    k = {**SH, **RULES, **kw}
    if kw.get("grow_pay") and "fund_rate" not in kw: k["fund_rate"] = (1 + kw["grow_pay"]) * (1 + REAL) - 1
    return L.run(**k)

def best_rate(first=False, **kw):
    """Highest whole-cent value at which every leaver is paid within 12 months for 30 years, with no cut and the reserve intact."""
    b = 0
    for c in range(1, 61):
        r = (L.run if first else charter)(**{**(SH if first else {}), **kw, "cents": c / 100})
        if r["breach"] or r["cut"] > 0 or r["lowest_value"] < c - .01 or r["reserve_gone"]: break
        b = c
    return b

def brief(r):
    return {"paid_within_12_months_pct": r["within_12_months_pct"], "longest_wait_years": r["worst_wait"], "target_missed": r["breach"], "unpaid_at_year_30": round(r["arrears_end"]),
            "claims_cut": round(r["cut"]), "lowest_published_cents": round(r["lowest_value"], 1), "lowest_reserve": round(r["lowest_reserve"]), "reserve_gone_year": r["reserve_gone"],
            "leavers_with_nothing_pct": r["nothing_pct"], "average_cash_per_leaver": round(r["paid_total"] / r["leavers"]),
            "coverage_years_5_10_20_30": [None if r["rows"][k - 1]["coverage_12_months"] is None else round(r["rows"][k - 1]["coverage_12_months"], 2) for k in (5, 10, 20, 30)]}

def bisect(ok, lo, hi, n=22):
    """Smallest x in [lo, hi] with ok(x); ok must turn from False to True."""
    if not ok(hi): return None
    for _ in range(n):
        m = (lo + hi) / 2
        if ok(m): hi = m
        else: lo = m
    return hi

def pv(amounts, r): return sum(a / (1 + r) ** (k + 1) for k, a in enumerate(amounts))

def annuity(months, r):
    i = r / 12
    return months if r == 0 else (1 - (1 + i) ** -months) / i

def household(payment, rent, years, cash, r, delay=0, extra_year=0):
    """Gain against renting: rent not paid, plus cash on leaving, in today's money at discount rate r."""
    m = years * 12
    saved = (rent - payment) * annuity(m, r)
    out = payment * CREDIT * m * cash / (1 + r) ** (years + delay)
    return {"saved_on_rent": round(saved), "cash_on_leaving": round(out), "gain": round(saved + out)}

def outcomes(r):
    """Late payment and reduced payment kept apart. Claims made in the last year are left out of the 12-month shares."""
    H = [h for h in r["households"] if h["year"] < 30]; asked = sum(h["asked"] for h in H); n = sum(h["homes"] for h in H)
    allpaid = sum(k for _, k in r["waits"]); total = sum(h["asked"] for h in r["households"])
    share = lambda test: round(100 * sum(k for w, k in r["waits"] if test(w)) / total)
    return {"leavers_with_no_vested_claim_pct": r["nothing_pct"], "vested_leavers_paid_in_full_in_12_months_pct": round(100 * sum(h["homes"] * h["in_full"] / h["asked"] for h in H) / n),
            "claim_dollars_paid_in_12_months_pct": round(100 * sum(h["in_time"] for h in H) / asked), "claim_dollars_paid_in_1_to_3_years_pct": share(lambda w: 1 < w <= 3), "claim_dollars_paid_later_pct": share(lambda w: w > 3),
            "claim_dollars_cut_pct": round(100 * r["cut"] / total), "claim_dollars_unpaid_at_year_30_pct": round(100 * r["arrears_end"] / total), "years_of_leavers_with_a_cut": sum(h["cut"] > .005 * h["asked"] for h in r["households"])}

def pilot(savings):
    """Sample sizes. 80% power, two-sided 5%; 80% of households stay two years; 15% lost to follow-up; 10% leave a year."""
    z = 2.8; p = .8; lost = .15; m = 50 * (1 - lost); deff = 1 + (m - 1) * .02
    def need(gap, take=1.0, cluster=1.0): return round(2 * z * z * p * (1 - p) / (gap * take) ** 2 * cluster / (1 - lost))
    out = {"per_group": {f"{g}_points": {"terms_drawn_after_moving_in": need(g / 100), "offer_of_a_home_80pct_accept": need(g / 100, .8), "whole_trusts_drawn": need(g / 100, 1, deff), "trusts_per_group_if_whole_trusts": -(-need(g / 100, 1, deff) // 50)} for g in (5, 10, 15)}}
    yearly = PAY * CREDIT * 12
    def cash(rate, wait, T=7):   # cash received by year T per household assigned, by year of leaving
        pts = [(.1 * .9 ** (t - 1), (yearly * t * rate if wait else yearly * rate * ((1 + REAL) ** t - 1) / REAL) if t >= wait else 0) for t in range(1, T + 1)] + [(.9 ** T, 0)]
        mean = sum(a * b for a, b in pts); return mean, sum(a * (b - mean) ** 2 for a, b in pts)
    (a, va), (b, vb) = cash(.15, 5), cash(savings, 0)
    out["cash_received_by_year_7_per_assigned_household"] = {"pth_15": round(a), "savings_same_cost": round(b), "sd": [round(va ** .5), round(vb ** .5)], "per_group_to_detect_the_gap": round(z * z * (va + vb) / (a - b) ** 2 / (1 - lost)),
        "per_group_to_detect_500": round(z * z * (va + vb) / 500 ** 2 / (1 - lost))}
    out["left_by_year_2_pct"] = round(100 * (1 - .9 ** 2)); out["left_in_years_5_to_7_pct"] = round(100 * (.9 ** 4 - .9 ** 7))
    return out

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

def cleveland(c):
    """Recurring aid a month per home so that the lender's 1.15 test holds and leavers are paid within 12 months with no refinancing."""
    run0 = c["owner_cost_no_mortgage"] + ASSUMED["routine_repairs_month"] + ASSUMED["management_month"]; full = SOURCED["capital_needs_year"] / 12
    def need(payment, grant, cents, price=c["price"], repairs=full):
        loan = price * (1 - grant); cut = min(loan, 9 * (run0 + repairs + (pmt(loan) if loan else 0))); debt = pmt(loan - cut) if loan > cut else 0
        net = payment * (1 - VAC) - run0 - repairs; lender = COVER * debt - net
        ok = lambda a: not (lambda r: r["breach"] or r["reserve_gone"])(charter(**{"price": price, "payment": payment, "run": run0, "repairs": repairs, "loan": loan, "cents": cents, "refi_years": (), "aid": a, "write_down": False}))
        a = max(0, lender); return round(a if ok(a) else bisect(ok, a, a + 600))
    base = c["renter_income"] * .3 / 12
    grid = lambda f: {str(g): {str(round(100 * v)): f(g, v) for v in (0.0001, .07, .15)} for g in (1.0, .75, .5)}
    reserve = (run0 + full) * 9                                   # no loan to cut, so the other nine months are not raised
    a15 = need(base, 1.0, .15); each = c["price"] + reserve + pv([a15 * 12] * 30, .03)
    sale = SOURCED["cleveland_median_sale_price"] + each - c["price"]
    return {"at_recent_sale_price": {"public_money_per_home_with_aid": round(sale), "homes_per_10_million": int(10e6 // sale), "homes_per_10_million_with_25000_rehab": int(10e6 // (sale + 25_000)),
                                     "above_census_value_pct": round(100 * (SOURCED["cleveland_median_sale_price"] / c["price"] - 1))},
            "public_money_per_home_with_aid": round(each), "homes_per_10_million_with_aid": int(10e6 // each), "homes_per_10_million_with_aid_and_25000_rehab": int(10e6 // (each + 25_000)),
            "payment": round(base), "running": round(run0), "repairs": round(full), "by_grant_and_cents": grid(lambda g, v: need(base, g, v)), "at_90pct_of_3br_rent": grid(lambda g, v: need(.9 * c["rent_3br"], g, v)),
            "by_income_full_grant": {str(s): {"income": round(c["renter_income"] * s), "payment": round(base * s), **{str(round(100 * v)): need(base * s, 1.0, v) for v in (0.0001, .07, .15)}} for s in (.5, .8, 1.0, 1.25)},
            "by_repairs_full_grant_15": {str(r): need(base, 1.0, .15, repairs=r) for r in (40, 150, round(full))},
            "by_price_grant_75_15": {str(p): need(base, .75, .15, price=p) for p in (77_000, 122_600, 145_000)},
            "pv_30_years_of_100_a_month_at_3pct": round(pv([1200] * 30, .03)), "opening_reserve": round(reserve), "homes_per_10_million_full_grant": int(10e6 // (c["price"] + reserve)),
            "vacant_homes_for_sale": SOURCED["cleveland_vacant_for_sale"], "lower_quartile_value": SOURCED["cleveland_lower_quartile_value"]}

def same_subsidy(c):
    """$10 million of public money for Cleveland renters, 30 years at a 3% discount rate. Rent help pays the gap to the rent of households that moved in 2023 or later."""
    run0 = c["owner_cost_no_mortgage"] + ASSUMED["routine_repairs_month"] + ASSUMED["management_month"]; full = SOURCED["capital_needs_year"] / 12
    ann = pv([12] * 30, .03); reserve = (run0 + full) * 9; out = {}
    for name, s in (("median", 1.0), ("half", .5)):
        pay = c["renter_income"] * .3 / 12 * s; rent = c["rent_moved_2023_on"]
        def ok(a, cents): r = charter(**{"price": c["price"], "payment": pay, "run": run0, "repairs": full, "loan": 0, "cents": cents, "refi_years": (), "aid": a, "write_down": False}); return not (r["breach"] or r["reserve_gone"])
        aid = lambda cents: 0 if ok(0, cents) else bisect(lambda a: ok(a, cents), 0, 900)
        def row(cost, years, left): return {"public_money_per_home": round(cost), "homes_or_households": int(10e6 // cost), "household_years": round(10e6 / cost * years), "cost_per_household_year": round(cost / (years / 30 * ann / 12)), "cost_net_of_home": round((cost - left / 1.03 ** 30) / (years / 30 * ann / 12))}
        pth = c["price"] + reserve + aid(.15) * ann; gap = max(0, rent - pay); gap3 = max(0, c["rent_3br"] - pay)
        out[name] = {"payment": round(pay), "gap_to_recent_rent": round(gap), "gap_to_three_bedroom_rent": round(gap3), "home_at_restricted_value": round(max(0, pay * (1 - VAC) - run0 - full) * 12 / .072), "pth_15": row(pth, 28.5, c["price"] + reserve), "rental_trust_no_credits": row(c["price"] + reserve + aid(.0001) * ann, 28.5, c["price"] + reserve),
                     "rent_help": row(gap * 1.1 * ann, 30, 0), "rent_help_three_bedroom": row(gap3 * 1.1 * ann, 30, 0),
                     "rent_help_rents_rise_1pct_faster": row(1.1 * pv([12 * (rent * 1.01 ** k - pay) for k in range(30)], .03), 30, 0), "rent_help_and_100_saved": row((gap * 1.1 + 100) * ann, 30, 0),
                     "repair_grant_and_rent_cap": row(25_000 * (1 + 1 / 1.03 ** 15) + (0 if s == 1 else (c["renter_income"] * .3 / 12 - pay) * 1.1 * ann), 30, 0)}
    return out

def main():
    A, S = ASSUMED, SOURCED
    m = A["months"]
    lo, hi = A["payment"][0] * A["credit_share"][0], A["payment"][1] * A["credit_share"][1]
    credits = [lo * m, hi * m]
    bonus = (5 * 1 + 5 * 1.5 + 10 * 2) / 20
    month_credit = PAY * CREDIT
    cash_cents = (LEFT + EARNED) / (month_credit * (1 - VAC)) * 100   # credits are recorded on payments received

    run = lambda **kw: charter(**{"refi_years": (), **kw})     # the baseline charter does not refinance
    REFI = dict(refi_years=(10, 20)); saved = lambda y: ((1 + REAL) ** y - 1) / REAL    # years of deposits, with interest
    mild = {y: dict(income=.9, vac=.10, exits=.15) for y in (6, 7, 8)}
    severe = {y: dict(income=.8, vac=.12, exits=.20, no_entry=y in (6, 7)) for y in (6, 7, 8, 9)}
    full = S["capital_needs_year"] / 12
    stress = {"base": {}, "funds earn nothing above inflation": dict(fund_rate=0.0), "refinancing in years 10 and 20": REFI, "the same, lender values the home at a 9% return": dict(cap_rate=.09, **REFI),
              "20% leave a year": dict(exits=.20), "21% leave a year in the first three years, then 8%": dict(early_exits=.21, exits=.08),
              "a third leave at once in year 8": dict(shocks={8: dict(wave=1 / 3)}), "5% of households draw hardship cash each year": dict(hardship=.05),
              "vacancy and missed payments 10%": dict(vac=.10), "running costs 10% higher": dict(extra_cost=RUN * .1),
              "repairs budgeted at $263 a month from the start": dict(repairs=full),
              "repairs cost $263 a month, budgeted at $40": dict(extra_cost=full - RES),
              "linked downturn: incomes -10%, vacancy 10%, 15% leave in years 6-8": dict(shocks=mild),
              "deep downturn: incomes -20%, vacancy 12%, 20% leave in years 6-9, none enter in years 6-7": dict(shocks=severe),
              "payments and costs rise 2.5% a year": dict(grow_pay=.025, grow_cost=.025, grow_price=.025), "payments rise 1.5%, costs 2.5%": dict(grow_pay=.015, grow_cost=.025, grow_price=.015),
              "payments rise 2.5%, costs 3.5%": dict(grow_pay=.025, grow_cost=.035, grow_price=.025)}
    tests = {n: {k: brief(run(cents=v, **kw)) for k, kw in stress.items()} for n, v in (("at_15_cents", .15), ("at_7_cents", .07), ("at_40_cents", .40))}
    honest = {k: {"repairs": full, **kw} for k, kw in stress.items() if "repairs" not in k}      # the same tests with big repairs budgeted in full
    tests["at_15_cents_repairs_263"] = {k: brief(run(cents=.15, **kw)) for k, kw in honest.items()}; tests["at_7_cents_repairs_263"] = {k: brief(run(cents=.07, **kw)) for k, kw in honest.items()}

    # reverse stress test: the yearly cash shortfall the trust can carry before the 12-month target is missed
    def room(cents, **kw):
        x = bisect(lambda gain: not (lambda r: r["breach"] or r["reserve_gone"] or r["cut"] > 0)(run(cents=cents, extra_cost=-gain, **kw)), -400, 400)
        return None if x is None else round(-x)
    reverse = {f"{round(100 * c)} cents, {'refinancing' if rf else 'no refinancing'}": {w: room(c, refi_years=(10, 20) if rf else (), **({"shocks": {8: dict(wave=v)}} if v else {}))
               for w, v in (("no wave", 0), ("15% extra leave in year 8", .15), ("a third leave in year 8", 1 / 3))} for c in (.07, .15) for rf in (True, False)}
    reverse["15 cents, no refinancing, repairs $263"] = {"no wave": room(.15, repairs=full)}; reverse["7 cents, no refinancing, repairs $263"] = {"no wave": room(.07, repairs=full)}
    rates = {"refinancing": best_rate(), "no_refinancing": best_rate(refi_years=()), "no_refinancing_no_wait": best_rate(refi_years=(), wait=0), "no_refinancing_two_year_wait": best_rate(refi_years=(), wait=2),
             "no_refinancing_3_cents_protected": best_rate(refi_years=(), protected=.03, savings_rate=REAL), "no_refinancing_5_cents_protected": best_rate(refi_years=(), protected=.05, savings_rate=REAL),
             "full_repairs_refinancing": best_rate(repairs=full), "full_repairs_no_refinancing": best_rate(repairs=full, refi_years=()),
             "growth_2.5pct_no_refinancing": best_rate(grow_pay=.025, grow_cost=.025, grow_price=.025, refi_years=()), "growth_2.5pct_costs_3.5pct_no_refinancing": best_rate(grow_pay=.025, grow_cost=.035, grow_price=.025, refi_years=()),
             "growth_2.5pct_costs_10pct_higher_no_refinancing": best_rate(grow_pay=.025, grow_cost=.025, grow_price=.025, refi_years=(), extra_cost=RUN * .1),
             "no_refinancing_no_interest": best_rate(refi_years=(), fund_rate=0.0), "full_repairs_no_refinancing_no_interest": best_rate(repairs=full, refi_years=(), fund_rate=0.0),
             "first_rules": {"refinancing": best_rate(True), "no_refinancing": best_rate(True, refi_years=()), "full_repairs_no_refinancing": best_rate(True, repairs=full, refi_years=())}}

    # the published ledger, per home
    ledger = run(cents=.15)
    keys = [k for k in ledger["rows"][0] if k != "coverage_12_months"]
    text = "\n".join([",".join(keys)] + [",".join(str(round(r[k], 1)) for k in keys) for r in ledger["rows"]]) + "\n"
    path = ROOT / "data" / "real-estate-ledger.csv"
    if "--check" in sys.argv:
        if path.read_text() != text: sys.exit("out of date: data/real-estate-ledger.csv")
    else: path.write_text(text)
    pick = lambda r: {str(y): {k: (None if v is None else round(v, 2 if k.startswith("cov") else 0)) for k, v in r["rows"][y - 1].items()} for y in (1, 5, 10, 20, 30)}

    # what a household leaves with, by time in the home and rule (payment never missed)
    yearly = PAY * CREDIT * 12
    def leaves(years, cents, wait, protected=0): return round(yearly * (saved(years) * protected + years * (max(0, cents - protected) if years >= wait else 0)))   # protected money earns interest
    vest = {n: {"cents": c, **{f"year_{y}": leaves(y, c / 100, w, p) for y in (2, 4, 6, 10, 20)}} for n, c, w, p in (
        ("five-year wait", rates["no_refinancing"], 5, 0), ("two-year wait", rates["no_refinancing_two_year_wait"], 2, 0), ("no wait", rates["no_refinancing_no_wait"], 0, 0),
        ("3 cents protected, five-year wait for the rest", rates["no_refinancing_3_cents_protected"], 5, .03))}
    residents = {"A_leaves_after_4_years": {"credits": round(4 * yearly), "recorded_at_15": leaves(4, .15, 0), "cash_under_baseline": 0, "cash_with_3_cents_protected": leaves(4, .03, 0, .03), "if_move_was_involuntary": leaves(4, .15, 0)},
                 "B_moves_trust_after_6_years": {"credits": round(6 * yearly), "claim_at_15": leaves(6, .15, 5), "after_value_falls_to_12": leaves(6, .12, 5)}}
    by_income = {str(i): {"payment": round(i * .3 / 12), "claim_after_10_years_at_15": round(i * .3 * CREDIT * 10 * .15)} for i in (35_000, 57_048, 80_000)}

    # equal total public cost, 30 years, 3% discount rate. Protected savings sit in residents' own accounts, already paid for out of the surplus,
    # so they are not taken off what the public keeps. Until Jan 2, 2027 they were, which charged the rental for its savings twice.
    surplus_rate = (LEFT + EARNED) / (month_credit * (1 - VAC))
    aid15 = bisect(lambda a: not (lambda r: r["breach"] or r["cut"] > 0)(run(cents=.15, refi_years=(), aid=a, loan=LOAN)), 0, 300)
    def option(r, aid=0):
        e = r["rows"][-1]; kept = PRICE + e["operating_reserve"] + e["payout_fund"] + e["repair_reserve"] - e["loan"] - e["current_vested_claims"] - e["current_unvested_claims"] - e["queued_claims"]
        put_in = GRANT + r["raised"] + pv([aid * 12] * 30, .03); net = put_in - kept / 1.03 ** 30
        return {"public_money_put_in": round(put_in), "kept_at_year_30": round(kept), "net_cost_per_household_year": round(net / (30 * (1 - VAC))), "average_cash_per_leaver": round(r["paid_total"] / r["leavers"]),
                "leavers_with_nothing_pct": r["nothing_pct"], "paid_within_12_months_pct": r["within_12_months_pct"] if r["within_12_months_pct"] is not None else 100}
    sav = lambda a: run(cents=surplus_rate + a / (month_credit * (1 - VAC)), protected=surplus_rate + a / (month_credit * (1 - VAC)), wait=0, refi_years=(), aid=a, loan=LOAN, savings_rate=REAL)
    equal = {"rental_surplus_saved": option(sav(0)), "pth_7_cents": option(run(cents=.07, refi_years=())), "pth_15_cents_refinancing": option(run(cents=.15, **REFI)),
             "pth_15_cents": {"aid_a_month": round(aid15), **option(run(cents=.15, refi_years=(), aid=aid15, loan=LOAN), aid15)}, "rental_saved_same_aid": {"aid_a_month": round(aid15), **option(sav(aid15), aid15)},
             "rental_saved_same_net_cost_as_15": None, "surplus_cents": round(100 * surplus_rate, 1), "voucher_cost_per_household_year": SHARED["voucher"]["cost_per_household_year"]}

    target = equal["pth_15_cents"]["net_cost_per_household_year"]
    same = bisect(lambda a: option(sav(a), a)["net_cost_per_household_year"] >= target, -150, 200)
    equal["rental_saved_same_net_cost_as_15"] = {"aid_a_month": round(same), **option(sav(same), same)}

    savings_rate = surplus_rate + same / (month_credit * (1 - VAC))
    equal["same_cost_by_years_stayed"] = {"rental_cents_from_day_one": round(100 * savings_rate, 1), **{f"rental_{y}": leaves(y, savings_rate, 0, savings_rate) for y in (2, 4, 6, 10, 20)}, **{f"pth_15_{y}": leaves(y, .15, 5) for y in (2, 4, 6, 10, 20)}}

    # the same comparison under other values, discount rates and savings terms; aid and cents are held as above
    def cost(r, aid, home, d, years_d):
        e = r["rows"][-1]; kept = home + e["operating_reserve"] + e["payout_fund"] + e["repair_reserve"] - e["loan"] - e["current_vested_claims"] - e["current_unvested_claims"] - e["queued_claims"]
        net = GRANT + r["raised"] + pv([aid * 12] * 30, d) - kept / (1 + d) ** 30
        return net / (pv([1 - VAC] * 30, years_d) if years_d else 30 * (1 - VAC))
    P15 = run(cents=.15, refi_years=(), aid=aid15, loan=LOAN); avg = lambda r: r["paid_total"] / r["leavers"]
    def match(home, d, years_d, interest=REAL, admin=0.0, fund=REAL):
        """Rental with savings at the same net cost as PTH at 15 cents with aid, both on these terms."""
        p15 = run(cents=.15, refi_years=(), aid=aid15, loan=LOAN, fund_rate=fund)
        goal = cost(p15, aid15, home, d, years_d)
        def at(a):
            s = (LEFT + KEPT * fund / 12 + a - admin) / (month_credit * (1 - VAC))
            return run(cents=s, protected=s, wait=0, refi_years=(), aid=a, loan=LOAN, savings_rate=interest, savings_admin=admin, fund_rate=fund)
        a = bisect(lambda x: cost(at(x), x, home, d, years_d) >= goal, -150, 400); r = at(a)
        return {"net_cost_per_household_year": round(goal), "rental_aid_a_month": round(a), "pth_cash_per_leaver": round(avg(p15)), "rental_cash_per_leaver": round(avg(r)), "pth_advantage_pct": round(100 * (avg(p15) / avg(r) - 1))}
    rv = NET * 12 / .072
    sens = {"as published": match(rv, .03, .03), "home kept at full price": match(PRICE, .03, .03), "home kept counted as nothing": match(0, .03, .03), "years not discounted, home at full price (drafts before Jan 2, 2027)": match(PRICE, .03, 0),
            **{f"{n}, {round(100 * d)}% discount, years discounted too": match(h, d, d) for h, n in ((PRICE, "market value"), (rv, "restricted value")) for d in (.0, .03, .05, .07)},
            "savings earn nothing, the trust's funds 2%": match(rv, .03, .03, 0.0), "savings earn 1%, the trust's funds 2%": match(rv, .03, .03, .01), "savings and the trust's funds both earn 1%": match(rv, .03, .03, .01, 0, .01),
            "savings and the trust's funds both earn nothing": match(rv, .03, .03, 0.0, 0, 0.0), "$10 a month to run the savings accounts": match(rv, .03, .03, REAL, 10)}
    equal["pth_15_outcomes"] = outcomes(P15); equal["sensitivity"] = sens; equal["restricted_value_used"] = round(rv)
    equal["advantage_range_pct"] = [min(v["pth_advantage_pct"] for v in sens.values()), max(v["pth_advantage_pct"] for v in sens.values())]
    equal["advantage_gone_if_savings_earn_pct"] = round(100 * bisect(lambda i: match(PRICE, .03, 0, i)["pth_advantage_pct"] <= 0, 0, .10, 12), 1)

    # one cost measure for the main table: home kept at restricted value, costs and occupied years both discounted at 3%; gross outlay beside it
    ann30 = pv([1 - VAC] * 30, .03)
    for k, r, a in (("rental_surplus_saved", sav(0), 0), ("pth_7_cents", run(cents=.07, refi_years=()), 0), ("pth_15_cents_refinancing", run(cents=.15, **REFI), 0), ("pth_15_cents", P15, aid15), ("rental_saved_same_net_cost_as_15", sav(same), same)):
        equal[k]["cost_per_household_year_restricted_discounted"] = round(cost(r, a, rv, .03, .03)); equal[k]["gross_outlay_per_household_year_discounted"] = round((GRANT + r["raised"] + pv([a * 12] * 30, .03)) / ann30)
        equal[k]["kept_at_year_30_restricted"] = round(equal[k]["kept_at_year_30"] - PRICE + rv)
    # extra running cost of the pooled claim (audits, settlement between trusts), met by aid, with the rental's aid raised to match
    def admin(x):
        goal = cost(P15, aid15, rv, .03, .03) + x * pv([12] * 30, .03) / ann30
        a = bisect(lambda q: cost(sav(q), q, rv, .03, .03) >= goal, -150, 400); return {"rental_cash_per_leaver": round(avg(sav(a))), "pth_advantage_pct": round(100 * (avg(P15) / avg(sav(a)) - 1))}
    equal["if_pth_costs_more_to_run_a_month"] = {str(x): admin(x) for x in (5, 10, 25)}
    # the same match when PTH pays out more of what it collects: at 15 cents it keeps a cushion that the public holds only in year 30
    def level(c):
        p = run(cents=c, loan=LOAN); goal = cost(p, 0, rv, .03, .03)
        r = sav(bisect(lambda q: cost(sav(q), q, rv, .03, .03) >= goal, -150, 400))
        return {"pth_cash_per_leaver": round(avg(p)), "rental_cash_per_leaver": round(avg(r)), "pth_advantage_pct": round(100 * (avg(p) / avg(r) - 1)), "pth_payout_fund_year_30": round(p["rows"][-1]["payout_fund"])}
    equal["same_cost_by_cents"] = {str(round(100 * c)): level(c) for c in (.15, .20, .24, .30)}
    # lower running cost in PTH only, kept as lower public cost, at which PTH pays leavers 25% more than the rental at equal public cost
    equal["running_cost_saving_for_25pct_more_a_month"] = round(bisect(lambda x: admin(-x)["pth_advantage_pct"] >= 25, 0, 120))
    # what each promise is worth to a household at move-in: 10% leave each year, cash discounted to move-in, and a risk-adjusted value
    def worth(rate, part, late=0.0, years_late=0, paid=1.0):
        W0, out = ASSUMED["renter_net_worth"], {}
        pts = []
        for t_ in range(1, 61):
            p_ = .1 * .9 ** (t_ - 1); c_ = t_ * yearly * rate * part(t_) * paid
            pts += [(p_ * (1 - late), c_, t_), (p_ * late, c_, t_ + years_late)]
        for d in (.03, .07): out[f"expected_at_{round(100 * d)}pct"] = round(sum(p_ * c_ / (1 + d) ** s for p_, c_, s in pts))
        u = sum(p_ / (W0 + c_ / 1.03 ** s) for p_, c_, s in pts) + (1 - sum(p_ for p_, _, _ in pts)) / W0
        out["risk_adjusted_at_3pct"] = round(1 / u - W0); return out
    cliff, fifth, full_ = (lambda t_: float(t_ >= 5)), (lambda t_: min(1, t_ / 5)), (lambda t_: 1.0)
    # other vesting rules at the same net public cost as 15 cents with a five-year wait
    goal15 = cost(P15, aid15, rv, .03, .03)
    def rule(**kw):
        q = kw.get("protected", 0); w = kw.get("wait", 5); at = lambda c: run(cents=c, aid=aid15, savings_rate=REAL, **kw)
        c = bisect(lambda x: cost(at(x), aid15, rv, .03, .03) >= goal15, q + .001, .30, 30); r = at(c)
        part = lambda y: min(1, y / w) if kw.get("graduated") else float(y >= w)
        return {"cents": round(100 * c, 1), "every_leaver_paid_within_12_months": not (r["breach"] or r["cut"] > 0 or r["reserve_gone"]), "net_cost_per_household_year": round(cost(r, aid15, rv, .03, .03)), "average_cash_per_leaver": round(avg(r)), "leavers_with_nothing_pct": r["nothing_pct"],
                **{f"year_{y}": round(yearly * (q * saved(y) + y * (c - q) * part(y))) for y in (2, 4, 6, 10, 20)}}
    equal["vesting_rules_same_cost"] = {"five-year wait": rule(), "three-year wait": rule(wait=3), "two-year wait": rule(wait=2), "a fifth vests each year": rule(graduated=True), "3 cents protected, rest after five years": rule(protected=.03),
                                       "5 cents protected, rest after five years": rule(protected=.05), "no wait": rule(wait=0)}

    fr = equal["vesting_rules_same_cost"]["a fifth vests each year"]["cents"] / 100; sr = surplus_rate + same / (month_credit * (1 - VAC))
    equal["worth_at_move_in"] = {"rental savings": worth(sr, lambda t_: saved(t_) / t_), "five-year wait, paid on time": worth(.15, cliff), "a fifth a year, paid on time": worth(fr, fifth), "a fifth a year, late as in the monthly test": worth(fr, fifth, LATE_15[0], LATE_15[1] / 12)}

    settle = {k: outcomes(run(cents=v, **kw)) for k, v, kw in [(f"{n} cents: {name}", n / 100, kw) for n in (7, 15) for name, kw in stress.items()] + [(f"{n} cents, repairs $263: {name}", n / 100, kw) for n in (7, 15) for name, kw in honest.items()]}
    order = {k: [run(cents=v, **kw)["within_12_months_pct"], run(cents=v, cut_first=False, **kw)["within_12_months_pct"]] for k, v, kw in [(f"{n} cents: {name}", n / 100, kw) for n in (7, 15) for name, kw in stress.items()]}
    # one pool worked through: assets short of claims by a tenth
    pool = {"eligible_assets": 540_000, "current_credits": 540_000, "leaver": 12_000, "hardship": 3_000, "receiving_trust": 15_000, "older_queue": 30_000}
    claims_ = sum(v for k, v in pool.items() if k != "eligible_assets"); f_ = pool["eligible_assets"] / claims_
    pool.update(total_claims=claims_, share=round(f_, 4), **{k + "_after": round(pool[k] * f_) for k in ("current_credits", "leaver", "hardship", "receiving_trust", "older_queue")}, queue_paid_first_would_leave_current_residents=pool["eligible_assets"] - 60_000,
                current_residents_share_if_queue_first=round((pool["eligible_assets"] - 60_000) / 540_000, 4), credits_opened_if_receiving_value_is_12=round(pool["receiving_trust"] * f_ / .12), credits_opened_if_receiving_value_is_15=round(pool["receiving_trust"] * f_ / .15))

    gr = rates["growth_2.5pct_no_refinancing"] / 100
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
    left = LEFT + EARNED; k10, k20 = 120, 240; grown_ = lambda k: left * ((1 + REAL / 12) ** k - 1) / (REAL / 12)   # savings earn the same interest
    down = .05 * LOAN; clt_loan = LOAN - down; clt_pay = pmt(clt_loan) + RUN + RES
    same_money = {"public_money": round(GRANT), "start_reserve_each_trust_model": round(BUFFER),
        "nonprofit_rental_with_savings": {"payment": round(PAY), "after_10": round(grown_(k10)), "after_20": round(grown_(k20))},
        "pth_15_cents": {"payment": round(PAY), "after_10": round(month_credit * k10 * .15), "after_20": round(month_credit * k20 * .15)},
        "pth_7_cents": {"payment": round(PAY), "after_10": round(month_credit * k10 * .07), "after_20": round(month_credit * k20 * .07)},
        "shared_equity_owner": {"cash_needed_first": round(down), "payment": round(clt_pay),
            "after_10": round(down + clt_loan - bal(clt_loan, k10)), "after_20": round(down + clt_loan - bal(clt_loan, k20)),
            "extra_per_10000_of_price_gain_at_25pct": 2500},
        "limited_equity_coop_share_5000_at_2pct": {"after_10": round(5000 * 1.02 ** 10), "after_20": round(5000 * 1.02 ** 20), "payment": round(PAY)}}

    res = {
        "sourced": S, "assumed": A, "shared_budget": {"payment": round(PAY), "credited": round(month_credit), "loan": round(LOAN), "loan_payment": round(DEBT),
            "loan_after_paydown": round(NEWLOAN), "loan_payment_after_paydown": round(NEWDEBT), "paydown": round(PAYDOWN), "public_money_in_the_home": round(GRANT + PAYDOWN), "public_share_of_price_pct": round(100 * (GRANT + PAYDOWN) / PRICE),
            "operating_reserve": round(6 * MONTH), "opening_repair_fund": round(3 * MONTH), "kept": round(KEPT), "built_by_payments_in_ten_years_cents": round(100 * (NEWLOAN - bal(NEWLOAN, 120) + LEFT * 120) / (PAY * CREDIT * 120), 1), "surplus_cents_repairs_263": round(100 * honest_surplus() / (PAY * CREDIT * (1 - VAC)), 1), "interest_on_funds_month": round(EARNED, 1), "left_from_payments": round(LEFT, 1),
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
        "ledger_at_15_cents": pick(ledger), "ledger_with_refinancing": pick(run(cents=.15, **REFI)), "stress": tests, "reverse_stress_room_a_month": reverse, "highest_rate": rates, "growth_case_20_years": growth_value,
        "vesting": vest, "worked_residents": residents, "settlement_outcomes": settle, "cut_before_or_after_paying_pct_in_12_months": order, "one_pool_example": pool, "pilot": pilot(savings_rate), "same_subsidy_cleveland": same_subsidy(by["Cleveland city, Ohio"]), "by_income": by_income, "equal_public_cost": equal,
        "restricted_value": {"at_7.2pct": round(NET * 12 / .072), "at_8pct": round(NET * 12 / .08), "at_9pct": round(NET * 12 / .09), "sale_to_next_trust_loan_supported": round(LOAN)},
        "cleveland_break_even": cleveland(by["Cleveland city, Ohio"]),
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
        "pilot_detectable_gap_points_adjusted": {str(n): round(100 * 2.8 * (2 * .8 * .2 * (1 + (50 * .85 - 1) * .02) / (n * .85)) ** .5 / .8) for n in (50, 100, 400)},
        "pilot_detectable_gap_points": {str(n): round(100 * 2.8 * (2 * .8 * .2 / n) ** .5) for n in (50, 100, 400)},
        "start_reserve_40_60_homes": [round(BUFFER * n) for n in (40, 60)],
        "hardship_draw_example": {"credits": 90000, "quarter": 22500, "cash_at_15": 3375},
        "same_public_money": same_money,
        "votes_after_20_years": votes(), "pathways": pathways(),
        "rollout": {"examples_total_at_70000": [70000 * n for n in (200e3, 400e3)],
                    "gross_homes_billion": [PRICE * n / 1e9 for n in (200e3, 400e3)],
                    "resident_claims_year_10_at_15_cents_billion": [round(month_credit * k10 * .15 * n / 1e9, 1) for n in (200e3, 400e3)],
                    "loans_billion": [round(NEWLOAN * n / 1e9, 1) for n in (200e3, 400e3)], "grants_and_reserves_billion": [round((GRANT + BUFFER) * n / 1e9, 1) for n in (200e3, 400e3)],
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
