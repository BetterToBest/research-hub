#!/usr/bin/env python3
"""Recompute the figures of pth-government-integration.html from its own inputs (step S25).

Writes data/government-integration.json. Usage: build_government_integration.py [--check]
Inputs are the paper's own numbers, except the ones in SOURCED, whose sources are named beside them.
"""
import json, math, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

# NLIHC, FY24 Budget Chart for Selected Federal Housing Programs (Mar 3, 2024), "FY24 Final", $ million.
# The homeless line ($4,051,000,000) and the operating formula line ($5,475,784,000; the chart's 5,501 adds
# $25M of shortfall funds) were checked against Public Law 118-42.
SOURCED = {
    "hud_fy2024_million": {"tenant_based": 32386, "project_based": 16010, "public_housing_operating": 5501,
                           "homeless_grants": 4051},
    "voucher_admin_fees_million": 2771,
    "us_households_2023": 132_200_000,       # Census P60-282, Table A-2
    "mean_household_income_2023": 114_500,   # Census P60-282, Table A-2
    "gini_2023": 0.485,                      # Census P60-282, money income
    "cost_burdened_renters_2022": 22_400_000,  # Harvard JCHS, America's Rental Housing 2024
}
# scenario: (budget $B, households low/high, budget for pay-in homes $B, pay-in households low/high)
SCEN = {"0.25x": (12.5, 150e3, 250e3, 5, 90e3, 150e3), "1x": (50, 500e3, 800e3, 20, 300e3, 300e3),
        "5x": (250, 2.5e6, 4e6, 100, 1.5e6, 1.5e6), "10x": (500, 5e6, 8e6, None, 3e6, 3e6),
        "50x": (2500, 30e6, 50e6, None, None, None)}
UNIT = 5e9 / 40000          # the paper's own price of a pay-in home ($5B for 40,000)
LEVERAGE = 3                # the paper's 3:1 private capital, stated for 0.25x only

def years(target, start, factor):
    return math.log(target / start) / math.log(factor)

def main():
    h = SOURCED["hud_fy2024_million"]; hud = sum(h.values())
    scen = {}
    for k, (b, lo, hi, homes, plo, phi) in SCEN.items():
        r = {"budget_billion": b, "households": [lo, hi],
             "budget_per_household": [round(b * 1e9 / hi), round(b * 1e9 / lo)],
             "share_of_us_households_pct": [round(100 * x / SOURCED["us_households_2023"], 1) for x in (lo, hi)],
             "share_of_cost_burdened_renters_pct": [round(100 * x / SOURCED["cost_burdened_renters_2022"], 1) for x in (lo, hi)],
             # Section 7.2 standalone row: $8,000 a year to the household, $25,000 a year of community assets
             "wealth_per_year_billion_from_7_2": {"households": [lo * 8000 / 1e9, hi * 8000 / 1e9],
                                                  "community": [lo * 25000 / 1e9, hi * 25000 / 1e9],
                                                  "both": [lo * 33000 / 1e9, hi * 33000 / 1e9]}}
        if homes:
            r["pay_in_homes_public_money_only"] = round(homes * 1e9 / UNIT)
            r["pay_in_homes_with_3_to_1"] = round(homes * 1e9 * (1 + LEVERAGE) / UNIT)
            r["pay_in_households_claimed"] = [plo, phi]
        scen[k] = r

    growth = {"passive_rate": round(0.30 * 6000 / 50000, 4), "by_endowment": []}
    for usd, start in ((10e6, 200), (100e6, 2000), (1e9, 20000), (10e9, 200000), (25e9, 500000), (100e9, 2_000_000)):
        growth["by_endowment"].append({"endowment_usd": usd, "start_households": start,
            "doubling_years": round(years(66.3e6, start, 2), 1),
            "passive_years_e_0.036t": round(math.log(69.4e6 / start) / 0.036),
            "growth_25pct_years": round(years(66.3e6, start, 1.25), 1),
            "growth_10pct_years": round(years(66.3e6, start, 1.10), 1)})
    growth["last_doubling"] = {"households_added": 33.15e6, "cost_trillion_at_50000": 33.15e6 * 50000 / 1e12}

    def yearly(initial, ongoing, n, savings, mult):
        """The same investment made every year for n years. Each year's homes are one cohort; a cohort earns
        savings and multiplier evenly (the Section 7.3 total / n a year) from the year it is funded, so the
        n cohorts have n(n+1)/2 cohort-years between them. Ongoing cost: the same per cohort, read two ways."""
        cy = n * (n + 1) / 2
        f = lambda cost, ret: {"cost_billion": round(cost, 1), "return_billion": round(ret, 1), "net_billion": round(ret - cost, 1), "ratio": round(ret / cost, 2)}
        sav, mul = savings / n * cy, mult / n * cy
        low, high = initial * n + ongoing / n * cy, initial * n + ongoing * cy
        return {"cohort_years": cy, "savings_billion": sav, "multiplier_billion": mul,
                "ongoing_as_total": {"with_multiplier": f(low, sav + mul), "savings_only": f(low, sav)},
                "ongoing_every_year": {"with_multiplier": f(high, sav + mul), "savings_only": f(high, sav)}}

    us, burdened = SOURCED["us_households_2023"], SOURCED["cost_burdened_renters_2022"]
    repeated = {k: {"cost_10y_billion": b * 10, "households_5y": [lo * 5, hi * 5], "households_10y": [lo * 10, hi * 10],
                    "share_of_us_10y_pct": [round(1000 * x / us, 1) for x in (lo, hi)],
                    "years_to_equal_cost_burdened_renters": [round(burdened / hi, 1), round(burdened / lo, 1)],
                    "years_to_equal_all_us_households": [round(us / hi, 1), round(us / lo, 1)],
                    "wealth_by_year_billion": {y: [round(y * x * 33000 / 1e9, 2) for x in (lo, hi)] for y in (1, 2, 3, 10)},
                    "wealth_10y_total_billion": [round(55 * x * 33000 / 1e9) for x in (lo, hi)]}
                for k, (b, lo, hi, *_) in SCEN.items()}

    def roi(initial, ongoing, n, savings, mult):
        once, yearly = initial + ongoing, initial + ongoing * n
        f = lambda cost, ret: {"cost_billion": cost, "return_billion": ret, "net_billion": ret - cost, "ratio": round(ret / cost, 2)}
        return {"ongoing_as_total": {"with_multiplier": f(once, savings + mult), "savings_only": f(once, savings)},
                "ongoing_every_year": {"with_multiplier": f(yearly, savings + mult), "savings_only": f(yearly, savings)}}

    income = SOURCED["us_households_2023"] * SOURCED["mean_household_income_2023"]
    transfer = 4e6 * 15000                       # the largest benefit the paper gives, to its largest 5x household count
    s = transfer / (income + transfer)
    out = {
        "sourced_inputs": SOURCED,
        "hud_four_lines_billion": round(hud / 1000, 1),
        "hud_shares_pct": {k: round(100 * v / hud, 1) for k, v in h.items()},
        "voucher_admin_fee_share_pct": round(100 * SOURCED["voucher_admin_fees_million"] / h["tenant_based"], 1),
        "rental_programs_per_household_at_4_7m": round((hud - h["homeless_grants"]) * 1e6 / 4.7e6),
        "paper_average_assistance": round(50e9 / 4.7e6),
        "pay_in_home_price": UNIT, "scenarios": scen, "growth_to_half_of_households": growth,
        "integration_savings": {"sum_pct": 45, "compounded_pct": round(100 * (1 - 0.85 * 0.88 * 0.82), 1),
            "table_7_2": {"initial_cost_cut_pct": 20, "household_wealth_ratio": 1.5, "community_assets_ratio": 1.4,
                          "both_ratio": round(47 / 33, 2), "break_even_cut_pct": 40}},
        "roi_moderate_10y": roi(50, 25, 10, 150, 200), "roi_substantial_20y": roi(250, 100, 20, 650, 800),
        "repeated_every_year": repeated,
        "roi_moderate_10y_repeated": yearly(50, 25, 10, 150, 200), "roi_substantial_20y_repeated": yearly(250, 100, 20, 650, 800),
        "gini_bound": {"transfer_billion": transfer / 1e9, "us_income_trillion": round(income / 1e12, 2),
                       "largest_possible_fall": round(s * (1 + SOURCED["gini_2023"]), 4)},
        "healthcare_5x_billion_at_8000": [2.5e6 * 8000 / 1e9, 4e6 * 8000 / 1e9],
        "healthcare_5x_implied_per_household": [round(50e9 / 4e6), round(75e9 / 2.5e6)],
    }
    text = json.dumps(out, indent=1) + "\n"
    path = ROOT / "data" / "government-integration.json"
    if "--check" in sys.argv:
        sys.exit(0 if path.exists() and path.read_text() == text else 1)
    path.write_text(text); print(text)

main()
