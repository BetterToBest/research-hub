#!/usr/bin/env python3
"""Calculations added to pth-independent-financing.html after the Dec 28, 2026 paper review.
Writes data/housing-review-examples.json. Usage: build_housing_review_examples.py [--check]
Pure arithmetic from stated inputs; no outside data. Every sweep value is a labelled assumption."""
import json, math, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
BASE = [("A", 180000, .065, 1400), ("B", 220000, .058, 1650), ("C", 150000, .072, 1200),
        ("D", 200000, .060, 1500), ("E", 160000, .068, 1300)]

def run(loans, extra, pooled, lapse=None, cap=1200):
    """Monthly simulation. extra: monthly added contribution per household. lapse: (household, first lapsed month).
    pooled: every payment goes to one pool, each open mortgage gets its own payment, the rest the highest rate first.
    Not pooled: each household pays its own payment plus its own extra on its own mortgage only.
    Returns interest, final month, and for each household the cash paid and the months it paid."""
    bal = {n: p for n, p, r, m in loans}; rate = {n: r / 12 for n, p, r, m in loans}
    pay = {n: m for n, p, r, m in loans}; order = sorted(bal, key=lambda n: -rate[n])
    paid = {n: [] for n in bal}; interest = 0.0; mo = 0
    while any(b > .005 for b in bal.values()) and mo < cap:
        mo += 1
        for n in bal:
            if bal[n] > 0: x = bal[n] * rate[n]; bal[n] += x; interest += x
        con = {n: (0 if lapse and lapse[0] == n and mo >= lapse[1] else extra) for n in bal}
        out = {n: 0.0 for n in bal}
        if pooled:
            avail = sum(pay.values()) + sum(con.values()); demand = 0.0
            for n in bal:
                if bal[n] > 0: q = min(bal[n], pay[n]); bal[n] -= q; avail -= q; demand += q
            for n in order:
                if avail > 0 and bal[n] > 0: q = min(bal[n], avail); bal[n] -= q; avail -= q; demand += q
            full = sum(pay.values()) + sum(con.values())
            for n in bal: out[n] = (pay[n] + con[n]) * demand / full
        else:
            for n in bal:
                if bal[n] > 0: q = min(bal[n], pay[n] + con[n]); bal[n] -= q; out[n] = q
        for n in bal: paid[n].append(out[n])
    return interest, mo, paid

def ledger_csv(loans=BASE, extra=640):
    """Month-by-month ledger of the pooled case: interest added, payment received and balance of each mortgage."""
    bal = {n: p for n, p, r, m in loans}; rate = {n: r / 12 for n, p, r, m in loans}
    pay = {n: m for n, p, r, m in loans}; order = sorted(bal, key=lambda n: -rate[n])
    names = [n for n, *_ in loans]
    lines = ["month," + ",".join(f"{n}_interest,{n}_paid,{n}_balance" for n in names) + ",pool_unused"]
    mo = 0
    while any(b > .005 for b in bal.values()) and mo < 1200:
        mo += 1; row = [str(mo)]; intr = {}; got = {n: 0.0 for n in names}
        for n in names:
            intr[n] = bal[n] * rate[n] if bal[n] > 0 else 0.0; bal[n] += intr[n]
        avail = sum(pay.values()) + extra * len(names)
        for n in names:
            if bal[n] > 0: q = min(bal[n], pay[n]); bal[n] -= q; avail -= q; got[n] += q
        for n in order:
            if avail > 0 and bal[n] > 0: q = min(bal[n], avail); bal[n] -= q; avail -= q; got[n] += q
        for n in names: row += [f"{intr[n]:.2f}", f"{got[n]:.2f}", f"{max(bal[n], 0):.2f}"]
        lines.append(",".join(row) + f",{avail:.2f}")
    return "\n".join(lines) + "\n"

def pv(flows, d):
    return sum(f / (1 + d / 12) ** (k + 1) for k, f in enumerate(flows))

def household_ledger(loans=BASE, extra=640):
    ii, im, ip = run(loans, extra, False); pi, pm, pp = run(loans, extra, True)
    rows = {}
    for n, *_ in loans:
        rows[n] = dict(months_independent=len([x for x in ip[n] if x > 0]), months_pooled=len([x for x in pp[n] if x > 0]),
                       cash_independent=round(sum(ip[n])), cash_pooled=round(sum(pp[n])),
                       pv4_independent=round(pv(ip[n], .04)), pv4_pooled=round(pv(pp[n], .04)))
        rows[n]["cash_difference_pooled_minus_independent"] = rows[n]["cash_pooled"] - rows[n]["cash_independent"]
        rows[n]["pv4_difference_pooled_minus_independent"] = rows[n]["pv4_pooled"] - rows[n]["pv4_independent"]
    return dict(interest_independent=round(ii), interest_pooled=round(pi), pooling_gain=round(ii - pi),
                last_month_independent=im, last_month_pooled=pm, households=rows,
                gain_per_household_per_month_if_spent_on_administration=round((ii - pi) / pm / 5, 2))

def sensitivity():
    cases = {"base (rates 5.8%-7.2%)": BASE,
             "similar rates (all 6.5%)": [(n, p, .065, m) for n, p, r, m in BASE],
             "dispersed rates (4%, 5%, 6.5%, 8%, 9%)": [(n, p, r, m) for (n, p, _, m), r in zip(BASE, (.04, .05, .065, .08, .09))],
             "staggered balances (half-paid loans A, B)": [("A", 90000, .065, 1400), ("B", 110000, .058, 1650)] + BASE[2:]}
    out = {}
    for k, L in cases.items():
        ii, im, _ = run(L, 640, False); pi, pm, _ = run(L, 640, True)
        out[k] = dict(interest_independent=round(ii), interest_pooled=round(pi), pooling_gain=round(ii - pi), last_month_pooled=pm)
    ii, _, _ = run(BASE, 640, False)
    for who, start in (("E", 37), ("B", 37)):
        li, lm, _ = run(BASE, 640, False, (who, start)); lp, pm, _ = run(BASE, 640, True, (who, start))
        out[f"household {who} stops its $640 from month {start} (both paths)"] = dict(
            interest_independent=round(li), interest_pooled=round(lp), pooling_gain=round(li - lp), last_month_pooled=pm)
    return out

def growth(targets=(66_000_000, 69_000_000)):
    """Years until a network reaches `target` households from a starting endowment housing 20 households per $1 million."""
    res = {}
    for label, endow in (("$10 million", 10e6), ("$1 billion", 1e9), ("$100 billion", 100e9)):
        s = endow / 1e6 * 20
        res[label] = {"households_at_start": round(s)}
        for name, g in (("doubling every year", 1.0), ("25% a year", .25), ("10% a year", .10), ("3.6% a year", .036)):
            ys = [math.log(t / s) / math.log(1 + g) for t in targets]
            res[label][name] = [round(min(ys), 1), round(max(ys), 1)]
    res["passive_rate_check"] = dict(yearly_savings=6000, reinvested_share=.30, cost_per_household=50000, rate=round(6000 * .30 / 50000, 4))
    return res

def pay_in_ledger():
    """One pay-in unit: monthly payment 1,200 (the paper's assumption). Sweep of costs not given in the paper."""
    pay = 1200; rows = []
    for price in (125000, 204000):
        for share in (0, .5, 1.0):
            for r in (.04, .06):
                for opex in (400, 700):
                    for vac in (.05, .10):
                        loan = price * share; i = r / 12; n = 360
                        ds = loan * i / (1 - (1 + i) ** -n) if loan else 0.0
                        surplus = pay * (1 - vac) - opex - ds
                        rows.append(dict(price=price, debt_share=share, rate=r, opex_month=opex, vacancy=vac,
                                         debt_service_month=round(ds), surplus_month=round(surplus),
                                         cash_equity_share_max=round(max(0.0, surplus) / pay, 3)))
    ok = [x for x in rows if x["surplus_month"] >= 960]
    best = max(x["surplus_month"] for x in rows)
    return dict(payment=pay, assumed_equity_share=.8, equity_per_month_assumed=960, cases=len(rows),
                cases_where_960_is_covered_by_cash=len(ok), best_surplus_month=best, rows=rows)

def pay_in_pr55_inputs():
    """Same ledger with the inputs of the government integration paper (draft): payment $1,426, operating cost $746 plus $40
    replacements a month, vacancy 5%, 7.2% over 30 years. Those inputs were taken from that paper, not opened here."""
    pay, opex, vac, r = 1426, 746 + 40, .05, .072; out = []
    for price in (125000, 204000):
        for share in (0, .5, 1.0):
            loan = price * share; i = r / 12
            ds = loan * i / (1 - (1 + i) ** -360) if loan else 0.0
            s = pay * (1 - vac) - opex - ds
            out.append(dict(price=price, debt_share=share, debt_service_month=round(ds), surplus_month=round(s),
                            cash_equity_share_max=round(max(0.0, s) / pay, 3)))
    return out

def instruments(outlay=10_000_000):
    """Equal philanthropic outlay, four instruments; homes started in year 1 and cumulative at year 20. Assumptions labelled."""
    out = {}
    for price in (125000, 204000):
        grant = outlay / price
        loan_rate = 0.0; term = 20; loan_total = outlay
        loan_repay_year = loan_total / term; loan_cum = outlay / price + sum((loan_repay_year) / price for _ in range(term - 1))
        g = {"first_loss_share": .15}
        guar_loans = outlay / g["first_loss_share"]; guar_homes = guar_loans * 0.75 / price
        endow_year = outlay * .04; endow_cum = endow_year * 20 / price
        out[f"price ${price:,}"] = dict(
            grant_homes_year1=round(grant), grant_homes_cumulative_20y=round(grant),
            zero_interest_loan_repaid_over_20y_homes_year1=round(grant), recycled_homes_cumulative_20y=round(loan_cum),
            guarantee_15pct_first_loss_homes_year1=round(guar_homes), guarantee_note="needs lenders to accept the guarantee; loans must still be repaid by rents",
            endowment_4pct_spending_homes_per_year=round(endow_year / price, 1), endowment_cumulative_20y=round(endow_cum))
    return out

def main():
    data = dict(note="Illustrative arithmetic for pth-independent-financing.html; see tools/build_housing_review_examples.py",
                household_ledger=household_ledger(), sensitivity=sensitivity(), growth=growth(), pay_in_ledger=pay_in_ledger(), pay_in_pr55_inputs=pay_in_pr55_inputs(), instruments=instruments())
    txt = json.dumps(data, indent=1, sort_keys=True) + "\n"; f = ROOT / "data" / "housing-review-examples.json"
    c = ROOT / "data" / "housing-example-ledger.csv"; ctxt = ledger_csv()
    if "--check" in sys.argv: sys.exit(0 if f.read_text() == txt and c.read_text() == ctxt else 1)
    f.write_text(txt); c.write_text(ctxt); print("wrote", f, c)
if __name__ == "__main__": main()
