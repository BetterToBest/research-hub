#!/usr/bin/env python3
"""Recompute the figures of integrated-digital-governance.html from its own inputs (step S139).

Writes data/integrated-governance.json. Usage: build_integrated_governance.py [--check]
BUDGET and PHASES are the planning figures printed in Section 7. ZONES is the illustration of Section 4.3:
its settings are assumed, it is not calibrated to any place, and it holds no random draw.
"""
import json, math, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "integrated-governance.json"

# $ billion: years 1-2, years 3-5
BUDGET = {"technology": (2.1, 1.8), "ptf_property": (8.7, 12.3), "cco_distribution": (4.2, 18.6),
          "personnel": (1.9, 3.1), "legal": (0.8, 0.6)}
# participants, months at that scale (phase 4 keeps phase 3's scale: the plan names no larger one)
PHASES = [(1_000, 9), (10_000, 12), (100_000, 24), (100_000, 15)]
# Compassionism Simulation v5.9.23, Reference, 20 years, fully backed: cost per adult a year (all adults, joined or not)
MODEL_COST = {"full_coverage": 80_835, "full_coverage_basic_units_only": 16_758,
              "opt_in": 38_267, "opt_in_basic_units_only": 12_107}
HOME_PRICES = (300_000, 400_000)   # assumed cost of a home bought by a foundation
SURPLUS = 89e9                     # the first edition's Year 10 surplus
ZONES, GROUPS, YEARS, MOBILITY = 10, 2, 20, 0.10


def zone_run(pull, start_gap, open_share=0.0):
    """Section 4.3's flows for two equal groups of residents in equal zones.

    F_ij = M * Z_i * f * g(Z_i / C_i), g(x) = x, f = 1 / (1 + exp(-pull * (own share in j - own share in i))).
    pull = 0 means residents ignore who lives where. open_share = share of moves made without regard to group.
    Returns the dissimilarity index at the start and after YEARS (0 = evenly mixed, 1 = fully separate).
    """
    n = ZONES
    z = [[0.5 + start_gap * (1 if k % 2 else -1) / 2, 0.5 - start_gap * (1 if k % 2 else -1) / 2] for k in range(n)]
    cap = 1.0

    def dissim():
        a, b = sum(r[0] for r in z), sum(r[1] for r in z)
        return 0.5 * sum(abs(r[0] / a - r[1] / b) for r in z)
    d0, steps = dissim(), 12
    for _ in range(YEARS * steps):
        tot = [sum(r) for r in z]
        share = [[r[h] / t for h in range(GROUPS)] for r, t in zip(z, tot)]
        new = [r[:] for r in z]
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                for h in range(GROUPS):
                    f = 1 / (1 + math.exp(-pull * (share[j][h] - share[i][h])))
                    f = open_share * 0.5 + (1 - open_share) * f
                    m = MOBILITY / steps / (n - 1) * 2 * z[i][h] * f * (tot[i] / cap)
                    new[i][h] -= m
                    new[j][h] += m
        z = new
    assert abs(sum(map(sum, z)) - n) < 1e-9 and min(map(min, z)) > 0
    return round(d0, 3), round(dissim(), 3)


def engagement(x):
    """Section 4.2: the bounded form, P = x / (1 + x)."""
    return x / (1 + x)


def main():
    early, late = (round(sum(v[i] for v in BUDGET.values()), 1) for i in (0, 1))
    years = sum(p * m / 12 for p, m in PHASES)
    cco = sum(BUDGET["cco_distribution"]) * 1e9
    odds = lambda p: p / (1 - p)
    return {
        "note": "Computed by tools/build_integrated_governance.py. Budget, phases, home prices and zone settings are planning inputs or assumptions, not findings.",
        "budget_busd": {"years_1_2": early, "years_3_5": late, "total": round(early + late, 1),
                        "by_line": {k: round(sum(v), 1) for k, v in BUDGET.items()}},
        "participant_years": round(years),
        "cco_line_per_participant_year": round(cco / years),
        "cco_line_if_priced_at_model_cost_busd": {k: round(v * years / 1e9, 1) for k, v in MODEL_COST.items()},
        "homes_the_property_line_buys": {str(p): round(sum(BUDGET["ptf_property"]) * 1e9 / p) for p in HOME_PRICES},
        "surplus": {"per_participant_at_plan_scale": round(SURPLUS / PHASES[-1][0]),
                    "participants_needed_at_1000_each": round(SURPLUS / 1000)},
        "engagement_odds_multiple_55_to_85": round(odds(0.85) / odds(0.55), 1),
        "network_value_10x_people": {"square_law": 100, "n_log_n_from_100k": round(10 * math.log(1e6) / math.log(1e5), 1)},
        "zones_dissimilarity": {
            "from_nearly_mixed": {str(b): zone_run(b, 0.10) for b in (0, 2, 4, 6, 8)},
            "from_half_separated": {str(b): zone_run(b, 0.50) for b in (0, 2, 4, 6, 8)},
            "from_nearly_mixed_half_of_moves_open": {str(b): zone_run(b, 0.10, 0.5) for b in (0, 2, 4, 6, 8)},
        },
    }


if __name__ == "__main__":
    text = json.dumps(main(), indent=1) + "\n"
    if "--check" in sys.argv:
        ok = OUT.exists() and OUT.read_text() == text
        print("integrated-governance.json", "matches" if ok else "is out of date")
        sys.exit(0 if ok else 1)
    OUT.write_text(text)
    print("wrote", OUT.relative_to(ROOT))
