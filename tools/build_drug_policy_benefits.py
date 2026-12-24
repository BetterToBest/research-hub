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
 'price_level_2006_to_2025': {
   'source': 'US Bureau of Labor Statistics via FRED (opened Dec 24, 2026): CPI-U medical care services in US city average (series CUSR0000SAM2) and CPI-U all items (CPIAUCSL), annual averages of the monthly values. '
             'Jones et al. (2009) express costs in 2006 dollars.',
   'medical_care_services_2006': 350.6, 'medical_care_services_2025': 632.8, 'all_items_2006': 201.6, 'all_items_2025': 322.0},
 'retention_in_opioid_treatment_programs': {
   'source': 'DeLisle, Mark, Katz, Dowd, Barch & Kluckman (2026), JAMA Network Open 9(1):e2553538 (abstract opened via PubMed; no conflicts reported). Medicaid patients at 1,138 US opioid treatment programs, measurement year 2023: median share of an episode retained beyond 30, 90 and 180 days.',
   'beyond_30_days': 0.612, 'beyond_90_days': 0.415, 'beyond_180_days': 0.275},
 'medicare_otp_weekly_bundle_usd': {
   'source': 'CMS, Final Rule Payment Rates for Opioid Treatment Programs (page text pasted from the CMS site by the author on Dec 24, 2026, page last modified Nov 23, 2026; national rates, no locality adjustment). '
             'Medicare payment rates for the weekly bundle of dispensing, counselling, therapy and toxicology testing in a Medicare-enrolled opioid treatment programme: a price paid, not a measured cost. '
             'Intake (G2076: $234.59 in 2026) and periodic assessment (G2077: $151.93 in 2026) are billed on top and are not included here. The 2026 and earlier rows are as relayed from the same page.',
   'methadone_G2067': {'2024': 259.80, '2025': 268.89, '2026': 277.29, '2027': 283.93},
   'buprenorphine_oral_G2068': {'2024': 290.85, '2025': 295.87, '2026': 296.57, '2027': 308.87}},
 'regulated_market_miron_waldock_2010': {
   'source': 'Miron & Waldock (2010), The Budgetary Impact of Ending Drug Prohibition, Cato Institute white paper (PDF pasted by the author and read: executive summary, tables 5 and the assumptions text, funding note). '
             'Billions of 2008 dollars a year. Published by the Cato Institute, where Miron is a senior fellow; the authors acknowledge a grant from the Criminal Justice Policy Foundation (a reform advocacy foundation). Not peer reviewed. Assumes legal prices of 50% (marijuana), 20% (cocaine), 5% (heroin and other drugs) of current prices, demand elasticity -0.5, unchanged use, and excise taxes of 50% of retail price on top of ordinary taxes.',
   'enforcement_savings_all_drugs_busd': 41.3, 'enforcement_savings_state_local_busd': 25.7, 'enforcement_savings_federal_busd': 15.6,
   'enforcement_savings_marijuana_busd': 8.7, 'tax_revenue_all_drugs_busd': 46.7, 'tax_revenue_marijuana_busd': 8.7,
   'cpi_all_items_2008': 215.25, 'cpi_all_items_2025': 321.96},
 'context_only': {
   'source': 'Florence, Luo & Rice (2021), Drug and Alcohol Dependence 218:108350 (abstract opened). Not used in the model.',
   'opioid_use_disorder_and_fatal_overdose_cost_2017_trillion_usd': 1.02}}

# Design parameters: labelled assumptions, swept across [low, central, high]. None is tuned to a result.
design = {
 'share_redirected': {'values': [0.25, 0.5, 0.75, 1.0], 'note': 'Share of FY2023 federal supply-reduction spending redirected (section 7.1).'},
 'treatment_type': {'values': ['methadone', 'buprenorphine'], 'note': 'Which mortality gap and which monthly cost is used (clinic methadone and office buprenorphine).'},
 'cost_multiplier': {'values': ['jones_cpi', 'medicare_2026', 'medicare_2026_x1.5'], 'note': 'Price per person-year of treatment. jones_cpi: Jones et al. (2009) 2006 costs of providing treatment for stable patients, times the CPI medical-care factor of 1.8. medicare_2026 (central): the 2026 Medicare weekly bundle times 52. medicare_2026_x1.5: a labelled assumption of 50% more, for intake, periodic assessment, outreach and start-up billed or spent outside the weekly bundle.'},
 'causal_share': {'values': [0.25, 0.5, 1.0], 'note': 'Share of the in-treatment versus out-of-treatment mortality gap that is caused by treatment, not by who enters or stays in it.'},
 'vsl_case': {'values': ['low', 'central', 'high'], 'note': 'HHS value per statistical life.'}}

def price_py(ttype, case):
    j = sourced['treatment_cost_per_patient_month_usd']['clinic_methadone' if ttype == 'methadone' else 'office_buprenorphine'] * 12
    fac = sourced['price_level_2006_to_2025']['medical_care_services_2025'] / sourced['price_level_2006_to_2025']['medical_care_services_2006']
    mc = sourced['medicare_otp_weekly_bundle_usd']['methadone_G2067' if ttype == 'methadone' else 'buprenorphine_oral_G2068']['2026'] * 52
    return {'jones_cpi': j * fac, 'medicare_2026': mc, 'medicare_2026_x1.5': mc * 1.5}[case]

pop = sourced['oud_population_2022']
untreated_with_medication = pop['needed_treatment'] - pop['received_medication']   # most that could be added

def run(share, ttype, cm, cs, vsl, outcome='overdose'):
    annual = share * supply_reduction_busd * 1e9
    per_py = price_py(ttype, cm)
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

central = dict(cm='medicare_2026', cs=0.5, vsl='central')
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
base = dict(share=0.25, ttype='methadone', cm='medicare_2026', cs=0.5, vsl='central')
oat = {}
for name, key in (('cost_multiplier', 'cm'), ('causal_share', 'cs'), ('vsl_case', 'vsl'), ('treatment_type', 'ttype')):
    oat[name] = {str(v): run(**{**base, key: v})['value_busd_per_year'] for v in design[{'cm':'cost_multiplier','cs':'causal_share','vsl':'vsl_case','ttype':'treatment_type'}[key]]['values']}


# ---- Phased expansion with retention and an enrolment limit (added Dec 24, 2026, answering the outside review of Dec 24) ----
import math
r = sourced['retention_in_opioid_treatment_programs']
pts = [(0, 1.0), (30, r['beyond_30_days']), (90, r['beyond_90_days']), (180, r['beyond_180_days'])]

def survival(day, tail_hazard):
    """Share of an enrolment cohort still in treatment after `day` days: log-linear between the observed 0/30/90/180-day points, then a constant daily hazard."""
    for (d0, s0), (d1, s1) in zip(pts, pts[1:]):
        if day <= d1:
            return s0 * (s1 / s0) ** ((day - d0) / (d1 - d0))
    return pts[-1][1] * math.exp(-tail_hazard * (day - pts[-1][0]))

def py_by_lag(tail_hazard, years=10):
    """Person-years in treatment, in the k-th year after enrolment, per person enrolled (enrolment spread evenly over a year)."""
    out = []
    for m in range(years):
        tot = 0.0
        for d in range(0, 365 * 2):          # day of calendar year `m` offsets
            pass
        # integrate S(t) * triangular weight over t in [m-1, m+1] years
        tot = 0.0
        for step in range(-365, 365):
            t_days = m * 365 + step + 0.5
            if t_days < 0: continue
            w = 1 - abs(step + 0.5) / 365
            tot += survival(t_days, tail_hazard) * w / 365
        out.append(tot)
    return out

def phased(share, ttype, cm, cs, cap_growth, tail_hazard, years=10):
    annual = share * supply_reduction_busd * 1e9
    per_py = price_py(ttype, cm)
    funded_py = min(annual / per_py, untreated_with_medication)
    lag = py_by_lag(tail_hazard, years)
    cap_enrol = cap_growth * pop['received_medication']        # most people that can newly start treatment in a year
    enrol, pys = [], []
    for k in range(years):
        existing = sum(enrol[j] * lag[k - j] for j in range(k))
        need = max(0.0, (funded_py - existing) / lag[0])
        e = min(need, cap_enrol)
        enrol.append(e)
        pys.append(existing + e * lag[0])
    m = sourced['mortality_per_1000_person_years'][ttype]
    gap = (m['overdose_out'] - m['overdose_in']) / 1000
    deaths = [x * gap * cs for x in pys]
    return {'funded_person_years_per_year_if_unconstrained': round(funded_py),
            'enrolments_per_year_cap': round(cap_enrol),
            'person_years_in_year_1': round(pys[0]), 'person_years_in_year_5': round(pys[4]), 'person_years_in_year_10': round(pys[9]),
            'people_enrolled_over_10_years': round(sum(enrol)),
            'deaths_averted_year_1': round(deaths[0]), 'deaths_averted_year_5': round(deaths[4]), 'deaths_averted_year_10': round(deaths[9]),
            'deaths_averted_10_years_total': round(sum(deaths)),
            'share_of_funded_person_years_reached_in_year_10': round(pys[9] / funded_py, 2),
            'spent_year_10_busd': round(pys[9] * per_py / 1e9, 2)}

phased_design = {
 'enrolment_cap_as_share_of_current_recipients_per_year': {'values': [0.10, 0.25, 0.50],
     'note': 'Design parameter, no source: the most people who can newly start medication in a year, as a share of the 2.353 million who received it in 2022. Stands for workforce, clinic and prescriber limits, which this paper has no data to measure.'},
 'tail_hazard_per_day_after_180_days': {'values': [0.0046, 0.0020],
     'note': 'Daily chance of leaving treatment after 180 days. 0.0046 continues the observed 90 to 180 day rate (ln(0.275/0.415)/90); 0.0020 is a labelled assumption that long-stay patients leave more slowly. Neither is observed beyond 180 days in the source opened.'},
 'cost_multiplier': design['cost_multiplier'],
 'causal_share': design['causal_share']}
phased_table = {}
for share in (0.25, 0.5):
    for ttype in ('methadone', 'buprenorphine'):
        grid = [phased(share, ttype, cm, cs, cap, th)
                for cm, cs, cap, th in itertools.product(phased_design['cost_multiplier']['values'], phased_design['causal_share']['values'],
                                                         phased_design['enrolment_cap_as_share_of_current_recipients_per_year']['values'],
                                                         phased_design['tail_hazard_per_day_after_180_days']['values'])]
        cen = phased(share, ttype, 'medicare_2026', 0.5, 0.25, 0.0046)
        phased_table[f'{int(share*100)}% {ttype}'] = {'central': cen,
            'low_end_of_grid': {k: min(g[k] for g in grid) for k in grid[0]},
            'high_end_of_grid': {k: max(g[k] for g in grid) for k in grid[0]}}
mean_days = {str(h): round(sum(survival(d, h) for d in range(0, 365 * 30)) / 365.0, 2) for h in phased_design['tail_hazard_per_day_after_180_days']['values']}

# Plausibility check, not a validation: what the model's in-treatment gaps and causal share imply for the treatment already in place.
m_all = sourced['mortality_per_1000_person_years']
existing = {t: {'deaths_averted_per_year_at_causal_share_0.25_to_1': [round(pop['received_medication'] * (m_all[t]['overdose_out'] - m_all[t]['overdose_in']) / 1000 * c) for c in (0.25, 1.0)]}
            for t in ('methadone', 'buprenorphine')}
existing['note'] = ('If all 2.353 million people who received medication in 2022 had the mortality gap of one drug, the model would say existing treatment averts this many overdose deaths a year; '
                    'compare 81,806 opioid-involved overdose deaths in 2022. The true mix of drugs is not in the sources opened. A scale check only, not a validation.')
price_level = {'medical_care_services': round(sourced['price_level_2006_to_2025']['medical_care_services_2025'] / sourced['price_level_2006_to_2025']['medical_care_services_2006'], 2),
               'all_items': round(sourced['price_level_2006_to_2025']['all_items_2025'] / sourced['price_level_2006_to_2025']['all_items_2006'], 2)}


# ---- Price comparison (the Medicare rate is now a sourced input) ----
price_compare = {t: {c: round(price_py(t, c)) for c in design['cost_multiplier']['values']} for t in ('methadone', 'buprenorphine')}

# ---- Regulated-market scenario from Miron & Waldock (2010): their figures, updated for prices only ----
mw = sourced['regulated_market_miron_waldock_2010']
cpi_factor = mw['cpi_all_items_2025'] / mw['cpi_all_items_2008']
def upd(x): return round(x * cpi_factor, 1)
regulated = {'note': 'Miron and Waldock (2010) figures in billions of 2008 dollars a year, multiplied by the CPI all-items factor 2008 to 2025 only. Quantities (use, prices, enforcement) are NOT updated; this is a 2008 scenario in 2025 prices, not a forecast.',
             'cpi_factor_2008_to_2025': round(cpi_factor, 3),
             'all_drugs': {'enforcement_savings_2008': mw['enforcement_savings_all_drugs_busd'], 'tax_revenue_2008': mw['tax_revenue_all_drugs_busd'],
                           'total_2008': round(mw['enforcement_savings_all_drugs_busd'] + mw['tax_revenue_all_drugs_busd'], 1),
                           'enforcement_savings_2025_prices': upd(mw['enforcement_savings_all_drugs_busd']), 'tax_revenue_2025_prices': upd(mw['tax_revenue_all_drugs_busd']),
                           'total_2025_prices': upd(mw['enforcement_savings_all_drugs_busd'] + mw['tax_revenue_all_drugs_busd'])},
             'marijuana_only': {'enforcement_savings_2008': mw['enforcement_savings_marijuana_busd'], 'tax_revenue_2008': mw['tax_revenue_marijuana_busd'],
                                'total_2008': round(mw['enforcement_savings_marijuana_busd'] + mw['tax_revenue_marijuana_busd'], 1),
                                'total_2025_prices': upd(mw['enforcement_savings_marijuana_busd'] + mw['tax_revenue_marijuana_busd'])},
             'federal_share_of_enforcement_savings_2025_prices': upd(mw['enforcement_savings_federal_busd']),
             'compare_federal_supply_reduction_2023_busd': round(supply_reduction_busd, 1)}

obj = {'note': 'Illustrative benefit model for section 7 (derived calculation, labelled design parameters swept). Treatment expansion only; the primary outcome is overdose deaths (the all-cause outcome is shown for the central case). Enforcement effects, '
               'who would enter treatment and stay, and costs of delivery beyond the multiplier are not modelled. Not a forecast.',
       'sourced_inputs': sourced, 'design_parameters': design, 'central_case': central,
       'results_by_scenario': table,
       'one_at_a_time_value_busd_per_year_25pct_methadone': oat,
       'price_level_factor_2006_to_2025': price_level,
       'phased_design_parameters': phased_design, 'phased_results_by_scenario': phased_table,
       'mean_person_years_per_enrolment_over_30_years_by_tail_hazard': mean_days,
       'plausibility_check_existing_treatment': existing,
       'price_per_person_year_usd_by_case': price_compare,
       'regulated_market_scenario_miron_waldock': regulated}
txt = json.dumps(obj, indent=1) + '\n'
if '--check' in sys.argv:
    sys.exit(0 if OUT.exists() and OUT.read_text() == txt else 1)
OUT.write_text(txt)
for k, v in table.items():
    print(k, 'cap' if v['central']['cap_binds'] else '', 'central:', v['central']['deaths_averted_per_year'], 'deaths/yr,', v['central']['value_busd_per_year'], 'B/yr; range deaths',
          v['low_end_of_grid']['deaths_averted_per_year'], '-', v['high_end_of_grid']['deaths_averted_per_year'],
          '; value', v['low_end_of_grid']['value_busd_per_year'], '-', v['high_end_of_grid']['value_busd_per_year'])
print(json.dumps(oat, indent=1))

for k, v in phased_table.items():
    print('phased', k, 'central yr10 PY', v['central']['person_years_in_year_10'], 'deaths yr10', v['central']['deaths_averted_year_10'], '10y', v['central']['deaths_averted_10_years_total'], 'range 10y', v['low_end_of_grid']['deaths_averted_10_years_total'], '-', v['high_end_of_grid']['deaths_averted_10_years_total'], 'reached', v['low_end_of_grid']['share_of_funded_person_years_reached_in_year_10'], '-', v['high_end_of_grid']['share_of_funded_person_years_reached_in_year_10'])
print(price_level, mean_days, json.dumps(existing))
