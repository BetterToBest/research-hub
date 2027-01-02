#!/usr/bin/env python3
"""PTH charter credit-rate and timeline study. Implements, without changes, the grids and
definitions in research-update prereg/housing-charter-credit-study.md.
Deterministic; no outside data; no random numbers. Illustrative only.
  python3 tools/charter_model.py          writes data/charter-credit-study.json
  python3 tools/charter_model.py --check  compares the file with a fresh run"""
import itertools, json, math, sys
from statistics import NormalDist
from pathlib import Path
N = 1000
Z = [NormalDist().inv_cdf((i + .5) / N) for i in range(N)]
def incomes(med, sig): return [med * math.exp(sig * z) for z in Z]
def quint(x):  # x ascending-by-income order; returns bottom and top quintile means
    k = N // 5; return sum(x[:k]) / k, sum(x[-k:]) / k
def clip(v): return max(0.0, min(1.0, v))
def fair(burdens):
    lo, hi = quint(burdens)  # incomes ascend, so index order is income order
    return min(1.0, hi / lo) if lo > 0 else 1.0
def mean(x): return sum(x) / len(x)

def pay_in():
    bases = [("flat", k) for k in (.6, .7, .8, .9, 1.0)] + [("income", s) for s in (.2, .25, .3)]
    rows = []
    for (kind, v), e in itertools.product(bases, (.5, .7, .8)):
        envs = []
        for R, cf, med, sig, rho in itertools.product((1500, 1800, 2200), (.6, .7, .8), (40000, 50000, 60000), (.6, .8), (.1, .3, .5)):
            inc = incomes(med, sig); c = cf * R
            ch = [v * R] * N if kind == "flat" else [v * i / 12 for i in inc]
            bur = [x * 12 / i for x, i in zip(ch, inc)]
            acc = mean([1.0 if b <= .3 + 1e-12 else 0.0 for b in bur])
            sur = mean(ch) - c
            sol = 0.0 if sur <= 0 else clip(sur / (rho * e * mean(ch)))
            envs.append(dict(R=R, cf=cf, med=med, sig=sig, rho=rho, s=(acc, fair(bur), sol)))
        rows.append(dict(choice=dict(basis=kind, value=v, equity=e), envs=envs))
    return rows

def buy_in():
    rows = []
    for b, e in itertools.product((.6, .7, .8, .9, 1.0), (.5, .7, .8)):
        envs = []
        for M, S, med, sig, rho in itertools.product((1200, 1500, 2000), (10000, 30000, 60000), (60000, 75000, 90000), (.6, .8), (.1, .3, .5)):
            inc = incomes(med, sig)
            stressed = [i for i in inc if M * 12 / i > .3]
            acc = 1.0 if not stressed else mean([1.0 if b * M * 12 / i <= .3 + 1e-12 else 0.0 for i in stressed])
            bur = [b * M * 12 / i for i in inc]
            sol = clip((S - 120 * (1 - b) * M) / (rho * e * b * M * 120))
            envs.append(dict(M=M, S=S, med=med, sig=sig, rho=rho, s=(acc, fair(bur), sol)))
        rows.append(dict(choice=dict(payment_share=b, equity=e), envs=envs))
    return rows

def sell_in():
    rows = []
    for y, kap in itertools.product((.02, .03, .04, .05), (0, .5, 1.0)):
        envs = []
        for V, r, o, q, med, sig, rho in itertools.product((250000, 400000, 600000), (.03, .05, .07), (.01, .02), (0, .03, .05), (60000, 75000, 90000), (.6, .8), (.1, .3, .5)):
            inc = incomes(med, sig)
            acc = 1.0 if y < q + o else 0.0
            bur = [y * V / i for i in inc]
            n = y - o - r
            sol = 0.0 if n <= 0 else (1.0 if kap == 0 else min(1.0, 10 * n / (rho * kap)))
            envs.append(dict(V=V, r=r, o=o, q=q, med=med, sig=sig, rho=rho, s=(acc, fair(bur), sol)))
        rows.append(dict(choice=dict(leaseback=y, credit_share=kap), envs=envs))
    return rows

WAGE = dict(maint=18, admin=24, health=35, teach=30, create=22)
MIX = dict(maint=.3, admin=.2, health=.2, teach=.15, create=.15)
SCHEMES = {"equal_per_hour_20": dict.fromkeys(WAGE, 20.0),
           "wage_x1": {t: float(w) for t, w in WAGE.items()},
           "paper_multipliers": {t: WAGE[t] * m for t, m in dict(maint=1.5, admin=2, health=2.5, teach=2, create=2).items()},
           "high_multipliers": {t: WAGE[t] * m for t, m in dict(maint=2, admin=3, health=3.5, teach=3, create=3).items()}}
def earn_in():
    rows = []
    for (name, cph), ms in itertools.product(SCHEMES.items(), (100, 250, 500)):
        envs = []
        for h, sh, rho in itertools.product((3, 10, 20, 40), (.5, .8), (.1, .3, .5)):
            hrs = incomes(h, sh)
            acc = sum(MIX[t] * mean([1.0 if 6 * x * cph[t] >= ms else 0.0 for x in hrs]) for t in MIX)
            fr = min(cph.values()) / max(cph.values())
            sol = min(1.0, sum(MIX[t] * WAGE[t] for t in MIX) / sum(MIX[t] * cph[t] for t in MIX))
            envs.append(dict(hours=h, sig_h=sh, rho=rho, s=(acc, fr, sol)))
        rows.append(dict(choice=dict(scheme=name, milestone=ms), envs=envs))
    return rows

WEIGHTS = {"equal": (1/3, 1/3, 1/3), "access": (.5, .25, .25), "fairness": (.25, .5, .25), "solvency": (.25, .25, .5)}
def summarize(rows):
    out = []
    for r in rows:
        S = [e["s"] for e in r["envs"]]; n = len(S)
        m = [mean([s[j] for s in S]) for j in range(3)]
        eq = [sum(s) / 3 for s in S]
        weighted = {k: sum(w * x for w, x in zip(ws, m)) for k, ws in WEIGHTS.items()}
        out.append(dict(choice=r["choice"], mean_access=m[0], mean_fairness=m[1], mean_solvency=m[2],
                        mean_equal=mean(eq), min_equal=min(eq),
                        balanced=(mean(eq) >= .5 and min(eq) >= .25),
                        share_below_025=sum(1 for s in S if min(s) < .25) / n,
                        weighted=weighted, n_env=n))
    tops = {k: [json.dumps(x["choice"]) for x in sorted(out, key=lambda x: -x["weighted"][k])[:3]] for k in WEIGHTS}
    return dict(choices=out, top3=tops)
def marginals(rows, dims):
    res = {}
    for d in dims:
        vals = sorted({e[d] for r in rows for e in r["envs"]})
        res[d] = {str(v): mean([sum(e["s"]) / 3 for r in rows for e in r["envs"] if e[d] == v]) for v in vals}
    return res
def run():
    P = dict(pay_in=(pay_in(), ("R", "cf", "med", "sig", "rho")), buy_in=(buy_in(), ("M", "S", "med", "sig", "rho")),
             sell_in=(sell_in(), ("V", "r", "o", "q", "med", "sig", "rho")), earn_in=(earn_in(), ("hours", "sig_h", "rho")))
    return {k: dict(summary=summarize(rows), marginal_equal_weight_mean=marginals(rows, dims)) for k, (rows, dims) in P.items()}
if __name__ == "__main__":
    f = Path(__file__).resolve().parent.parent / "data" / "charter-credit-study.json"
    txt = json.dumps(dict(note="Illustrative model; see research-update prereg/housing-charter-credit-study.md", results=run()), indent=1, sort_keys=True) + "\n"
    if "--check" in sys.argv: sys.exit(0 if f.read_text() == txt else 1)
    f.write_text(txt); print("wrote", f)
