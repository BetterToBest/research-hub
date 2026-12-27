#!/usr/bin/env python3
"""Recompute the worked figures of optimal-transfer-design.html (Sections 4.6 and 8.2).

Writes data/transfer-design-examples.json. Usage: build_transfer_design.py [--check]
Pure arithmetic: no outside data except the spending share named below. The clustering
values are planning assumptions, swept, not estimates.
"""
import json, math, pathlib, sys
from statistics import NormalDist

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / 'data' / 'transfer-design-examples.json'
B = 1200          # basic units a month (design parameter)
SHARE = 0.4347    # food, housing with utilities, and medical care in MIT's 2026 single-adult budget,
                  # as used in compassionism-simulation dev/reports/c22-coverage-adequacy.md
Y = 500           # example: other income a month


def example():
    """Section 4.6: a person who would spend SHARE of any budget on essentials."""
    total = Y + B
    ess = SHARE * total
    short = B - ess   # units the person would rather hold as money
    return {
        'basic_units': B, 'essentials_share': SHARE, 'other_income': Y,
        'cash_budget': total, 'cash_essentials': round(ess), 'cash_other': round(total - ess),
        'units_essentials': B, 'units_other': Y,
        'units_converted_to_match_cash': {str(m): round(short / m) for m in (1, 2, 4)},
        'other_income_above_which_units_equal_cash': round(B * (1 - SHARE) / SHARE),
        'payout_if_match_at_rate': {str(m): round(B + (m - 1) * short / m) for m in (1, 2, 4)},
    }


def per_arm(p1, cut, alpha=0.05, power=0.80):
    """Households per arm, two proportions, two-sided test, individual randomization."""
    z = NormalDist().inv_cdf
    p2 = p1 * (1 - cut)
    return (z(1 - alpha / 2) + z(power)) ** 2 * (p1 * (1 - p1) + p2 * (1 - p2)) / (p1 - p2) ** 2


def clusters(n, icc, m):
    """Communities per arm when m households are surveyed in each (design effect 1 + (m-1) icc)."""
    return math.ceil(n * (1 + (m - 1) * icc) / m)


def power():
    m = 100
    out = {'alpha': 0.05, 'power': 0.80, 'households_per_community': m, 'rows': []}
    for p1, cut in ((0.35, 0.10), (0.35, 0.20), (0.35, 0.30), (0.35, 0.50)):
        n = per_arm(p1, cut)
        out['rows'].append({'starting_poverty': p1, 'relative_cut': cut, 'households_per_arm': math.ceil(n),
                            'communities_per_arm': {str(r): clusters(n, r, m) for r in (0.01, 0.02, 0.05)}})
    n = per_arm(0.35, 0.10)
    out['largest_icc_with_25_communities_per_arm'] = round(25 / n, 4)
    return out


def main():
    txt = json.dumps({'source': 'tools/build_transfer_design.py', 'example_4_6': example(), 'power_8_2': power()}, indent=1) + '\n'
    if '--check' in sys.argv:
        sys.exit(0 if OUT.read_text() == txt else 'data/transfer-design-examples.json is out of date')
    OUT.write_text(txt)


if __name__ == '__main__':
    main()
