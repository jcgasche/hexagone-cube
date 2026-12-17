"""A dispatcher for the drawn stations: it takes any set of disruptions, at any place and time, and proposes the resolution that delays
the passengers least; and the library of disruptions it is tested on, run over thousands of days.

    python3 model/dispatch.py                       # -> src/data/dispatch.json (about 30 minutes on 4 cores; JOBS=n, DAYS=n)
    python3 model/dispatch.py --case my.json        # one set of disruptions -> the resolution, train by train (see CASE below)

It runs on model/disruption.py, model/levels.py and model/resilience.py: the same drawn stations (two levels, one per direction), the
same least times between trains on each tunnel track (block by block, braking by the European rule), the same crossings in the fans of
points, the timetable of the 'full' hour six hours in a row (so late trains of one hour spill into the next), today's branches from
SNCF's published timetable and today's delays from SNCF's published punctuality.

1. THE LIBRARY (LIBRARY): ten kinds of disruption, each with the causes it covers, its group in the international coding of delays
   (UIC leaflet 450-2) and in SNCF's published causes, what it takes away (a train, a platform track, a whole level, a tunnel track, an
   approach both ways, speed), how long it lasts (a law, ASSUMPTION from SNCF's incident records) and how often it comes (WEIGHT, from
   the shares of causes SNCF publishes for the TGVs reaching Paris more than 15 minutes late, 2023-2025).
2. THE MEASURES the dispatcher may take, each modelled: another platform track of the same level (and, at Nord-Est, a TGV track for a
   regional train); no shorter stop than the timetable's (SHORT: 7 minutes for a TGV, the absolute minimum); the order in which trains take a
   path (who goes first at a junction, a platform, a tunnel); holding a train before Paris or at its platform; single-track working
   through the crossovers of a two-track tunnel when one track is closed (SINGLE: after XOVER_SET minutes, trains both ways in turn).
3. THE SEARCH: for a set of disruptions, the dispatcher places every train with each of several rules of priority (RULES), with
   the stops of the timetable, then improves the best by swapping the order of trains in conflict (SWAPS); it keeps the resolution with
   the least passenger delay (OBJECTIVE). A train that finds no path within MAX_WAIT is ended at its first station.
4. THOUSANDS OF DAYS: each day draws its ordinary delays from SNCF's laws per line, and one to three disruptions from the library (by
   WEIGHT), at random places and times; it is run with the simple rule (first come, first served) and with the dispatcher, both
   against the same day without the disruptions. Then the same days again with a fourth TGV platform track on each level of each
   station (EXTRA_TRACK), to see what one more platform per direction buys in stability.
Every figure that is not from the model or a source is marked ASSUMPTION.
"""
import collections, contextlib, io, json, math, multiprocessing as mp, os, random, sys
with contextlib.redirect_stdout(io.StringIO()):
    import resilience as R
    D, L = R.D, R.L

_side_rank = L.side_rank; _SR = {}
def _cached_side_rank(st, half):
    r = _SR.get((st, half))
    if r is None: r = _SR[(st, half)] = _side_rank(st, half)
    return r
L.side_rank = _cached_side_rank            # the drawing does not change during a run (setup_world clears the cache)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('OUT') or os.path.join(HERE, '..', 'src', 'data', 'dispatch.json')

HOURS = 5                   # hours of the timetable in a row; disruptions start in the second or third
MAX_WAIT = 5400.0           # s
SHORT = (D.STOP_MIN['tgv'],)        # minutes a TGV stands at a platform, late or not (model/disruption.py STOP_MIN: 8, never under 7)
SHORT_TER = {D.STOP_MIN['tgv']: D.STOP_MIN['ter']}
XOVER_TURN = 2.0            # minutes to turn single-track working round: the single track empty, then points and route set the other way (ASSUMPTION)
XOVER_SET = 10.0            # minutes to set up single-track working through the crossovers (authorisation, points; ASSUMPTION)
APPROACH_SINGLE = 4.5       # minutes for a train to clear a single track between the crossovers of an approach tunnel (ASSUMPTION)
WEIGHT_TRAIN = {'tgv': 1.5, 'ter': 1.0}      # passengers of a TGV against a regional train (seats: about 600 and 400; ASSUMPTION)
LOST_MIN = 120.0            # minutes of delay counted for a train ended at its first station (its passengers wait for the next; ASSUMPTION)
BACK = R.BACK; GAP = R.GAP
SWAP_SECONDS = 15.0         # s of computing the swaps may take on one day (the dispatcher must answer at once)
SWAPS = 10                  # pairs of trains in conflict whose order the dispatcher tries to swap
N_DAYS = int(os.environ.get('DAYS', 1500))

# SNCF's published causes for TGVs reaching Paris more than 15 minutes late, 2023-2025 (read by causes() below): external, infrastructure,
# traffic management, rolling stock, station management, passengers. Each kind of the library takes its share of one or two causes.
LIBRARY = [
    {'id': 'hold', 'en': 'Train held at its platform', 'fr': 'Train retenu à quai',
     'causes_en': 'door or brake fault, passenger taken ill, assistance to a passenger, late crew', 'causes_fr': 'porte ou frein en défaut, voyageur malade, assistance à un voyageur, équipe en retard',
     'uic_fr': '50-69 causes commerciales, matériel roulant', 'uic': '50-69 commercial, rolling stock', 'sncf': {'materiel_roulant': 0.4, 'gestion_gare': 0.6, 'prise_en_charge_voyageurs': 0.6},
     'takes': 'the train and its platform track', 'median': 8.0, 'spread': 0.6, 'max': 45.0},
    {'id': 'platform', 'en': 'Platform track out of use', 'fr': 'Voie à quai hors service',
     'causes_en': 'unattended luggage (safety perimeter), points of that track, track defect at the platform', 'causes_fr': 'bagage abandonné (périmètre de sécurité), aiguille de cette voie, défaut de voie à quai',
     'uic_fr': '20-24 infrastructure, 80 causes externes', 'uic': '20-24 infrastructure, 80 external', 'sncf': {'infra': 0.10, 'externe': 0.10, 'gestion_gare': 0.4},
     'takes': 'one platform track (and the train on it)', 'median': 30.0, 'spread': 0.5, 'max': 90.0},
    {'id': 'level', 'en': 'A whole level out of use', 'fr': 'Un niveau entier hors service',
     'causes_en': 'failure of the points or signals of a level, evacuation of a level, smoke alarm', 'causes_fr': 'panne des aiguillages ou des signaux d’un niveau, évacuation d’un niveau, alarme incendie',
     'uic_fr': '20-23 infrastructure, 80 causes externes', 'uic': '20-23 infrastructure, 80 external', 'sncf': {'infra': 0.10, 'externe': 0.05},
     'takes': 'every platform track of one level', 'median': 15.0, 'spread': 0.6, 'max': 60.0},
    {'id': 'tunnel_stop', 'en': 'Train stopped in a tunnel', 'fr': 'Train arrêté dans un tunnel',
     'causes_en': 'traction or pantograph fault, passenger alarm, signal passed at danger', 'causes_fr': 'panne de traction ou de pantographe, signal d’alarme, franchissement de signal',
     'uic_fr': '60-69 matériel roulant, 50 causes commerciales', 'uic': '60-69 rolling stock, 50 commercial', 'sncf': {'materiel_roulant': 0.6, 'prise_en_charge_voyageurs': 0.4},
     'takes': 'one tunnel track, behind the train', 'median': 12.0, 'spread': 0.6, 'max': 60.0},
    {'id': 'track', 'en': 'Tunnel track out of use', 'fr': 'Voie de tunnel hors service',
     'causes_en': 'signalling or points failure, overhead line fault, broken rail', 'causes_fr': 'panne de signalisation ou d’aiguillage, défaut de caténaire, rail cassé',
     'uic_fr': '20-24 infrastructure', 'uic': '20-24 infrastructure', 'sncf': {'infra': 0.45},
     'takes': 'one tunnel track (single-track working on the other)', 'median': 30.0, 'spread': 0.6, 'max': 120.0},
    {'id': 'approach', 'en': 'Approach closed both ways', 'fr': 'Accès fermé dans les deux sens',
     'causes_en': 'person or animal on the track, object in the overhead line, police operation', 'causes_fr': 'personne ou animal sur la voie, objet dans la caténaire, opération de police',
     'uic_fr': '80-89 causes externes', 'uic': '80-89 external', 'sncf': {'externe': 0.45},
     'takes': 'both tracks of one approach tunnel', 'median': 25.0, 'spread': 0.6, 'max': 90.0},
    {'id': 'slow', 'en': 'Speed restriction', 'fr': 'Limitation de vitesse',
     'causes_en': 'track defect found, works handed back late, rail too hot', 'causes_fr': 'défaut de voie constaté, travaux rendus en retard, rail trop chaud',
     'uic_fr': '24-25 infrastructure, 30 travaux', 'uic': '24-25 infrastructure, 30 works', 'sncf': {'infra': 0.35},
     'takes': 'speed on one tunnel track: each train 2 minutes slower and 4 minutes apart', 'median': 60.0, 'spread': 0.5, 'max': 240.0},
    {'id': 'late_one', 'en': 'One train very late', 'fr': 'Un train très en retard',
     'causes_en': 'incident far away, a failed train before Paris, a late set from the depot', 'causes_fr': 'incident lointain, train en panne avant Paris, rame sortie en retard du dépôt',
     'uic_fr': '90-99 retards induits, 60 matériel roulant', 'uic': '90-99 consequential, 60 rolling stock', 'sncf': {'gestion_trafic': 0.4, 'materiel_roulant': 0.0},
     'takes': 'nothing in Paris: the train arrives in another train\'s place', 'median': 30.0, 'spread': 0.6, 'max': 120.0},
    {'id': 'series', 'en': 'A late series on one branch', 'fr': 'Une série en retard sur une branche',
     'causes_en': 'incident on a line beyond Paris, slowed section, weather', 'causes_fr': 'incident sur une ligne au-delà de Paris, section ralentie, météo',
     'uic_fr': '80-83 causes externes et météo, 90 retards induits', 'uic': '80-83 external and weather, 90 consequential', 'sncf': {'gestion_trafic': 0.6, 'externe': 0.40},
     'takes': 'nothing in Paris: an hour of one branch arrives late', 'median': 20.0, 'spread': 0.6, 'max': 90.0},
]
CAUSES = ('externe', 'infra', 'gestion_trafic', 'materiel_roulant', 'gestion_gare', 'prise_en_charge_voyageurs')


def causes():
    """Shares of SNCF's published causes for the TGVs reaching the four Paris stations more than 15 minutes late, 2023-2025."""
    import csv
    f = lambda x: float(x) if x not in ('', None) else 0.0
    s = collections.Counter(); n = 0.0
    for r in csv.DictReader(open(R.AQST, encoding='utf-8-sig'), delimiter=';'):
        if r['gare_arrivee'] not in R.STATION_OF.values() or r['date'][:4] not in R.YEARS: continue
        w = f(r['nb_train_retard_sup_15']); n += w
        for c in CAUSES: s[c] += w * f(r['prct_cause_' + c]) / 100.0
    tot = sum(s.values())
    return {c: s[c] / tot for c in CAUSES}, n


def weights(cs):
    """How often each kind of the library comes, from the shares of causes it takes."""
    w = {k['id']: sum(cs[c] * v for c, v in k['sncf'].items()) for k in LIBRARY}
    t = sum(w.values()); return {k: v / t for k, v in w.items()}


def duration(rng, kind):
    """Minutes a disruption lasts: lognormal around its median (ASSUMPTION), at least 3 and at most its max."""
    return min(kind['max'], max(3.0, kind['median'] * math.exp(rng.gauss(0.0, kind['spread']))))


# --- the world: what is placed, what is blocked ---------------------------------------------------------------------------------------
class World(D.World):
    def __init__(self, need, W, dis):
        super().__init__(need, W); self.dis = dis; self.single = collections.defaultdict(list)

    def tunnel_ok(self, key, t, kind):
        for (b0, b1, alt) in self.dis['tblock'].get(key, []):
            if b0 < t < b1:
                if not alt or t < b0 + XOVER_SET * 60: return False
                # single-track working: no train the other way on the single track within the time to clear it
                pair, sec = alt
                for (u, other) in self.single[pair]:
                    if other != key and abs(t - u) < sec: return False
        for (s0, s1, extra, gap) in self.dis['slow'].get(key, []):
            if s0 <= t <= s1:
                for (u, k) in self.tun.get(key, []):
                    if abs(t - u) < gap: return False
        for (s0, s1, alt) in self.dis['open_single'].get(key, []):       # the open track, during single-track working: the other way too
            if s0 + XOVER_SET * 60 < t < s1:
                pair, sec = alt
                for (u, other) in self.single[pair]:
                    if other != key and abs(t - u) < sec: return False
        return super().tunnel_ok(key, t, kind)

    def hard_end(self, key, t):
        """End of a block that no train may pass at t (a closed track, before single-track working starts), or None."""
        for (b0, b1, alt) in self.dis['tblock'].get(key, []):
            if b0 < t < b1: return b0 + XOVER_SET * 60 if alt else b1
        return None

    def plat_ok(self, key, a, d):
        for (b0, b1) in self.dis['pblock'].get(key, []):
            if a < b1 and b0 < d: return False
        return super().plat_ok(key, a, d)

    def slow_extra(self, key, t):
        return sum(extra for (s0, s1, extra, gap) in self.dis['slow'].get(key, []) if s0 <= t <= s1)

    def note_single(self, key, t):
        for lst in (self.dis['tblock'].get(key, []), self.dis['open_single'].get(key, [])):
            for item in lst:
                b0, b1, alt = item[0], item[1], item[2]
                if alt and b0 < t < b1: self.single[alt[0]].append((t, key))


def route(world, tr, ready, stop_tgv, inc):
    """The earliest path of one train (D.route with the disruptions: the train in trouble keeps its track, stays longer or runs longer;
    speed restrictions lengthen runs)."""
    k = tr['kind']; s1, s2 = tr['s1'], tr['s2']
    stop = (stop_tgv if k == 'tgv' else SHORT_TER[stop_tgv]) * 60; cl = D.clear(k)
    o1 = [tr['trk1']] + ([] if inc.get('force') == 1 else [o for o in options(s1, 'in', k) if o != tr['trk1']])
    o2 = [tr['trk2']] + ([] if inc.get('force') == 2 else [o for o in options(s2, 'out', k) if o != tr['trk2']])
    h1 = inc.get('hold1', 0.0); h2 = inc.get('hold2', 0.0)
    key_in, key_tun, key_out = L.TRACK_INTO[(s1, tr['from'])], L.TRACK_FROM[(s1, s2)], L.TRACK_FROM[(s2, tr['to'])]
    a1 = ready; run = tr['a2'] - tr['d1']
    while a1 <= ready + MAX_WAIT:
        # skip at once past a closed track ahead: on the way in; or, when the wait at the platform could not last until it reopens, on
        # the way through or out (STEP by STEP would take as long and find nothing)
        e = world.hard_end(key_in, a1)
        if e: a1 = max(a1 + D.STEP, e); continue
        e = world.hard_end(key_tun, a1 + stop)
        if e and e - (a1 + stop) > h1 + 1800: a1 = max(a1 + D.STEP, e - stop - h1 - 1800); continue
        e = world.hard_end(key_out, a1 + 2 * stop + run)
        if e and e - (a1 + 2 * stop + run) > h1 + h2 + 1800: a1 = max(a1 + D.STEP, e - 2 * stop - run - h1 - h2 - 1800); continue
        if world.tunnel_ok(key_in, a1, k):
            a1x = a1 + world.slow_extra(key_in, a1)
            for t1 in o1:
                if not world.fan_ok(s1, 'in', 'arr', a1x, tr['from'], k, t1): continue
                d1 = max(a1x + stop, tr['d1'] if a1x <= tr['a1'] else a1x + stop)
                if h1: d1 = max(d1, tr['d1'] + h1)
                while world.plat_ok((s1, 'in', t1), a1x, d1 + cl) and d1 <= a1x + stop + h1 + 1800:
                    a2 = d1 + D.run_time(tr, d1) + inc.get('slow', 0.0) + world.slow_extra(key_tun, d1) + world.dis['single_extra'](key_tun, d1)
                    if world.tunnel_ok(key_tun, d1, k) and world.exit_ok(key_tun, d1, a2, k) and world.fan_ok(s1, 'in', 'dep', d1, s2, k, t1):
                        for t2 in o2:
                            if not world.fan_ok(s2, 'out', 'arr', a2, s1, k, t2): continue
                            d2 = max(a2 + stop, tr['d2'] if a2 <= tr['a2'] else a2 + stop)
                            if h2: d2 = max(d2, a2 + (tr['d2'] - tr['a2']) + h2)
                            while world.plat_ok((s2, 'out', t2), a2, d2 + cl) and d2 <= a2 + stop + h2 + 1800:
                                if world.tunnel_ok(key_out, d2, k) and world.fan_ok(s2, 'out', 'dep', d2, tr['to'], k, t2):
                                    return a1x, d1, a2, d2, t1, t2, (key_in, a1), (key_tun, d1), (key_out, d2)
                                d2 += D.STEP
                    d1 += D.STEP
        a1 += D.STEP
    return None


MIXED = False               # every platform track 400 m long and open to TGVs and regional trains alike (layout 'mixed' and 'both')


def options(st, half, kind):
    """Platform tracks a train may take on its level: as model/disruption.py, or, with MIXED, every track of the level, TGV tracks first
    for a TGV and regional tracks first for a regional train."""
    if not MIXED: return D.options(st, half, kind)
    pos, _ = L.side_rank(st, half); tg = sorted(k for k in pos if k[0] == 'tgv'); te = sorted(k for k in pos if k[0] == 'ter' and k not in tg)
    seen = set(); out = []
    for k in (tg + te if kind == 'tgv' else te + tg):
        if pos[k] not in seen: seen.add(pos[k]); out.append(k)
    return out


def place(world, tr, r):
    a1, d1, a2, d2, t1, t2, e_in, e_tun, e_out = r
    D.put(world, tr, a1, d1, a2, d2, t1, t2)
    for key, t in (e_in, e_tun, e_out): world.note_single(key, t)


# --- disruptions ----------------------------------------------------------------------------------------------------------------------
def tunnel_keys():
    return sorted({k for k in L.TRACK_INTO.values()} | {k for k in L.TRACK_FROM.values()}, key=str)


def opposite(key):
    (tube, use), way = key; a, b = way.split()
    for k in tunnel_keys():
        if k[0][0] == tube and k[1] == b + ' ' + a: return k
    return None


SINGLE_MIN = {}             # minutes to clear the single track of each tunnel between its crossovers (model/disruption.py closures)


def build(trains, lab, items):
    """The disruptions of one day, as blocks on the world and changes to the trains. items: [{'kind', 'where', 't0' (s), 'T' (min)}]."""
    dis = {'tblock': collections.defaultdict(list), 'pblock': collections.defaultdict(list), 'slow': collections.defaultdict(list),
           'open_single': collections.defaultdict(list), 'train': {}, 'extra': collections.Counter(), 'starts': [], 'ends': []}
    for it in items:
        kind, where, t0, T = it['kind'], it['where'], it['t0'], it['T'] * 60.0
        dis['starts'].append(t0); end = t0 + T
        if kind in ('hold', 'tunnel_stop'):
            inc = R.make_incident(trains, 'platform' if kind == 'hold' else 'tunnel', where, t0, it['T'], lab)
            if inc is None: continue
            for i, v in inc['train'].items(): dis['train'].setdefault(i, {}).update(v)
            for k, b in inc.get('blocks', {}).items(): dis['tblock'][k] += [(x, y, None) for x, y in b]
            for i, e in inc.get('extra', {}).items(): dis['extra'][i] += e
            end = inc['end']
        elif kind == 'platform':
            dis['pblock'][where] .append((t0, t0 + T))
            # the train standing there at t0 stays until the track is free again
            for i, tr in enumerate(trains):
                if where == (tr['s1'], 'in', tr['trk1']) and tr['a1'] <= t0 < tr['d1']: dis['train'].setdefault(i, {}).update({'force': 1, 'hold1': t0 + T - tr['d1']})
                if where == (tr['s2'], 'out', tr['trk2']) and tr['a2'] <= t0 < tr['d2']: dis['train'].setdefault(i, {}).update({'force': 2, 'hold2': t0 + T - tr['d2']})
        elif kind == 'level':
            st, half = where; pos, _ = L.side_rank(st, half)
            for trk in pos: dis['pblock'][(st, half, trk)].append((t0, t0 + T))
            for i, tr in enumerate(trains):
                if half == 'in' and tr['s1'] == st and tr['a1'] <= t0 < tr['d1']: dis['train'].setdefault(i, {}).update({'force': 1, 'hold1': t0 + T - tr['d1']})
                if half == 'out' and tr['s2'] == st and tr['a2'] <= t0 < tr['d2']: dis['train'].setdefault(i, {}).update({'force': 2, 'hold2': t0 + T - tr['d2']})
        elif kind == 'track':
            opp = opposite(where); pair = tuple(sorted([str(where), str(opp)]))
            sec = 60.0 * (SINGLE_MIN.get(where[0][0], APPROACH_SINGLE) + XOVER_TURN)   # a train the other way waits until the single track is empty and set
                                                                                # its way: trains run in batches one way, then the other (an emergency working)
            dis['tblock'][where].append((t0, t0 + T, (pair, sec)))
            if opp: dis['open_single'][opp].append((t0, t0 + T, (pair, sec)))
        elif kind == 'approach':
            for k in (where, opposite(where)):
                if k: dis['tblock'][k].append((t0, t0 + T, None))
        elif kind == 'slow':
            dis['slow'][where].append((t0, t0 + T, 120.0, 240.0))
        elif kind == 'late_one':
            dis['extra'][where] += T; end = trains[where]['a1'] + T
        elif kind == 'series':
            line, br = where
            late = [i for i, tr in enumerate(trains) if tr['kind'] == 'tgv' and tr['from'] == line and lab[i]['in'] == br and t0 <= tr['a1'] < t0 + 3600]
            for i in late: dis['extra'][i] += T
            end = max([trains[i]['a1'] + T for i in late] or [t0])
        dis['ends'].append(end)
    # single-track working lengthens the run through the crossovers (60 km/h instead of the line speed)
    singles = {k: v for k, v in dis['tblock'].items() if any(a for (_, _, a) in v)}
    def single_extra(key, t):
        for lst in (dis['tblock'].get(key, []), dis['open_single'].get(key, [])):
            for (b0, b1, alt) in lst:
                if alt and b0 < t < b1: return 60.0
        return 0.0
    dis['single_extra'] = single_extra
    return dis


# --- the dispatcher -------------------------------------------------------------------------------------------------------------------
RULES = ['arrival', 'tgv_first', 'late_last']


def order(trains, delays, rule):
    ready = lambda i: trains[i]['a1'] + delays[i]
    if rule == 'arrival': key = lambda i: (ready(i), trains[i]['a1'])
    elif rule == 'timetable': key = lambda i: (max(ready(i), trains[i]['a1'] + 0.0) if delays[i] < 600 else ready(i), trains[i]['a1'])
    elif rule == 'tgv_first': key = lambda i: (round(ready(i) / 180.0), trains[i]['kind'] != 'tgv', ready(i))
    else: key = lambda i: (delays[i] > 900, ready(i))
    return sorted(range(len(trains)), key=key)


def run(trains, need, W, delays, dis, seq, stop_tgv):
    world = World(need, W, dis); out = [None] * len(trains)
    for i in seq:
        tr = trains[i]; r = route(world, tr, tr['a1'] + delays[i], stop_tgv, dis['train'].get(i, {}))
        if r is None: continue
        place(world, tr, r); out[i] = r[:6]
    return out


def cost(trains, base, got, delays, dis):
    """Passenger delay the disruptions add, in weighted train-minutes (OBJECTIVE): each train's exit delay beyond what it had on the
    same day without them, less its own late start; a train with no path counts LOST_MIN."""
    c = 0.0
    for i, tr in enumerate(trains):
        if base[i] is None: continue
        w = WEIGHT_TRAIN[tr['kind']]
        if got[i] is None: c += w * LOST_MIN; continue
        c += w * max(0.0, (got[i][3] - base[i][3] - dis['extra'].get(i, 0.0)) / 60.0)
    return c


def dispatch(trains, need, W, bg, base, dis, search=True):
    """The best resolution found: (cost, placement, rule, stop)."""
    delays = [bg[i] + dis['extra'].get(i, 0.0) for i in range(len(trains))]
    best = None
    tries = [(r, s) for r in RULES for s in SHORT] if search else [('arrival', SHORT[0])]
    for rule, s in tries:
        seq = order(trains, delays, rule); got = run(trains, need, W, delays, dis, seq, s); c = cost(trains, base, got, delays, dis)
        if best is None or c < best[0]: best = (c, got, rule, s, seq)
    if search and best[0] > 0:
        import time; t_end = time.time() + SWAP_SECONDS
        c0, got, rule, s, seq = best
        # swap the order of pairs of trains in conflict: the most delayed trains, with the train just before them in the order
        hurt = sorted((i for i in range(len(trains)) if got[i] and base[i] and got[i][3] - base[i][3] - dis['extra'].get(i, 0.0) > 60), key=lambda i: -(got[i][3] - base[i][3]))
        pos = {i: p for p, i in enumerate(seq)}; tried = 0
        for i in hurt:
            if tried >= SWAPS or time.time() > t_end: break
            p = pos[i]
            for q in (p - 1, p - 2):
                if q < 0 or tried >= SWAPS: continue
                s2 = list(seq); s2[p], s2[q] = s2[q], s2[p]; tried += 1
                g2 = run(trains, need, W, delays, dis, s2, s); c2 = cost(trains, base, g2, delays, dis)
                if c2 < best[0] - 1e-9: best = (c2, g2, rule + '+swap', s, s2); seq = s2; pos = {j: k for k, j in enumerate(seq)}; break
    return best


def measures(trains, base, got, dis, delays):
    """What the resolution did, train by train: another platform track, a shorter stop, held before Paris, held at a platform; and the
    time back to normal."""
    how = collections.Counter(); late_out = []; hit = 0
    for i, tr in enumerate(trains):
        b, h = base[i], got[i]
        if b is None or h is None: continue
        dd = h[3] - b[3] - dis['extra'].get(i, 0.0)
        if dd > 60:
            hit += 1
            if h[4] != b[4] or h[5] != b[5]: how['other platform track'] += 1
            if (h[1] - h[0]) < (b[1] - b[0]) - 30 or (h[3] - h[2]) < (b[3] - b[2]) - 30: how['shorter stop'] += 1
            if h[0] - b[0] - delays[i] + (b[0] - tr['a1']) > 60: how['held before Paris'] += 1
            else: how['held at a platform'] += 1
        if dd > BACK * 60: late_out.append(h[3])
    end = max(dis['ends']) if dis['ends'] else 0.0; last = end
    for t in sorted(late_out):
        if t <= end: continue
        if t - last > GAP * 60: break
        last = t
    lost = sum(1 for i in range(len(trains)) if base[i] is not None and got[i] is None)
    return {'hit': hit, 'back_min': (last - end) / 60.0, 'from_start_min': (last - min(dis['starts'])) / 60.0 if dis['starts'] else 0.0, 'lost': lost, 'how': dict(how)}


# --- many days ------------------------------------------------------------------------------------------------------------------------
CTX = {}


def places(kind, trains, lab):
    if kind in ('hold', 'platform'):
        out = []
        for st in ('NE', 'MP', 'LY'):
            for half in ('in', 'out'):
                pos, _ = L.side_rank(st, half)
                out += [(st, half, t) for t in sorted(pos) if t[0] == 'tgv']
        return out
    if kind == 'level': return [(st, half) for st in ('NE', 'MP', 'LY') for half in ('in', 'out')]
    if kind in ('tunnel_stop', 'track', 'slow'): return tunnel_keys()
    if kind == 'approach': return [k for k in tunnel_keys() if k[0][1] == 'in']
    if kind == 'late_one': return [i for i, t in enumerate(trains) if 1 <= t['h'] <= 2]
    if kind == 'series': return sorted({(trains[i]['from'], lab[i]['in']) for i in lab if trains[i]['kind'] == 'tgv'})
    raise ValueError(kind)


def draw_day(seed):
    c = CTX; rng = random.Random(seed)
    bg = [c['draws'][tr['from']][0](rng) for tr in c['trains']]
    k = 1 if rng.random() < 0.6 else (2 if rng.random() < 0.75 else 3)        # one disruption 60 %, two 30 %, three 10 % (ASSUMPTION)
    items = []
    for _ in range(k):
        kid = rng.choices(list(c['w']), weights=list(c['w'].values()))[0]; kind = next(x for x in LIBRARY if x['id'] == kid)
        pl = places(kid, c['trains'], c['lab']); where = pl[rng.randrange(len(pl))]
        items.append({'kind': kid, 'where': where, 't0': 3600.0 + rng.uniform(0, 3600.0 * (1 if k == 1 else 1.5)), 'T': duration(rng, kind)})
    return bg, items


def added(trains, got, delays):
    """What Paris adds to each train of the middle hours: minutes it leaves Paris later than its own delay on arrival explains."""
    n = n1 = n5 = n15 = 0; m1 = 0.0
    for i, tr in enumerate(trains):
        if not 1 <= tr['h'] <= HOURS - 2: continue
        n += 1
        if got[i] is None: n1 += 1; n5 += 1; n15 += 1; m1 += LOST_MIN; continue
        a = (got[i][3] - tr['d2'] - delays[i]) / 60.0
        if a > 1: n1 += 1; m1 += a
        if a > 5: n5 += 1
        if a > 15: n15 += 1
    return {'n': n, 'n1': n1, 'n5': n5, 'n15': n15, 'm1': m1}


def one_day(args):
    seed, lay = args; c = CTX[lay]
    bg, items = draw_day(seed)
    trains, need, W, lab = c['trains'], c['need'], c['W'], c['lab']
    base = run(trains, need, W, bg, {'tblock': {}, 'pblock': {}, 'slow': {}, 'open_single': {}, 'train': {}, 'extra': {}, 'single_extra': lambda k, t: 0.0, 'starts': [], 'ends': []},
               order(trains, bg, 'arrival'), SHORT[0])
    dis = build(trains, lab, items)
    out = {'seed': seed, 'items': [{'kind': it['kind'], 'where': str(it['where']), 'start_min': (it['t0'] - 3600) / 60.0, 'T': it['T']} for it in items],
           'ordinary': added(trains, base, bg)}
    for tag, search in (('fcfs', False), ('dispatch', True)):
        c_, got, rule, s, _ = dispatch(trains, need, W, bg, base, dis, search)
        delays = [bg[i] + dis['extra'].get(i, 0.0) for i in range(len(trains))]
        m = measures(trains, base, got, dis, delays)
        out[tag] = dict(m, cost=c_, rule=rule, stop=s, added=added(trains, got, delays))
    return out


def setup_world(extra_track=False, mixed=False):
    global MIXED
    MIXED = mixed; Hh = L.setup()
    D.apply_layout({(False, False): 'plain', (False, True): 'mixed', (True, False): 'extra', (True, True): 'both'}[(extra_track, mixed)]); D.MIXED = False
    ter = json.load(open(os.path.join(HERE, 'inputs', 'ter_timetable.json'))); D.TER_GAP = ter['params']['gap']
    need = L.need_table('rule', 'rule'); W = L.windows('rule', 'rule')
    _SR.clear()
    trains = D.trains_of(Hh['full'], HOURS); lab = R.label_branches(trains, R.read_sillons())
    return {'trains': trains, 'need': need, 'W': W, 'lab': lab}


LAYOUTS = {'plain': (False, False), 'mixed': (False, True), 'extra': (True, False), 'both': (True, True)}
# The four layouts were run together on 11 Dec 2026 on the stations then drawn with four TGV tracks a level (commit c8c630c); the plan kept
# 'mixed' (three TGV tracks, every track 400 m and open to every train) and the stations are now drawn so: 'extra' and 'both' need that drawing.
EXTRA_M = {'mixed': 8 * (400 - 350), 'extra': 6 * 400, 'both': 8 * (400 - 350) + 6 * 400}     # platform track metres added: the 8 regional
# tracks of Nord-Est and Montparnasse lengthened from 350 to 400 m (Gare de Lyon's shared track is already 400 m); one 400 m TGV track on each
# of the six levels


def layout_costs():
    """Cost of each layout against the plan, at the study's rate per metre of platform track in a deep station, with design, client,
    land and risk (model/nordest.py)."""
    import nordest as N
    f = (1 + N.RATE['design'] + N.RATE['client'] + N.RATE['land']) * (1 + N.RATE['risk'])
    out = {'rate_bn_m': N.RATE['platform_m'], 'rate_low': N.RATE_LOW['platform_m'], 'rate_high': N.RATE_HIGH['platform_m'], 'gross_up': f}
    for k in LAYOUTS:
        m = EXTRA_M.get(k, 0)
        out[k] = {'metres': m, 'cost': m * N.RATE['platform_m'] * f, 'low': m * N.RATE_LOW['platform_m'] * f, 'high': m * N.RATE_HIGH['platform_m'] * f}
    return out


def today():
    """Today's four Paris terminals (SNCF, 2023-2025): share of TGVs leaving late and their average delay; share arriving over 15."""
    lw = R.laws(); ran = sum(v['trains'] for v in lw.values())
    return {'lines': lw, 'leave_late': sum(v['leave_late'] * v['trains'] for v in lw.values()) / ran,
            'leave_late_mean': sum(v['leave_late_mean'] * v['leave_late'] * v['trains'] for v in lw.values()) / sum(v['leave_late'] * v['trains'] for v in lw.values()),
            'over15_in': sum(v['over15'] * v['trains'] for v in lw.values()) / ran,
            'leave_mean_all': sum(v['leave_mean_all'] * v['departures'] for v in lw.values()) / sum(v['departures'] for v in lw.values())}


def summarise(days, tag):
    n = len(days); xs = [d[tag] for d in days]
    backs = sorted(x['back_min'] for x in xs)
    how = collections.Counter()
    for x in xs: how.update(x['how'])
    return {'days': n, 'in_hour': sum(1 for x in xs if x['from_start_min'] <= 60 and x['lost'] == 0) / n,
            'back15': sum(1 for x in xs if x['back_min'] <= 15 and x['lost'] == 0) / n, 'back30': sum(1 for x in xs if x['back_min'] <= 30 and x['lost'] == 0) / n,
            'back_p50': backs[n // 2], 'back_p90': backs[int(0.9 * n)], 'back_p99': backs[int(0.99 * n)], 'hit': sum(x['hit'] for x in xs) / n,
            'cost': sum(x['cost'] for x in xs) / n, 'lost_days': sum(1 for x in xs if x['lost']) / n, 'lost': sum(x['lost'] for x in xs) / n,
            'how': {k: v / n for k, v in how.items()}, 'paris': pool_added([x['added'] for x in xs if 'added' in x])}


def pool_added(rows):
    t = collections.Counter()
    for r in rows: t.update(r)
    if not t['n']: return {}
    return {'trains': t['n'], 'over1': t['n1'] / t['n'], 'over5': t['n5'] / t['n'], 'over15': t['n15'] / t['n'], 'mean_over1': t['m1'] / t['n1'] if t['n1'] else 0.0,
            'per_train': t['m1'] / t['n']}


def by(days, key):
    g = collections.defaultdict(list)
    for d in days: g[key(d)].append(d)
    return g


def main():
    global SINGLE_MIN
    cs, n15 = causes(); w = weights(cs)
    plain = setup_world(False)
    # minutes to clear the single track between the crossovers of each tunnel of the triangle (model/disruption.py closures)
    Hh = L.setup(); c = D.closures(Hh['full'], None)
    SINGLE_MIN = {'nemont': c['tunnels']['NE-MP']['single_track']['clear_min'], 'nelyon': c['tunnels']['NE-LY']['single_track']['clear_min'], 'link': c['tunnels']['MP-LY']['single_track']['clear_min']}
    lw = R.laws(); draws = {line: R.drawer(lw[line]) for line in lw}
    CTX.update(w=w, draws=draws, plain=plain, trains=plain['trains'], lab=plain['lab'])
    import multiprocessing as mp
    seeds = list(range(1, N_DAYS + 1)); res = {}
    for tag, (ex, mx) in [(k, v) for k, v in LAYOUTS.items() if k in os.environ.get('LAYOUTS', ','.join(LAYOUTS)).split(',')]:
        CTX[tag] = setup_world(ex, mx)                  # the drawing of this layout; the workers fork it
        days = []
        with mp.get_context('fork').Pool(int(os.environ.get('JOBS', os.cpu_count() or 1))) as pool:
            for j, d in enumerate(pool.imap_unordered(one_day, [(s, tag) for s in seeds], chunksize=2)):
                days.append(d)
                if (j + 1) % 100 == 0: print(tag, j + 1, flush=True)
        res[tag] = days
    L.setup(); setup_world(False, False)
    out = {'params': {'days': N_DAYS, 'hours': HOURS, 'short': SHORT, 'short_ter': SHORT_TER[SHORT[0]], 'xover_set': XOVER_SET, 'xover_turn': XOVER_TURN, 'approach_single': APPROACH_SINGLE, 'single_min': SINGLE_MIN,
                      'weight_train': WEIGHT_TRAIN, 'lost_min': LOST_MIN, 'back': BACK, 'gap': GAP, 'swaps': SWAPS, 'rules': RULES, 'max_wait': MAX_WAIT},
           'causes': cs, 'trains_over15': n15, 'library': [dict(k, weight=w[k['id']]) for k in LIBRARY], 'summary': {}, 'by_kind': {}, 'by_count': {}, 'examples': [],
           'layouts': layout_costs(), 'today': today()}
    import nordest as N
    tpl = sum(1 for t in plain['trains'] if t['kind'] == 'tgv') * 2 / 6.0 / HOURS     # TGVs an hour on each level (two stops, six levels)
    out['params'].update(tgv_per_level=tpl, clear_min=D.CLEAR_COUNT, clear_timed=N.CLEAR_MIN, taken3=tpl * (SHORT[0] + D.CLEAR_COUNT) / (3 * 60.0), taken3_timed=tpl * (N.STOP_MIN + N.CLEAR_MIN) / (3 * 60.0),
                         fast_vmax=D.FAST_VMAX, fast_vt=D.FAST_VT, fast={'-'.join(sorted(p)): {k: D.fast_run(*sorted(p), k) / 60.0 for k in ('tgv', 'ter')} for p in (('NE', 'MP'), ('NE', 'LY'), ('MP', 'LY'))})
    for tag, days in res.items():
        out.setdefault('ordinary', {})[tag] = pool_added([d['ordinary'] for d in days])
        out['summary'][tag] = {t: summarise(days, t) for t in ('fcfs', 'dispatch')}
        g = by([d for d in days if len(d['items']) == 1], lambda d: d['items'][0]['kind'])
        out['by_kind'][tag] = {k: {t: summarise(v, t) for t in ('fcfs', 'dispatch')} for k, v in g.items()}
        g = by(days, lambda d: str(len(d['items'])))
        out['by_count'][tag] = {k: {t: summarise(v, t) for t in ('fcfs', 'dispatch')} for k, v in g.items()}
        rules = collections.Counter(d['dispatch']['rule'] for d in days); out['summary'][tag]['rules'] = {k: v / len(days) for k, v in rules.items()}
    # a few days to show, worst first
    ex = res['mixed'] if 'mixed' in res else next(iter(res.values()))    # examples from the plan's layout
    worst = sorted(ex, key=lambda d: -d['dispatch']['back_min'])[:5] + sorted(ex, key=lambda d: d['seed'])[:5]
    out['examples'] = worst
    json.dump(out, open(OUT, 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(out['summary'], indent=1))


def solve_case(path):
    """CASE: one set of disruptions from a JSON file, e.g.
       [{"kind": "track", "where": [["nemont", "tun"], "NE MP"], "start_min": 10, "T": 30},
        {"kind": "hold", "where": ["MP", "in", ["tgv", 2]], "start_min": 25, "T": 15}]
    -> the resolution: rule, stops, and every train that changes (delay, track, held), against the same hour without them."""
    c = setup_world(False); lw = R.laws(); rng = random.Random(1)
    global SINGLE_MIN
    Hh = L.setup(); cl = D.closures(Hh['full'], None)
    SINGLE_MIN = {'nemont': cl['tunnels']['NE-MP']['single_track']['clear_min'], 'nelyon': cl['tunnels']['NE-LY']['single_track']['clear_min'], 'link': cl['tunnels']['MP-LY']['single_track']['clear_min']}
    trains, need, W, lab = c['trains'], c['need'], c['W'], c['lab']
    tup = lambda x: tuple(tup(y) for y in x) if isinstance(x, list) else x
    items = [{'kind': x['kind'], 'where': tup(x['where']), 't0': 3600.0 + 60.0 * x['start_min'], 'T': x['T']} for x in json.load(open(path))]
    bg = [0.0] * len(trains)
    base = run(trains, need, W, bg, build(trains, lab, []), order(trains, bg, 'arrival'), SHORT[0])
    dis = build(trains, lab, items); c_, got, rule, s, _ = dispatch(trains, need, W, bg, base, dis, True)
    m = measures(trains, base, got, dis, bg)
    print(f"resolution: rule {rule}, late TGVs stop {s:.0f} min; {m['hit']} trains delayed, back to normal {m['back_min']:.0f} min after the end, {m['lost']} ended early")
    for i, tr in enumerate(trains):
        if got[i] is None: print(f"  {tr['from']}->{tr['to']} due {tr['a1'] / 60:.0f}: ended at its first station"); continue
        dd = got[i][3] - base[i][3]
        if dd > 60 or got[i][4] != base[i][4] or got[i][5] != base[i][5]:
            print(f"  {tr['kind']} {tr['from']}->{tr['to']} due at {tr['s1']} min {tr['a1'] / 60:.0f}: leaves Paris {dd / 60:+.1f} min, tracks {base[i][4]}/{base[i][5]} -> {got[i][4]}/{got[i][5]}")


def fair_one(args):
    """One ordinary day (no disruption) on one layout: for each train of the middle hours, the minutes the other trains cost it in Paris,
    which is its time out of Paris less the time out of the same train, as late on arrival, alone on the stations. The stop counted
    longer than timed (a TGV timed 7 minutes and counted 8 leaves 1 minute after its time even alone and on time, a counting choice) is
    in both and so is left out. Trains are split by their delay on reaching Paris: on time (5 minutes at most) or late."""
    seed, tag = args; c = WORLDS[tag]; tr = c['trains']
    rng = random.Random(seed); bg = [DRAWS[t['from']][0](rng) for t in tr]
    none = build(tr, c['lab'], [])
    b = run(tr, c['need'], c['W'], bg, none, order(tr, bg, 'arrival'), SHORT[0])
    alone = lambda t, late: run([t], c['need'], c['W'], [late], build([t], c['lab'], []), [0], SHORT[0])[0][3]
    tot = dict.fromkeys(FAIR_KEYS, 0.0)
    for i, t in enumerate(tr):
        if not 1 <= t['h'] <= HOURS - 2: continue
        g = 'gon' if bg[i] <= 300 else 'glate'
        tot['n'] += 1; tot[g + '_n'] += 1; tot['in5'] += bg[i] > 300; tot['in15'] += bg[i] > 900; tot['in_min'] += max(bg[i] / 60.0, 0.0)
        if b[i] is None:
            for k in ('o1', 'o5', 'o15', 'late_n', 'late15', g + '_o1', g + '_o5'): tot[k] += 1
            continue
        a = max(0.0, (b[i][3] - alone(t, bg[i])) / 60.0)          # what the other trains cost it
        out = (b[i][3] - alone(t, 0.0)) / 60.0                     # its delay on leaving Paris, beside the same train alone and on time
        tot['m'] += a; tot['o1'] += a > 1; tot['o5'] += a > 5; tot['o15'] += a > 15
        tot[g + '_m'] += a; tot[g + '_o1'] += a > 1; tot[g + '_o5'] += a > 5
        if out > 5: tot['late_n'] += 1; tot['late_min'] += out
        tot['late15'] += out > 15; tot['out_min'] += max(out, 0.0)
    return tag, tot


FAIR_KEYS = ('n', 'o1', 'o5', 'o15', 'm', 'late_n', 'late_min', 'late15', 'in5', 'in15', 'out_min', 'in_min') + tuple(g + k for g in ('gon', 'glate') for k in ('_n', '_m', '_o1', '_o5'))


def perfect(tag):
    """A day with every train on time, on one layout: what the trains cost one another (it should be nothing)."""
    c = WORLDS[tag]; tr = c['trains']; z = [0.0] * len(tr)
    b = run(tr, c['need'], c['W'], z, build(tr, c['lab'], []), order(tr, z, 'arrival'), SHORT[0])
    rows = [(t['kind'], max(0.0, (b[i][3] - run([t], c['need'], c['W'], [0.0], build([t], c['lab'], []), [0], SHORT[0])[0][3]) / 60.0))
            for i, t in enumerate(tr) if 1 <= t['h'] <= HOURS - 2 and b[i] is not None]
    mean = lambda k: sum(a for kind, a in rows if k in (None, kind)) / max(1, sum(1 for kind, _ in rows if k in (None, kind)))
    return {'mean': mean(None), 'tgv_mean': mean('tgv'), 'ter_mean': mean('ter'), 'over1': sum(a > 1 for _, a in rows) / len(rows), 'max': max(a for _, a in rows)}


def fair():
    """--fair: ordinary days on each layout, with the stop length of DWELL_TGV; merged into src/data/dispatch_fair.json under that length."""
    global WORLDS, DRAWS
    lw = R.laws(); DRAWS = {l: R.drawer(lw[l]) for l in lw}; n_days = int(os.environ.get('FAIR_DAYS', 120))
    tags = [t for t in LAYOUTS if t in os.environ.get('LAYOUTS', ','.join(LAYOUTS)).split(',')]
    path = os.environ.get('OUT') or os.path.join(HERE, '..', 'src', 'data', 'dispatch_fair.json')
    out = json.load(open(path)) if os.path.exists(path) else {'params': {'days': n_days, 'hours': HOURS}, 'by_stop': {}}
    out['params'].update(fast_vmax=D.FAST_VMAX, fast_vt=D.FAST_VT, clear_min=D.CLEAR_COUNT,
                         fast={'-'.join(sorted(p)): {k: D.fast_run(*sorted(p), k) / 60.0 for k in ('tgv', 'ter')} for p in (('NE', 'MP'), ('NE', 'LY'), ('MP', 'LY'))})
    key = '%g' % D.STOP_MIN['tgv']; res = out['by_stop'].setdefault(key, {})
    for tag in tags:
        WORLDS = {tag: setup_world(*LAYOUTS[tag])}
        tot = dict.fromkeys(FAIR_KEYS, 0.0)
        with mp.get_context('fork').Pool(int(os.environ.get('JOBS', os.cpu_count() or 1))) as pool:
            for _, t in pool.imap_unordered(fair_one, [(s, tag) for s in range(1, n_days + 1)]):
                for k in tot: tot[k] += t[k]
        n = tot['n']; res[tag] = {'over1': tot['o1'] / n, 'over5': tot['o5'] / n, 'over15': tot['o15'] / n, 'mean': tot['m'] / n, 'leave_late5': tot['late_n'] / n,
                                  'leave_late5_mean': tot['late_min'] / max(tot['late_n'], 1), 'leave_late15': tot['late15'] / n,
                                  'arrive_late5': tot['in5'] / n, 'arrive_late15': tot['in15'] / n, 'leave_mean': tot['out_min'] / n, 'arrive_mean': tot['in_min'] / n}
        for g, name in (('gon', 'on_time'), ('glate', 'late')):          # by the train's own delay on reaching Paris
            res[tag][name] = {'share': tot[g + '_n'] / n, 'mean': tot[g + '_m'] / max(tot[g + '_n'], 1), 'over1': tot[g + '_o1'] / max(tot[g + '_n'], 1),
                              'over5': tot[g + '_o5'] / max(tot[g + '_n'], 1)}
        res[tag]['perfect'] = perfect(tag)
        print(key, tag, res[tag], flush=True)
    out['params']['days'] = n_days
    out['today'] = {k: v for k, v in today().items() if k != 'lines'}
    json.dump(out, open(path, 'w'), indent=1)


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == '--case': solve_case(sys.argv[2])
    elif len(sys.argv) > 1 and sys.argv[1] == '--fair': fair()
    else: main()
