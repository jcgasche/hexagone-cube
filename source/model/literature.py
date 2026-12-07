"""What the studies give for the figures behind the crossing of Paris, and what the plan's count becomes with each (annex G2, work in
progress). One figure changes at a time; everything else is the plan as the economic return counts it, with the report's rules (wider
effects beside the total). The same amounts move the other two columns of annex G, whose transport benefits are the report's.

  The value of a change of train (the minutes a traveller would give to avoid it); traffic unchanged:
    count       the model as it stands: RFF's 2010 value below, 37.5 minutes a change (nordest.CHANGE_PEN), the count's floor since
                6 December 2026 (figures that studies back are the floor)
    report      the ministry's sheet of 3 May 2019 (CGSP 2013 weights): the time spent changing counts twice, no penalty per change;
                the report's rule before 6 December 2026
    rff/30/45   RFF's study for the southern bypass of Paris, March 2010 (p. 55): a change of train is worth 30 to 45 minutes on the train
                by purpose, for a 3-hour trip, valued at the official value of time; 'rff' the middle, 37.5, must give the count
    bypass      RFF's ex-post review of the Paris bypass line, 2005: two hours for the two changes of a crossing of Paris avoided, an hour
                each (CGPC 2006, annex 4)
    mnvroute    SNCF Réseau's national model, as documented for the POCL line in 2010 (p. 12): 30 minutes per change and waiting x2.5,
                the rule by which it picks routes; time on the metro and on foot at face value
    mnvcoef     the same model's demand coefficients (p. 24, table 7): a change is worth c_change / (c_time * T^(lambda - 1)) minutes of train
                time at the trip's train time T (time enters by a Box-Cox transform), mean of the four purposes other than commuting (derived)
    ns          Dutch railways, measured: 24 minutes a change (de Keizer, Kouwenhoven and Hofker 2014)
    pdfh        British handbook: 65 minutes a change at 200 miles (as quoted by Wheat and Wardman 2017)
    ww          the British paper's preferred model: the handbook's value +75% (Wheat and Wardman 2017, Model IX)
  Each is applied to every change of vehicle today (train to metro, metro to train), as the report counts the passengers lost, and in
  full to the change inside one station that the plan keeps for half of the travellers on pairs with direct trains. Variants: the
  crossing of Paris counted as a single change ('_one'), the change inside one station scaled down as Swiss counts suggest ('_sbb'),
  or counted by the ministry's sheet as in the report ('_v3'). The clock minutes of today's change count once under every rule but the report's.
  Traffic lost per change: the national model's coefficients, 1 - exp(c_change), mean of the same four purposes (derived), against 37%.
  Response to journey time: Ivaldi and Vibes' model on the 19 pairs of annex G3 (median -1.5), against -1.1.

Run: python3 model/literature.py  ->  outputs/literature.json and src/sections/revisions/data.json  (about four minutes on four cores;
after french.py)"""
import io, json, math, os, contextlib, multiprocessing as mp

HERE = os.path.dirname(os.path.abspath(__file__))

# SNCF Réseau's national passenger model, POCL file of April 2010, table 7 (p. 24): coefficient of train time (per minute, Box-Cox),
# coefficient of the number of changes (linear), Box-Cox exponent of time. DT/DE (home to work or study) is left out of the means.
MNV = {'DT/DE': (-0.2553, -0.5023, 0.3), 'PRO': (-0.3693, -0.3662, 0.3), 'WE': (-0.2126, -0.3237, 0.4), 'VAC': (-0.3185, -0.3970, 0.3),
       'PER': (-0.1530, -0.3083, 0.4)}
MNV_USED = ('PRO', 'WE', 'VAC', 'PER')
MNV_ROUTE = dict(penalty=30.0, wait=2.5)     # POCL file p. 12, table 1: penalty per change "en plus du temps d'attente", weight of the wait at a change
BYPASS = 120.0                               # minutes for the two changes of a crossing of Paris avoided, an hour each: "un équivalent temps gagné supplémentaire de deux
                                             # heures en moyenne pour les correspondances évitées à Paris" (RFF, ex-post review of the bypass line, 2005, p. 9); "2 h en
                                             # considérant deux ruptures de charge évitées (deux correspondances soit 2h estimées en équivalent temps)" (CGPC 2006, annex 4, p. 23)
RFF_2010 = (30.0, 45.0)                      # "1 rupture de charge vaut entre 30 et 45 minutes de temps de parcours ferroviaire selon le motif", for a 3-hour trip
                                             # (RFF, southern bypass of Paris, traffic and socio-economic study, March 2010, p. 55), valued at the official value of time
NS = 24.0                                    # minutes, measured (de Keizer et al. 2014)
PDFH = 65.0                                  # minutes at 200 miles, British handbook (Wheat and Wardman 2017, pp. 3-4)
WW_UP = 0.75                                 # Model IX raises the handbook's value by 75% (p. 20)
IVALDI = -1.5                                # median time elasticity of Ivaldi and Vibes' model on the pairs of annex G3
SPLIT = (20.0, 20.0, 17.5)                   # today's change of station, clock minutes: metro, on foot, waiting (as nordest.CHANGE_METRO)
IN_STATION = (5.0, 7.5)                      # the plan's change inside one station: on foot, waiting (as nordest.CHANGE_METRO)


def mnv_minutes(T):
    """Minutes of train time a change is worth in the national model at a trip of T minutes on the train, by purpose and on average."""
    by = {p: (c / t) * T ** (1 - lam) for p, (t, c, lam) in MNV.items()}
    return sum(by[p] for p in MNV_USED) / len(MNV_USED), by


def mnv_loss():
    by = {p: 1 - math.exp(c) for p, (t, c, lam) in MNV.items()}
    return sum(by[p] for p in MNV_USED) / len(MNV_USED), by


def pair_train_minutes(N):
    """Mean minutes on the train (both trains, outside Paris) of the city pairs of each pair of lines (nordest.DEST)."""
    return {frozenset(p): sum(ta + tb for ta in N.DEST[p[0]].values() for tb in N.DEST[p[1]].values()) / (len(N.DEST[p[0]]) * len(N.DEST[p[1]]))
            for p in N.PSH}


def values(N, rule, oc, n, T):
    """(weighted minutes of today's change, weighted minutes of the plan's change inside one station) under a rule. Suffixes: '_one' the
    crossing of Paris as a single change; '_sbb' the change inside one station scaled down as Swiss counts suggest; '_v3' the change inside
    one station by the ministry's sheet, as in the report."""
    base, _, suf = rule.partition('_')
    if suf == 'one': n = 1
    r_station = math.log(N.STATION_KEEP) / math.log(N.CHANGE_KEEP) if suf == 'sbb' else 1.0
    if base == 'report': return 2 * oc, 2 * N.T_NEW
    if base == 'mnvroute':
        metro, walk, wait = SPLIT if oc >= sum(SPLIT) else (0.0, oc - SPLIT[2], SPLIT[2])        # Nord to Est: on foot
        return metro + walk + MNV_ROUTE['wait'] * wait + MNV_ROUTE['penalty'] * n, IN_STATION[0] + MNV_ROUTE['wait'] * IN_STATION[1] + MNV_ROUTE['penalty'] * r_station
    pen = {'mnvcoef': mnv_minutes(T)[0], 'rff': sum(RFF_2010) / 2, 'rff30': RFF_2010[0], 'rff45': RFF_2010[1], 'bypass': BYPASS / 2, 'ns': NS, 'pdfh': PDFH, 'ww': PDFH * (1 + WW_UP)}[base]
    return oc + pen * n, (2 * N.T_NEW if suf == 'v3' else N.T_NEW + pen * r_station)


def run(job):
    kind, arg = job
    with contextlib.redirect_stdout(io.StringIO()):
        import nordest as N, estimate as E, french as F, rules as RL
        if kind == 'mnvset': N.UPLIFT_DIRECT = arg; N.CHANGE_KEEP = 1 - arg; arg = 'mnvcoef'      # the national model throughout: its value of a change and its loss per change
        if kind in ('value', 'mnvset') and arg != 'count':
            _conn = N.connecting; T = pair_train_minutes(N)

            def conn(c=None, evidence=N.UPLIFT_DIRECT, tag='eq', direct_share=N.DIRECT_SHARE, weights='official', method='changes', keep=N.STATION_KEEP, pen=None):
                if method != 'changes' or weights != 'official' or pen is not None: return _conn(c, evidence, tag, direct_share, weights, method, keep, pen)
                c = N.CONN if c is None else c
                _, ae = N.trip_eq(tag); _, axis = N.destinations(keep)
                out = {'new': 0.0, 'ben': 0.0, 'saving': 0.0, 'direct_share': 0.0, 'pairs': {}, 'parts': []}
                for p, s in N.PSH.items():
                    ps, fp = set(p), frozenset(p); n = N.TRANSFERS[fp]; oc = N.OLD_CLOCK[fp]
                    old_eq, chg = values(N, arg, oc, n, T[fp])
                    old = N.CONN_TRAIN + old_eq + ae
                    ride = N.pair_ride(ps); served = ride is not None
                    t_direct, t_change = (ride + N.STOP_MIN if served else None), (ride or 0.0) + chg
                    parts = [(direct_share, t_direct, True), (1 - direct_share, t_change, False)] if served else [(1.0, t_change, False)]
                    ax = axis['-'.join(p)]
                    for sh, repl, is_direct in parts:
                        q = c * s * sh; new = N.CONN_TRAIN + repl + ae
                        up = (ax['mult_direct'] if is_direct else ax['mult_change']) - 1
                        out['new'] += q * up; out['saving'] += s * sh * (old - new); out['ben'] += N.gain(q, q * up, old - new, N.VOT_LD)
                        out['parts'].append({'q': q, 'mult': 1 + up, 'through': is_direct, 'saving': old - new})
                        if is_direct: out['direct_share'] += s * sh
                    out['pairs']['-'.join(p)] = {'share': s, 'served': served, 'direct': t_direct, 'change': t_change, 'change_clock': t_change - chg + N.T_NEW,
                                                 'old_clock': oc, 'transfers': n, 'growth': sum(sh * ((ax['mult_direct'] if d else ax['mult_change']) - 1) for sh, _, d in parts)}
                out['uplift'] = out['new'] / c; out['base'] = c
                return out
            N.connecting = conn
        elif kind == 'keep':
            N.UPLIFT_DIRECT = arg; N.CHANGE_KEEP = 1 - arg
        elif kind == 'elast':
            E.ELAST = arg; N.ELAST = arg; F.GC_ELAST = arg
        m = F.model_figures(); head, add, capex = RL.streams(m)
        base = {**head, **{k: add[k] for k in add if k not in F.WIDER_ADDED}}
        c = RL.count(base); k = N.connecting()
    return {'benefits': c['benefits'], 'costs': c['costs'], 'npv': c['npv'], 'ratio': c['ratio'], 'irr': c['irr'], 'crossing_yearly': k['ben'],
            'saving': k['saving'], 'growth': k['uplift'], 'paid': RL.paid_year(base)}


VALUE_RULES = ['count', 'report', 'rff', 'rff30', 'rff45', 'rff30_sbb', 'rff45_sbb', 'mnvcoef', 'mnvcoef_one', 'mnvcoef_sbb', 'bypass', 'bypass_sbb', 'bypass_v3', 'mnvroute', 'mnvroute_one',
               'ns', 'ns_sbb', 'pdfh', 'pdfh_sbb', 'ww', 'ww_sbb']


def main():
    loss, loss_by = mnv_loss()
    jobs = [('value', r) for r in VALUE_RULES] + [('keep', round(loss, 4)), ('elast', IVALDI), ('mnvset', round(loss, 4))]
    with mp.get_context('fork').Pool(min(4, os.cpu_count() or 1), maxtasksperchild=1) as pool:       # a fresh process for each rule: the patches must not leak
        res = pool.map(run, jobs, chunksize=1)
    v = {r: x for (kind, r), x in zip(jobs, res) if kind == 'value'}
    rep = v['count']['benefits']
    assert abs(v['rff']['benefits'] - rep) < 1e-6, (v['rff']['benefits'], rep)       # the model's own count is RFF's middle value
    for x in v.values(): x['delta'] = x['benefits'] - rep
    keep, el, ms = res[-3], res[-2], res[-1]
    for x in (keep, el, ms): x['delta'] = x['benefits'] - rep
    with contextlib.redirect_stdout(io.StringIO()):
        import nordest as N
    T = pair_train_minutes(N); w = sum(N.PSH.values())
    t_mean = sum(N.PSH[p] * T[frozenset(p)] for p in N.PSH) / w
    pen_mean, pen_by = mnv_minutes(t_mean)
    pens = [mnv_minutes(T[frozenset(p)])[0] for p in N.PSH]
    out = {'value': v, 'keep': keep, 'elast': el, 'mnvset': ms,
           'par': {'mnv_route': MNV_ROUTE, 'mnv_minutes': pen_mean, 'mnv_minutes_by': pen_by, 'mnv_minutes_range': [min(pens), max(pens)],
                   'mnv_minutes_purpose_range': [min(pen_by[p] for p in MNV_USED), max(pen_by[p] for p in MNV_USED)],
                   'train_minutes': t_mean, 'mnv_loss': loss, 'mnv_loss_by': loss_by, 'mnv_loss_range': [min(loss_by[p] for p in MNV_USED), max(loss_by[p] for p in MNV_USED)],
                   'lost': N.UPLIFT_DIRECT, 'bypass': BYPASS, 'bypass_change': BYPASS / 2, 'rff_2010': list(RFF_2010), 'ns': NS, 'pdfh': PDFH, 'ww': PDFH * (1 + WW_UP), 'ww_up': WW_UP, 'ivaldi': IVALDI, 'elast': N.ELAST,
                   'change_clock': N.T_OLD, 'change_eq': 2 * N.T_OLD, 'station_clock': N.T_NEW, 'station_eq': 2 * N.T_NEW,
                   'pen': N.CHANGE_PEN, 'count_eq': N.change_minutes(('Lyon', 'Nord'))[0], 'count_station_eq': N.change_minutes(('Lyon', 'Nord'))[1],
                   'transfers': N.TRANSFERS[frozenset(('Lyon', 'Nord'))],
                   'sbb_lift': [f(v[r + '_sbb']['benefits'] - v[r]['benefits'] for r in ('rff30', 'rff45', 'mnvcoef', 'bypass', 'ns', 'pdfh', 'ww')) for f in (min, max)],
                   'station_keep': N.STATION_KEEP, 'change_keep': N.CHANGE_KEEP, 'vot': N.VOT_LD}}
    out['_note'] = 'What each study gives for the crossing of Paris, one figure at a time, against the count (RFF 2010, 37.5 minutes a change). model/literature.py'
    json.dump(out, open(os.path.join(HERE, 'outputs', 'literature.json'), 'w'), indent=1)
    os.makedirs(os.path.join(HERE, '..', 'src', 'sections', 'revisions'), exist_ok=True)
    json.dump({'lit': out}, open(os.path.join(HERE, '..', 'src', 'sections', 'revisions', 'data.json'), 'w'), indent=1)
    print('national model: a change = %.1f min of train time at %.0f min (%.1f to %.1f by pair; %s); loss per change %.1f%% (%s)' % (
        pen_mean, t_mean, min(pens), max(pens), {p: round(x, 1) for p, x in pen_by.items()}, 100 * loss, {p: round(100 * x, 1) for p, x in loss_by.items()}))
    for r, x in v.items(): print(f"{r:13s} benefits {x['benefits']:6.2f}  {x['delta']:+6.2f}  npv {x['npv']:+6.2f}  saving {x['saving']:6.1f}")
    print(f"keep {1 - loss:.3f}   benefits {keep['benefits']:6.2f}  {keep['delta']:+6.2f}  growth {keep['growth']:.3f}")
    print(f"elast {IVALDI}   benefits {el['benefits']:6.2f}  {el['delta']:+6.2f}")


if __name__ == '__main__':
    main()
