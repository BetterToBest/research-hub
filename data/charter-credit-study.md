# Charter credit-rate and timeline study: results

Illustrative model run once as preregistered (research-update `prereg/housing-charter-credit-study.md`, committed before the run). Scores run 0 to 1 and are properties of the model's definitions, not forecasts about real charters. Full output: `data/charter-credit-study.json`; code: `tools/charter_model.py`. Every choice in the registered grid is shown, including ones that fail.

Clarifications made while coding (no grid value changed): the environment lists set owner and renter median incomes (the sentence about owners earning 1.5 times renters was not used); in sell-in the fairness burden is the yearly leaseback over yearly income (the ratio is the same).

## buy-in

| Choice | Access | Fairness | Solvency | Mean (equal weights) | Worst environment | Balanced |
|---|---|---|---|---|---|---|
| equity 0.5, payment_share 0.6 | 0.60 | 0.14 | 0.03 | 0.26 | 0.16 | no |
| equity 0.7, payment_share 0.6 | 0.60 | 0.14 | 0.02 | 0.25 | 0.16 | no |
| equity 0.8, payment_share 0.6 | 0.60 | 0.14 | 0.02 | 0.25 | 0.16 | no |
| equity 0.5, payment_share 0.7 | 0.45 | 0.14 | 0.15 | 0.25 | 0.13 | no |
| equity 0.7, payment_share 0.7 | 0.45 | 0.14 | 0.12 | 0.24 | 0.13 | no |
| equity 0.8, payment_share 0.7 | 0.45 | 0.14 | 0.11 | 0.24 | 0.13 | no |
| equity 0.5, payment_share 0.8 | 0.30 | 0.14 | 0.28 | 0.24 | 0.09 | no |
| equity 0.7, payment_share 0.8 | 0.30 | 0.14 | 0.25 | 0.23 | 0.09 | no |
| equity 0.8, payment_share 0.8 | 0.30 | 0.14 | 0.23 | 0.22 | 0.09 | no |
| equity 0.5, payment_share 0.9 | 0.15 | 0.14 | 0.50 | 0.27 | 0.06 | no |
| equity 0.7, payment_share 0.9 | 0.15 | 0.14 | 0.45 | 0.25 | 0.06 | no |
| equity 0.8, payment_share 0.9 | 0.15 | 0.14 | 0.42 | 0.24 | 0.06 | no |
| equity 0.5, payment_share 1.0 | 0.00 | 0.14 | 0.79 | 0.31 | 0.09 | no |
| equity 0.7, payment_share 1.0 | 0.00 | 0.14 | 0.71 | 0.28 | 0.07 | no |
| equity 0.8, payment_share 1.0 | 0.00 | 0.14 | 0.67 | 0.27 | 0.07 | no |

Balanced choices: 0 of 15 (mean at least 0.5 and worst environment at least 0.25).
Top choice by weighting: access: {"payment_share": 0.6, "equity": 0.5}; equal: {"payment_share": 1.0, "equity": 0.5}; fairness: {"payment_share": 1.0, "equity": 0.5}; solvency: {"payment_share": 1.0, "equity": 0.5}

## earn-in

| Choice | Access | Fairness | Solvency | Mean (equal weights) | Worst environment | Balanced |
|---|---|---|---|---|---|---|
| milestone 100, scheme equal_per_hour_20 | 0.99 | 1.00 | 1.00 | 1.00 | 0.98 | yes |
| milestone 250, scheme equal_per_hour_20 | 0.93 | 1.00 | 1.00 | 0.98 | 0.89 | yes |
| milestone 500, scheme equal_per_hour_20 | 0.80 | 1.00 | 1.00 | 0.93 | 0.75 | yes |
| milestone 100, scheme wage_x1 | 0.99 | 0.51 | 1.00 | 0.84 | 0.82 | yes |
| milestone 250, scheme wage_x1 | 0.95 | 0.51 | 1.00 | 0.82 | 0.75 | yes |
| milestone 500, scheme wage_x1 | 0.84 | 0.51 | 1.00 | 0.78 | 0.64 | yes |
| milestone 100, scheme paper_multipliers | 1.00 | 0.31 | 0.49 | 0.60 | 0.60 | yes |
| milestone 250, scheme paper_multipliers | 0.98 | 0.31 | 0.49 | 0.59 | 0.57 | yes |
| milestone 500, scheme paper_multipliers | 0.93 | 0.31 | 0.49 | 0.58 | 0.50 | yes |
| milestone 100, scheme high_multipliers | 1.00 | 0.29 | 0.34 | 0.55 | 0.54 | yes |
| milestone 250, scheme high_multipliers | 0.99 | 0.29 | 0.34 | 0.54 | 0.53 | yes |
| milestone 500, scheme high_multipliers | 0.96 | 0.29 | 0.34 | 0.53 | 0.49 | yes |

Balanced choices: 12 of 12 (mean at least 0.5 and worst environment at least 0.25).
Top choice by weighting: access: {"scheme": "equal_per_hour_20", "milestone": 100}; equal: {"scheme": "equal_per_hour_20", "milestone": 100}; fairness: {"scheme": "equal_per_hour_20", "milestone": 100}; solvency: {"scheme": "equal_per_hour_20", "milestone": 100}

## pay-in

| Choice | Access | Fairness | Solvency | Mean (equal weights) | Worst environment | Balanced |
|---|---|---|---|---|---|---|
| basis flat, equity 0.5, value 0.6 | 0.57 | 0.14 | 0.00 | 0.24 | 0.16 | no |
| basis flat, equity 0.7, value 0.6 | 0.57 | 0.14 | 0.00 | 0.24 | 0.16 | no |
| basis flat, equity 0.8, value 0.6 | 0.57 | 0.14 | 0.00 | 0.24 | 0.16 | no |
| basis flat, equity 0.5, value 0.7 | 0.48 | 0.14 | 0.28 | 0.30 | 0.13 | no |
| basis flat, equity 0.7, value 0.7 | 0.48 | 0.14 | 0.23 | 0.29 | 0.13 | no |
| basis flat, equity 0.8, value 0.7 | 0.48 | 0.14 | 0.22 | 0.28 | 0.13 | no |
| basis flat, equity 0.5, value 0.8 | 0.41 | 0.14 | 0.59 | 0.38 | 0.11 | no |
| basis flat, equity 0.7, value 0.8 | 0.41 | 0.14 | 0.52 | 0.36 | 0.11 | no |
| basis flat, equity 0.8, value 0.8 | 0.41 | 0.14 | 0.50 | 0.35 | 0.11 | no |
| basis flat, equity 0.5, value 0.9 | 0.35 | 0.14 | 0.90 | 0.46 | 0.25 | no |
| basis flat, equity 0.7, value 0.9 | 0.35 | 0.14 | 0.83 | 0.44 | 0.21 | no |
| basis flat, equity 0.8, value 0.9 | 0.35 | 0.14 | 0.78 | 0.43 | 0.19 | no |
| basis flat, equity 0.5, value 1.0 | 0.30 | 0.14 | 0.98 | 0.47 | 0.36 | no |
| basis flat, equity 0.7, value 1.0 | 0.30 | 0.14 | 0.93 | 0.46 | 0.28 | no |
| basis flat, equity 0.8, value 1.0 | 0.30 | 0.14 | 0.90 | 0.45 | 0.26 | no |
| basis income, equity 0.5, value 0.2 | 1.00 | 1.00 | 0.19 | 0.73 | 0.67 | yes |
| basis income, equity 0.7, value 0.2 | 1.00 | 1.00 | 0.17 | 0.72 | 0.67 | yes |
| basis income, equity 0.8, value 0.2 | 1.00 | 1.00 | 0.16 | 0.72 | 0.67 | yes |
| basis income, equity 0.5, value 0.25 | 1.00 | 1.00 | 0.46 | 0.82 | 0.67 | yes |
| basis income, equity 0.7, value 0.25 | 1.00 | 1.00 | 0.41 | 0.80 | 0.67 | yes |
| basis income, equity 0.8, value 0.25 | 1.00 | 1.00 | 0.39 | 0.80 | 0.67 | yes |
| basis income, equity 0.5, value 0.3 | 1.00 | 1.00 | 0.70 | 0.90 | 0.67 | yes |
| basis income, equity 0.7, value 0.3 | 1.00 | 1.00 | 0.65 | 0.88 | 0.67 | yes |
| basis income, equity 0.8, value 0.3 | 1.00 | 1.00 | 0.62 | 0.87 | 0.67 | yes |

Balanced choices: 9 of 24 (mean at least 0.5 and worst environment at least 0.25).
Top choice by weighting: access: {"basis": "income", "value": 0.3, "equity": 0.5}; equal: {"basis": "income", "value": 0.3, "equity": 0.5}; fairness: {"basis": "income", "value": 0.3, "equity": 0.5}; solvency: {"basis": "income", "value": 0.3, "equity": 0.5}

## sell-in

| Choice | Access | Fairness | Solvency | Mean (equal weights) | Worst environment | Balanced |
|---|---|---|---|---|---|---|
| credit_share 0, leaseback 0.02 | 0.67 | 0.14 | 0.00 | 0.27 | 0.03 | no |
| credit_share 0.5, leaseback 0.02 | 0.67 | 0.14 | 0.00 | 0.27 | 0.03 | no |
| credit_share 1.0, leaseback 0.02 | 0.67 | 0.14 | 0.00 | 0.27 | 0.03 | no |
| credit_share 0, leaseback 0.03 | 0.67 | 0.14 | 0.00 | 0.27 | 0.03 | no |
| credit_share 0.5, leaseback 0.03 | 0.67 | 0.14 | 0.00 | 0.27 | 0.03 | no |
| credit_share 1.0, leaseback 0.03 | 0.67 | 0.14 | 0.00 | 0.27 | 0.03 | no |
| credit_share 0, leaseback 0.04 | 0.50 | 0.14 | 0.00 | 0.21 | 0.03 | no |
| credit_share 0.5, leaseback 0.04 | 0.50 | 0.14 | 0.00 | 0.21 | 0.03 | no |
| credit_share 1.0, leaseback 0.04 | 0.50 | 0.14 | 0.00 | 0.21 | 0.03 | no |
| credit_share 0, leaseback 0.05 | 0.33 | 0.14 | 0.33 | 0.27 | 0.03 | no |
| credit_share 0.5, leaseback 0.05 | 0.33 | 0.14 | 0.11 | 0.20 | 0.03 | no |
| credit_share 1.0, leaseback 0.05 | 0.33 | 0.14 | 0.09 | 0.19 | 0.03 | no |

Balanced choices: 0 of 12 (mean at least 0.5 and worst environment at least 0.25).
Top choice by weighting: access: {"leaseback": 0.02, "credit_share": 0}; equal: {"leaseback": 0.02, "credit_share": 0}; fairness: {"leaseback": 0.02, "credit_share": 0}; solvency: {"leaseback": 0.05, "credit_share": 0}

## What the results say, and do not say

- Pay-in: income-based charges meet access and fairness by construction; their weak score is solvency, because a 20 to 30 percent income share does not cover unit cost in every environment. Flat charges below market fail access for low incomes.
- Buy-in and sell-in: no choice in the grid is balanced. Buy-in is limited by the seed fund (solvency) when the payment is below the mortgage payment; sell-in is limited by the leaseback needing to exceed owner costs plus the trust's financing rate while staying low enough to help the seller.
- Earn-in: with equal credits per hour, access depends only on hours and the milestone, fairness is 1 and solvency is 1; multiplier schemes raise credits issued above the labour value, so their solvency and fairness scores fall. The fairness definition (lowest over highest credit rate) treats any multiplier as unfair by definition, so this result follows from the definition and should not be read as a finding about real charters.
- Where a score is 0 or 1 in every environment the grid is not discriminating; the next step is to calibrate with a real charter's records.

Calibration anchors: the Canadian co-op report, the Champlain Housing Trust case study and the Austrian limited-profit paper were opened and checked (preregistration Amendment 2); the Austrian equity-contribution figure first noted was not in the paper and is withdrawn. Thaden's land-trust foreclosure figures were opened by another thread. The volunteer-hour figures (Habitat for Humanity, time banks) are still from search results. None was used as a target.
