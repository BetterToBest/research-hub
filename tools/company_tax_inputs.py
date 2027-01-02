#!/usr/bin/env python3
"""Read the published IRS and BEA workbooks into data/company-tax-inputs.json (ledger S171).

Usage: company_tax_inputs.py IRS_DIR BEA_DIR
IRS_DIR holds 22co51ccr, 22co52ccr, 22co54ccr, 22co12ccr, 22co21ccr (.xlsx) from www.irs.gov/pub/irs-soi/ (tax year 2022).
BEA_DIR holds the unzipped AllTablesIO.zip from apps.bea.gov/industry/iTables Static Files/ (tables dated Sep 2024).
"""
import json, pathlib, sys
import openpyxl

irs, bea = map(pathlib.Path, sys.argv[1:3])
OUT = pathlib.Path(__file__).resolve().parents[1] / "data" / "company-tax-inputs.json"
clean = lambda s: " ".join(str(s).replace("[1]", "").split())
num = lambda v: v if isinstance(v, (int, float)) else 0

def sheet(path, name=None):
    wb = openpyxl.load_workbook(path, data_only=True)
    return list((wb[name] if name else wb.active).iter_rows(values_only=True))

def table(path, top, cols, stop=None):
    """{column name: {row label: value}}; the first row with a label is kept."""
    rows = sheet(path)
    out = {c: {} for c in cols}
    for r in rows[top:stop]:
        if r[0] and any(isinstance(x, (int, float)) for x in r[1:]):
            for c, j in cols.items():
                out[c].setdefault(clean(r[0]), num(r[j]))
    return out

def sectors(path, hdr, sub):
    rows = sheet(path)
    cols = {clean(c): j for j, c in enumerate(rows[hdr]) if c and j}
    if sub:
        for j, c in enumerate(rows[sub]):
            if c and clean(c) in ("Food and beverage retailers", "New and used car dealers", "General merchandise retailers",
                                  "Other motor vehicle and parts dealers"):
                cols["> " + clean(c)] = j
    return cols

T51, T52, T12, T21 = (irs / f"22co{n}ccr.xlsx" for n in (51, 52, 12, 21))
c51 = sectors(T51, 4, 5)
size = {clean(c): j for j, c in enumerate(sheet(T21)[4]) if c and j > 1}; size["All"] = 1
make = sheet(bea / "IOMake_Before_Redefinitions_PRO_1997-2023_Summary.xlsx", "2022")
use = sheet(bea / "IOUse_Before_Redefinitions_PRO_1997-2023_Summary.xlsx", "2022")
ind = [r[0] for r in make[7:78]]
com = list(make[5][2:75])
ujcol = {c: j for j, c in enumerate(use[5]) if c}
urow = {r[0]: r for r in use[7:80]}
data = {
    "irs_all": table(T51, 9, c51), "irs_with_net_income": table(T52, 9, sectors(T52, 4, 5)),
    "irs_taxed_directly_with_net_income": table(irs / "22co54ccr.xlsx", 9, {"All Industries": 1}),
    "irs_cost_of_goods": table(T12, 7, sectors(T12, 4, None), 18), "irs_by_assets": table(T21, 4, size),
    "bea": {"industries": ind, "names": [r[1] for r in make[7:78]], "commodities": com,
            "make": [[num(x) for x in r[2:75]] for r in make[7:78]],
            "use": [[num(urow[c][ujcol[i]]) for i in ind] for c in com],
            "value_added": [num(use[84][ujcol[i]]) for i in ind], "output": [num(use[85][ujcol[i]]) for i in ind],
            "consumer_spending": [num(urow[c][ujcol["F010"]]) for c in com],
            "imports": [-num(urow[c][ujcol["F050"]]) for c in com], "exports": [num(urow[c][ujcol["F040"]]) for c in com]},
}
OUT.write_text(json.dumps(data, separators=(",", ":")) + "\n")
print("wrote", OUT.name, OUT.stat().st_size)
