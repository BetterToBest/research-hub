#!/usr/bin/env python3
"""Recompute the figures of us-real-estate-transformation.html from its own inputs (step S25/S137).

Writes data/real-estate-transformation.json. Usage: build_real_estate.py [--check]
All amounts are in constant dollars with no rent growth, price growth or discounting, as in the paper.
SOURCED values name their source; ASSUMED values are the paper's or this script's and are labelled so in the text.
"""
import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "real-estate-transformation.json"

SOURCED = {
    "median_renter_cost_2023": 1406,        # Census, ACS-61 (2025), median monthly housing cost, renters
    "median_owner_no_mortgage_2023": 629,   # Census, ACS-61 (2025), owners without a mortgage
    "apartment_operating_cost_year": 8950,  # Yardi Matrix, Jan 2024; read in a search result, page not opened
    "rented_homes": 44_600_000,             # Census, ACS 2019-2023 5-year release
}
ASSUMED = {
    "payment": [800, 1400], "credit_share": [0.70, 0.80], "months": 240,
    "cash_value_share": 0.40,               # implied by the paper's own cash range ($67,000 / $168,000)
    "original_market_rent": 2000,           # the paper's 2025 companion draft, Section 7.1
    "home_price": 125_000,                  # pth-government-integration.html ($5B for 40,000 homes)
    "loan_rate": 0.06, "loan_months": 360,  # assumed 30-year loan at 6%
    "example_payment": 1000, "example_share": 0.75,
}

def pay(p, r, n):
    i = r / 12
    return p * i / (1 - (1 + i) ** -n)

def balance(p, r, n, k):
    i = r / 12
    return p * (1 + i) ** k - pay(p, r, n) * ((1 + i) ** k - 1) / i

def growth(a, b, years):
    return round(100 * ((b / a) ** (1 / years) - 1))

def main():
    A, S = ASSUMED, SOURCED
    m, cash = A["months"], A["cash_value_share"]
    lo, hi = A["payment"][0] * A["credit_share"][0], A["payment"][1] * A["credit_share"][1]
    credits = [lo * m, hi * m]
    op = S["apartment_operating_cost_year"] / 12
    # tenure bonus read as a multiplier on each year's credits: 1x years 1-5, 1.5x years 6-10, 2x after
    bonus = (5 * 1 + 5 * 1.5 + 10 * 2) / 20

    def versus(rent):
        """20-year position against renting at `rent`: rent not paid plus cash value kept."""
        ends = []
        for p, s in ((A["payment"][0], A["credit_share"][0]), (A["payment"][1], A["credit_share"][1])):
            ends.append({"payment": p, "rent_paid": round(rent * m), "pth_paid": p * m,
                         "paid_less": round((rent - p) * m), "cash_value": round(p * s * m * cash),
                         "better_by": round((rent - p) * m + p * s * m * cash),
                         "cost_cut_pct": round(100 * (1 - p / rent), 1)})
        return ends

    ex = A["example_payment"] * A["example_share"]
    grants = []
    for g in (0, .25, .5, .75, 1):
        loan = A["home_price"] * (1 - g)
        debt = pay(loan, A["loan_rate"], A["loan_months"]) if loan else 0
        left = balance(loan, A["loan_rate"], A["loan_months"], m) if loan else 0
        grants.append({"grant_share": g, "loan_payment": round(debt), "running_cost": round(op),
                       "payment_needed": round(debt + op), "with_629": round(debt + S["median_owner_no_mortgage_2023"]),
                       "trust_equity_year_20": round(A["home_price"] - left),
                       "cash_value_example_year_20": round(ex * m * cash)})
    res = {
        "sourced": S, "assumed": A,
        "credits": {"per_month": [lo, hi], "per_year": [lo * 12, hi * 12], "twenty_years": credits,
                    "cash_value": [c * cash for c in credits], "tenure_bonus_multiplier": bonus,
                    "twenty_years_with_tenure_bonus": [c * bonus for c in credits],
                    "cash_value_with_tenure_bonus": [c * bonus * cash for c in credits],
                    "monthly_payment_for_70000_cash_at_75pct": round(70000 / cash / m / .75),
                    "monthly_payment_range_for_70000_cash": [round(70000 / cash / m / s) for s in (.8, .7)]},
        "rent_380000_per_month": round(380000 / m), "median_rent_20_years": S["median_renter_cost_2023"] * m,
        "versus_renting": {"median_1406": versus(1406), "at_380000": versus(380000 / m), "original_2000": versus(2000)},
        "old_450000": "70,000 + 380,000: leaves out what the PTH household pays",
        "operating_share_per_month": [A["payment"][0] * .2, A["payment"][1] * .3],
        "what_payments_must_cover": grants,
        "reserve_18_months": round(op * 18), "reserve_18_months_40_60_homes": [round(op * 18 * n) for n in (40, 60)],
        "cash_out_one_year": {"credits_year_10": ex * 120, "quarter_of_credits_cash": ex * 120 * .25 * cash,
                              "share_of_households_that_empties_reserve": round(op * 18 / (ex * 120 * .25 * cash), 2)},
        "rollout": {"assets_at_70000": [70000 * n for n in (200e3, 400e3)],
                    "pct_of_rented_homes": [round(100 * n / S["rented_homes"], 1) for n in (200e3, 400e3)],
                    "market_implied_by_8_12pct": [round(200e3 / .08), round(400e3 / .12)],
                    "market_implied_by_2_3pct": [round(25e3 / .02), round(50e3 / .03)],
                    "growth_pct_year_3_to_7": [growth(1e3, 25e3, 4), growth(2e3, 50e3, 4)],
                    "growth_pct_year_7_to_12": [growth(25e3, 200e3, 5), growth(50e3, 400e3, 5)],
                    "homes_cost_billion": [A["home_price"] * n / 1e9 for n in (200e3, 400e3)],
                    "seed_per_household": [5e6 / 100, 10e6 / 100]},
        "released_2000_4000_means_payment_of": [round(1406 - x / 12) for x in (2000, 4000)],
    }
    text = json.dumps(res, indent=1) + "\n"
    if "--check" in sys.argv:
        ok = OUT.exists() and OUT.read_text() == text
        print("up to date" if ok else "OUT OF DATE"); sys.exit(0 if ok else 1)
    OUT.write_text(text)

main()
