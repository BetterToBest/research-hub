#!/usr/bin/env python3
"""Compare a company tax on revenue, value added and profit (ledger S171, stages 1 and 2).

Plan: BetterToBest/research-update prereg/2027-01-company-tax.md. Inputs: data/company-tax-inputs.json
(tools/company_tax_inputs.py). Writes data/company-tax.json. Usage: build_company_tax.py [--check]
Money in the inputs is thousands of dollars (IRS) and millions (BEA); results are billions or percent.
"""
import json, pathlib, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "company-tax.json"
I = json.loads((ROOT / "data" / "company-tax-inputs.json").read_text())
A, P, G, Z, B = (I[k] for k in ("irs_all", "irs_with_net_income", "irs_cost_of_goods", "irs_by_assets", "bea"))
RATES = {"revenue": [.25, .5, 1, 1.5, 2, 3, 5, 10, 15], "value_added": [1, 2, 2.5, 3, 4, 5, 7.5, 10, 12.5, 15, 20],
         "profit": [5, 10, 15, 21, 25, 30, 35, 40]}
TARGET = {"T1": None, "T2": 850.0}
ALL = "All Industries"
FOOD = "> Food and beverage retailers"
SECT = [s for s in A if s != ALL and s[0] != ">"]
r1, r2 = (lambda x: round(float(x), 1)), (lambda x: round(float(x), 2))

def purchases(s):
    """Goods bought, $ thousands. Table 12 has sectors only; subsectors take their sector's share of cost of goods."""
    if s in G: return G[s]["Purchases"]
    t = "Retail trade"
    return A[s]["Cost of goods sold"] * G[t]["Purchases"] / A[t]["Cost of goods sold"]

def labor_in_goods(s):
    if s in G: return G[s]["Cost of labor"]
    t = "Retail trade"
    return A[s]["Cost of goods sold"] * G[t]["Cost of labor"] / A[t]["Cost of goods sold"]

def bases(s):
    a = A[s]; g = lambda k: a.get(k, 0)
    profit = g("Net income (less deficit)")
    low = (g("Compensation of officers") + g("Salaries and wages") + labor_in_goods(s) + g("Pension, profit-sharing, etc., plans")
           + g("Employee benefit programs") + g("Interest paid") - g("Interest") + g("Depreciation") + g("Depletion")
           + g("Amortization") + g("Taxes and licenses") + profit)
    high = (g("Business receipts") - purchases(s) - g("Repairs and maintenance") - g("Rents paid") - g("Advertising")
            - g("Bad debts") - g("Other deductions"))
    return {"revenue": g("Business receipts") / 1e6, "value_added": low / 1e6, "value_added_high": high / 1e6,
            "profit": P[pkey(s)]["Net income"] / 1e6 if "Net income" in P[pkey(s)] else P[pkey(s)]["Net income (less deficit)"] / 1e6,
            "net_profit": profit / 1e6, "domestic_profit": (profit - g("Foreign deemed income")) / 1e6,
            "total_receipts": g("Total receipts") / 1e6, "tax_now": g("Total income tax after credits") / 1e6,
            "revenue_of_loss_makers": (g("Business receipts") - P[pkey(s)]["Business receipts"]) / 1e6}

def pkey(s):
    return s if s in P else next(k for k in P if k.lower() == s.lower())

# --- prices: open input-output model, BEA 2022, summary level ---
IRS_OF = [("11", "Agriculture"), ("21", "Mining"), ("22", "Utilities"), ("23", "Construction"), ("3", "Manufacturing"),
          ("42", "Wholesale"), ("44", "Retail"), ("45", "Retail"), ("4A", "Retail"), ("48", "Transportation"), ("49", "Transportation"),
          ("51", "Information"), ("52", "Finance"), ("53", "Real estate"), ("ORE", "Real estate"), ("54", "Professional"),
          ("55", "Management"), ("56", "Administrative"), ("61", "Educational"), ("62", "Health"), ("71", "Arts"), ("72", "Accommodation"), ("81", "Other")]
NOT_TAXED = {"HS", "GFGD", "GFGN", "GFE", "GSLG", "GSLE"}
def irs_sector(code):
    if code == "532RL": return next(s for s in SECT if s.startswith("Real estate"))
    for p, n in IRS_OF:
        if code.startswith(p): return next(s for s in SECT if s.startswith(n))

def price_model():
    ind, com = B["industries"], B["commodities"]
    V, U, x = np.array(B["make"], float), np.array(B["use"], float), np.array(B["output"], float)
    va, c = np.array(B["value_added"], float), np.array(B["consumer_spending"], float)
    q, m, e = V.sum(0), np.array(B["imports"], float), np.array(B["exports"], float)
    dom = np.clip(np.divide(q - e, q - e + m, out=np.ones_like(q), where=(q - e + m) > 0), 0, 1)
    dom[com.index("Other")] = 0
    D = np.divide(V, q, out=np.zeros_like(V), where=q > 0)
    BU = U / x
    Ad = D @ (dom[:, None] * BU)
    fixed = ((1 - dom)[:, None] * BU).sum(0)
    v = 1 - Ad.sum(0) - fixed                      # value added per dollar of output
    assert np.allclose(v, va / x, atol=2e-3)
    taxed = np.array([i not in NOT_TAXED for i in ind], float)
    k = np.ones(len(ind)); marg = np.zeros(len(ind))
    sub = {"42": "Wholesale trade", "445": FOOD, "452": "> General merchandise retailers", "4A0": "Retail trade"}
    for j, i in enumerate(ind):
        if not taxed[j]: continue
        if i == "441":
            keys = ["> New and used car dealers", "> Other motor vehicle and parts dealers"]
            rec, pur = sum(A[s]["Business receipts"] for s in keys), sum(purchases(s) for s in keys)
        elif i in sub: rec, pur = A[sub[i]]["Business receipts"], purchases(sub[i])
        else: rec, pur = 1, 0
        k[j] = rec / (rec - pur)
        b = bases(irs_sector(i)); marg[j] = b["profit"] / b["revenue"]
    w = c / c.sum()
    gro = np.array([1.0 if i in ("111CA", "311FT", "445") else 0 for i in com]) * c; gro /= gro.sum()
    AT = Ad.T; n = len(ind); E = np.eye(n)
    def consumer(pi):
        pc = dom * (D.T @ pi + (D.sum(0) == 0)) + (1 - dom)
        return 100 * (w @ pc - 1), 100 * (gro @ pc - 1)
    def prices(base, t):
        if base == "revenue": pi = np.linalg.solve(np.diag(1 - t * k * taxed) - AT, v + fixed)
        elif base == "value_added": pi = np.linalg.solve(E - AT, v / (1 - t * taxed) + fixed)
        else: pi = np.linalg.solve(E - AT, v + fixed + t * marg * k * taxed)
        return consumer(pi)
    assert abs(prices("revenue", 0)[0]) < 1e-6
    final_share = 1 - sum(w[com.index(i)] for i in NOT_TAXED if i in com)
    return prices, final_share, {i: k[ind.index(i)] for i in ("42", "441", "445", "452", "4A0")}

# --- stage 2: response cases, fixed in amendment 1 of the plan before use ---
CASES = {"low": {"pass": {"revenue": .30, "value_added": .30, "profit": 0}, "profit_loss": 0, "revenue_loss": 0, "va_gap": 0, "workers": 0},
         "middle": {"pass": {"revenue": .65, "value_added": .65, "profit": .26}, "profit_loss": .0215, "revenue_loss": .0046, "va_gap": .035, "workers": .25},
         "high": {"pass": {"revenue": 1, "value_added": 1, "profit": .52}, "profit_loss": .043, "revenue_loss": .0092, "va_gap": .07, "workers": .5}}
TOP = {"revenue": 15, "value_added": 20, "profit": 40}

def raised(base, t, tot, case):
    """Billions raised at t percent after the response."""
    c = CASES[case]
    if base == "revenue": return t / 100 * tot["revenue"] * np.exp(-c["revenue_loss"] * t)
    if base == "value_added": return t / 100 * tot["value_added"] * (1 - c["va_gap"])
    direct = I["irs_taxed_directly_with_net_income"][ALL]
    direct = direct.get("Net income", direct.get("Net income (less deficit)")) / 1e6
    s = c["profit_loss"]
    return t / 100 * (direct * np.exp(-s * max(0, t - 21)) + (tot["profit"] - direct) * np.exp(-s * t))

def first(test, top, n=60):
    """Smallest t in (0, top] where test holds, for a test that turns true once; None if it never does on a 0.01 grid."""
    grid = np.arange(1, int(top * 100) + 1) / 100
    lo, hi = 0, len(grid) - 1
    hit = [i for i in range(0, len(grid), 25) if test(grid[i])] + ([hi] if test(grid[hi]) else [])
    if not hit: return None
    hi = hit[0]; lo = max(-1, hi - 25)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if test(grid[mid]): hi = mid
        else: lo = mid
    return float(grid[hi])

def verdicts(S, tot, prices):
    out = {}
    for b, top in TOP.items():
        worst = lambda t: max(t / 100 * S[s][b] / S[s]["net_profit"] * 100 for s in SECT)
        cap = {z: r2(min(top, z / worst(1))) for z in (33, 50, 75)}
        res = {"highest_rate_by_profit_cap": cap, "cases": {}}
        for case, c in CASES.items():
            need = {T: first(lambda t: raised(b, t, tot, case) >= v, top) for T, v in TARGET.items()}
            price = {}
            for z in (1, 2, 3, 5):
                over = first(lambda t: prices(b, t / 100)[0] * c["pass"][b] > z, top)
                price[z] = top if over is None else r2(over - .01)
            res["cases"][case] = {"lowest_rate_raising": need, "highest_rate_by_price_cap": price,
                "range": {T: {f"profit_{p}_price_{z}": [n, min(cap[p], price[z])] if n and n <= min(cap[p], price[z]) else None
                    for p in cap for z in price} for T, n in need.items()}}
        out[b] = res
    return out

def main():
    tot = bases(ALL); S = {s: bases(s) for s in SECT}; S[FOOD] = bases(FOOD)
    TARGET["T1"] = tot["tax_now"]
    prices, final_share, trade = price_model()
    rows = {}
    for b, rates in RATES.items():
        rows[b] = []
        for t in rates:
            f = t / 100
            burden = {s: 100 * f * x[b] / x["net_profit"] for s, x in S.items()}
            dburden = {s: 100 * f * x[b] / x["domestic_profit"] for s, x in S.items()}
            nineteen = {s: burden[s] for s in SECT}
            worst = max(nineteen, key=lambda s: nineteen[s] if nineteen[s] >= 0 else 1e9)
            up, food = prices(b, f); tt = max(0, 100 * (1 - f * final_share * 100 / up))
            rows[b].append({"rate": t, "raises_billion": r1(f * tot[b]),
                "raises_billion_high_estimate": r1(f * tot["value_added_high"]) if b == "value_added" else None,
                "share_of_all_net_profit_pct": r1(100 * f * tot[b] / tot["net_profit"]),
                "share_of_net_profit_pct": {s: r1(v) for s, v in burden.items()},
                "worst_sector": worst, "worst_pct": r1(nineteen[worst]),
                "worst_pct_domestic_profit": r1(max(dburden[s] if dburden[s] >= 0 else 1e9 for s in SECT)),
                "sectors_over_33_50_75_100_pct": [sum(v > z or v < 0 for v in nineteen.values()) for z in (33, 50, 75, 100)],
                "paid_by_loss_makers_billion": r1(f * tot["revenue_of_loss_makers"]) if b == "revenue" else (0.0 if b == "profit" else None),
                "consumer_price_rise_full_pct": r2(up), "grocery_price_rise_full_pct": r2(food), "tax_on_tax_pct": r1(tt) if b != "profit" else None})
    eq = {T: {b: r2(100 * v / tot[b]) for b in (*RATES, "value_added_high")} for T, v in TARGET.items()}
    size = []
    for c, a in Z.items():
        n = a["Net income (less deficit)"]
        size.append({"assets_thousand": c, "receipts_billion": r1(a["Business receipts"] / 1e6), "net_profit_pct_of_receipts": r2(100 * n / a["Total receipts"]),
            "share_of_net_profit_taken_by_1pct_of_revenue": r1(a["Business receipts"] / n) if n > 0 else None})
    adj = {"reductions_points": -7, "additions_points": 15,
        "industries_with_margin_below_7_points": [s for s in SECT if 100 * S[s]["net_profit"] / S[s]["total_receipts"] < 7],
        "proportional_range_at_12pct_base": [r2(1 - 7 / 12), r2(1 + 15 / 12)]}
    out = {"note": "Generated by tools/build_company_tax.py; do not edit by hand.",
        "bases_billion": {"All industries": {k: r1(v) for k, v in tot.items()}, **{s: {k: r1(v) for k, v in x.items()} for s, x in S.items()}},
        "targets_billion": {k: r1(v) for k, v in TARGET.items()}, "rate_that_raises_target_pct": eq,
        "trade_receipts_over_margin": {k: r2(v) for k, v in trade.items()}, "taxed_share_of_consumer_spending_pct": r1(100 * final_share),
        "results": rows, "by_size_of_assets": size, "behavior_adjustments": adj}
    out["response_cases"], out["verdicts"] = CASES, verdicts(S, tot, prices)
    out["verdicts"]["passes_C4_no_tax_on_tax"] = {"revenue": False, "value_added": True, "profit": None}
    # Checks on what the verdict depends on (added after the verdicts were read; they change no verdict)
    direct = I["irs_taxed_directly_with_net_income"][ALL]["Net income"] / 1e6
    same = {}
    for T, v in TARGET.items():
        same[T] = {b: {"rate_pct": r2(100 * v / tot[b]), "consumer_price_rise_if_fully_passed_on_pct": r2(prices(b, v / tot[b])[0]),
                       "tax_on_tax_pct": r1(max(0, 100 * (1 - 100 * v / tot[b] * final_share / prices(b, v / tot[b])[0]))) if b != "profit" else None,
                       "share_of_food_store_profit_pct": r1(100 * v / tot[b] * S[FOOD][b] / S[FOOD]["net_profit"]),
                       "share_of_finance_profit_pct": r1(100 * v / tot[b] * next(S[s][b] / S[s]["net_profit"] for s in SECT if s.startswith("Finance"))),
                       "paid_by_loss_makers_billion": r1(v / tot[b] * tot["revenue_of_loss_makers"]) if b == "revenue" else None} for b in RATES}
    s = CASES["middle"]["profit_loss"]
    out["checks"] = {"same_money_no_response": same,
        "profit_tax_price_cap_2pct_if_65pct_passed_on": r2(2 / .65 / prices("profit", .01)[0]),
        "profit_billion": {"ordinary_corporations": r1(direct), "taxed_through_owners": r1(tot["profit"] - direct)},
        "profit_rate_on_ordinary_corporations_only_pct": {T: first(lambda t: t / 100 * direct * np.exp(-s * max(0, t - 21)) >= v, 40) for T, v in TARGET.items()}}
    text = json.dumps(out, indent=1) + "\n"
    if "--check" in sys.argv:
        ok = OUT.exists() and OUT.read_text() == text
        print("OK" if ok else "data/company-tax.json is out of date"); sys.exit(not ok)
    OUT.write_text(text)

if __name__ == "__main__":
    main()
