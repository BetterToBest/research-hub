#!/usr/bin/env python3
"""What each company tax option means for households, as inputs to the Compassionism Simulation (ledger S171, stage 3).

Divides the change in the company tax in 2022 (the new tax less the present one it replaces) between buyers, workers and owners, and
turns each part into the switch `ct` of the simulation: px (price rise of each part of the basket), w (cut in the wage rate),
e and b (share of the value of shares and of private business lost), u (dollars per adult a year if added tax money is returned).
Rules: research-update prereg/2027-01-company-tax-households.md. Writes data/company-tax-households.json. Usage: [--check]
"""
import json, pathlib, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import build_company_tax_years as Y
M = Y.M
OUT = Y.ROOT / "data" / "company-tax-households.json"
PASS = {"revenue": .65, "value_added": .65, "profit": .26}          # middle case of the first plan (amendment 1)
WORKERS = {"w0": 0, "w25": .25, "w50": .50}                         # share of the tax borne by pay; buyers first, so never more than what is left
COMPENSATION = 13447.8     # BEA compensation of employees, 2022, $ billion (FRED series COE, mean of four quarters), opened
ADULTS = 260.8             # million people 18 and over, July 1, 2022 (Census, Vintage 2022); search summary
S_CORP = {"receipts": 10689.5, "net": 763.3, "gain": 915.4}         # IRS 2022, tables 6.1 and 6.2, $ billion: receipts, net income less deficit, net income of those with a profit; opened
OTHER_PRIVATE = 2560.0 + 410.7                                      # IRS 2022, partnerships' and nonfarm sole proprietors' net income, $ billion; search summary
# parts of the model's basket and the BEA commodities that price them (weights: consumer spending; housing: the model's own 12.8% utilities)
PARTS = {"food": ["111CA", "311FT", "445"], "medical": ["325", "621", "622", "623"], "transport": ["3361MV", "324", "441", "485"],
         "civic": ["711AS", "713"], "internet": ["513"]}
UTIL = .1279
# option: (base in the years script, kind, rate %)
OPTIONS = {"profit9": ("profit_all", "profit", 8.58), "income16": ("profit_taxable", "profit", 15.59), "value4": ("value_added", "value_added", 3.74),
           "revenue1": ("revenue", "revenue", 1.13), "profit17": ("profit_all", "profit", 17.0), "value7": ("value_added", "value_added", None),
           "revenue2": ("revenue", "revenue", None), "revenue10": ("revenue", "revenue", 10.0)}
MORE = ("profit17", "value7", "revenue2", "revenue10")              # raise more than today's tax

def main():
    np.seterr(invalid="ignore")    # a price index asked for without the food weights
    I = Y.Y["2022"]
    rec = I["irs_all"][M.ALL]["Business receipts"] / 1e6
    y22 = Y.one_year(I, rec); tot = y22["bases_billion"]; now = tot["tax_now"]
    sect = {s: M.bases(s) for s in M.SECT}; real = M.bases
    taxable = {s: M.A[s]["Income subject to tax"] / 1e6 for s in M.SECT}
    com = I["bea"]["commodities"]; c = np.array(I["bea"]["consumer_spending"], float)
    at = [com.index(x) for x in com]
    # commodity prices: the price model returns a weighted mean, so it is asked once per commodity group
    def level(base, t, groups, margins):
        M.bases = (lambda s: {**real(s), "profit": margins[s]}) if margins else real
        out = {}
        spend = I["bea"]["consumer_spending"]
        for k, g in groups.items():
            I["bea"]["consumer_spending"] = [x if i in g else 0 for x, i in zip(spend, com)]
            out[k] = M.price_model()[0](base, t)[0] / 100
        I["bea"]["consumer_spending"] = spend; M.bases = real
        return out
    groups = {**PARTS, "utilities": ["22"], "other": [x for x in com if x != "HS"], "all": com}
    margin = {"profit_all": {s: sect[s]["profit"] for s in M.SECT}, "profit_taxable": taxable}
    old = level("profit", now / tot["profit_taxable"], groups, taxable)
    after = {"e": tot["net_all"] - S_CORP["net"] - now, "b": S_CORP["net"] + OTHER_PRIVATE}
    def split(name, raised):    # the tax borne at first by (shares, private business), before any of it is shifted
        if name is None or name == "profit_taxable": return raised, 0.0
        if name == "profit_all":
            s = S_CORP["gain"] * np.exp(-M.CASES["middle"]["profit_loss"] * raised[1]) * raised[1] / 100
            return raised[0] - s, s
        s = S_CORP["receipts"] / tot["revenue"]
        return raised * (1 - s), raised * s
    res = {}
    for k, (base, kind, t) in OPTIONS.items():
        if t is None: t = y22["bases"][base]["cases"]["middle"]["lowest_rate"]["T2"]
        if base == "profit_all": d = tot["profit_ordinary"]; money = float(t / 100 * (d + (tot[base] - d) * np.exp(-M.CASES["middle"]["profit_loss"] * t)))
        else: money = float(tot[base] * t / 100 if kind == "profit" else M.raised(kind, t, tot, "middle"))
        new = level(kind, t / 100, groups, margin.get(base))
        px = {g: PASS[kind] * new[g] - PASS["profit"] * old[g] for g in groups}
        keep = {"food": px["food"], "housing": UTIL * px["utilities"], "medical": px["medical"], "transport": px["transport"], "civic": px["civic"], "internet": px["internet"], "other": px["other"]}
        row = {"base": base, "rate_pct": t, "raises_billion": round(money, 1), "consumer_prices_pct": round(100 * px["all"], 2), "px": {g: round(float(v), 5) for g, v in keep.items()}}
        ne, nb = split(base, (money, t) if base == "profit_all" else money)
        for w, sh in WORKERS.items():
            wn, wo = min(sh, 1 - PASS[kind]), sh
            oe = (ne * (1 - PASS[kind] - wn) - now * (1 - PASS["profit"] - wo)) / after["e"]
            row[w] = {"w": round((wn * money - wo * now) / COMPENSATION, 5), "e": round(float(oe), 5), "b": round(float(nb * (1 - PASS[kind] - wn) / after["b"]), 5)}
        row["u"] = round((money - now) * 1000 / ADULTS, 0) if k in MORE else 0
        res[k] = row
    out = {"note": "Generated by tools/build_company_tax_households.py; do not edit by hand.", "present_tax_billion": now,
           "after_tax_income_billion": {k: round(v, 1) for k, v in after.items()}, "options": res}
    text = json.dumps(out, indent=1) + "\n"
    if "--check" in sys.argv:
        ok = OUT.exists() and OUT.read_text() == text
        print("OK" if ok else "data/company-tax-households.json is out of date"); sys.exit(not ok)
    OUT.write_text(text)

if __name__ == "__main__":
    main()
