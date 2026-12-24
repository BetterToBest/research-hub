#!/usr/bin/env python3
"""Tables of economic-modeling-simulation.html, written from the simulation's release data (S139).

  python3 tools/build_economic_modeling.py [--check]     # needs BetterToBest/compassionism-simulation beside this repository

Writes what is inside each <!-- EMS:name -->...<!-- /EMS --> block. The numbers come from data/studies/r2-effects.json,
r2-backing.json, r2-financed.json, r2-work.json, r2-distribution.json, r2-curves.json (release v5.9.23, engine 50bc51d) and
cp-means.json, cp-cost.json, cp-parts.json, cp-children.json (the equal-cost and five-parts study, same engine; cash below full backing from the corrected rerun). The pilot
sample sizes are computed here from the stated assumptions. Nothing in a block is typed by hand.
"""
import json, math, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIM = os.path.join(os.path.dirname(ROOT), 'compassionism-simulation', 'data', 'studies')
PAGE = os.path.join(ROOT, 'economic-modeling-simulation.html')
DES = [('C2.2', 'Full coverage'), ('release design', 'Opt-in')]
CELLS = [(e, y) for e in ('Reference', 'Adverse', 'Stress') for y in (20, 40)]
PARTS = [('Basic Units and conversion', 'Creative Currency Octaves (Basic Units and conversion)'),
         (('Public Trust Foundations', 'Pass-Through Funding'), 'Public Trust Foundations'),
         (('Public Trust Housing', 'housing trusts'), 'Public Trust Housing'),
         (('Social Zone Harmonization', 'safe zones for the unhoused'), 'Social Zone Harmonization'),
         (('Citizens Internet Portal', "citizens' portal"), 'Citizens Internet Portal')]


def T(name):
    d = json.load(open(os.path.join(SIM, name + '.json')))
    return [dict(zip(d['columns'], r)) for r in zip(*d['data'])]


def num(x, n=1): return f'{x:.{n}f}'.replace('-', '−')
def usd(x): return ('−' if x < 0 else '') + '$' + format(abs(round(x)), ',')
def sgn(x, n=1): return ('+' if round(x, n) > 0 else '') + (num(x, n) if round(x, n) else num(0, n))
def table(head, rows): return ('\n<table>\n<thead><tr>' + ''.join(f'<th>{h}</th>' for h in head) + '</tr></thead>\n<tbody>\n'
                              + '\n'.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows) + '\n</tbody>\n</table>\n')


def pick(rows, start, **kw):
    for r in rows:
        if all(r[k] == v for k, v in kw.items()) and r['outcome' if 'outcome' in r else 'measure'].startswith(start): return r
    raise KeyError((start, kw))


def main_effects():
    e, out = T('r2-effects'), []
    for d, dn in DES:
        for env, y in CELLS:
            row = [dn, f'{env}, {y}']
            for k in ('basic living', 'cost of living', 'wealth poverty'):
                r = pick(e, k, design=d, environment=env, years=y)
                row.append(f'{num(r["no programme"])} → {num(r["programme"])} ({num(r["effect"])}; {num(r["lo95"])} to {num(r["hi95"])})')
            r = pick(e, 'median real', design=d, environment=env, years=y)
            row.append(f'+{usd(r["effect"])} ({usd(r["lo95"])} to {usd(r["hi95"])})')
            out.append(row)
    return table(['Design', 'Environment, years', 'Below 30 days of basic living, %', 'Below the cost of living, %', 'Too little wealth, %', 'Median real wealth, change'], out)


def backing():
    b, out = T('r2-backing'), []
    for s in (0.0, 0.25, 0.5, 0.75, 1.0):
        row = [f'{s*100:.0f}%']
        for d, _ in DES:
            g = [r for r in b if r['design'] == d and r['environment'] == 'Reference' and r['years'] == 20 and r['row'] == 'grid' and r['backed share (fraction of the payout)'] == s]
            row += [num(pick(g, 'programme inflation')['effect']), num(pick(g, 'cost of living')['effect']), '+' + usd(pick(g, 'median real')['effect'])]
        out.append(row)
    return table(['Share of the payout backed by new output', 'Full coverage: inflation, points a year', 'cost of living, points', 'median real wealth',
                  'Opt-in: inflation, points a year', 'cost of living, points', 'median real wealth'], out)


def financed():
    f, out = T('r2-financed'), []
    for d, dn in DES:
        for env, y in CELLS:
            g = lambda k: pick(f, k, design=d, environment=env, years=y)['estimate']
            out.append([dn, f'{env}, {y}', num(g('mean contribution')) + '%', sgn(g('basic living')), sgn(g('cost of living')), sgn(g('wealth poverty')),
                        ('+' if g('median real') > 0 else '') + usd(g('median real'))])
    return table(['Design', 'Environment, years', 'Mean contribution', 'Below 30 days of basic living, points', 'Below the cost of living, points', 'Too little wealth, points', 'Median real wealth'], out)


def work():
    w, s, out = T('r2-work'), T('r2-distribution'), []
    names = [(w, 'employment', 'Employed, % of adult-years'), (s, 'top 10% share of wealth', 'Top 10% share of wealth, %'), (s, 'bottom 50% share of wealth', 'Bottom 50% share of wealth, %'),
             (s, 'bottom 50% share of income', 'Bottom 50% share of money income, %'), (s, 'families in debt', 'Families in debt, %'),
             (s, 'stayed in the lowest wealth fifth', 'Stayed in the lowest wealth fifth, %'), (s, "labour's share", "Labor's share of money income, %")]
    for src, k, label in names:
        a, b = (pick(src, k, design=d, environment='Reference', years=20) for d, _ in DES)
        out.append([label, num(a['no programme']), f'{num(a["programme"])} ({sgn(a["effect"])})', f'{num(b["programme"])} ({sgn(b["effect"])})'])
    return table(['Measure (Reference, 20 years)', 'No program', 'Full coverage (change)', 'Opt-in (change)'], out)


def readings():
    c, out = T('r2-curves'), []
    for d, dn in DES:
        for k, label in (('basic living', 'Below 30 days of basic living, points'), ('cost of living', 'Below the cost of living, points'), ('wealth poverty', 'Too little wealth, points'), ('median real', 'Median real wealth')):
            r = next(x for x in c if x['design'] == d and x['environment'] == 'Reference' and x['years'] == 20 and x['outcome'].startswith(k) and 'contribution' not in x['outcome'])
            f = usd if k == 'median real' else num
            out.append([dn, label, f(r['main row']), f'{f(r["lowest reading"])} to {f(r["highest reading"])}', f'{r["readings keeping the sign"]} of {r["readings"]}'])
    return table(['Design', 'Outcome (change against no program)', 'Main reading', 'Range over all readings', 'Readings with the same sign'], out)


def _tables(title):
    """a table of the study's own published tables file (cells already carry the verdicts)"""
    s = open(os.path.join(os.path.dirname(os.path.dirname(SIM)), 'dev', 'reports', 'equal-cost-and-parts-tables.md'), encoding='utf-8').read()
    part = s.split('## ' + title + '\n')[1].split('\n## ')[0]
    return [[c.strip() for c in l.strip()[1:-1].split('|')] for l in part.splitlines() if l.startswith('|') and not l.startswith('|---')]


def cost(pay):
    out = []
    for name in ('Full-coverage design', 'Opt-in design'):
        rows = _tables(f'{name}, {pay}: Reference, 20 years')
        for r in rows[1:]:
            c = [x for x in r if x != '']
            if c[0] == 'No programme' and out: continue
            c = [x.replace('No programme', 'No program').replace('design better', 'design better').replace(' only', ' only') for x in c]
            if c[0] == name: c = [f'<strong>{x}</strong>' for x in c]
            out.append(c)
    return table(['Reference, 20 years', 'Cost per adult a year', 'Below 30 days of basic living, %', 'Below the cost of living, %', 'Too little wealth, %', 'Median real wealth', 'Inflation, points a year'], out)


def verdicts():
    out = []
    want = [('new money, fully backed', 'New money, fully backed'), ('new money, half backed', 'New money, half backed'), ('new money, not backed', 'New money, not backed'), ('a contribution', 'A contribution')]
    for n, dn in (('full-coverage design', 'Full coverage'), ('opt-in design', 'Opt-in')):
        rows = _tables(f'Against cash, all six cells: {n}')
        for k, label in want:
            for r in rows[1:]:
                if r[0] == k: out.append([dn, label, r[1]] + [x.replace('no material difference', 'level') for x in r[2:]])
    return table(['Design', 'Both paid for by', 'Compared with', 'Below 30 days of basic living', 'Below the cost of living', 'Too little wealth', 'Median real wealth', 'Inflation'], out)


def unequal():
    out = []
    for n, dn in (('full-coverage design', 'Full coverage'), ('opt-in design', 'Opt-in')):
        for r in _tables(f'Fully backed design against cash with less backing: {n}')[1:]:
            out.append([dn, r[0].replace('new money, ', '').capitalize(), r[1]] + [x.replace('no material difference', 'level') for x in r[2:]])
    return table(['Fully backed design', 'Cash is', 'Compared with', 'Below 30 days of basic living', 'Below the cost of living', 'Too little wealth', 'Median real wealth', 'Inflation'], out)


def partial():
    """cash below full backing, corrected rows; the superseded first figures in the source table are left out"""
    rows = _tables('Half backed and not backed, corrected: Reference, 20 years')
    want = ['', 'Backing', 'below the cost of living (points)', 'too little wealth (points)', 'Median real wealth, corrected', 'Inflation, corrected']
    at, out = [rows[0].index(w) for w in want], []
    for r in rows[1:]:
        c = [r[i] for i in at]
        out.append([f'<strong>{x}</strong>' for x in c] if c[0].endswith('design') else c)
    return table(['Reference, 20 years', 'Backing', 'Below the cost of living, %', 'Too little wealth, %', 'Median real wealth', 'Inflation, points a year'], out)


def parts():
    p, out = T('cp-parts'), []
    for key, label in PARTS:
        ks = key if isinstance(key, tuple) else (key,)
        row = [label]
        for d, _ in DES:
            for m in ('alone', 'added last'):
                r = next(x for x in p if x['environment'] == 'Reference' and x['years'] == 20 and x['design'] == d and x['measure'] == m and x['part'] in ks and x['outcome'].startswith('below the cost of living'))
                row.append(f'{sgn(r["effect"], 2)} ({num(r["lo95"], 2)} to {num(r["hi95"], 2)})')
        out.append(row)
    return table(['Part (change in the share below the cost of living, points; Reference, 20 years)', 'Full coverage: alone', 'added last', 'Opt-in: alone', 'added last'], out)


def children():
    rows = _tables('Children, paid for by new money, fully backed: Reference, 20 years')
    return table(['Reference, 20 years, new money, fully backed', "Below the family's cost of living, %", 'Below 30 days of basic living, %', 'Family has too little wealth, last year, %'],
                 [[x.replace('No programme', 'No program').replace(' only as the', ' only, beside the').replace('total cost as', 'total cost as') for x in r] for r in rows if r[-1][:1].isdigit()])


def pilot():
    e, icc, size, out = T('r2-effects'), 0.02, 100, []
    p0 = pick(e, 'cost of living', design='C2.2', environment='Reference', years=20)['no programme'] / 100
    for pts in (10, 5, 3):
        p1 = p0 - pts / 100
        n = math.ceil((1.959964 + 0.841621) ** 2 * (p0 * (1 - p0) + p1 * (1 - p1)) / (pts / 100) ** 2)
        de = 1 + (size - 1) * icc
        out.append([f'{pts} points', f'{n:,}', f'{math.ceil(n * de):,}', str(math.ceil(n * de / size))])
    return table(['Smallest fall in the share below the cost of living the pilot should detect', 'Adults per arm if people are assigned at random', 'Adults per arm if neighborhoods are', 'Neighborhoods per arm'], out)


BLOCKS = {'main': main_effects, 'backing': backing, 'financed': financed, 'work': work, 'readings': readings, 'cost-money': lambda: cost('paid for by new money, fully backed'),
          'cost-contribution': lambda: cost('paid for by a contribution'), 'verdicts': verdicts, 'partial': partial, 'unequal': unequal, 'parts': parts, 'children': children, 'pilot': pilot}

if __name__ == '__main__':
    s = open(PAGE, encoding='utf-8').read()
    new = re.sub(r'(<!-- EMS:([\w-]+) -->).*?(<!-- /EMS -->)', lambda m: m.group(1) + BLOCKS[m.group(2)]() + m.group(3), s, flags=re.S)
    if '--check' in sys.argv: sys.exit(0 if new == s else 'economic-modeling-simulation.html disagrees with the release data')
    open(PAGE, 'w', encoding='utf-8').write(new)
    print(len(re.findall('<!-- EMS:', new)), 'tables written')
