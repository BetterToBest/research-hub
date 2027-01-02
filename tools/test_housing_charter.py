#!/usr/bin/env python3
"""Charter cases checked in both housing models (us-real-estate-transformation.html, Appendix B). Run: python3 tools/test_housing_charter.py"""
import build_real_estate as B
import portability_sim as P
import real_estate_ledger as L

def led(**kw): return L.run(**{**B.SH, "refi_years": (), **kw})
def net(aid=0.0, **kw): return P.network(1, {**P.BASE, **kw}, aid)

def main():
    done = []
    def case(name, ok): assert ok, "FAILED: " + name; done.append(name)
    rows = led(cents=.15)["rows"]
    case("ledger: no cash before five full years, some at five", all(r["new_claims"] == 0 for r in rows[:4]) and rows[4]["new_claims"] > 0)
    case("ledger: no more than half the payout fund is paid in a year", all(r["paid_to_leavers"] <= (r["payout_fund"] + r["paid_to_leavers"]) / 2 + 1e-6 for r in rows))
    a, b = led(cents=.07)["rows"][0], led(cents=.07, aid=100)["rows"][0]
    case("ledger: outside aid earns no credits", a["current_unvested_claims"] == b["current_unvested_claims"])
    case("ledger: credits follow payments received, not payments due", abs(a["current_unvested_claims"] - B.PAY * .95 * .75 * 12 * .9 * .07) < 1e-6)   # a tenth left at year end
    r = led(cents=.40, loan=200_000)
    case("ledger: negative net assets give a value of zero, never below", r["lowest_value"] == 0 and min(x["published_cents"] for x in r["rows"]) >= 0)
    case("ledger: with no claims nothing is cut and the target stands", abs(led(cents=.07, credit=0.0, loan=200_000)["lowest_value"] - 7) < 1e-9)
    case("ledger: every move forced, nobody leaves with nothing", led(cents=.07, involuntary=1.0)["nothing_pct"] == 0)
    case("ledger: gradual vesting leaves nobody past a year with nothing", led(cents=.07, graduated=True)["nothing_pct"] == 0)
    a, b = L.run(**{**B.SH, "cents": .15}), B.charter(cents=.15, refi_years=())
    case("present money rules: the same money is raised as under the first rules", abs(a["opening_reserve"] - b["raised"]) < 1e-6)
    case("present money rules: nine months cut the loan, six and three are kept", abs(b["paydown"] - 9 * B.MONTH) < 1e-6 and abs(b["opening_reserve"] - 6 * B.MONTH) < 1e-6 and abs(b["opening_repair_fund"] - 3 * B.MONTH) < 1e-6)
    n = B.charter(cents=.15, refi_years=(), loan=0)
    case("present money rules: with no loan only nine months are raised", abs(n["raised"] - 9 * (B.RUN + B.RES)) < 1e-6)
    case("present money rules: the first year's interest is 2% of the money kept", abs(b["rows"][0]["surplus"] - B.charter(cents=.15, refi_years=(), fund_rate=0.0)["rows"][0]["surplus"] - B.REAL * B.KEPT) < 1e-6)
    off = L.run(**{**B.SH, "cents": .15, "paydown_months": 0, "repair_months": 0, "fund_rate": 0.0, "target_grows": True})
    case("present money rules: all switched off gives the first rules", off["rows"] == a["rows"])
    h0, h1 = led(cents=.07), led(cents=.07, hardship=.2)
    case("ledger: a hardship draw removes its credits at once", h1["rows"][0]["current_unvested_claims"] < h0["rows"][0]["current_unvested_claims"] and h1["rows"][0]["new_claims"] > 0)
    case("households: every move forced, nobody leaves with nothing", net(forced=1.0)["nothing"] == 0)
    case("households: wait leaves some with nothing, gradual vesting fewer", 0 < net(gradual=True)["nothing"] < net()["nothing"])
    case("households: hardship draws are recorded as claims", net(hardship=1.0)["hard"][0] > 0 and net()["hard"][0] == 0)
    case("households: savings accounts are never late and never claims", net(cents=0.0, savings=.05)["trusts_missed"] == 0 and net(cents=0.0, savings=.05)["cashed"] > 0)
    case("households: with one trust there is nowhere to move", net(trusts=1)["met"] == 0)
    case("households: credits of returning residents revive and are paid when they vest", net(returns=1.0)["cashed"] != net()["cashed"] and net(returns=1.0)["nothing"] < net()["nothing"])
    for n in done: print("ok  " + n)
    print(f"{len(done)} charter cases pass")

if __name__ == "__main__": main()
