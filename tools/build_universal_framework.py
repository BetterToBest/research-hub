#!/usr/bin/env python3
"""Recompute the derived figures of universal-implementation-framework.html (step S139).

Writes data/universal-framework.json. Usage: build_universal_framework.py [--check]

Cost floor: what it would cost, before any saving, to give every resident Basic Units worth a
World Bank poverty line, as a share of the country's output. Output per person is the IMF's 2024
estimate in current international dollars, read through Worldometer. The lines are in 2021
international dollars and are carried to 2024 with US consumer prices (CPI-U annual averages).
Conversion, administration and savings in other programmes are left out.
"""
import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "universal-framework.json"

LINES = {"extreme": 3.00, "lower_middle": 4.20, "upper_middle": 8.30}  # 2021 PPP dollars a day
CPI = {"2021": 270.970, "2024": 313.689}
GDP_PC = {"Somalia": 1868, "Togo": 3772, "Rwanda": 3899, "Ghana": 8020, "Nigeria": 9087,
          "India": 10807, "Indonesia": 16608, "Netherlands": 81470}
# Assumptions for the size of a national payment ledger
PAYMENTS_PER_PERSON_DAY, PEAK = 2, 10
POPULATION_M = {"Netherlands": 18, "India": 1450}  # rounded
VALIDATORS, AVAILABILITY = 21, 0.9995


def main():
    up = CPI["2024"] / CPI["2021"]
    yearly = {k: v * 365 * up for k, v in LINES.items()}
    out = {
        "note": "Written by tools/build_universal_framework.py. Gross cost floors, not programme costs.",
        "line_per_year_2024": {k: round(v) for k, v in yearly.items()},
        "share_of_output_pct": {c: {k: round(100 * v / g) for k, v in yearly.items()}
                                for c, g in GDP_PC.items()},
        "payments_per_second": {c: {"average": round(m * 1e6 * PAYMENTS_PER_PERSON_DAY / 86400),
                                    "peak": round(m * 1e6 * PAYMENTS_PER_PERSON_DAY / 86400 * PEAK)}
                                for c, m in POPULATION_M.items()},
        "faulty_validators_tolerated": (VALIDATORS - 1) // 3,
        "downtime_hours_per_year": round((1 - AVAILABILITY) * 8766, 1),
    }
    text = json.dumps(out, indent=1) + "\n"
    if "--check" in sys.argv:
        if OUT.read_text() != text:
            sys.exit("data/universal-framework.json is out of date")
        print("up to date")
    else:
        OUT.write_text(text)
        print(text)


main()
