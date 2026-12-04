"""Train, plane and car between French cities whose rail route runs through Paris: the competition model of M. Ivaldi and C. Vibes
("Intermodal and Intramodal Competition in Passenger Rail Transport", 2005; "Analyse coût-bénéfice dans un contexte de concurrence
intermodale et intramodale", Économie & prévision 178-179, 2007), applied pair by pair.

Their model, kept as written: a traveller picks a mode, then a service inside the mode, or does not travel (the "outside alternative");
nested logit demand in Berry's form, ln(s_j) - ln(s_0) = psi_j - h p_j + sigma ln(s_j|g) (their equation 5); the quality index psi_j is a
mode constant plus weights on speed and on 1/frequency (their table 3); operators set prices at a Bertrand-Nash equilibrium,
p_j = c_j + (1 - sigma) / (h (1 - sigma s_j|g - (1 - sigma) s_j)) (equation 8); the gain to travellers is the change of
CS = (1/h) ln(1 + sum_g D_g^(1 - sigma)) (equation 9). A new piece of infrastructure enters as a rail service of higher quality, as in
their 2007 simulation of an express train between Cologne and Berlin.

What is theirs: h, sigma, the weights of speed and frequency and the share of non-travellers (their tables 2 and 3: leisure with 30 % of
non-travellers, business with 15 %). What is ours: the rail times and trains a day, read from SNCF's timetable (inputs/paris_crossing.json),
and the air passengers (DGAC 2025, french.AIR_PAIRS). What we do NOT have and assume, each marked MISSING below: rail and car
passengers by city pair, the split between business and leisure, the fares paid by mode.

Run: python3 model/intermodal.py  ->  outputs/intermodal.json"""
import json, math, os
import french as F

HERE = os.path.dirname(os.path.abspath(__file__))

# Ivaldi and Vibes 2005, tables 2 and 3 (h: marginal utility of income, per euro; sigma: within-mode correlation; speed: per km a minute;
# inv_freq: per 1/(services a day); outside: share of potential travellers who do not travel)
SEG = {'leisure': dict(h=0.032, sigma=0.26, speed=0.97, inv_freq=-3.67, outside=0.30),
       'business': dict(h=0.016, sigma=0.21, speed=0.94, inv_freq=-1.57, outside=0.15)}
RAIL_ELAST = 1.25                                   # rail's own-price elasticity the paper finds for the train on both markets (table 2: -1.21 to -1.30)
BUSINESS = 0.25                                     # MISSING: share of business travellers on these pairs (ASSUMPTION, same for every mode)
CAR = {'low': 0.40, 'central': 0.55, 'high': 0.70}  # MISSING: the car's share of today's travellers on a pair (ASSUMPTION; national share of trips over 80 km is 72 %, EMP 2019)
FARE = {'leisure': dict(rail=80.0, air=90.0, car=80.0), 'business': dict(rail=120.0, air=180.0, car=110.0)}   # MISSING: fares paid (ASSUMPTION; rail as french.FARE_DOM; car as the paper's)
FREQ_DEFAULT = (10.0, 16.0)                         # trains a day by Paris today and with the project, where the timetable count was not made (ASSUMPTION)


def rail_products(a, b, t_fallback):
    """Today's rail services on a pair and the project's: (name, minutes, trains a day). Where the SNCF timetable was read, the direct
    train round Paris and the journey with a change of station in Paris are two services; the project replaces the second by a through train."""
    m = F.CROSSING['pairs'].get(f'{a}-{b}') or F.CROSSING['pairs'].get(f'{b}-{a}')
    legs = F.CITIES[a][2] + F.CITIES[b][2]
    if not m:
        return [('by Paris', t_fallback, FREQ_DEFAULT[0])], [('by Paris', legs + F.X_PROJ, FREQ_DEFAULT[1])], False
    today = [('by Paris', m['via_paris_min'], m['via_paris_day'])]; proj = [('by Paris', m['legs_min'] + F.X_PROJ, max(m['via_paris_day'], m['through_more_day']))]
    if m['direct_day'] >= 0.5:
        d = ('round Paris', m['direct_min'], m['direct_day']); today.append(d); proj.append(d)
    return today, proj, True


def quality(p, km, minutes, per_day):
    return p['speed'] * km / minutes + p['inv_freq'] / per_day


def shares(p, V):
    """Nested logit shares. V: {mode: [mean utility of each service]}. Returns ({mode: [share of each service]}, share of non-travellers, CS in euros)."""
    D = {g: sum(math.exp(v / (1 - p['sigma'])) for v in vs) for g, vs in V.items()}
    tot = 1 + sum(d ** (1 - p['sigma']) for d in D.values())
    s = {g: [math.exp(v / (1 - p['sigma'])) / D[g] * D[g] ** (1 - p['sigma']) / tot for v in vs] for g, vs in V.items()}
    return s, 1 / tot, math.log(tot) / p['h']


def markup(p, s_j, s_in_g):
    return (1 - p['sigma']) / (p['h'] * (1 - p['sigma'] * s_in_g - (1 - p['sigma']) * s_j))


def segment(seg, km, today, proj, obs, reprice, how='recalibrated', freq=True):
    """One market (leisure or business) on one pair. obs: observed shares of travellers {rail, air, car}. Returns passengers per potential
    traveller before and after, and the gain of consumer surplus in euros per potential traveller."""
    p = dict(SEG[seg]); f = FARE[seg]; s0 = p['outside']
    obs = {g: v * (1 - s0) for g, v in obs.items()}
    if how == 'recalibrated':
        # the paper's first calibration step: h is set on the market itself, from a price elasticity taken from the literature (equation 6 for
        # the rail mode as a whole); the euro value of speed and of frequency is kept as the paper found it
        h = RAIL_ELAST / (f['rail'] * (1 - obs['rail']))
        p['speed'] *= h / p['h']; p['inv_freq'] *= h / p['h']; p['h'] = h
    if not freq:
        proj = [(n, t, today[i][2]) for i, (n, t, _) in enumerate(proj)]
    # calibration: the mode constants that give today's shares (equation 5 inverted)
    q0 = [quality(p, km, t, n) for _, t, n in today]
    c_rail = math.log(obs['rail'] / s0) - (1 - p['sigma']) * math.log(sum(math.exp((q - p['h'] * f['rail']) / (1 - p['sigma'])) for q in q0))
    psi = {'air': math.log(obs['air'] / s0) + p['h'] * f['air'], 'car': math.log(obs['car'] / s0) + p['h'] * f['car']}

    def V(qs, price):
        return {'rail': [c_rail + q - p['h'] * pr for q, pr in zip(qs, price['rail'])], 'air': [psi['air'] - p['h'] * price['air'][0]], 'car': [psi['car'] - p['h'] * price['car'][0]]}
    price = {'rail': [f['rail']] * len(q0), 'air': [f['air']], 'car': [f['car']]}
    sh0, out0, cs0 = shares(p, V(q0, price))
    # marginal costs from the price equation (8) at today's prices; the car is priced at cost
    cost = {g: [price[g][i] - markup(p, sh0[g][i], sh0[g][i] / sum(sh0[g])) for i in range(len(sh0[g]))] for g in ('rail', 'air')}
    q1 = [quality(p, km, t, n) for _, t, n in proj]
    price1 = {g: list(v) for g, v in price.items()}
    sh1, out1, cs1 = shares(p, V(q1, price1))
    if reprice:
        for _ in range(500):
            new = {g: [cost[g][i] + markup(p, sh1[g][i], sh1[g][i] / sum(sh1[g])) for i in range(len(sh1[g]))] for g in ('rail', 'air')}
            for g in new: price1[g] = [0.5 * a + 0.5 * b for a, b in zip(price1[g], new[g])]
            sh1, out1, cs1 = shares(p, V(q1, price1))
    tot = lambda s: {g: sum(v) for g, v in s.items()}
    return dict(before=tot(sh0), after=tot(sh1), out_before=out0, out_after=out1, cs=cs1 - cs0, rail_cost=min(cost['rail']), air_cost=cost['air'][0],
                rail_price=price1['rail'][0], air_price=price1['air'][0], rail_split_before=sh0['rail'], rail_split_after=sh1['rail'])


def pair(a, b, air_pax, t_fallback, natural, car_share, reprice=False, how='recalibrated', freq=True):
    today, proj, read = rail_products(a, b, t_fallback)
    km = F.CITIES[a][3] + F.CITIES[b][3]
    best = min(t for _, t, _ in today)
    s = F.rail_share(best)                          # MISSING: rail passengers on the pair; taken from rail's share of rail plus air by rail time (Steer curve, french.SHARE_CURVE)
    air = air_pax * natural; rail = air * s / (1 - s); car = (air + rail) * car_share / (1 - car_share)
    trav = air + rail + car
    obs = {'rail': rail / trav, 'air': air / trav, 'car': car / trav}
    r = dict(pair=[a, b], timetable_read=read, today_min=best, project_min=min(t for _, t, _ in proj), air=air, rail=rail, car=car,
             rail_new=0.0, from_air=0.0, from_car=0.0, induced=0.0, cs_meur=0.0)
    for seg, w in (('leisure', 1 - BUSINESS), ('business', BUSINESS)):
        x = segment(seg, km, today, proj, obs, reprice, how, freq)
        N = trav * w / (1 - SEG[seg]['outside'])    # potential travellers
        r['rail_new'] += N * (x['after']['rail'] - x['before']['rail']); r['from_air'] += N * (x['before']['air'] - x['after']['air'])
        r['from_car'] += N * (x['before']['car'] - x['after']['car']); r['induced'] += N * (x['out_before'] - x['out_after']); r['cs_meur'] += N * x['cs'] / 1e6
        r[seg] = x
    r['rail_growth'] = r['rail_new'] / rail
    r['elasticity_time'] = math.log(1 + r['rail_growth']) / math.log(r['project_min'] / r['today_min']) if r['project_min'] < r['today_min'] else None
    return r


def run(car='central', reprice=False, how='recalibrated', freq=True):
    rows = [pair(p[0], p[1], p[2], p[3], p[4] if len(p) > 4 else 1.0, CAR[car], reprice, how, freq) for p in F.AIR_PAIRS]
    t = {k: sum(r[k] for r in rows) for k in ('air', 'rail', 'car', 'rail_new', 'from_air', 'from_car', 'induced', 'cs_meur')}
    t['rail_growth'] = t['rail_new'] / t['rail']
    t['share_from_air'], t['share_from_car'], t['share_induced'] = (t[k] / t['rail_new'] for k in ('from_air', 'from_car', 'induced'))
    return dict(pairs=rows, total=t)


def main():
    out = {'_note': 'Ivaldi and Vibes (2005, 2007) nested logit with price competition, applied to the city pairs of french.AIR_PAIRS. model/intermodal.py',
           'parameters': SEG, 'assumed': dict(business_share=BUSINESS, car_share=CAR, fares=FARE, rail_elasticity=RAIL_ELAST),
           'recalibrated': {k: run(k) for k in CAR}, 'recalibrated_price_reaction': {k: run(k, True) for k in CAR},
           'recalibrated_time_only': {k: run(k, freq=False) for k in CAR},
           'transplanted': {k: run(k, how='transplanted') for k in CAR}, 'transplanted_time_only': {k: run(k, how='transplanted', freq=False) for k in CAR}}
    study = F.france(1)
    out['study'] = dict(air_switch=study['air_pax'], pairs={'-'.join(a['pair']): a['switch'] for a in study['air']}, elasticity=F.GC_ELAST)
    json.dump(out, open(os.path.join(HERE, 'outputs', 'intermodal.json'), 'w'), indent=1)
    for name in ('recalibrated', 'recalibrated_price_reaction', 'recalibrated_time_only', 'transplanted', 'transplanted_time_only'):
        for k in CAR:
            t = out[name][k]['total']
            print(f"{name:28s} car {k:8s} rail today {t['rail']/1e6:5.2f}M  new rail {t['rail_new']/1e3:6.0f}k (+{t['rail_growth']:.0%})  from air {t['from_air']/1e3:4.0f}k {t['share_from_air']:.0%}  "
                  f"from car {t['share_from_car']:.0%}  induced {t['share_induced']:.0%}  travellers' gain {t['cs_meur']:.0f} MEUR/yr")
    print(f"study today: air passengers who switch {study['air_pax']/1e3:.0f}k")
    print('\npair                    today  proj   air k  rail k  +rail  time only  elast.  from air  study air   prices after reaction (leisure)')
    for r, r2, r3 in zip(out['recalibrated']['central']['pairs'], out['recalibrated_price_reaction']['central']['pairs'], out['recalibrated_time_only']['central']['pairs']):
        k = '-'.join(r['pair']); e = r3['elasticity_time']
        print(f"{k:22s} {r['today_min']:6.0f} {r['project_min']:5.0f} {r['air']/1e3:7.0f} {r['rail']/1e3:7.0f} {r['rail_growth']:6.0%} {r3['rail_growth']:9.0%} {e if e is None else round(e, 2):>7} {r['from_air']/1e3:8.1f}k "
              f"{out['study']['pairs'][k]/1e3:8.1f}k  rail {r2['leisure']['rail_price']:.0f} air {r2['leisure']['air_price']:.0f} (rail cost {r2['leisure']['rail_cost']:.0f}, air cost {r2['leisure']['air_cost']:.0f}) {'' if r['timetable_read'] else '(times estimated)'}")


if __name__ == '__main__':
    main()
