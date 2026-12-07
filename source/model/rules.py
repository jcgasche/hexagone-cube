"""Annex G, the benefits under three sets of rules (work in progress): the report's, those of the Grand Paris Express appraisal as its
reviewers corrected them, and those of the Grand Paris Express appraisal as the State's operator applied them in 2020.

The three share the rate (4.5%), the horizon (2070, then flat to 2140), the euros (constant) and the cost of public funds: the Grand
Paris Express was appraised with the same ministry sheets as this report. They differ in what enters the total:

  report      the report as it stands: wider effects beside the total; 373 jobs from a research elasticity, half counted; cars carbon-free
              by 2050; plots at 650 euros a m2 of floor.
  corrected   wider effects inside the total, as the Grand Paris Express; the plan's share of the programme's 138,000 jobs (job_yardstick.json),
              half counted as until 2015 and as the reviewers ask to show, at the 19,000 euros of the 2019 counter-expertise, building up
              over twenty years (the report's own pace for homes and jobs to move); construction jobs beside the total (reviewers'
              recommendation 17); plots at the prices the City of Paris obtained in 2024 and 2025.
  gpe         as the programme's 2020 appraisal: wider effects inside; every job counted at 10,000 euros a year, 115/138 of them at the
              opening and all five years later; construction jobs inside, at the share of the works that lines 15 East and West count;
              carbon against the reference without the low-carbon strategy (the ministry's AME scenario); plots as above.

Run: python3 model/rules.py   ->  outputs/rules.json and src/sections/review/data.json   (about one minute; after french.py and jobs_yardstick.py)"""
import json, os
import nordest as N, french as F

HERE = os.path.dirname(os.path.abspath(__file__))
JY = json.load(open(os.path.join(HERE, 'inputs', 'job_yardstick.json')))

# ------------------------------------------------------------------ the Grand Paris Express appraisal, as read in the State's reviews
# counter-expertise of lines 15 East and West (SGPI, 25 January 2021), table 6: benefits of the whole programme, bn euros of 2010, 2020 dossier
GPE_BENEFITS = {'time': 14.2, 'regularity': 4.6, 'comfort': 3.9, 'environment': 4.04, 'urban': 7.49, 'agglomeration': 11.3, 'jobs': 19.6, 'build_jobs': 5.2, 'total': 70.4}
GPE_BENEFITS_2015 = {'time': 17.7, 'regularity': 3.5, 'comfort': 1.6, 'environment': 6.2, 'urban': 5.7, 'reallocation': 9.0, 'agglomeration': 6.0, 'jobs': 10.3, 'build_jobs': 0.0, 'total': 59.9}   # same table, dossier of 2015
GPE_JOBS_BN = {'2015': 10.3, '2019': 20.2, '2020': 19.6}      # value of the induced jobs in the three dossiers, same 115,000 jobs in 2030 (p. 24)
GPE_JOBS = JY['gpe_jobs']                                     # 115,000 in 2030, 138,000 from 2035
GPE_JOBS_MAX = (200000, 400000)                               # what the operator calls justified, and possible before double counts (p. 24)
JOB_VALUE = {'gpe': 10000.0, 'review': 19000.0}               # euros a job a year: cost of unemployment benefits (operator); 2019 counter-expertise
GPE_HALF_ADDS = 10.4                                          # bn added by counting all the jobs instead of half (p. 25)
GPE_REVIEW_TOTALS = (115.0, 156.0)                            # what the benefits could reach, intermediate and high (p. 26), against 70.4
# counter-expertise of line 18 (SGPI, 1 April 2021), table 3: the programme in the dossier of December 2020, bn euros of 2015 discounted to 2010
GPE_PROGRAMME = {'benefits': 69.37, 'costs': 34.37, 'npv': 34.94, 'irr': 0.092, 'agglomeration': 11.90, 'jobs': 26.22, 'transport': 14.44, 'regularity': 4.48, 'comfort': 3.66, 'env_urban': 8.67, 'build_jobs': 5.51}
# its 'jobs' 26.22 = induced jobs 20.71 + construction jobs 5.51, the two lines of table 6 of the L15 counter-expertise in euros of 2015 (checked to the cent)
GPE_L18 = {'transport': 0.9, 'regularity': 0.6, 'env_urban': 0.9, 'agglomeration': 2.4, 'jobs': 4.2, 'benefits': 9.5, 'cost': 3.6, 'npv': 5.9, 'irr': 0.109,
           'share_transport': 0.066, 'share_jobs': 0.203, 'share_agglo': 0.202}
GPE_L15E_2016 = {'conventional': 2.068, 'wider': 3.888, 'cost': 3.994, 'npv': -1.926, 'npv_wider': 1.962, 'share': 0.12}      # counter-expertise of 19 February 2016, bn euros of 2010
# opinion of the SGPI on lines 15 East and West (27 January 2021): rate, programme, construction jobs and cost of the two lines
GPE_AVIS = {'rate': 0.045, 'npv': 30.5, 'cost': 38.6, 'irr_l15e': 0.067, 'irr_l15w': 0.083, 'build_jobs': (0.6, 0.6), 'cost_lines': (5.651, 5.341), 'risk': (0.12, 0.08), 'risk_asked': 0.20}
GPE_IRR_2025 = {'wider': 0.073, 'direct': 0.036}              # re-estimate presented in December 2025 (D. Bureau): with wider effects, with users' benefits only
BUILD_JOBS_SHARE = GPE_PROGRAMME['build_jobs'] / GPE_PROGRAMME['costs']      # construction jobs per euro of the programme's costs, both discounted the same way (16%);
                                                                              # applied to the plan's works alone, a lower bound since the programme's costs include running
BUILD_JOBS_L15 = sum(GPE_AVIS['build_jobs']) / sum(GPE_AVIS['cost_lines'])       # lines 15 East and West: 1.2bn discounted against 11bn of works not discounted (10.9%)

# ------------------------------------------------------------------ the choices of the two other readings
JOB_MEASURE = 'access'               # of the three measures of the yardstick, the lowest (the range goes to the highest)
JOB_START_GPE, JOB_RAMP_GPE = GPE_JOBS['2030'] / GPE_JOBS['2035'], 5      # the programme's pace, used in both readings: 115/138 at the opening, all five years later
JOB_VALUE_YEAR, JOB_VALUE_GROWTH = 2010, 0.012      # the values a job are euros of 2010 and grow with GDP per head (1.2% a year, reference scenario) to 2070:
                                                    # the rule that gives back the programme's 10.3bn for half its jobs (2015) and 20.2bn for all (2019); checked below
EUR2010 = F.EUR2015 * 1.056          # euros of 2026 per euro of 2010: consumer prices +5.6% from 2010 to 2015 (INSEE), then the report's factor from 2015
JOB_HALF = 0.5                       # share counted in the corrected reading (the dossiers of 2015 and 2016; the reviewers ask to show it)
LAND_PRICE = {'report': F.P['plot_price'][1], 'paris': 1700.0, 'paris_low': 1000.0, 'paris_high': 2600.0}      # euros a m2 of floor: Gare Massena 2024 (homes 1,750, offices 1,444), Python-Duvernois 2025
LAND_GROWTH = 0.01                   # land follows incomes: +1% a year above prices until the sale (ASSUMPTION; the official income growth is 1.2%)
AME_G = {2015: 157.2, 2030: 120.9, 2050: 87.2, 2070: 0.0}     # grams of CO2 a car-km without the low-carbon strategy (ministry's reference scenario sheet, table 19)
# option outside the plan (Charles, 6 December 2026): a third of the freed land built to the Paris height limit instead of 15%
THIRD = {'share': 1 / 3, 'height_m': 37.0, 'floor_m2': 1.0e6, 'homes': 8100, 'jobs': 27000}
PUBLIC_MONEY = {'vat_land': 1.0, 'developer_low': (3.1, 1.5), 'developer_high': (3.9, 1.7)}      # bn at the sale: VAT on the homes built; land and margin, VAT, if a public developer sells at 11,000 or 12,500 euros a m2
RATES = (0.045, 0.04, 0.032)         # the report's rate; the rate of a project that passes the stress test; the revised public rate of 2021
YEARS_SHOWN = (2030, 2040, 2050, 2060, 2070, 2100, 2140)


def ame_factor(t):
    """Car emissions a km against today's, without the low-carbon strategy: the ministry's AME path, straight lines between its years."""
    def g(y):
        ys = sorted(AME_G)
        if y >= ys[-1]: return AME_G[ys[-1]]
        for a, b in zip(ys, ys[1:]):
            if a <= y <= b: return AME_G[a] + (AME_G[b] - AME_G[a]) * (y - a) / (b - a)
    return g(t) / g(F.BASE_YEAR)


def streams(m, ame=False):
    """Yearly flows of the report's central case, item by item, as french.evaluate builds them: (headline items, added items)."""
    o = {'cost': 'central', 'ame': ame}
    keep = F.car_decarb
    if ame: F.car_decarb = lambda t, a=False: ame_factor(t) if a else keep(t, a)
    try:
        add = F.added_streams(m, 1, o); fl, capex = F.official_streams(m, dict(o, corridor_scale=0.0))
    finally:
        F.car_decarb = keep
    fl = dict(fl); fl[F.COMFORT] = [0.0] * len(F.YEARS)
    return {k: v for k, v in fl.items() if k not in F.BORROWED}, add, capex


def job_value(value, t):
    """Euros of 2026 for a job in year t: 'value' euros of 2010, grown with GDP per head until 2070, then flat, as the programme's appraisal."""
    return value * EUR2010 * (1 + JOB_VALUE_GROWTH) ** (min(t, F.LAST) - JOB_VALUE_YEAR)


def jobs_flow(jobs, value, start, ramp):
    """bn a year: 'jobs' at 'value' euros of 2010 each, a share 'start' of them at the opening and all of them 'ramp' years later."""
    return [0.0 if t < F.OPEN else jobs * job_value(value, t) / 1e9 * min(1.0, start + (1 - start) * (t - F.OPEN) / ramp) for t in F.YEARS]


def gpe_check(share, value=10000.0):
    """The programme's own jobs benefit, rebuilt with the rule above: 115,000 jobs from 2030, 138,000 from 2035, euros of 2010 discounted
    to 2010 at 4.5% until 2140. Half the jobs gave 10.3bn in the 2015 dossier, all of them 20.2bn in 2019."""
    return sum(share * (GPE_JOBS['2030'] if t < 2035 else GPE_JOBS['2035']) * value * (1 + JOB_VALUE_GROWTH) ** (min(t, F.LAST) - JOB_VALUE_YEAR) / 1e9
               / (1 + GPE_AVIS['rate']) ** (t - JOB_VALUE_YEAR) for t in range(2030, F.RESID_END + 1))


def land_flows(add, price, growth):
    """The plots of the plan sold at 'price' euros a m2 of floor, rising 'growth' a year above prices: the extra sale and the public money it spares."""
    k = price / LAND_PRICE['report']
    extra = [v * (k * (1 + growth) ** (t - F.BASE_YEAR) - 1) for t, v in zip(F.YEARS, add[F.PLOTS])]
    return extra, [F.COFP * v for v in extra]


JOBS_ITEM, BUILD_ITEM, LAND_ITEM, LAND_COFP = 'Jobs, on the yardstick of the Grand Paris Express', 'Construction jobs', 'Plots at the prices obtained by the City of Paris', 'Public money spared by the dearer plots'
AGGLO_ITEM = 'Denser job markets, on the yardstick of the Grand Paris Express'
W_OTHER = [F.W_BETTER, F.W_MARKET, F.W_BUSINESS]      # the report's measured wider effects that the yardstick does not replace
AGGLO_MEASURE = 'density'            # productivity follows the effective density of jobs: the plan's share of the programme's change of density


def paid_year(flows, r=F.R_FR):
    """First year in which the sum of everything counted so far, each year weighted at the rate, turns positive."""
    run = 0.0
    for i, t in enumerate(F.YEARS):
        run += sum(v[i] for v in flows.values()) * (1 + r) ** -(t - F.BASE_YEAR)
        if run >= 0 and t >= F.OPEN: return t
    return None


def count(flows, r=F.R_FR):
    pv = {k: F.npv(flows, r, [k]) for k in flows}
    ben = sum(v for v in pv.values() if v > 0); cost = -sum(v for v in pv.values() if v < 0)
    return {'pv': pv, 'benefits': ben, 'costs': cost, 'npv': ben - cost, 'ratio': ben / cost, 'irr': F.irr(flows, list(flows))}


GROUPS = [('transport', ['Passengers’ time', 'Room for more trains in the busy hours', 'Comfort and ease', 'Job access across Paris']), ('railway', ['The railway’s own gains']),
          ('environment', ['Environment']), ('land', ['Parks, land and one-off savings'])]


def agglo_flow(share, start, ramp):
    """The plan's share of the programme's agglomeration benefit (11.3bn of 2010), spread as its jobs: the programme's 11.3bn are worth so many jobs
    at 10,000 euros (11.3 / 20.5 x 138,000, about 76,000), and the plan gets 'share' of them, valued, grown and paced like jobs."""
    return jobs_flow(share * GPE_BENEFITS['agglomeration'] / gpe_check(1.0) * GPE_JOBS['2035'], JOB_VALUE['gpe'], start, ramp)


def rows(c, extra_land=()):
    """The benefits of a reading by subject (bn, today's money)."""
    fam = dict(F.FAMILIES); pv = c['pv']
    out = {g: sum(pv.get(k, 0.0) for f in fs for k in fam[f]) for g, fs in GROUPS}
    out['land'] += pv.get(F.COFP_ADDED, 0.0) + sum(pv.get(k, 0.0) for k in extra_land)
    out['agglo'] = pv.get(AGGLO_ITEM, pv.get(F.W_AGGLO, 0.0)); out['wider'] = sum(pv.get(k, 0.0) for k in W_OTHER if k in pv)
    out['jobs'] = pv.get(JOBS_ITEM, pv.get(F.W_LABOUR, 0.0)); out['build_jobs'] = pv.get(BUILD_ITEM, 0.0)
    return out


def main():
    m = F.model_figures()
    head, add, capex = streams(m); head_a, add_a, _ = streams(m, ame=True)
    base = {**head, **{k: add[k] for k in add if k not in F.WIDER_ADDED}}
    base_a = {**head_a, **{k: add_a[k] for k in add_a if k not in F.WIDER_ADDED}}
    wider = {k: add[k] for k in F.WIDER_ADDED}
    plan = JY['plan']; jobs = plan['jobs'][JOB_MEASURE]; jr = sorted(plan['jobs'].values())
    land, land_cofp = land_flows(add, LAND_PRICE['paris'], LAND_GROWTH)
    build = [-BUILD_JOBS_SHARE * v for v in head[F.CONSTRUCTION]]
    j_rev = jobs_flow(jobs * JOB_HALF, JOB_VALUE['review'], JOB_START_GPE, JOB_RAMP_GPE); j_gpe = jobs_flow(jobs, JOB_VALUE['gpe'], JOB_START_GPE, JOB_RAMP_GPE)
    F_rep = base
    a_share = JY['plan']['share'][AGGLO_MEASURE]; agglo = agglo_flow(a_share, JOB_START_GPE, JOB_RAMP_GPE)
    F_cor = {**base, **{k: wider[k] for k in W_OTHER}, AGGLO_ITEM: agglo, JOBS_ITEM: j_rev, LAND_ITEM: land, LAND_COFP: land_cofp}
    F_gpe = {**base_a, **{k: wider[k] for k in W_OTHER}, AGGLO_ITEM: agglo, JOBS_ITEM: j_gpe, BUILD_ITEM: build, LAND_ITEM: land, LAND_COFP: land_cofp}
    rep, cor, gpe = count(F_rep), count(F_cor), count(F_gpe)
    rep_w = count({**base, **wider})                                        # the report with its wider effects, which it shows beside
    pvw = {k: F.npv(wider, F.R_FR, [k]) for k in wider}
    extra = (LAND_ITEM, LAND_COFP)
    R = {'report': dict(rows(rep), agglo=pvw[F.W_AGGLO], wider=sum(pvw[k] for k in W_OTHER), jobs=pvw[F.W_LABOUR]), 'corrected': rows(cor, extra), 'gpe': rows(gpe, extra)}
    R['corrected']['build_beside'] = F.npv({'b': build}, F.R_FR, ['b'])      # shown beside the total, as the reviewers ask
    out = {'_note': 'The plan under three sets of rules. model/rules.py', 'rows': R}
    for name, c, w in (('report', rep, rep_w), ('corrected', cor, None), ('gpe', gpe, None)):
        out[name] = {k: c[k] for k in ('benefits', 'costs', 'npv', 'ratio', 'irr')}
        if w: out[name].update(beside=w['benefits'] - c['benefits'], benefits_wider=w['benefits'], npv_wider=w['npv'], ratio_wider=w['ratio'], irr_wider=w['irr'])
    direct = count({k: v for k, v in F_gpe.items() if k not in (AGGLO_ITEM, JOBS_ITEM, BUILD_ITEM, *W_OTHER)})      # the third column without effects on jobs and productivity
    out['gpe'].update(ratio_direct=direct['ratio'], irr_direct=direct['irr'], benefits_direct=direct['benefits'])
    out['gain'] = {k: out[k]['benefits'] - rep['benefits'] for k in ('corrected', 'gpe')}
    # ---- the ladder of the summary: the same plan from the most favourable rules to the most cautious, and the figure retained
    paid = paid_year
    plain = lambda flows: (sum(sum(x for x in v if x > 0) for v in flows.values()), -sum(sum(x for x in v if x < 0) for v in flows.values()))
    def cum(flows, r=F.R_FR):                  # running total in today's money, year by year (F.YEARS): the curve of the presentation
        run, out = 0.0, []
        for i, t in enumerate(F.YEARS): run += sum(v[i] for v in flows.values()) * (1 + r) ** -(t - F.BASE_YEAR); out.append(round(run, 4))
        return out
    def step(c, flows): return dict({k: c[k] for k in ('benefits', 'costs', 'npv', 'ratio', 'irr')}, paid=paid(flows), plain_benefits=plain(flows)[0], plain_costs=plain(flows)[1], cum=cum(flows))
    low = F.evaluate(m, 0, timeline=True)
    out['ladder'] = {'gpe': step(gpe, F_gpe), 'corrected': step(cor, F_cor), 'own': step(rep_w, {**base, **wider}), 'strict': step(rep, F_rep),
                     'low': {'benefits': low['pv_benefits'], 'costs': low['pv_costs'], 'npv': low['npv'], 'ratio': low['ratio'], 'irr': low['irr'], 'paid': low['timeline']['break_even']},
                     'retained': 'corrected', 'years': list(F.YEARS), 'capex': m['cost'], 'works_pv': -rep['pv'][F.CONSTRUCTION], 'hurdle': F.R_FR}
    out['gain_share'] = {k: out[k]['benefits'] / rep_w['benefits'] - 1 for k in ('corrected', 'gpe')}
    # ---- the rate: what the plan brings year by year in today's euros, and how the 4.5% turns it into one number
    ben_keys = [k for k, v in rep['pv'].items() if v > 0]; cost_keys = [k for k, v in rep['pv'].items() if v < 0]
    B = [sum(base[k][i] for k in ben_keys) for i in range(len(F.YEARS))]; C = [-sum(base[k][i] for k in cost_keys) for i in range(len(F.YEARS))]
    w = lambda t, r=F.R_FR: (1 + r) ** -(t - F.BASE_YEAR)
    at = lambda t: F.YEARS.index(t)
    out['rate'] = {'rate': F.R_FR, 'base_year': F.BASE_YEAR, 'open': F.OPEN, 'last': F.LAST, 'end': F.RESID_END, 'build_start': F.BUILD_START,
                   'years': [{'year': t, 'weight': w(t), 'benefit': B[at(t)], 'cost': C[at(t)], 'benefit_counted': B[at(t)] * w(t), 'cost_counted': C[at(t)] * w(t)} for t in YEARS_SHOWN],
                   'plain': {'benefits': sum(B), 'costs': sum(C), 'net': sum(B) - sum(C)}, 'counted': {'benefits': rep['benefits'], 'costs': rep['costs'], 'net': rep['npv']},
                   'first': B[at(F.OPEN)], 'at_2050': B[at(2050)], 'at_last': B[at(F.LAST)], 'growth': (B[at(F.LAST)] / B[at(F.OPEN)]) ** (1 / (F.LAST - F.OPEN)) - 1,
                   'weight_open': w(F.OPEN), 'grow_back': (1 + F.R_FR) ** (F.OPEN - F.BASE_YEAR), 'irr': rep['irr'],
                   'cases': [{'rate': r, **{k: v for k, v in count(F_rep, r).items() if k in ('benefits', 'costs', 'npv')},
                              'corrected': count(F_cor, r)['npv'], 'gpe': count(F_gpe, r)['npv']} for r in RATES],
                   'stress': F.evaluate(m, 1, r=0.04, o=dict(ld_growth=0.0, sd_growth=0.0, vot_growth=0.0))['npv'],
                   'risk_free': 0.025, 'risk': 0.02, 'risk_free_2021': 0.012, 'time_pref': 0.01}
    # ---- the Grand Paris Express, as its reviews give it
    g = GPE_PROGRAMME; no_w = g['benefits'] - g['agglomeration'] - g['jobs']
    out['gpe_facts'] = {'benefits': GPE_BENEFITS, 'benefits_2015': GPE_BENEFITS_2015, 'wider_share': (GPE_BENEFITS['agglomeration'] + GPE_BENEFITS['jobs'] + GPE_BENEFITS['build_jobs']) / GPE_BENEFITS['total'],      # jobs and productivity only; urban gains stay with the conventional benefits, as in the counter-expertise of line 18
                        'jobs_bn': GPE_JOBS_BN, 'jobs': GPE_JOBS, 'jobs_max': GPE_JOBS_MAX, 'job_value': JOB_VALUE, 'half_adds': GPE_HALF_ADDS, 'review_totals': GPE_REVIEW_TOTALS,
                        'review_jobs': (20.0, 38.0), 'programme': dict(g, ratio=g['benefits'] / g['costs'], no_wider=no_w, no_wider_npv=no_w - g['costs'], no_wider_ratio=no_w / g['costs']),
                        'l18': dict(GPE_L18, no_wider=GPE_L18['benefits'] - GPE_L18['agglomeration'] - GPE_L18['jobs']), 'l15e': GPE_L15E_2016, 'avis': GPE_AVIS, 'irr_2025': GPE_IRR_2025,
                        'build_share': BUILD_JOBS_SHARE, 'build_share_l15': BUILD_JOBS_L15, 'risk_plan': N.RATE['risk']}
    # ---- jobs
    yr = lambda fl: fl[at(F.LAST)]
    out['jobs'] = {'yardstick': JY, 'measure': JOB_MEASURE, 'jobs': jobs, 'low': jr[0], 'high': jr[-1], 'share_low': min(plan['share'].values()), 'share_high': max(plan['share'].values()),
                   'report': {'jobs': F.JOBS['induced_jobs_net']['central'], 'pv': pvw[F.W_LABOUR], 'elasticity': 0.02, 'half': 0.5, 'value': JOB_VALUE['review']},
                   'corrected': {'jobs': jobs * JOB_HALF, 'value': JOB_VALUE['review'], 'yearly': yr(j_rev), 'yearly_full': j_rev[at(F.OPEN + JOB_RAMP_GPE)], 'pv': cor['pv'][JOBS_ITEM],
                                 'pv_high': F.npv({'j': jobs_flow(jr[-1] * JOB_HALF, JOB_VALUE['review'], JOB_START_GPE, JOB_RAMP_GPE)}, F.R_FR, ['j'])},
                   'gpe': {'jobs': jobs, 'value': JOB_VALUE['gpe'], 'yearly': yr(j_gpe), 'yearly_full': j_gpe[at(F.OPEN + JOB_RAMP_GPE)], 'pv': gpe['pv'][JOBS_ITEM], 'start': JOB_START_GPE, 'ramp': JOB_RAMP_GPE,
                           'pv_high': F.npv({'j': jobs_flow(jr[-1], JOB_VALUE['gpe'], JOB_START_GPE, JOB_RAMP_GPE)}, F.R_FR, ['j'])},
                   'all_review': F.npv({'j': jobs_flow(jobs, JOB_VALUE['review'], JOB_START_GPE, JOB_RAMP_GPE)}, F.R_FR, ['j']),      # every job at the reviewers' value: what took the programme from 20 to 38 bn
                   'per_access_research': 0.02, 'per_access_gpe': JY['jobs_per_access'],
                   'value': {'eur2010': EUR2010, 'growth': JOB_VALUE_GROWTH, 'today': job_value(JOB_VALUE['gpe'], F.BASE_YEAR), 'full': job_value(JOB_VALUE['gpe'], F.OPEN + JOB_RAMP_GPE),
                             'last': job_value(JOB_VALUE['gpe'], F.LAST), 'review_full': job_value(JOB_VALUE['review'], F.OPEN + JOB_RAMP_GPE),
                             'check_half': gpe_check(0.5), 'check_all': gpe_check(1.0), 'check_flat_all': gpe_check(1.0) and sum(
                                 (GPE_JOBS['2030'] if t < 2035 else GPE_JOBS['2035']) * 10000.0 / 1e9 / (1 + GPE_AVIS['rate']) ** (t - JOB_VALUE_YEAR) for t in range(2030, F.RESID_END + 1))},
                   'build': {'share': BUILD_JOBS_SHARE, 'pv': gpe['pv'][BUILD_ITEM], 'works': capex, 'works_pv': -rep['pv'][F.CONSTRUCTION],
                             'pv_l15': F.npv({'b': [-BUILD_JOBS_L15 * v for v in head[F.CONSTRUCTION]]}, F.R_FR, ['b'])},
                   'slow': {'ramp': 20, 'corrected': F.npv({'j': jobs_flow(jobs * JOB_HALF, JOB_VALUE['review'], 0.0, 20)}, F.R_FR, ['j']),
                            'gpe': F.npv({'j': jobs_flow(jobs, JOB_VALUE['gpe'], 0.0, 20)}, F.R_FR, ['j'])},
                   'wider': {k: pvw[k] for k in F.WIDER_ADDED}, 'wider_total': sum(pvw.values()), 'wider_other': sum(pvw[k] for k in W_OTHER),
                   'agglo': {'measure': AGGLO_MEASURE, 'share': a_share, 'gpe_bn': GPE_BENEFITS['agglomeration'], 'job_equiv': a_share * GPE_BENEFITS['agglomeration'] / gpe_check(1.0) * GPE_JOBS['2035'],
                             'programme_equiv': GPE_BENEFITS['agglomeration'] / gpe_check(1.0) * GPE_JOBS['2035'], 'pv': cor['pv'][AGGLO_ITEM], 'report': pvw[F.W_AGGLO]},
                   'names': {'agglo': F.W_AGGLO, 'labour': F.W_LABOUR, 'better': F.W_BETTER, 'market': F.W_MARKET, 'business': F.W_BUSINESS}}
    # ---- the freed land
    pk = F.parks(1); n_years = F.LAND_YEARS[1] - F.LAND_YEARS[0] + 1
    f_flat = sum(w(t) for t in range(F.LAND_YEARS[0], F.LAND_YEARS[1] + 1)) / n_years
    f_grow = sum(w(t) * (1 + LAND_GROWTH) ** (t - F.BASE_YEAR) for t in range(F.LAND_YEARS[0], F.LAND_YEARS[1] + 1)) / n_years
    floor = pk['plots_ha'] * F.P['plot_density'][1]
    third_ha = F.P['freed_ha'][1] * THIRD['share']; parks_third = F.P['freed_ha'][1] - third_ha
    parks_pv = rep['pv'][F.PARKS]
    out['land'] = {'freed_ha': F.P['freed_ha'][1], 'park_share': F.PARK_SHARE, 'plot_share': F.PLOT_SHARE, 'park_ha': pk['ha'], 'plots_ha': pk['plots_ha'], 'density': F.P['plot_density'][1], 'floor_m2': floor,
                   'price': LAND_PRICE, 'growth': LAND_GROWTH, 'years': F.LAND_YEARS, 'factor_flat': f_flat, 'factor_grow': f_grow,
                   'sale': {'report': floor * LAND_PRICE['report'] / 1e9, 'paris': floor * LAND_PRICE['paris'] / 1e9},
                   'pv': {'report': rep['pv'][F.PLOTS], 'paris': rep['pv'][F.PLOTS] + cor['pv'][LAND_ITEM], 'paris_flat': rep['pv'][F.PLOTS] * LAND_PRICE['paris'] / LAND_PRICE['report'], 'cofp': cor['pv'][LAND_COFP]},
                   'parks_pv': parks_pv, 'parks_value': pk['value'], 'signal_pv': rep['pv'][F.RESIGNAL],
                   'third': dict(THIRD, ha=third_ha, parks_ha=parks_third, sale={k: THIRD['floor_m2'] * LAND_PRICE[p] / 1e9 for k, p in (('low', 'paris_low'), ('central', 'paris'), ('high', 'paris_high'))},
                                 pv={k: THIRD['floor_m2'] * LAND_PRICE[p] / 1e9 * f_grow for k, p in (('low', 'paris_low'), ('central', 'paris'), ('high', 'paris_high'))},
                                 parks_pv=parks_pv * parks_third / pk['ha'], public={'land': THIRD['floor_m2'] * LAND_PRICE['paris'] / 1e9, **PUBLIC_MONEY})}
    t = out['land']['third']; t['net'] = t['pv']['central'] + t['parks_pv'] - (out['land']['pv']['paris'] + parks_pv)
    t['public']['bare'] = t['public']['land'] + PUBLIC_MONEY['vat_land']
    t['public']['grant'] = json.load(open(os.path.join(HERE, '..', 'src', 'data', 'finance.json')))['cases']['central']['grant_bn']
    # ---- carbon: the reference without the low-carbon strategy
    env = lambda c: sum(c['pv'].get(k, 0.0) for k in dict(F.FAMILIES)['Environment'])
    out['carbon'] = {'report': env(rep), 'ame': env(gpe), 'extra': env(gpe) - env(rep), 'g': AME_G, 'ame_2040': ame_factor(2040), 'ame_2050': ame_factor(2050)}
    json.dump(out, open(os.path.join(HERE, 'outputs', 'rules.json'), 'w'), indent=1, ensure_ascii=False)
    os.makedirs(os.path.join(HERE, '..', 'src', 'sections', 'review'), exist_ok=True)
    json.dump(out, open(os.path.join(HERE, '..', 'src', 'sections', 'review', 'data.json'), 'w'), indent=1, ensure_ascii=False)
    for k in ('report', 'corrected', 'gpe'):
        v = out[k]; print(f"{k:10s} benefits {v['benefits']:.1f}  costs {v['costs']:.1f}  net {v['npv']:+.1f}  ratio {v['ratio']:.2f}  irr {v['irr']:.2%}   " + ' '.join(f"{a} {b:.2f}" for a, b in R[k].items()))
    print('report with its wider effects beside:', {k: round(out['report'][k], 3) for k in ('beside', 'benefits_wider', 'npv_wider', 'irr_wider')})
    print('jobs', round(jobs), 'range', round(jr[0]), round(jr[-1]), '| corrected', round(out['jobs']['corrected']['pv'], 2), 'gpe', round(out['jobs']['gpe']['pv'], 2), 'all at 19k', round(out['jobs']['all_review'], 2), '| build', round(out['jobs']['build']['pv'], 2))
    print('land', {k: round(v, 3) for k, v in out['land']['pv'].items()}, 'third', {k: round(v, 2) for k, v in t['pv'].items()}, 'net', round(t['net'], 2), '| carbon', {k: round(v, 2) for k, v in out['carbon'].items() if not isinstance(v, dict)})
    print('rate', {k: (round(v, 3) if isinstance(v, float) else v) for k, v in out['rate'].items() if k in ('plain', 'first', 'at_last', 'growth', 'irr', 'stress')}, [(c['rate'], round(c['benefits'], 1), round(c['npv'], 1), round(c['corrected'], 1), round(c['gpe'], 1)) for c in out['rate']['cases']])


if __name__ == '__main__':
    main()
