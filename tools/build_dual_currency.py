#!/usr/bin/env python3
"""Recompute the figures of dual-currency-inflation.html from their inputs (step S139).

Writes data/dual-currency-inflation.json. Usage: build_dual_currency.py [--check]
SOURCED values name their source; PAPER values are the paper's own proposals and calibration;
SIMULATION values are copied from the Compassionism Simulation, release v5.9.23 (engine 50bc51d).
"""
import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "dual-currency-inflation.json"

SOURCED = {  # FRED (Bureau of Economic Analysis and Federal Reserve series), 2023, billions of dollars; read Dec 24, 2026
    "gdp_GDPA": 27825.886, "consumer_spending_PCECA": 18772.629, "housing_and_utilities_DHUTRC1A027NBEA": 3373.287,
    "health_care_DHLCRC1A027NBEA": 3063.935, "food_at_home_DFXARC1A027NBEA": 1438.280, "m2_average_M2SL": 20850.7,
}
PAPER = {"gdp_billion": 26900, "adults_million": 258, "units_month": 1200, "essential_share": 0.45, "alpha_E": 0.18, "alpha_N": 0.12,
         "participation": 0.15, "conversion_rate": 2.1, "intro_cash": [12000, 250]}
ILLUSTRATION = {"growth": 0.02, "unmatched_payout_share_of_output": [0.02, 0.05, 0.10, 0.14], "substitution": [0, 0.5, 1]}
SIMULATION = {  # data/studies/cp-means.json and cp-cost.json, Reference environment, 20 years, new money, fully backed
    "columns": ["cost per adult a year, $", "below 30 days of basic living, %", "below the cost of living, %", "too little wealth, %",
                "median real wealth, $", "inflation, points a year"],
    "no programme": [0, 20.3, 36.4, 25.1, 224185, 0.0],
    "full-coverage design": [80835, 1.0, 3.5, 6.2, 434102, 0.2],
    "basic income, same total cost": [81131, 0.0, 0.8, 3.1, 415245, 0.2],
    "basic income, cost of the Basic Units only": [16758, 12.2, 24.6, 19.3, 265457, 0.1],
    "opt-in design": [38267, 8.0, 16.0, 14.3, 323882, 0.1],
    "basic income, same total cost as opt-in": [38138, 0.0, 9.8, 11.6, 319526, 0.1],
    "basic income, cost of the opt-in Basic Units only": [12107, 14.8, 27.8, 21.1, 253412, 0.1],
    # the same files after the Dec 24 correction (engine option yc: 'cash'): half backed, then not backed
    "corrected, columns": ["backed share", "below 30 days of basic living, %", "below the cost of living, %", "too little wealth, %", "median real wealth, $", "inflation, points a year"],
    "corrected": {
        "full-coverage design": [[0.5, 0.5, 4.1, 4.8, 360008, 20.0], [0, 0.5, 4.5, 5.2, 318241, 38.8]],
        "basic income, same total cost": [[0.5, 0.0, 1.4, 3.0, 329890, 27.2], [0, 0.0, 1.8, 4.3, 296986, 51.0]],
        "negative income tax, same total cost": [[0.5, 0.0, 0.7, 2.0, 317993, 28.9], [0, 0.0, 1.0, 2.7, 289457, 54.2]],
        "basic income, cost of the Basic Units only": [[0.5, 9.2, 24.5, 15.7, 289494, 10.1], [0, 8.6, 24.8, 14.9, 278497, 20.0]],
        "opt-in design": [[0.5, 5.0, 16.2, 10.8, 311757, 19.0], [0, 4.8, 16.6, 10.7, 286459, 36.5]],
        "basic income, same total cost as opt-in": [[0.5, 0.0, 10.6, 9.0, 309399, 18.1], [0, 0.0, 11.9, 9.6, 285822, 34.3]],
        "basic income, cost of the opt-in Basic Units only": [[0.5, 11.8, 27.6, 17.6, 281091, 7.8], [0, 10.9, 27.7, 16.6, 276631, 15.5]]},
    # research-update audits/2026-12-24-equal-cost-results-for-papers.md: the planned second reading, which also counts Basic Units spent as income (no verdicts)
    "second reading, half backed, inflation, points a year": {
        "full-coverage design": 17.2, "basic income, same total cost": 27.5, "negative income tax, same total cost": 29.2,
        "opt-in design": 16.6, "basic income, same total cost as opt-in": 18.3, "negative income tax, same total cost as opt-in": 19.4},
    # data/studies/r2-backing.json, 20 years: programme inflation by backed share 0, 0.25, 0.5, 0.75, 1, then the share where it reaches 5 points
    "inflation by backed share": {
        "full coverage, Reference": [38.8, 29.5, 20.0, 10.0, 0.2, 0.88], "full coverage, Adverse": [43.8, 33.0, 22.3, 11.2, 0.2, 0.89],
        "full coverage, Stress": [46.4, 34.8, 23.3, 11.9, 0.2, 0.90], "opt-in, Reference": [36.5, 27.9, 19.0, 9.7, 0.1, 0.87],
        "opt-in, Adverse": [42.3, 32.4, 22.1, 11.3, 0.1, 0.89], "opt-in, Stress": [19.2, 14.5, 9.8, 4.9, 0.0, 0.75]},
}


def path(k, g, d, m0, indexed, v, years):
    """Money over real output, year by year. Fixed: payouts keep their dollar value per unit of output. Indexed: they follow prices."""
    m, out = m0, [m0]
    for _ in range(years):
        m = ((1 - d) * m + (k * v * m if indexed else k)) / (1 + g)
        out.append(m)
    return out


def main():
    S, P, I = SOURCED, PAPER, ILLUSTRATION
    r = lambda x, n=1: round(x, n)
    gdp = S["gdp_GDPA"]
    units = P["units_month"] * 12 * P["adults_million"] / 1000            # billions of dollars a year
    ess = S["housing_and_utilities_DHUTRC1A027NBEA"] + S["health_care_DHLCRC1A027NBEA"] + S["food_at_home_DFXARC1A027NBEA"]
    share, aE, aN = P["essential_share"], P["alpha_E"], P["alpha_N"]
    E, N = share * P["gdp_billion"], (1 - share) * P["gdp_billion"]
    first = []
    for f in I["substitution"]:                                          # f: share of the units that replaces dollar spending on essentials
        dE, dN = units * (1 - f) + units * f * share, units * f * (1 - share)
        first.append({"share_of_units_replacing_dollars": f, "added_demand_essentials_pct": r(100 * dE / E), "added_demand_other_pct": r(100 * dN / N),
                      "price_essentials_pct": r(100 * aE * dE / E), "price_other_pct": r(100 * aN * dN / N),
                      "price_overall_pct": r(100 * (share * aE * dE / E + (1 - share) * aN * dN / N))})
    m0, g = S["m2_average_M2SL"] / gdp, I["growth"]
    v = 1 / m0
    money = []
    for k in I["unmatched_payout_share_of_output"]:
        d = max(0, k / m0 - g)
        fixed, idx, held = path(k, g, 0, m0, False, v, 2000), path(k, g, 0, m0, True, v, 1), path(k, g, d, m0, True, v, 200)
        assert abs(fixed[-1] - k / g) < 1e-6 and abs(held[-1] - m0) < 1e-9   # the closed forms of Propositions 4 and 5
        money.append({"unmatched_payout_pct_of_output": r(100 * k, 0), "fixed_payouts_price_level_after_20_years": r(fixed[20] / m0, 2),
                      "fixed_payouts_final_price_level": r(k / g / m0, 1), "indexed_payouts_inflation_pct_a_year": r(100 * (idx[1] / m0 - 1)),
                      "withdrawal_for_stable_prices_pct_of_money": r(100 * d), "withdrawal_for_stable_prices_pct_of_output": r(100 * (k - g * m0))})
    conv = P["participation"] * units * P["conversion_rate"]
    c, n = P["intro_cash"]
    out = {"note": "Generated by tools/build_dual_currency.py; do not edit by hand.", "sourced": S, "paper": P, "illustration": I, "simulation": SIMULATION,
           "scale": {"units_trillion": r(units / 1000, 2), "units_pct_of_paper_gdp": r(100 * units / P["gdp_billion"]), "units_pct_of_gdp": r(100 * units / gdp),
                     "intro_example_trillion": r(c * n / 1e6, 1), "intro_example_pct_of_gdp": r(100 * c * n / 1000 / gdp),
                     "essential_spending_trillion": r(ess / 1000, 2), "essential_pct_of_consumer_spending": r(100 * ess / S["consumer_spending_PCECA"], 0),
                     "essential_pct_of_gdp": r(100 * ess / gdp, 0), "units_pct_of_essential_spending": r(100 * units / ess, 0),
                     "units_per_adult": P["units_month"] * 12, "essential_spending_per_adult": r(ess * 1000 / P["adults_million"], 0),
                     "same_without_health_care": r((ess - S["health_care_DHLCRC1A027NBEA"]) * 1000 / P["adults_million"], 0),
                     "conversion_at_paper_inputs_trillion": r(conv / 1000, 2), "conversion_pct_of_gdp": r(100 * conv / gdp),
                     "conversion_if_all_convert_trillion": r(units * P["conversion_rate"] / 1000, 1)},
           "first_year_demand_and_prices": first,
           "money": {"m2_over_gdp": r(m0, 3), "income_velocity": r(v, 2), "growth_absorbs_pct_of_output": r(100 * g * m0), "rows": money}}
    text = json.dumps(out, indent=1) + "\n"
    if "--check" in sys.argv:
        ok = OUT.exists() and OUT.read_text() == text
        print("OK" if ok else "data/dual-currency-inflation.json is out of date"); sys.exit(not ok)
    OUT.write_text(text)


if __name__ == "__main__":
    main()
