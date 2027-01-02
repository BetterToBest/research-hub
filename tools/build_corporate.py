#!/usr/bin/env python3
"""Recompute the figures of corporate-transformation.html from their inputs (step S25/S142).

Writes data/corporate-transformation.json. Usage: build_corporate.py [--check]
SOURCED values name their source; PAPER values are the paper's own proposals and examples.
"""
import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "corporate-transformation.json"

SOURCED = {
    "median_renter_cost_2023": 1406,          # Census, ACS-61 (2025), median monthly housing cost, renters
    "corporate_receipts_2022_trillion": 45.3, # IRS Publication 5655, tax year 2022; read in a search summary
    "corporate_net_income_2022_trillion": 4.8,# same
    "corporate_tax_after_credits_2022_billion": 448.7,  # same
    # IRS, 22co01ccr.xlsx, tax year 2022, opened Jan 2, 2027: total receipts, net income, deficit ($ thousands)
    "industry_2022": {
        "All corporations": [45344721435, 5511487484, 717595111],
        "Construction": [2673000640, 172418478, 28719908],
        "Manufacturing": [10470235050, 1578250359, 78134051],
        "Wholesale trade": [7337040504, 404236592, 27663750],
        "Retail trade": [6247071570, 315503812, 31229835],
        "Food and beverage stores": [912078606, 25432793, 2890744],
        "Information": [2251537799, 515059418, 73335214],
        "Finance and insurance": [5349885945, 1158399758, 123909783],
        "Health care and social assistance": [1442604555, 116808627, 29684519],
        "Hotels and food services": [771389786, 72251371, 16073981],
    },
    "income_tax_2026": {"standard_deduction": 16100, "ten_pct_up_to": 12400},   # IRS news release for tax year 2026, single filer, opened
    "payroll_tax_employee": 0.0765,                                            # 6.2% Social Security and 1.45% Medicare
    "adults_2025": 269_763_509,               # Census, Vintage 2025 estimate, 18 and over; search summary
    "federal_outlays_2025_trillion": 7.0,     # CBO, Monthly Budget Review FY2025; search summary
    "insurer_admin_share_2024": 0.112,        # NAIC, 2024 health insurance industry report; search summary
    "insurer_profit_share_2024": 0.008,       # same
    "uk_trial_hours": [38, 34],               # Autonomy (2023), average weekly hours before and during
    # FRED, seasonally adjusted consumer price indexes, Jan 2000, Jan 2010, Nov 2026; read Dec 24, 2026
    "cpi": {"all items (CPIAUCSL)": [169.300, 217.488, 337.196],
            "shelter (CUSR0000SAH1)": [190.600, 248.034, 434.992],
            "medical care (CPIMEDSL)": [255.600, 382.742, 595.470],
            "college tuition and fees (CUSR0000SEEB)": [316.300, 561.896, 935.584]},
}
PAPER = {
    "wage": 25, "hours": 40, "new_wage": 40, "new_hours": 25,
    "basic_units_month": [1000, 1200], "pth_saving_month": 900,
    "pth_payment_month": [800, 1200],         # us-real-estate-transformation.html
    "departments": {  # archived first version, Section 6.7: positions before, after, budget change in $M
        "Marketing/Advertising": [65, 8, -11.2], "Finance": [50, 15, -5], "HR": [25, 15, -1.5], "Legal": [15, 10, -1.2],
        "Sales": [35, 35, 0], "Product Dev": [50, 75, 5], "R&D": [30, 60, 6], "Customer Success": [25, 32, 1.4],
        "Operations": [40, 28, -2], "IT/Technology": [25, 25, 0], "Facilities": [15, 12, -0.8],
        "Sustainability": [0, 8, 1.6], "Community Relations": [0, 10, 2]},
    "tax_base_rate": [0.10, 0.15], "tax_reductions": [2, 1, 2, 1, 1], "tax_penalties": [5, 3, 2, 2, 3],
    "claims_spread_per_member": [3, 4, 5],    # ASSUMPTION: standard deviation of a member's yearly claims, as a multiple of the mean
    "fund_reserve_share": 0.20, "fund_admin_share": 0.10, "fund_prevention_share": 0.05,
    "fund_members": 10_000, "fund_month": 250, "fund_claims_share": 0.65, "fund_traditional": 40_000_000,
}

def main():
    S, P = SOURCED, PAPER
    wk = lambda m: m * 12 / 52
    old = P["wage"] * P["hours"]
    bu, save = [wk(x) for x in P["basic_units_month"]], wk(P["pth_saving_month"])
    med = [wk(S["median_renter_cost_2023"] - x) for x in reversed(P["pth_payment_month"])]
    raised, same = P["new_wage"] * P["new_hours"], P["wage"] * P["new_hours"]
    h0, h1 = S["uk_trial_hours"]
    d = P["departments"]
    before, after = sum(v[0] for v in d.values()), sum(v[1] for v in d.values())
    ov = ["Marketing/Advertising", "Finance", "HR", "Legal"]
    ovb, ova = sum(d[k][0] for k in ov), sum(d[k][1] for k in ov)
    rec = S["corporate_receipts_2022_trillion"]; lo, hi = [100 * x for x in P["tax_base_rate"]]
    margin = S["corporate_net_income_2022_trillion"] / rec
    dues = P["fund_members"] * P["fund_month"] * 12
    over = S["insurer_admin_share_2024"] + S["insurer_profit_share_2024"]
    trad_claims, fund_claims = P["fund_traditional"] * (1 - over), dues * P["fund_claims_share"]
    r = lambda x, n=1: round(x, n)
    def net(wage):    # yearly pay after federal income tax (single, no children) and employee payroll tax
        t = S["income_tax_2026"]; x = max(0, wage - t["standard_deduction"]); low = min(x, t["ten_pct_up_to"])
        return wage - 0.10 * low - 0.12 * (x - low) - S["payroll_tax_employee"] * wage
    ft, pt = net(old * 52) / 52, net(same * 52) / 52
    ben = bu[0] + save
    issue = [S["adults_2025"] * 12 * m / 1e12 for m in P["basic_units_month"]]
    covered = lambda billions: 0.40 * billions * 1e9 / (12 * P["basic_units_month"][0]) / 1e6
    reserve = P["fund_reserve_share"] * dues
    out = {
        "note": "Generated by tools/build_corporate.py; do not edit by hand.",
        "sourced": S, "paper": P,
        "pay_example_weekly": {
            "hours_cut_pct": r(100 * (1 - P["new_hours"] / P["hours"])),
            "hourly_output_rise_needed_pct": r(100 * (P["hours"] / P["new_hours"] - 1)),
            "uk_trial_hourly_output_rise_if_output_held_pct": r(100 * (h0 / h1 - 1)),
            "basic_units": [r(x) for x in bu], "pth_saving_paper": r(save), "pth_saving_vs_median_rent": [r(x) for x in med],
            "total_wage_raised": [r(raised + x + save) for x in bu],
            "gain_wage_raised_pct": [r(100 * ((raised + x + save) / old - 1)) for x in bu],
            "total_wage_unchanged_paper_saving": r(same + bu[0] + save),
            "total_wage_unchanged_median_rent": [r(same + bu[0] + x) for x in med]},
        "same_benefits_weekly": {"pay_after_tax": {"40_hours": r(ft), "25_hours": r(pt), "ratio_pct": r(100 * pt / ft)},
            "total_with_benefits": {"40_hours": r(ft + ben), "25_hours": r(pt + ben), "ratio_pct": r(100 * (pt + ben) / (ft + ben))},
            "total_with_basic_units_only": {"40_hours": r(ft + bu[0]), "25_hours": r(pt + bu[0]), "ratio_pct": r(100 * (pt + bu[0]) / (ft + bu[0]))},
            "before_any_benefit_25h_with_benefits_vs_40h_without_pct": r(100 * (pt + ben) / ft),
            "given_up_per_hour_freed": r((ft - pt) / 15, 2)},
        "basic_units_cost": {"issued_per_year_trillion": [r(x, 2) for x in issue],
            "share_of_2025_federal_outlays_pct": [r(100 * x / S["federal_outlays_2025_trillion"], 0) for x in issue],
            "people_covered_by_40pct_of_tax_million": {"448.7": r(covered(448.7)), "850": r(covered(850))}},
        "departments": {"before": before, "after": after, "change_pct": r(100 * (after / before - 1)),
            "budget_lines_sum_musd": r(sum(v[2] for v in d.values())),
            "four_overhead_departments": [ovb, ova, r(100 * (ova / ovb - 1))]},
        "tax": {"range_pct": [lo - sum(P["tax_reductions"]), hi + sum(P["tax_penalties"])],
            "average_net_income_pct_of_receipts": r(100 * margin),
            "raised_at_base_rate_trillion": [r(rec * x, 2) for x in P["tax_base_rate"]],
            "current_tax_pct_of_receipts": r(S["corporate_tax_after_credits_2022_billion"] / rec / 10, 2),
            "receipts_rate_for_800_to_900_billion_pct": [r(x / rec / 10, 2) for x in (800, 900)],
            "share_of_profit_taken_at_5pct_of_revenue": r(100 * 0.05 / margin)},
        "industry_margin": {k: {"margin_pct": r(100 * (n - f) / t),
            "profit_taken_pct_at_2_and_10pct_of_revenue": [r(x * t / (n - f), 0) for x in (2, 10)]}
            for k, (t, n, f) in S["industry_2022"].items()},
        "mutual_aid_fund": {"dues": dues, "saving_pct": r(100 * (1 - dues / P["fund_traditional"])),
            "traditional_per_member": P["fund_traditional"] / P["fund_members"],
            "claims_paid_by_fund": fund_claims, "claims_paid_from_traditional_premiums": r(trad_claims, 0),
            "claims_reduction_needed_pct": r(100 * (1 - fund_claims / trad_claims)),
            "insurer_overhead_2024_pct": r(100 * over),
            "reserve_contribution_per_year": r(reserve, 0), "shortfall_if_claims_match_insurer": r(trad_claims - fund_claims, 0),
            "claims_budget_once_reserve_is_full": r(fund_claims + reserve, 0),
            "claims_reduction_needed_once_reserve_is_full_pct": r(100 * (1 - (fund_claims + reserve) / trad_claims)),
            "dues_needed_to_pay_insurer_level_claims_month": r(trad_claims / (1 - P["fund_admin_share"] - P["fund_prevention_share"]) / P["fund_members"] / 12, 0),
            "chance_variation_pct_of_claims": {str(n): [r(100 * k / n ** 0.5) for k in P["claims_spread_per_member"]] for n in (100, 10_000, 50_000)},
            "claims_rise_covered_by_one_year_of_reserve_pct": r(100 * reserve / fund_claims)},
        "price_rise_pct": {k: {"2000_to_2026": r(100 * (v[2] / v[0] - 1), 0), "2010_to_2026": r(100 * (v[2] / v[1] - 1), 0)}
            for k, v in S["cpi"].items()},
    }
    text = json.dumps(out, indent=1) + "\n"
    if "--check" in sys.argv:
        ok = OUT.exists() and OUT.read_text() == text
        print("OK" if ok else "data/corporate-transformation.json is out of date"); sys.exit(not ok)
    OUT.write_text(text)

if __name__ == "__main__":
    main()
