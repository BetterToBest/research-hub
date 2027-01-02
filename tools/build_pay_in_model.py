#!/usr/bin/env python3
"""One pay-in home: can the payment cover the running costs, the loan and the resident's credits?

Arithmetic behind Sections 3.8, 4.5 to 4.7, 7.4 and 7.5 of pth-government-integration.html.
Writes data/pay-in-model.json. Usage: build_pay_in_model.py [--check]
It is a worked budget, not a forecast. Every input is either sourced (named beside it) or an
assumption that is swept; none was adjusted to reach a result.
"""
import csv, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CITIES = ROOT / "data" / "pay-in" / "acs-2025-large-cities.csv"   # Census ACS 2025 1-year, B25077, B25064, B25119, B01003, B25003

PRICE = 125_000          # the paper's own price of a pay-in home (Section 3.6)
PRICE_NEW = 204_000      # GAO-18-637 median cost of a tax-credit home finished 2011-2015 (NLIHC summary)
RUNNING = 8_950 / 12     # Yardi Matrix, national average for apartments, January 2024 (search result, not opened)
TAX_CUT = 0.25           # the paper's assumption: property tax exemption cuts running costs 20-30%
RESERVE = 40             # assumption: $480 a year per home for big replacements
REPAIRS_PH = 3_155 / 12  # Abt Associates (2010): public housing repair need per home a year, 2010 dollars (also in the real estate paper)
CAP_RETURN = 0.072       # assumption: return used to value a home that must stay affordable (as in the real estate paper)
VACANCY = 0.05           # assumption; CohnReznick reports 95.7% of rent collected (search result, not opened)
RATE = 0.072             # Freddie Mac 30-year average, week of Dec 24, 2026: 7.21% (FRED); a stand-in for a trust's loan
YEARS = 30
COVER = 1.15             # assumption: lender wants $1.15 of net income per $1 of loan payment (HUD's 2025 letter: 1.11-1.15)
SHARE = 0.30             # payment as a share of income
CREDIT = 0.75            # middle of the paper's 70-80% credited
CASH = 0.40              # cash value per credit, from the real estate paper's draft (assumption)
VOUCHER = {"renewals_fy25": 31.9e9, "admin_fy25": 2.7e9, "households": 2.3e6, "tenant_pays_month": 450,
           "mean_income": 17_835}   # NLIHC Advocates' Guide 2026
# Renter households by income, ACS 2025 1-year, B25118 (top of band, households)
RENTERS = [(5e3, 2657913), (1e4, 1381004), (1.5e4, 2574715), (2e4, 1975562), (2.5e4, 2146507), (3.5e4, 3986922), (5e4, 5840539)]
RENTERS_ALL = 46_551_688
MEDICAID_SAVING = 576    # CORE 2016, per person a year (NLIHC summary)

def pay(loan, rate=RATE, years=YEARS):
    r, n = rate / 12, years * 12
    return loan / n if r == 0 else loan * r / (1 - (1 + r) ** -n)

def balance(loan, k, rate=RATE, years=YEARS):
    r, p = rate / 12, pay(loan, rate, years)
    return loan * (1 + r) ** k - p * ((1 + r) ** k - 1) / r

def loan_for(payment, rate=RATE, years=YEARS):
    return payment / pay(1, rate, years)

def home(price, payment, rate=RATE, running=RUNNING, vacancy=VACANCY, cover=COVER, years=YEARS, reserve=RESERVE):
    """Size the largest loan the payment can carry; the rest of the price must come from grants."""
    net = payment * (1 - vacancy) - running - reserve
    debt = max(0.0, net / cover)
    loan = min(price, loan_for(debt, rate, years)); debt = pay(loan, rate, years)
    grant = price - loan
    return {"price": price, "payment": round(payment), "lost_to_vacancy": round(payment * vacancy), "running": round(running),
            "reserve": round(reserve), "net_for_debt": round(net), "loan_payment": round(debt), "left_over": round(net - debt),
            "loan": round(loan), "public_or_gift_share_pct": round(100 * grant / price), "public_or_gift": round(grant),
            "private_per_public_dollar": round(loan / grant, 2) if grant > 1 else None, "_loan": loan, "_left": net - debt, "_grant": grant}

def clean(d):
    return {k: v for k, v in d.items() if not k.startswith("_")}

def payment_needed(price, loan_share, rate=RATE, running=RUNNING, vacancy=VACANCY, cover=COVER):
    p = (pay(price * loan_share, rate) * cover + running + RESERVE) / (1 - vacancy)
    return {"loan_share_pct": round(100 * loan_share, 1), "payment": round(p), "income_at_30pct": round(p * 12 / SHARE, -2)}

def equity(h, payment, year, credit=CREDIT, cash=CASH):
    """Resident credits against what the home has actually built by then (home value held flat)."""
    k = year * 12
    repaid = h["_loan"] - balance(h["_loan"], k)
    cash_kept = h["_left"] * k
    credits = payment * credit * k
    return {"year": year, "credits": round(credits), "cash_value_at_40_cents": round(credits * cash),
            "loan_repaid": round(repaid), "cash_left_over": round(cash_kept), "built_from_payments": round(repaid + cash_kept),
            "cents_per_credit_payments_can_back": round(100 * (repaid + cash_kept) / credits, 1),
            "trust_net_assets": round(h["price"] - h["_loan"] + repaid + cash_kept),
            "share_of_residents_payable_at_once_pct": round(100 * cash_kept / (credits * cash), 1)}

def renters_below(income):
    """Share of U.S. renter households under an income, spread evenly inside the band it falls in."""
    total = floor = 0
    for top, n in RENTERS:
        if income >= top:
            total += n
        else:
            total += n * (income - floor) / (top - floor); break
        floor = top
    return round(100 * total / RENTERS_ALL)

def pv(annual, years, rate):
    return annual * years if rate == 0 else annual * (1 - (1 + rate) ** -years) / rate

def main():
    rows = list(csv.DictReader(CITIES.open()))
    for r in rows:
        for k in ("population", "renter_households", "median_home_value", "median_gross_rent", "median_renter_income"):
            r[k] = int(r[k])
    us, cities = rows[0], rows[1:]
    p_us = us["median_renter_income"] * SHARE / 12
    base = home(PRICE, p_us)

    # what each layer of public money per home would require residents to pay
    layers = [dict(public_money=g, **payment_needed(PRICE, 1 - g / PRICE)) for g in (0, 15_000, 31_250, 62_500, 100_000, 125_000)]
    layers_exempt = [dict(public_money=g, **payment_needed(PRICE, 1 - g / PRICE, running=RUNNING * (1 - TAX_CUT))) for g in (0, 15_000, 31_250, 62_500, 100_000, 125_000)]

    def city(r, factor=1.0, **kw):
        h = home(r["median_home_value"] * factor, r["median_renter_income"] * SHARE / 12, **kw)
        return dict(name=r["name"], median_home_value=r["median_home_value"], median_gross_rent=r["median_gross_rent"],
                    median_renter_income=r["median_renter_income"], **clean(h))
    def spread(factor=1.0, **kw):
        c = sorted((city(r, factor, **kw) for r in cities), key=lambda x: x["public_or_gift"] / x["price"])
        pick = {q: c[i] for q, i in (("10th", 9), ("50th", 49), ("90th", 89))}
        return {"cities": len(c), "no_loan_possible": sum(x["loan"] == 0 for x in c),
                "match_3_to_1_reached": sum(x["loan"] >= 3 * x["public_or_gift"] for x in c),
                "match_1_to_1_reached": sum(x["loan"] >= x["public_or_gift"] for x in c),
                "payment_below_median_rent": sum(x["payment"] < x["median_gross_rent"] for x in c),
                "median_public_share_pct": pick["50th"]["public_or_gift_share_pct"],
                "lowest": c[0], "ranked_10th_50th_90th": pick}

    stress = {}
    for name, kw in {"base": {}, "loan rate 2 points higher (9.2%)": {"rate": RATE + .02}, "loan rate 2 points lower (5.2%)": {"rate": RATE - .02},
                     "running costs 20% higher": {"running": RUNNING * 1.2}, "vacancy and missed payments 10%": {"vacancy": .10},
                     "property tax exemption (running costs 25% lower)": {"running": RUNNING * (1 - TAX_CUT)},
                     "40-year loan": {"years": 40}, "lender asks for 1.25 cover": {"cover": 1.25}, "lender accepts 1.11 cover": {"cover": 1.11}}.items():
        stress[name] = clean(home(PRICE, p_us, **kw))
    # shocks after the loan is signed: the loan payment is fixed
    fixed = pay(base["_loan"])
    shock = {}
    for name, v, c in (("base", VACANCY, 1), ("vacancy and missed payments 10%", .10, 1), ("running costs 10% higher", VACANCY, 1.1),
                       ("running costs 20% higher", VACANCY, 1.2), ("both 10%", .10, 1.1)):
        shock[name] = round(p_us * (1 - v) - RUNNING * c - RESERVE - fixed)

    lowest = (RUNNING + RESERVE) / (1 - VACANCY)
    lowest_exempt = (RUNNING * (1 - TAX_CUT) + RESERVE) / (1 - VACANCY)

    v = VOUCHER
    subsidy = (v["renewals_fy25"] + v["admin_fy25"]) / v["households"]
    per_month = v["renewals_fy25"] / v["households"] / 12
    rent = per_month + v["tenant_pays_month"]
    def voucher_home(price, running, reserve=RESERVE):
        h = home(price, rent, running=running, reserve=reserve)
        gap = (running + reserve) / (1 - VACANCY) - v["tenant_pays_month"]     # help still needed once no loan is left
        return dict(clean(h), support_needed_a_month_after_loan_is_repaid=round(gap), voucher_support_a_month_now=round(per_month))
    def grant_vs_voucher(price, running, reserve=RESERVE):
        gap = ((running + reserve) / (1 - VACANCY) - v["tenant_pays_month"]) * 12
        save = subsidy - gap
        t = {str(r): next((y for y in range(1, 201) if pv(save, y, r) >= price), None) for r in (0, .02, .03, .07)}
        return {"price": price, "yearly_voucher_cost": round(subsidy), "yearly_help_still_needed": round(gap), "yearly_saving": round(save),
                "years_to_repay_grant_by_discount_rate": t,
                "thirty_year_cost_at_2pct": {"voucher": round(pv(subsidy, 30, .02)), "pth_grant": round(price + pv(gap, 30, .02))},
                "thirty_year_cost_at_7pct": {"voucher": round(pv(subsidy, 30, .07)), "pth_grant": round(price + pv(gap, 30, .07))}}
    cap = v["households"] * .20, v["households"] * .30
    turnover = 1 / 6.6
    vh = voucher_home(PRICE, RUNNING)

    lo, hi = 500e3, 800e3
    ramp = lambda n: sum(min((n - k) / 5, 1) for k in range(n))
    phased = {k: {"after_5y": [round(a * ramp(5)), round(b * ramp(5))], "after_10y": [round(a * ramp(10)), round(b * ramp(10))]}
              for k, (a, b) in {"0.25x": (150e3, 250e3), "1x": (lo, hi), "5x": (2.5e6, 4e6), "10x": (5e6, 8e6)}.items()}

    pub = 40_000
    p0 = home(PRICE, p_us)
    def with_public(net_extra=0, rate=RATE):
        return round(loan_for((p0["_left"] + pay(p0["_loan"])) / COVER, rate))
    guarantee_loan = with_public(rate=RATE - .025)
    instruments = {"senior_loan_alone": with_public(), "senior_loan_with_guarantee_2_5_points_lower": guarantee_loan,
                   "extra_private_from_guarantee": guarantee_loan - with_public(),
                   "junior_40000_counted_in_cap": max(0, with_public() - pub), "junior_40000_not_counted": with_public(),
                   "junior_40000_repaid_monthly_at_2pct": {"junior_payment": round(pay(pub, .02)),
                       "senior_loan_left": round(loan_for((p0["_left"] + pay(p0["_loan"])) / COVER - pay(pub, .02)))}}

    full = {"reserve": REPAIRS_PH}
    h_full = home(PRICE, p_us, **full)
    low_full = (RUNNING + REPAIRS_PH) / (1 - VACANCY)
    restricted = (p_us * (1 - VACANCY) - RUNNING - RESERVE) * 12 / CAP_RETURN
    full_repairs = {
        "repair_need_a_month": round(REPAIRS_PH), "budget": clean(h_full), "cents_a_credit_from_surplus": round(100 * h_full["_left"] / (p_us * CREDIT), 1),
        "lowest_payment_that_covers_running_costs": {"payment": round(low_full), "income": round(low_full * 12 / SHARE, -2), "renters_below_pct": renters_below(low_full * 12 / SHARE)},
        "voucher_in_pth_home": voucher_home(PRICE, RUNNING, REPAIRS_PH), "voucher_in_pth_home_tax_exempt": voucher_home(PRICE, RUNNING * (1 - TAX_CUT), REPAIRS_PH),
        "grant_instead_of_voucher": grant_vs_voucher(PRICE, RUNNING, REPAIRS_PH), "grant_instead_of_voucher_204000": grant_vs_voucher(PRICE_NEW, RUNNING, REPAIRS_PH),
        "large_cities_at_70pct_of_median_value": spread(.7, **full)}
    credits_received = p_us * (1 - VACANCY) * CREDIT
    funded = {"cents_a_credit_from_surplus": round(100 * base["_left"] / credits_received, 1), "restricted_value": round(restricted),
              "trust_net_assets_at_restricted_value_10y": round(restricted - balance(base["_loan"], 120) + base["_left"] * 120)}

    out = {
        "inputs": {"price": PRICE, "running_month": round(RUNNING), "reserve_month": RESERVE, "vacancy": VACANCY, "rate": RATE, "years": YEARS,
                   "cover": COVER, "payment_share_of_income": SHARE, "credit_share": CREDIT, "cash_per_credit": CASH, "tax_exemption_cut": TAX_CUT,
                   "voucher": VOUCHER, "us": us},
        "national_example": {"budget": clean(base), "equity": [equity(base, p_us, y) for y in (5, 10, 20, 30)],
                             "credited_a_month": round(p_us * CREDIT), "cash_available_a_month": base["left_over"],
                             "average_loan_repaid_a_month_first_10y": round((base["_loan"] - balance(base["_loan"], 120)) / 120)},
        "full_repair_budget": full_repairs, "credit_funding": funded,
        "payment_needed_by_public_money": layers, "payment_needed_with_tax_exemption": layers_exempt,
        "lowest_payment_that_covers_running_costs": {"payment": round(lowest), "income": round(lowest * 12 / SHARE, -2),
                                                     "renters_below_pct": renters_below(lowest * 12 / SHARE), "renters_below_with_exemption_pct": renters_below(lowest_exempt * 12 / SHARE),
                                                     "with_exemption": round(lowest_exempt), "income_with_exemption": round(lowest_exempt * 12 / SHARE, -2)},
        "large_cities": {"at_median_value": spread(), "at_70pct_of_median_value": spread(.7),
                         "at_70pct_with_tax_exemption": spread(.7, running=RUNNING * (1 - TAX_CUT))},
        "loan_sizing_sweep": stress, "monthly_cash_after_a_shock": shock,
        "voucher": {"cost_per_household_year": round(subsidy), "support_a_month": round(per_month), "total_rent_a_month": round(rent),
                    "voucher_in_pth_home": vh, "voucher_in_pth_home_tax_exempt": voucher_home(PRICE, RUNNING * (1 - TAX_CUT)),
                    "voucher_in_pth_home_204000": voucher_home(PRICE_NEW, RUNNING),
                    "grant_instead_of_voucher": grant_vs_voucher(PRICE, RUNNING), "grant_instead_of_voucher_204000": grant_vs_voucher(PRICE_NEW, RUNNING),
                    "legal_cap_households_20_30pct": [round(c) for c in cap], "voucher_years_per_billion": round(1e9 / subsidy), "turnover_pct_a_year": round(100 * turnover, 1),
                    "households_turning_over_a_year": round(v["households"] * turnover),
                    "share_moved_if_only_turnover_after_5_10y_pct": [round(100 * (1 - (1 - turnover) ** n)) for n in (5, 10)],
                    "years_to_reach_cap": [round(c / (v["households"] * turnover), 1) for c in cap],
                    "gap_money_to_reach_cap_billion": [round(c * vh["public_or_gift"] / 1e9, 1) for c in cap]},
        "phased_opening_of_yearly_scenarios": phased, "cohort_equivalents": {"5y": ramp(5), "10y": ramp(10)},
        "instruments_per_home": instruments,
        "savings_check": {"implied_per_household_year": [round(150e9 / 10 / hi), round(150e9 / 10 / lo)],
                          "implied_substantial": [round(650e9 / 20 / 4e6), round(650e9 / 20 / 2.5e6)],
                          "if_all_replace_vouchers_10y_billion": [round(x * (subsidy - (lowest - v["tenant_pays_month"]) * 12) * 10 / 1e9) for x in (lo, hi)],
                          "medicaid_only_10y_billion": [round(x * MEDICAID_SAVING * 10 / 1e9, 1) for x in (lo, hi)]},
        "wealth_check_1x": {"home_value_billion": [round(x * PRICE / 1e9, 1) for x in (lo, hi)], "claimed_10y_billion": [165, 264],
                            "claimed_per_household_10y": 330_000, "price_growth_needed_pct_a_year": round(100 * (((330_000 + PRICE) / PRICE) ** .1 - 1), 1)},
    }
    text = json.dumps(out, indent=1) + "\n"
    path = ROOT / "data" / "pay-in-model.json"
    if "--check" in sys.argv:
        sys.exit(0 if path.exists() and path.read_text() == text else 1)
    path.write_text(text); print(text)

main()
