#!/usr/bin/env python3
"""Read the published IRS and BEA workbooks into data/company-tax-inputs.json (2022) and
data/company-tax-inputs-years.json.gz (2018 to 2022), ledger S171.

Usage: company_tax_inputs.py IRS_DIR BEA_DIR
IRS_DIR holds YYco12, 21, 51, 52, 53 and 54ccr.xlsx from www.irs.gov/pub/irs-soi/, YY = 18 to 22 (tax years 2018 to 2022).
BEA_DIR holds the unzipped AllTablesIO.zip from apps.bea.gov/industry/iTables Static Files/ (tables dated Sep 2024).
"""
import functools, gzip, json, pathlib, re, sys
import openpyxl

OUT = pathlib.Path(__file__).resolve().parents[1] / "data"
clean = lambda s: " ".join(re.sub(r"\[\d\]", "", str(s)).split())
num = lambda v: v if isinstance(v, (int, float)) else 0
SUBS = {"food and beverage retailers": "Food and beverage retailers", "food and beverage stores": "Food and beverage retailers",
        "food, beverage, and liquor stores": "Food and beverage retailers", "new and used car dealers": "New and used car dealers",
        "other motor vehicle and parts dealers": "Other motor vehicle and parts dealers",
        "general merchandise retailers": "General merchandise retailers", "general merchandise stores": "General merchandise retailers"}
KEEP = ["Business receipts", "Total receipts", "Compensation of officers", "Salaries and wages", "Pension, profit-sharing, etc., plans",
        "Employee benefit programs", "Interest paid", "Interest", "Depreciation", "Depletion", "Amortization", "Taxes and licenses",
        "Net income (less deficit)", "Net income", "Repairs and maintenance", "Rents paid", "Advertising", "Bad debts", "Other deductions",
        "Foreign deemed income", "Income subject to tax", "Total income tax after credits", "Cost of goods sold", "Purchases", "Cost of labor"]

@functools.lru_cache(None)
def book(path):
    return openpyxl.load_workbook(path, data_only=True, read_only="IO" in path.name)

@functools.lru_cache(None)
def sheet(path, name=None):
    wb = book(path)
    return list((wb[name] if name else wb.active).iter_rows(values_only=True))

def table(path, top, cols, stop=None, keep=None):
    """{column name: {row label: value}}; the first row with a label is kept."""
    out = {c: {} for c in cols}
    for r in sheet(path)[top:stop]:
        if r[0] and any(isinstance(x, (int, float)) for x in r[1:]) and (not keep or clean(r[0]) in keep):
            for c, j in cols.items():
                v = r[j]    # "d" marks a cell the IRS withholds: null in the years file, 0 in the 2022 file (none of those is used)
                out[c].setdefault(clean(r[0]), None if keep and isinstance(v, str) and v.strip() == "d" else num(v))
    return out

def sectors(path, sub):
    rows = sheet(path)
    cols = {clean(c): j for j, c in enumerate(rows[4]) if c and j}
    for j, c in enumerate(rows[5] if sub else []):
        if c and clean(c).lower() in SUBS:
            cols["> " + SUBS[clean(c).lower()]] = j
    return cols

def year(irs, bea, y, keep=None):
    t = {n: irs / f"{y % 100}co{n}ccr.xlsx" for n in (51, 52, 53, 54, 12, 21)}
    make = sheet(bea / "IOMake_Before_Redefinitions_PRO_1997-2023_Summary.xlsx", str(y))
    use = sheet(bea / "IOUse_Before_Redefinitions_PRO_1997-2023_Summary.xlsx", str(y))
    ind, com = [r[0] for r in make[7:78]], list(make[5][2:75])
    ujcol = {c: j for j, c in enumerate(use[5]) if c}
    urow = {r[0]: r for r in use[7:80]}
    data = {"irs_all": table(t[51], 9, sectors(t[51], True), None, keep), "irs_with_net_income": table(t[52], 9, sectors(t[52], True), None, keep)}
    if keep:
        data["irs_ordinary"] = table(t[53], 9, sectors(t[53], False), None, keep)
        data["irs_ordinary_with_net_income"] = table(t[54], 9, sectors(t[54], False), None, keep)
    else:
        size = {clean(c): j for j, c in enumerate(sheet(t[21])[4]) if c and j > 1}; size["All"] = 1
        data["irs_taxed_directly_with_net_income"] = table(t[54], 9, {"All Industries": 1})
        data["irs_by_assets"] = table(t[21], 4, size)
    data["irs_cost_of_goods"] = table(t[12], 7, sectors(t[12], False), 18, keep)
    data["bea"] = {"industries": ind, "names": [r[1] for r in make[7:78]], "commodities": com,
        "make": [[num(x) for x in r[2:75]] for r in make[7:78]],
        "use": [[num(urow[c][ujcol[i]]) for i in ind] for c in com],
        "value_added": [num(use[84][ujcol[i]]) for i in ind], "output": [num(use[85][ujcol[i]]) for i in ind],
        "consumer_spending": [num(urow[c][ujcol["F010"]]) for c in com],
        "imports": [-num(urow[c][ujcol["F050"]]) for c in com], "exports": [num(urow[c][ujcol["F040"]]) for c in com]}
    return data

if __name__ == "__main__":
    irs, bea = map(pathlib.Path, sys.argv[1:3])
    (OUT / "company-tax-inputs.json").write_text(json.dumps(year(irs, bea, 2022), separators=(",", ":")) + "\n")
    years = {str(y): year(irs, bea, y, KEEP) for y in range(2018, 2023)}
    (OUT / "company-tax-inputs-years.json.gz").write_bytes(gzip.compress(json.dumps(years, separators=(",", ":")).encode(), 9, mtime=0))
