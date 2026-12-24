#!/usr/bin/env python3
"""Recompute the figures of citizens-internet-portal.html from its own inputs (step S142).

Writes data/citizens-portal.json. Usage: build_citizens_portal.py [--check]
SCENARIO holds the assumed levels printed in Section 6.6 of the December 2025 full text
(v1/papers/pdfs/citizens-internet-portal.pdf). They are assumptions, not measurements.
"""
import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "citizens-portal.json"

SPENDING = {"2000": 3.08, "2008": 5.29, "2020": 14.4}  # $ billion, OpenSecrets; 2020 read in a press report

# measure: baseline, CCO-PTF only, CIP only, all together (low, high)
SCENARIO = {
    "economic_vulnerability": [[35, 35], [5, 5], [35, 35], [5, 5]],
    "vote_buying": [[15, 15], [2, 2], [12, 12], [0.5, 0.5]],
    "manipulation": [[25, 40], [18, 28], [15, 25], [3, 8]],
    "detection": [[15, 20], [28, 35], [45, 60], [75, 88]],
    "accountability": [[3, 5], [8, 12], [35, 45], [62, 78]],
}
PENALTY = {"now": (0.15, 1_000_000, 0.05), "cip": (0.75, 5_000_000, 0.62)}
GUARD = {"corps": [500, 2000], "cost_each": 250_000}


def interaction(rows):
    """Is the assumed joint result bigger than the two assumed single effects combined?"""
    b, e, c, j = (sum(r) / 2 for r in rows)
    return {"baseline": b, "ccoptf_only": e, "cip_only": c, "together": j,
            "change_pct": round(100 * (j / b - 1)),
            "added_effects_give": round(b + (e - b) + (c - b), 1),
            "multiplied_effects_give": round(b * (e / b) * (c / b), 1)}


def cost(p, fine, conv):
    return p * fine * conv


def main():
    now, cip = cost(*PENALTY["now"]), cost(*PENALTY["cip"])
    sweep = {f"detect {d:.0%}, convict {v:.0%}": round(cost(d, 5_000_000, v) / now, 1)
             for d in (0.15, 0.30, 0.50, 0.75) for v in (0.05, 0.20, 0.62)}
    return {
        "note": "Computed by tools/build_citizens_portal.py. The scenario and penalty inputs are assumptions.",
        "spending_growth_pct": {"2000-2020": round(100 * (SPENDING["2020"] / SPENDING["2000"] - 1)),
                                "2008-2020": round(100 * (SPENDING["2020"] / SPENDING["2008"] - 1))},
        "scenario": {k: interaction(v) for k, v in SCENARIO.items()},
        "expected_penalty": {"now": round(now), "cip": round(cip), "ratio": round(cip / now),
                             "from_detection": 5.0, "from_fine": 5.0, "from_conviction": round(0.62 / 0.05, 1),
                             "ratio_with_5m_fine": sweep},
        "guard_budget_musd": [n * GUARD["cost_each"] / 1e6 for n in GUARD["corps"]],
        # k independent people could each expose a scheme; each is silenced with chance q
        "chance_all_silenced_pct": {f"{q:.0%}": {str(k): round(100 * q ** k, 1) for k in (1, 3, 5, 10, 20)}
                                    for q in (0.5, 0.8, 0.9)},
        # as above, but with chance c one common cause silences everyone at once
        "with_10pct_common_cause_pct": {f"{q:.0%}": {str(k): round(100 * (0.1 + 0.9 * q ** k), 1) for k in (1, 3, 5, 10, 20)}
                                        for q in (0.5, 0.8, 0.9)},
        # chance that at least one of n guardians misuses individual authority in a year
        "chance_any_misuse_pct": {f"{r:.1%}": {str(n): round(100 * (1 - (1 - r) ** n), 1) for n in (500, 2000)}
                                  for r in (0.001, 0.01)},
        "network_value_ratio_10x_people": round((0.3 * 1e14) / (0.3 * 1e12)),
    }


if __name__ == "__main__":
    text = json.dumps(main(), indent=1) + "\n"
    if "--check" in sys.argv:
        ok = OUT.exists() and OUT.read_text() == text
        print("citizens-portal.json", "matches" if ok else "is out of date")
        sys.exit(0 if ok else 1)
    OUT.write_text(text)
    print("wrote", OUT.relative_to(ROOT))
