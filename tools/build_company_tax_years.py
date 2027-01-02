#!/usr/bin/env python3
"""The company tax comparison for 2018 to 2022 and for three profit bases (ledger S171; plan amendment 2).

Uses the rules, cases and price model of build_company_tax.py. Input: data/company-tax-inputs-years.json.gz.
Writes data/company-tax-years.json. Usage: build_company_tax_years.py [--check]
"""
import gzip, json, pathlib, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import build_company_tax as M

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "company-tax-years.json"
Y = json.loads(gzip.decompress((ROOT / "data" / "company-tax-inputs-years.json.gz").read_bytes()))
ALL, r1, r2 = M.ALL, M.r1, M.r2
BASES = {"revenue": "revenue", "value_added": "value_added", "profit_all": "profit", "profit_ordinary": "profit", "profit_taxable": "profit"}
TOP = {"revenue": 15, "value_added": 20, "profit": 40}

def key(d, s): return s if s in d else next(k for k in d if k.lower() == s.lower())

def filled(table, item, guide, sect, allkey):
    """{sector: value} in billions, and the withheld sectors, which share the unpublished remainder in proportion to guide."""
    get = lambda s: next(table[key(table, s)][x] for x in item if x in table[key(table, s)])
    v = {s: get(s) for s in sect}
    gone = [s for s in sect if v[s] is None]
    rest, base = get(allkey) - sum(x for x in v.values() if x is not None), sum(max(guide[s], 0) for s in gone)
    for s in gone: v[s] = rest * max(guide[s], 0) / base if base else 0
    return {s: x / 1e6 for s, x in {**v, allkey: get(allkey)}.items()}, gone

def one_year(I, receipts_2022):
    M.I, M.A, M.P, M.G, M.B = I, I["irs_all"], I["irs_with_net_income"], I["irs_cost_of_goods"], I["bea"]
    M.SECT = [s for s in M.A if s.lower() != ALL.lower() and s[0] != ">"]
    assert len(M.SECT) == 19
    O, OP = I["irs_ordinary"], I["irs_ordinary_with_net_income"]
    allkey = next(k for k in M.A if k.lower() == ALL.lower())
    net, gain = ("Net income (less deficit)",), ("Net income", "Net income (less deficit)")
    allnet = {s: M.A[s][net[0]] for s in M.SECT}
    pa, g1 = filled(M.P, gain, allnet, M.SECT, allkey)
    po, g2 = filled(OP, gain, pa, M.SECT, allkey)
    no, g3 = filled(O, net, allnet, M.SECT, allkey)
    for t in (M.A, M.G):    # 0 for a few withheld deductions (listed in the plan, amendment 3); receipts, profit and tax base are never withheld here
        for d in t.values(): d.update({k: 0 for k, v in d.items() if v is None})
    for s in M.SECT + [allkey]: M.P[key(M.P, s)]["Net income"] = pa[s] * 1e6
    unscored = {"revenue": [], "value_added": [], "profit_all": g1, "profit_ordinary": sorted({*g2, *g3}), "profit_taxable": g3}
    S = {}
    for s in [allkey] + M.SECT:
        b = M.bases(s)
        S[s] = {"revenue": b["revenue"], "value_added": b["value_added"], "profit_all": b["profit"],
                "profit_ordinary": po[s], "profit_taxable": M.A[s]["Income subject to tax"] / 1e6,
                "net_all": b["net_profit"], "net_ordinary": no[s], "tax_now": b["tax_now"]}
    tot = S[allkey]; sect = M.SECT
    target = {"T1": tot["tax_now"], "T2": 850 * tot["revenue"] / receipts_2022}
    real = M.bases
    P = {}
    for b, kind in BASES.items():
        if kind == "profit":    # the price model reads the sector margin from bases()
            M.bases = lambda s, b=b: {**real(s), "profit": S[s][b]}
        P[b] = M.price_model()[0]; M.bases = real
    full = {b: {} for b in BASES}
    now = P["profit_taxable"]("profit", tot["tax_now"] / tot["profit_taxable"])[0]
    out = {"targets_billion": {k: r1(v) for k, v in target.items()}, "bases_billion": {k: r1(v) for k, v in tot.items()},
           "present_tax_price_effect_if_fully_passed_on_pct": r2(now), "bases": {},
           "present_tax_share_of_net_profit_pct": {s: r1(100 * S[s]["tax_now"] / S[s]["net_ordinary"]) if s not in g3 and S[s]["net_ordinary"] > 0 else None for s in sect}}
    for b, kind in BASES.items():
        net = "net_ordinary" if b in ("profit_ordinary", "profit_taxable") else "net_all"
        losers = [s for s in sect if S[s][net] <= 0 and s not in unscored[b]]
        load = {s: S[s][b] / S[s][net] for s in sect if S[s][net] > 0 and s not in unscored[b]}     # share of net profit taken per unit of rate
        worst = max(load, key=load.get)
        cap = r2(min(TOP[kind], 50 / load[worst]))
        res = {"worst_sector": worst, "sectors_with_net_loss": losers, "sectors_withheld": unscored[b], "highest_rate_by_profit_cap": cap, "cases": {}}
        for case, c in M.CASES.items():
            s = c["profit_loss"]
            direct = tot["profit_ordinary"]
            def raised(t):
                if kind != "profit": return M.raised(kind, t, tot, case)
                x = np.exp(-s * max(0, t - 21))
                return t / 100 * (tot[b] * x if b != "profit_all" else direct * x + (tot[b] - direct) * np.exp(-s * t))
            need = {T: M.first(lambda t: raised(t) >= v, TOP[kind]) for T, v in target.items()}
            over = M.first(lambda t: P[b](kind, t / 100)[0] * c["pass"][kind] > 2, TOP[kind])
            pcap = TOP[kind] if over is None else r2(over - .01)
            row = {"lowest_rate": need, "price_cap_rate": pcap, "range": {}}
            for T, n in need.items():
                row["range"][T] = [n, min(cap, pcap)] if n and n <= min(cap, pcap) else None
                if n and case == "middle":
                    g = P[b](kind, n / 100)[0] * c["pass"][kind]
                    row.setdefault("price_rise_at_lowest_rate_pct", {})[T] = {"gross": r2(g), "net_of_present_tax": r2(g - now * M.CASES[case]["pass"]["profit"])}
            res["cases"][case] = row
        out["bases"][b] = res
    return out

def common(years, b, T, cases):
    rs = [y["bases"][b]["cases"][c]["range"][T] for y in years.values() for c in cases]
    if any(r is None for r in rs): return None
    lo, hi = max(r[0] for r in rs), min(r[1] for r in rs)
    return [lo, hi] if lo <= hi else None

def main():
    rec = Y["2022"]["irs_all"]; rec = rec[next(k for k in rec if k.lower() == ALL.lower())]["Business receipts"] / 1e6
    years = {y: one_year(I, rec) for y, I in Y.items()}
    out = {"note": "Generated by tools/build_company_tax_years.py; do not edit by hand.", "years": years,
           "holds_across_years_middle": {b: {T: common(years, b, T, ["middle"]) for T in ("T1", "T2")} for b in BASES},
           "holds_across_years_and_cases": {b: {T: common(years, b, T, list(M.CASES)) for T in ("T1", "T2")} for b in BASES}}
    text = json.dumps(out, indent=1) + "\n"
    if "--check" in sys.argv:
        ok = OUT.exists() and OUT.read_text() == text
        print("OK" if ok else "data/company-tax-years.json is out of date"); sys.exit(not ok)
    OUT.write_text(text)

if __name__ == "__main__":
    main()
