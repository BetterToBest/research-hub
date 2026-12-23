#!/usr/bin/env python3
"""Derived calculation behind the cost figures in drug-policy-reform.html (S25).
Inputs are numbers read from sources opened on Dec 22, 2026 (listed in data/drug-policy-costs.json).
Usage: python3 tools/build_drug_policy_costs.py [--check]   (--check fails if the JSON on disk differs)"""
import json, sys, pathlib
OUT = pathlib.Path(__file__).resolve().parent.parent / 'data' / 'drug-policy-costs.json'

inp = {
 'federal_budget_musd': {  # ONDCP, FY 2025 Budget Highlights, Table 3 (budget authority, $ millions)
   'source': 'ONDCP, National Drug Control Budget: FY 2025 Funding Highlights, Table 3 (bidenwhitehouse.archives.gov/wp-content/uploads/2024/03/FY-2025-Budget-Highlights.pdf)',
   'FY2023_final': {'treatment': 22043.5, 'prevention': 2773.4, 'domestic_law_enforcement': 11521.3,
                    'interdiction': 6913.0, 'international': 945.7, 'total': 44196.8,
                    'demand_reduction': 24816.9, 'supply_reduction': 19379.9},
   'FY2025_request': {'treatment': 21831.6, 'prevention': 2874.8, 'domestic_law_enforcement': 12215.9,
                      'interdiction': 6538.0, 'international': 1032.3, 'total': 44492.5}},
 'prisoners_drug_offense': {
   'source': 'Bureau of Justice Statistics, Prisoners in 2023: Statistical Tables (Sept 2025), tables 16 and 19 (bjs.ojp.gov/document/p23st.pdf)',
   'state_yearend_2022': 131352, 'state_possession_yearend_2022': 37790, 'federal_sept30_2023': 64649},
 'federal_cost_per_inmate_FY2023_usd': {
   'source': 'Federal Bureau of Prisons, Annual Determination of Average Cost of Incarceration Fee, Federal Register 89 FR 97072 (Dec 6, 2024)',
   'value': 44090},
 'overdose_deaths': {
   'source': 'NCHS Data Brief 549, Drug Overdose Deaths in the United States, 2004-2024 (Jan 2026)',
   'deaths_2024': 79384, 'age_adjusted_rate_2024': 23.1, 'age_adjusted_rate_2023': 31.3},
 'miron_waldock_2010': {
   'source': 'Miron & Waldock (2010), The Budgetary Impact of Ending Drug Prohibition, Cato Institute (figures as reported by Cato)',
   'annual_enforcement_savings_busd': 41.3, 'annual_tax_revenue_busd': 46.7, 'annual_total_busd': 88.0}}

b = inp['federal_budget_musd']['FY2023_final']
c = inp['federal_cost_per_inmate_FY2023_usd']['value']
p = inp['prisoners_drug_offense']
derived = {
 'federal_supply_reduction_share_of_total_FY2023_pct': round(100*b['supply_reduction']/b['total'], 1),
 'federal_treatment_share_FY2023_pct': round(100*b['treatment']/b['total'], 1),
 'drug_offense_prisoners_total': p['state_yearend_2022'] + p['federal_sept30_2023'],
 'drug_prison_cost_federal_busd': round(p['federal_sept30_2023']*c/1e9, 2),
 'drug_prison_cost_state_at_federal_rate_busd': round(p['state_yearend_2022']*c/1e9, 2),
 'drug_prison_cost_total_at_federal_rate_busd': round((p['state_yearend_2022']+p['federal_sept30_2023'])*c/1e9, 2),
 'overdose_rate_change_2023_2024_pct': round(100*(inp['overdose_deaths']['age_adjusted_rate_2024']/inp['overdose_deaths']['age_adjusted_rate_2023']-1), 1),
 'redirect_illustration_25yr_busd': {  # share of FY2023 federal supply-reduction spending, 25 years, constant FY2023 dollars, undiscounted
    f'{int(r*100)}%': round(r*b['supply_reduction']*25/1000, 1) for r in (0.25, 0.5, 0.75, 1.0)}}
obj = {'note': 'Derived calculation (basis class) for drug-policy-reform.html. Arithmetic on opened sources; no benefit is estimated.',
       'inputs': inp, 'derived': derived}
txt = json.dumps(obj, indent=1) + '\n'
if '--check' in sys.argv:
    sys.exit(0 if OUT.exists() and OUT.read_text() == txt else 1)
OUT.write_text(txt); print(json.dumps(derived, indent=1))
