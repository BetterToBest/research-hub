#!/usr/bin/env python3
"""Recompute the worked figures of cco-ptf-integrated-framework.html (ledger step S139).

Writes data/integrated-framework.json. Usage: build_integrated.py [--check]
ENGINE values are settings of the Compassionism Simulation v5.9.23 (MODEL_SPEC.md sections 6.3, 6.6, 12.3, 14.1; index.html CFG).
PAPER values are the paper's own proposals and examples. Simulation results in the paper are quoted from
compassionism-simulation data/studies/cp-*.json and r2-effects.json, not recomputed here.
"""
import json, pathlib, sys

OUT = pathlib.Path(__file__).resolve().parents[1] / "data" / "integrated-framework.json"

ENGINE = {
    # shares of one adult's cost-of-living basket (MIT living wage budget)
    "basket": {"food": 0.0901, "housing": 0.2761, "medical": 0.0685, "transport": 0.1955,
               "civic": 0.0663, "internet": 0.0314, "other": 0.0924, "taxes": 0.1797},
    "utilities_share_of_housing": 487.685 / (3326.284 + 487.685),  # BEA 2025
    "food_price_ratio": 2.64, "utility_price_ratio": 1.80,         # market price / PTF price (Hub design values)
    "zone_factor": (0.12 + 0.04 * 0.72) / 0.12,                    # zone coherence 0.72, Reference environment
    "ptf_share_ceiling": 0.49,                                     # demand limit on the PTF share of sales
    "fee_base": 0.12, "fee_step": 0.04, "fee_pivot": 3, "fee_cap": 0.75,  # example fee schedule, a policy setting
}
PAPER = {"octave_base": 1000, "octaves": 8, "rate_max": 9, "phi": 1.618,
         "reference_price": 12, "offered_price": 4, "alphas": [0, 0.3, 0.5, 1], "base_rates": [1, 3]}


def fee(rate):
    E = ENGINE
    return min(E["fee_cap"], E["fee_base"] + max(0, rate - E["fee_pivot"]) * E["fee_step"])


def main():
    E, P = ENGINE, PAPER
    b = E["basket"]
    food = b["food"] * (1 - 1 / E["food_price_ratio"])
    util = b["housing"] * E["utilities_share_of_housing"] * (1 - 1 / E["utility_price_ratio"])
    extra = (b["transport"] + b["medical"]) * (1 - 1 / E["utility_price_ratio"])  # illustration: same discount as utilities
    full = food + util
    ptf = {
        "basket_total": sum(b.values()),
        "food_cut_of_basket": food, "utilities_cut_of_basket": util,
        "cut_if_every_purchase_is_at_ptfs": full,
        "same_with_zones": full * E["zone_factor"],
        "cut_at_share_ceiling": full * E["ptf_share_ceiling"],
        "cut_at_share_ceiling_with_zones": full * E["ptf_share_ceiling"] * E["zone_factor"],
        "illustration_adding_transport_and_medical_at_the_utility_discount": full + extra,
    }
    merchant = []
    for base in P["base_rates"]:
        for a in P["alphas"]:
            ratio = P["reference_price"] / P["offered_price"]
            rate = base * ratio ** a
            gross = P["offered_price"] * rate
            row = {"base_rate": base, "alpha": a, "rate": rate, "dollars_before_fee": gross,
                   "fee": fee(rate), "dollars_after_fee": gross * (1 - fee(rate)),
                   "extra_sales_needed_before_fee": P["reference_price"] / gross - 1}
            # lowest price, as a share of the reference price, at which one sale still brings in the reference price
            row["break_even_price_share_before_fee"] = None if a == 1 else (1 / base) ** (1 / (1 - a))
            merchant.append(row)
    capacity = [{"octave": n, "units_a_month": P["octave_base"] * 2 ** (n - 1)} for n in range(1, P["octaves"] + 1)]
    ex = {"octave": 3, "units": P["octave_base"] * 4, "rate": 3 * P["phi"], "dollars_before_fee": P["octave_base"] * 4 * 3 * P["phi"]}
    ex["fee"] = fee(ex["rate"]); ex["dollars_after_fee"] = ex["dollars_before_fee"] * (1 - ex["fee"])
    out = {"about": __doc__.strip().splitlines()[0], "inputs": {"engine": ENGINE, "paper": PAPER},
           "ptf_price_cut": ptf, "merchant": merchant, "octave_capacity": capacity, "conversion_example": ex,
           "highest_rate": P["rate_max"] * P["phi"]}
    text = json.dumps(out, indent=1, default=lambda x: x)
    text = json.dumps(json.loads(text, parse_float=lambda s: round(float(s), 5)), indent=1) + "\n"
    if "--check" in sys.argv:
        ok = OUT.exists() and OUT.read_text() == text
        print("OK" if ok else "data/integrated-framework.json is out of date"); sys.exit(not ok)
    OUT.write_text(text); print(text if "-v" in sys.argv else f"wrote {OUT}")


main()
