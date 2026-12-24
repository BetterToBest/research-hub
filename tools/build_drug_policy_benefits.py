#!/usr/bin/env python3
"""Illustrative benefit model for section 7 of drug-policy-reform.html (decision D49, Dec 23, 2026).

What it computes: if a share of federal supply-reduction spending were redirected to opioid agonist
treatment (methadone or buprenorphine), how many deaths would be averted and what would they be worth,
under ranges for every uncertain input. Treatment expansion only: the effects of cutting enforcement
(arrests, crime, supply) are NOT modelled and could be positive or negative.

Every input is a sourced number (opened source named in the JSON) or a labelled design parameter that is
swept across its range. No constant is set to reach a result. Output: data/drug-policy-benefits.json.
Usage: python3 tools/build_drug_policy_benefits.py [--check]   (--check fails if the JSON on disk differs)"""
import json, sys, pathlib, itertools

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'drug-policy-benefits.json'
COSTS = json.loads((ROOT / 'data' / 'drug-policy-costs.json').read_text())
supply_reduction_busd = COSTS['inputs']['federal_budget_musd']['FY2023_final']['supply_reduction'] / 1000

sourced = {
 'treatment_cost_per_patient_month_usd': {
   'source': 'Jones, Moore, Sindelar, O\'Connor, Schottenfeld & Fiellin (2009), Drug and Alcohol Dependence 99:132-140 (full text opened via PubMed Central). '
             'Stable patients; cost of providing one month of treatment. Study prices are from the mid-2000s and are not inflation-adjusted here.',
   'clinic_methadone': 147, 'office_methadone': 220, 'office_buprenorphine': 336},
 'mortality_per_1000_person_years': {
   'source': 'Sordo et al. (2017), BMJ 357:j1550 (abstract opened via PubMed). Pooled mortality out of and in treatment, from cohorts of people with opioid dependence. Observational, so not a causal effect.',
   'methadone': {'all_cause_out': 36.1, 'all_cause_in': 11.3, 'overdose_out': 12.7, 'overdose_in': 2.6},
   'buprenorphine': {'all_cause_out': 9.5, 'all_cause_in': 4.3, 'overdose_out': 4.6, 'overdose_in': 1.4}},
 'oud_population_2022': {
   'source': 'CDC MMWR 73(25), Treatment for Opioid Use Disorder: Population Estimates, United States, 2022 (opened; NSDUH 2022, adults 18 and over).',
   'needed_treatment': 9367000, 'received_medication': 2353000, 'opioid_involved_overdose_deaths_2022': 81806},
 'value_per_statistical_life_usd': {
   'source': 'HHS ASPE, Standard Values for Regulatory Analysis 2026 (Mar 10, 2026; opened). Constant 2025 dollars, for impacts occurring in 2026.',
   'low': 6.6e6, 'central': 14.1e6, 'high': 21.5e6},
 'context_only': {
   'source': 'Florence, Luo & Rice (2021), Drug and Alcohol Dependence 218:108350 (abstract opened). Not used in the model.',
   'opioid_use_disorder_and_fatal_overdose_cost_2017_trillion_usd': 1.02}}

# Design parameters: labelled assumptions, swept across [low, central, high]. None is tuned to a result.
design = {
 'share_redirected': {'values': [0.25, 0.5, 0.75, 1.0], 'note': 'Share of FY2023 federal supply-reduction spending redirected (section 7.1).'},
 'treatment_type': {'values': ['methadone', 'buprenorphine'], 'note': 'Which mortality gap and which monthly cost is used (clinic methadone and office buprenorphine).'},
 'cost_multiplier': {'values': [1.0, 2.0, 3.0], 'note': 'Applied to the Jones monthly cost: price level since the mid-2000s plus counselling, outreach and start-up not in clinic dosing costs.'},
 'causal_share': {'values': [0.25, 0.5, 1.0], 'note': 'Share of the in-treatment versus out-of-treatment mortality gap that is caused by treatment, not by who enters or stays in it.'},
 'vsl_case': {'values': ['low', 'central', 'high'], 'note': 'HHS value per statistical life.'}}

pop = sourced['oud_population_2022']
untreated_with_medication = pop['needed_treatment'] - pop['received_medication']   # most that could be added

def run(share, ttype, cm, cs, vsl, outcome='overdose'):
    annual = share * supply_reduction_busd * 1e9
    month = sourced['treatment_cost_per_patient_month_usd']['clinic_methadone' if ttype == 'methadone' else 'office_buprenorphine']
    per_py = month * 12 * cm
    py_wanted = annual / per_py
    py = min(py_wanted, untreated_with_medication)          # capacity cap: cannot treat more people than lack medication today
    m = sourced['mortality_per_1000_person_years'][ttype]
    gap = (m[outcome + '_out'] - m[outcome + '_in']) / 1000
    deaths = py * gap * cs
    spent = py * per_py
    value = deaths * sourced['value_per_statistical_life_usd'][vsl]
    return {'annual_redirected_busd': round(annual / 1e9, 2), 'annual_spent_on_treatment_busd': round(spent / 1e9, 2),
            'cap_binds': py_wanted > untreated_with_medication,
            'added_treatment_person_years_per_year': round(py),
            'deaths_averted_per_year': round(deaths), 'value_busd_per_year': round(value / 1e9, 1),
            'cost_per_death_averted_usd': round(per_py / (gap * cs)), 'benefit_cost_ratio': round(value / spent, 1)}

central = dict(cm=2.0, cs=0.5, vsl='central')
table = {}
for share in design['share_redirected']['values']:
    for ttype in design['treatment_type']['values']:
        grid = [run(share, ttype, cm, cs, v)
                for cm, cs, v in itertools.product(design['cost_multiplier']['values'], design['causal_share']['values'], design['vsl_case']['values'])]
        table[f'{int(share*100)}% {ttype}'] = {
            'central': run(share, ttype, **central),
            'central_all_cause_outcome': run(share, ttype, **central, outcome='all_cause'),
            'low_end_of_grid': {k: min(g[k] for g in grid) for k in grid[0] if k != 'cap_binds'},
            'high_end_of_grid': {k: max(g[k] for g in grid) for k in grid[0] if k != 'cap_binds'}}

# one-at-a-time sweep around the central case (25% of spending, methadone) so the reader sees which input matters
base = dict(share=0.25, ttype='methadone', cm=2.0, cs=0.5, vsl='central')
oat = {}
for name, key in (('cost_multiplier', 'cm'), ('causal_share', 'cs'), ('vsl_case', 'vsl'), ('treatment_type', 'ttype')):
    oat[name] = {str(v): run(**{**base, key: v})['value_busd_per_year'] for v in design[{'cm':'cost_multiplier','cs':'causal_share','vsl':'vsl_case','ttype':'treatment_type'}[key]]['values']}

obj = {'note': 'Illustrative benefit model for section 7 (derived calculation, labelled design parameters swept). Treatment expansion only; the primary outcome is overdose deaths (the all-cause outcome is shown for the central case). Enforcement effects, '
               'who would enter treatment and stay, and costs of delivery beyond the multiplier are not modelled. Not a forecast.',
       'sourced_inputs': sourced, 'design_parameters': design, 'central_case': central,
       'results_by_scenario': table,
       'one_at_a_time_value_busd_per_year_25pct_methadone': oat}
txt = json.dumps(obj, indent=1) + '\n'
if '--check' in sys.argv:
    sys.exit(0 if OUT.exists() and OUT.read_text() == txt else 1)
OUT.write_text(txt)
for k, v in table.items():
    print(k, 'cap' if v['central']['cap_binds'] else '', 'central:', v['central']['deaths_averted_per_year'], 'deaths/yr,', v['central']['value_busd_per_year'], 'B/yr; range deaths',
          v['low_end_of_grid']['deaths_averted_per_year'], '-', v['high_end_of_grid']['deaths_averted_per_year'],
          '; value', v['low_end_of_grid']['value_busd_per_year'], '-', v['high_end_of_grid']['value_busd_per_year'])
print(json.dumps(oat, indent=1))
