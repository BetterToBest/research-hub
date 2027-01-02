"""Year-by-year accounts of one pay-in home's share of a trust (us-real-estate-transformation.html, Section 4 and Appendix A).

Deterministic: shares of households, not random draws. Amounts are nominal dollars of each year; with growth at 0 they are also constant.
Order of events each year: payments in, running costs, loan payment, repair deposit; shortfalls drawn from the operating reserve, which is
refilled before the payout fund gets anything; refinancing in its year if the lender's tests pass; credits recorded; households leave and
claims are fixed at the last published value and join the queue; assets are compared with all claims, and if they fall short every claim, queued or
current, is cut by the same share (one pool, each claim counted once); then the queue is paid from the payout fund and new households move in.
Money rules of Jan 2, 2027: reserve_months of costs are raised; paydown_months of them cut the loan on day one (not raised where there is no loan to cut),
repair_months start the repair fund, the rest is the operating reserve. All off = the first rules. Repairs are smooth here, so no repair money comes back.
Each year's cash and queue are reconciled (assert). cut_first=False pays the queue before the comparison, the order used before Jan 2, 2027.
"""

def pmt(p, r, n=360):
    i = r / 12
    return p * i / (1 - (1 + i) ** -n)

def bal(p, k, r, n=360):
    i = r / 12
    return p * (1 + i) ** k - pmt(p, r, n) * ((1 + i) ** k - 1) / i

BASE = dict(price=125_000, payment=1426.2, credit=.75, run=8950 / 12, repairs=40.0, vac=.05, rate=.072, cover=1.15, loan=None, reserve_months=18,
            cents=.15, protected=0.0, wait=5, exits=.10, early_exits=None, involuntary=0.0, cap=.5, hardship=0.0, ltv=.80, fee=.02, cap_rate=.072, refi_years=(10, 20), aid=0.0,
            extra_cost=0.0, grow_pay=0.0, grow_cost=0.0, grow_price=0.0, shocks={}, value_factor=1.0, write_down=True, cut_first=True, graduated=False, savings_rate=0.0, savings_admin=0.0, fund_rate=0.0, years=30,
            paydown_months=0, repair_months=0, target_grows=False)

def net_income(c, y=1):
    return c["payment"] * (1 + c["grow_pay"]) ** (y - 1) * (1 - c["vac"]) + c["aid"] - (c["run"] + c["repairs"] + c["extra_cost"]) * (1 + c["grow_cost"]) ** (y - 1)

def size_loan(net, c):
    return max(0.0, net / c["cover"]) / pmt(1, c["rate"])

def run(**kw):
    c = {**BASE, **kw}
    planned = {**c, "vac": kw.get("plan_vac", BASE["vac"] if "vac" in kw else c["vac"]), "extra_cost": 0.0, "aid": c["aid"]}
    loan0 = c["loan"] if c["loan"] is not None else min(c["price"], size_loan(net_income(planned), c))
    N = c["years"]
    debt = pmt(loan0, c["rate"]) if loan0 else 0.0
    month = c["run"] + c["repairs"] + debt
    opening = month * (c["reserve_months"] - c["paydown_months"] - c["repair_months"]); start_repair = month * c["repair_months"]
    paydown = min(loan0, month * c["paydown_months"])
    if paydown: loan0 -= paydown; debt = pmt(loan0, c["rate"]) if loan0 else 0.0
    def target_reserve(y): return opening + ((c["run"] + c["repairs"]) * (c["reserve_months"] - c["paydown_months"] - c["repair_months"]) * ((1 + c["grow_cost"]) ** (y - 1) - 1) if c["target_grows"] else 0.0)
    raised, first_loan = opening + start_repair + paydown, loan0
    reserve, fund, repair, loan, age = opening, 0.0, start_repair, loan0, 0
    homes = [1.0] + [0.0] * N                   # homes[t]: share of homes whose household has t full years
    cred = [0.0] * (N + 1)                      # credits recorded by that cohort
    acct = [0.0] * (N + 1)                      # protected accounts by cohort, owned by residents outright
    households = []                             # one entry per year's leavers with a claim: households, dollars, dollars paid within 12 months, cut, paid late
    interest_paid = 0.0
    value = c["cents"]                          # published value per credit
    queue, rows, waits = [], [], []
    asked = paid = cut = leavers = nothing = aid_total = 0.0; empty = 0.0; by_year_paid = []
    for y in range(1, N + 1):
        s = c["shocks"].get(y, {})
        gp, gc = (1 + c["grow_pay"]) ** (y - 1), (1 + c["grow_cost"]) ** (y - 1)
        occ = sum(homes)
        vac = s.get("vac", c["vac"])
        pay_in = c["payment"] * gp * s.get("income", 1) * 12 * occ
        rent, aid = pay_in * (1 - vac), c["aid"] * 12
        running = (c["run"] + c["extra_cost"]) * 12 * gc + s.get("cost", 0)
        deposit = c["repairs"] * 12 * gc
        interest_principal = debt * 12
        credit_new = pay_in * (1 - vac) * c["credit"]
        protect = credit_new * c["protected"]
        surplus = rent + aid - running - deposit - interest_principal - protect - c["savings_admin"] * 12 * occ + c["fund_rate"] * (max(0, reserve) + fund + repair)
        r0, f0 = reserve, fund
        if surplus < 0: reserve += surplus
        else:
            top = min(surplus, max(0.0, target_reserve(y) - reserve)); reserve += top; fund += surplus - top
        repair += deposit; spent = repair - start_repair if y % 10 == 0 else 0.0; repair -= spent
        age += 12; loan = max(0.0, bal(loan0, age, c["rate"])) if loan0 else 0.0
        trend = net_income(c, y)
        restricted = max(0.0, trend * 12 / c["cap_rate"]) * (c["value_factor"] if y >= 5 else 1)
        drawn = 0.0; fee = 0.0
        if y in c["refi_years"] and not s.get("no_refi") and reserve >= target_reserve(y) - 1:
            new = min(c["ltv"] * restricted, size_loan(trend * s.get("dscr", 1), c)); f = c["fee"] * new
            if new - loan - f > 0:
                drawn, fee = new - loan - f, f; fund += drawn; loan0 = loan = new; age = 0; debt = pmt(new, c["rate"])
        share = [h / occ if occ else 0 for h in homes]
        cred = [0.0] + [k + credit_new * w for k, w in zip(cred[:-1], share[:-1])]
        homes = [0.0] + homes[:-1]
        gain = [a * c["savings_rate"] for a in acct]; interest_paid += sum(gain)
        acct = [0.0] + [a + g + protect * w for a, g, w in zip(acct[:-1], gain[:-1], share[:-1])]
        due = 0.0; vested_gone = 0.0; prot_out = 0.0; gone = 0.0
        for t in range(1, N + 1):
            if not homes[t]: continue
            x = s.get("exits", c["early_exits"] if c["early_exits"] and t <= 3 else c["exits"]) + s.get("wave", 0)
            out = cred[t] * x
            top_value = max(0.0, value - c["protected"])
            vest = min(1.0, t / c["wait"]) if c["graduated"] else 1.0 if t >= c["wait"] else c["involuntary"]
            claim = out * top_value * vest
            if c["hardship"]:
                h = cred[t] * (1 - x) * .25 * c["hardship"]; claim += h * top_value; cred[t] -= h
            due += claim
            prot_out += acct[t] * x; acct[t] *= 1 - x; vested_gone += homes[t] * x * (1.0 if c["graduated"] else vest)
            leavers += homes[t] * x; nothing += homes[t] * x * (1 - vest) * (0 if c["protected"] or c["graduated"] else 1)
            gone += homes[t] * x; homes[t] *= 1 - x; cred[t] -= out
        if due: queue.append([y, due, len(households), False]); asked += due; households.append(dict(year=y, homes=vested_gone, asked=due, in_time=0.0, in_full=0.0, paid=0.0, cut=0.0))
        target = max(0.0, c["cents"] - c["protected"])
        def revalue():
            """One pool: eligible assets against every claim at its target or fixed amount. Returns the common share."""
            owed = sum(q[1] for q in queue)
            eligible = restricted + fund + repair - loan + min(0.0, reserve)
            want = sum(cred) * target + owed
            f = 1.0 if eligible >= want or want <= 0 or not c["write_down"] else max(0.0, eligible) / want
            if f < 1:
                for q in queue: households[q[2]]["cut"] += q[1] * (1 - f); q[1] *= f; q[3] = True
            return f, owed * (1 - f)
        if c["cut_first"]: f, lost = revalue(); cut += lost
        free = fund * c["cap"] if c["cap"] < 1 else fund
        q0 = sum(q[1] for q in queue)
        pay = min(q0, free); fund -= pay; left = pay; paid += pay + prot_out; by_year_paid.append(pay + prot_out)
        while queue and left > 1e-9:
            k = min(queue[0][1], left); queue[0][1] -= k; left -= k; waits.append((y - queue[0][0], k)); h = households[queue[0][2]]; h["paid"] += k
            if y - queue[0][0] <= 1: h["in_time"] += k; h["in_full"] += 0 if queue[0][3] else k
            if queue[0][1] < 1e-9: queue.pop(0)
        assert abs(q0 - pay - sum(q[1] for q in queue)) < 1e-6
        empty += gone
        if not s.get("no_entry"): homes[0] += empty; empty = 0.0
        # published value: eligible assets count the home at its restricted value and leave the operating reserve out
        if not c["cut_first"]: f, lost = revalue(); cut += lost
        owed = sum(q[1] for q in queue)
        vested, unvested = sum(cred[c["wait"]:]), sum(cred[:c["wait"]])
        newv = c["protected"] + target * f
        value = newv
        top_value = max(0.0, value - c["protected"])
        assert abs((reserve + fund) - (r0 + f0 + surplus + drawn - pay)) < 1e-6
        next_due = owed + sum(k * c["exits"] for k in cred[max(0, c["wait"] - 1):]) * top_value
        late = sum(q[1] for q in queue if q[0] < y)
        market = c["price"] * (1 + c["grow_price"]) ** (y - 1)
        rows.append(dict(year=y, payments_received=rent, outside_aid=aid, running_costs=running, repair_deposit=deposit, loan_payment=interest_principal,
                         surplus=surplus, refinancing_cash=drawn, refinancing_fee=fee, new_claims=due, paid_to_leavers=pay + prot_out,
                         operating_reserve=reserve, payout_fund=fund, repair_reserve=repair, home_restricted_value=restricted, home_market_value=market, loan=loan,
                         current_vested_claims=vested * top_value, current_unvested_claims=unvested * top_value, queued_claims=owed, queued_over_12_months=late, protected_savings=sum(acct),
                         published_cents=100 * value, net_stake_restricted=restricted + fund + repair + reserve - loan - (vested + unvested) * top_value - owed,
                         coverage_12_months=(fund * c["cap"] / next_due) if next_due > 1 else None))
    worst = max([w for w, _ in waits] + [N - q[0] for q in queue] + [0])
    return dict(rows=rows, opening_reserve=opening, opening_repair_fund=start_repair, paydown=paydown, raised=raised, loan_opening=first_loan,
                breach=any(r["queued_over_12_months"] > .01 * max(1, r["new_claims"]) and r["queued_over_12_months"] > 5 for r in rows) , worst_wait=worst,
                within_12_months_pct=round(100 * sum(k for w, k in waits if w <= 1) / asked) if asked else None,
                paid_total=paid, asked=asked, cut=cut, arrears_end=rows[-1]["queued_claims"], lowest_reserve=min(r["operating_reserve"] for r in rows),
                reserve_gone=next((r["year"] for r in rows if r["operating_reserve"] < 0), None), households=households, waits=waits, savings_interest=interest_paid, lowest_value=min(r["published_cents"] for r in rows),
                final_value=rows[-1]["published_cents"], leavers=leavers, nothing_pct=round(100 * nothing / leavers), payouts=by_year_paid)
