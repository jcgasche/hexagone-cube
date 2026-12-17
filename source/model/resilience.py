"""Incidents on the drawn stations, and how long the timetable takes to come back: a train stuck on a platform, a train stuck in a
tunnel, a late series of trains on one branch that must merge into the next hour with the trains of the other branches.

    python3 model/resilience.py        # -> src/data/resilience.json (about 15 minutes on 4 cores; JOBS=n to set the workers)

It runs on model/disruption.py and model/levels.py: the same drawn stations (two levels, one per direction), the same least times
between two trains on each tunnel track (block by block, UIC code 406, braking by the rule), the same crossings in the fans of points,
the same rule of operation (first come, first served: each train, in the order it reaches Paris, takes the first time its whole path
is free; a late train may shorten its stops to STOP_MIN) and the timetable of the 'full' hour, six hours in a row.

What is new here, from SNCF's own published data:
1. Today's paths (model/sillons.py, SNCF's open timetable for Tuesday 19 January 2027): which branch beyond Paris each train of the
   plan's hour runs on. The trains of each line, in the order they reach Paris in today's morning peak (arrivals) and evening peak
   (departures), are given in that order to the places of that line in the plan's hour. And how far today's paths of the busiest hour
   would move to fit the plan's places (FIT, an order-keeping match at the best offset).
2. Today's delays at each Paris station (SNCF / AQST monthly punctuality of TGVs by city pair, 2023 to 2025: shares of trains more
   than 15, 30 and 60 minutes late on reaching Paris, mean delay of those over 15): a delay law per line (LAWS), used for the
   ordinary-day background under every incident.
3. Today's incidents at the entry of a Paris station (the same file's comments, 2018-2019, Montparnasse and its approaches, where SNCF
   wrote out each incident with the TGVs it delayed and the minutes lost): what each kind of incident does today (INCIDENTS).

The incidents, each at every 4th minute of the hour and for several durations, on top of DAYS ordinary days drawn at random:
- 'platform': the train standing at a platform track cannot leave (a door fault, a passenger taken ill, a brake test): it stays T
  minutes longer. The others of that level take the other tracks of their kind.
- 'tunnel': the train entering a tunnel track stops in it for T minutes (a pantograph, a signal fault, a passenger alarm). The trains
  behind it on that track wait at the platform (or outside Paris, on an approach) until it moves, then follow at the least spacing.
- 'branch': every train of one branch beyond Paris reaching Paris in one hour is late by D minutes (an incident at Tours, a slowed
  section, a late set of trains), as SNCF's incident log shows them: a series. They merge into the next hour with the others.
For each, against the same days without the incident: the trains it delays by more than 1 minute leaving Paris (besides the train in
trouble), the minutes added, the time from its start to the last train leaving Paris more than BACK minutes later than it would have
(the time to come back to normal), whether every train is back within the standard hour, the trains with no path within MAX_WAIT (to be
ended at the first station), and how the delays were absorbed (another platform track, a shortened stop, waiting).
Every figure that is not from the model or a source is marked ASSUMPTION.
"""
import collections, contextlib, csv, json, math, os, random
with contextlib.redirect_stdout(io_buf := __import__('io').StringIO()):
    import disruption as D
    L = D.L

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'src', 'data', 'resilience.json')
SILLONS = os.path.join(HERE, 'inputs', 'sillons', 'paris_20270119.json')
AQST = os.path.join(HERE, 'inputs', 'traffic', 'raw', 'sncf_regularite-mensuelle-tgv-aqst.csv')

HOURS = 6                   # hours of the 'full' timetable in a row; the incident starts in the second
DAYS = 6                    # ordinary days drawn under each incident (the same days with and without it)
STARTS = list(range(0, 60, 5))      # minute of the hour at which the incident starts
BACK = 3.0                  # minutes: a train leaving Paris this much later than without the incident is not yet 'back to normal'
                            # (the reserve the plan keeps after each stop, model/table_timetable.py; ASSUMPTION)
GAP = 30.0                  # minutes with no train back late that end the incident's trail (ASSUMPTION)
FELT = 1.0                  # minutes: a train delayed more than this counts as hit
MAX_WAIT = 5400.0           # s: a train that finds no path within this is ended at its first station (ASSUMPTION)
DURATIONS = {'platform': (5, 10, 20, 30, 45), 'tunnel': (5, 10, 20, 30), 'branch': (10, 20, 30, 60)}
PEAK = {'in': (7 * 60, 10 * 60), 'out': (16 * 60 + 30, 19 * 60 + 30)}      # today's peaks used to read the order of branches
SMALL = 0.20                # share of trains 1 to 15 minutes late below the published split (none published; ASSUMPTION)
YEARS = ('2023', '2024', '2025')
STATION_OF = {'N': 'PARIS NORD', 'E': 'PARIS EST', 'S': 'PARIS LYON', 'A': 'PARIS MONTPARNASSE'}


# --- 1. today's paths ------------------------------------------------------------------------------------------------------------------
def read_sillons():
    return json.load(open(SILLONS))


def label_branches(trains, sil):
    """Branch of each train of the plan, beyond Paris on its way in and on its way out, from the order of today's trains of the same
    line in today's peaks. Returns {index: (branch in, branch out)}."""
    lab = {}
    for way, key in (('in', 'from'), ('out', 'to')):
        for kind in ('tgv', 'ter'):
            for line in 'NEAS':
                real = [x for x in sil['trains'] if x['dir'] == way and x['kind'] == kind and x['line'] == line and PEAK[way][0] <= x['paris'] < PEAK[way][1]]
                if not real: real = [x for x in sil['trains'] if x['dir'] == way and x['kind'] == kind and x['line'] == line]
                real.sort(key=lambda x: x['paris'])
                mine = sorted([i for i, t in enumerate(trains) if t['kind'] == kind and t[key] == line], key=lambda i: trains[i]['a1' if way == 'in' else 'd2'])
                for j, i in enumerate(mine):
                    lab.setdefault(i, {})[way] = real[j % len(real)]['branch'] if real else 'other'
    return lab


def fit(sil, hour):
    """How far today's paths of the busiest hour of each station would move to take the plan's places there: the plan's places of one
    hour (minutes, repeating every 60), today's TGV paths of the busiest 60 minutes (two coupled trains are one path), matched in order
    at the best offset (the plan's hour can start at any minute), least total move. At Nord-Est the trains of the north and the east
    are taken together: the plan's places there can be shared between the two approach tunnels as the day needs."""
    out = {}
    for way, key, at in (('in', 'from', 0), ('out', 'to', 1)):
        for grp in ('NE', 'A', 'S'):
            lines = ('N', 'E') if grp == 'NE' else (grp,)
            slots = sorted((t['stops'][at]['arr_abs' if way == 'in' else 'dep_abs']) % 60 for t in hour['tgv'] if t[key] in lines)
            xs = sorted(x['paris'] for x in sil['trains'] if x['dir'] == way and x['kind'] == 'tgv' and x['line'] in lines)
            n, s0 = max((sum(1 for t in xs if s <= t < s + 60), s) for s in range(300, 1380))
            real = [t - s0 for t in xs if s0 <= t < s0 + 60]
            best = None
            for off in range(60):
                pl = sorted((s - off) % 60 for s in slots)
                cost, moves = match(real, pl)
                if cost is not None and (best is None or cost < best[0]): best = (cost, moves, off)
            k = grp + ' ' + way
            if best is None:
                out[k] = {'today': n, 'plan': len(slots), 'fits': False}; continue
            mv = sorted(abs(m) for m in best[1])
            out[k] = {'today': n, 'plan': len(slots), 'fits': True, 'from': '%02d:%02d' % divmod(int(s0), 60), 'mean_move': sum(mv) / len(mv),
                      'max_move': mv[-1], 'within3': sum(1 for m in mv if m <= 3) / len(mv), 'within6': sum(1 for m in mv if m <= 6) / len(mv),
                      'per_day': len(xs)}
    return out


def match(real, slots):
    """Order-keeping match of n real minutes to m >= n slots (both in [0, 60)), least sum of |move|. Returns (cost, moves)."""
    n, m = len(real), len(slots)
    if n > m: return None, None
    INF = float('inf'); C = [[INF] * (m + 1) for _ in range(n + 1)]; P = [[None] * (m + 1) for _ in range(n + 1)]
    for j in range(m + 1): C[0][j] = 0.0
    for i in range(1, n + 1):
        for j in range(i, m + 1):
            a = C[i][j - 1]; b = C[i - 1][j - 1] + abs(real[i - 1] - slots[j - 1])
            if b <= a: C[i][j] = b; P[i][j] = 'take'
            else: C[i][j] = a; P[i][j] = 'skip'
    moves = []; i, j = n, m
    while i > 0:
        if P[i][j] == 'take': moves.append(real[i - 1] - slots[j - 1]); i -= 1; j -= 1
        else: j -= 1
    return C[n][m], moves[::-1]


# --- 2. today's delays -----------------------------------------------------------------------------------------------------------------
def laws():
    """Per line: shares of TGVs more than 15, 30 and 60 minutes late on reaching its Paris station, and the mean delay of those over 15
    (SNCF / AQST, 2023-2025, all city pairs), with the trains that ran and were cancelled."""
    f = lambda x: float(x) if x not in ('', None) else 0.0
    out = {}
    rows = list(csv.DictReader(open(AQST, encoding='utf-8-sig'), delimiter=';'))
    for line, st in STATION_OF.items():
        s = collections.Counter()
        for r in rows:
            if r['gare_arrivee'] != st or r['date'][:4] not in YEARS: continue
            ran = f(r['nb_train_prevu']) - f(r['nb_annulation']); s['ran'] += ran; s['planned'] += f(r['nb_train_prevu'])
            for k in ('15', '30', '60'): s[k] += f(r['nb_train_retard_sup_' + k])
            s['m15'] += f(r['nb_train_retard_sup_15']) * f(r['retard_moyen_trains_retard_sup15'])
        s2 = collections.Counter()
        for r in rows:
            if r['gare_depart'] != st or r['date'][:4] not in YEARS: continue
            s2['ran'] += f(r['nb_train_prevu']) - f(r['nb_annulation']); s2['late'] += f(r['nb_train_depart_retard'])
            s2['min'] += f(r['nb_train_depart_retard']) * f(r['retard_moyen_depart'])
            s2['all'] += (f(r['nb_train_prevu']) - f(r['nb_annulation'])) * f(r['retard_moyen_tous_trains_depart'])
        out[line] = {'station': st, 'trains': int(s['ran']), 'cancelled': 1 - s['ran'] / s['planned'], 'over15': s['15'] / s['ran'], 'over30': s['30'] / s['ran'],
                     'over60': s['60'] / s['ran'], 'mean_over15': s['m15'] / s['15'],
                     'leave_late': s2['late'] / s2['ran'], 'leave_late_mean': s2['min'] / s2['late'],
                     'departures': int(s2['ran']), 'leave_mean_all': s2['all'] / s2['ran']}
    return out


def drawer(law):
    """A delay in seconds drawn from one line's law: the published shares over 15, 30 and 60 minutes, straight lines between them on a
    log scale, a tail beyond 60 minutes whose mean gives the published mean of the trains over 15; below 15, SMALL of the trains 1 to 15
    minutes late, evenly (ASSUMPTION)."""
    p15, p30, p60 = law['over15'], law['over30'], law['over60']
    # mean over 15 = (integral of the survival from 15) / p15 + 15; the part from 15 to 60 is known from the knots, the tail is p60 * tail
    def seg(a, b, pa, pb):
        k = math.log(pb / pa) / (b - a); return pa * (math.exp(k * (b - a)) - 1) / k
    known = seg(15, 30, p15, p30) + seg(30, 60, p30, p60)
    tail = max(5.0, ((law['mean_over15'] - 15) * p15 - known) / p60)     # mean minutes beyond 60 of a train over 60 (at least 5)
    def draw(rng):
        u = rng.random()
        if u < p60: return 60.0 * (60 + rng.expovariate(1.0 / tail))
        if u < p30: return 60.0 * (30 + 30 * math.log(u / p30) / math.log(p60 / p30))
        if u < p15: return 60.0 * (15 + 15 * math.log(u / p15) / math.log(p30 / p15))
        if u < p15 + SMALL: return 60.0 * rng.uniform(1.0, 15.0)
        return 0.0
    return draw, tail


# --- 3. today's incidents --------------------------------------------------------------------------------------------------------------
KINDS = [('train failure', ('panne', 'problème technique sur une rame', 'défaillance d\'un')),
         ('points and signalling', ('aiguill', 'poste', 'dérangement d\'install', 'dérangement des install', 'signalisation')),
         ('overhead line and power', ('caténaire', 'électrique', 'alimentation')),
         ('people or objects on the track', ('personne dans les voies', 'personne', 'projectile', 'barrière', 'choc', 'bâche')),
         ('unattended luggage', ('bagage', 'colis')),
         ('track', ('rail cassé', 'déformation de la voie', 'inondé', 'travaux'))]


def incidents():
    """The incidents SNCF wrote out in its monthly comments at the entry of Paris Montparnasse and on its approach (Massy, Chemin
    d'Antony), 2018-2019: for each, the TGVs it delayed and the minutes lost (the figure the comment gives for the whole line, the
    same in every city pair's row: the largest is kept)."""
    import re
    seg = re.compile(r"(?:le|Le)\s+(\d{1,2})(?:er)?\s*:\s*(.+?)\((\d+)\s*TGV[^()]*?(\d+)\s*(?:min|mn)", re.S)
    where = re.compile(r"montparnasse|massy|antony|marcoussis", re.I)
    found = {}
    for r in csv.DictReader(open(AQST, encoding='utf-8-sig'), delimiter=';'):
        t = (r['commentaires_retard_arrivee'] or '') + ' ' + (r['commentaire_retards_depart'] or '')
        for m in seg.finditer(t):
            d = ' '.join(m.group(2).split()).strip(' ,;-')
            if '(' in d or re.search(r'\d+\s*TGV', d) or not where.search(d): continue
            k = (r['date'], int(m.group(1)), d[:80].lower())
            tg, mn = int(m.group(3)), int(m.group(4))
            if k not in found or tg > found[k]['tgv']: found[k] = {'month': r['date'], 'day': int(m.group(1)), 'what': d, 'tgv': tg, 'min': mn}
    rows = sorted(found.values(), key=lambda x: (x['month'], x['day']))
    # the same incident written twice in one month (two wordings): keep one per month, day and kind
    out, seen = [], set()
    for x in rows:
        kind = next((k for k, ws in KINDS if any(w in x['what'].lower() for w in ws)), 'other')
        x['kind'] = kind; key = (x['month'], x['day'], kind)
        if key in seen: continue
        seen.add(key); out.append(x)
    by = collections.defaultdict(list)
    for x in out: by[x['kind']].append(x)
    summ = {k: {'n': len(v), 'tgv_median': sorted(y['tgv'] for y in v)[len(v) // 2], 'min_median': sorted(y['min'] for y in v)[len(v) // 2],
                'min_per_tgv': sum(y['min'] for y in v) / sum(y['tgv'] for y in v)} for k, v in by.items()}
    months = len({x['month'] for x in rows}) or 1
    return {'list': out, 'by_kind': summ, 'months': sorted({x['month'] for x in out}), 'per_year': len(out) / 2.0}


# --- 4. the simulation with an incident ------------------------------------------------------------------------------------------------
class World(D.World):
    """D.World with tunnel tracks blocked behind a stopped train."""
    def __init__(self, need, W):
        super().__init__(need, W); self.block = {}

    def tunnel_ok(self, key, t, kind):
        for (b0, b1) in self.block.get(key, []):
            if b0 < t < b1: return False
        return super().tunnel_ok(key, t, kind)


def route(world, tr, ready, max_wait, inc=None):
    """D.route, with what an incident does to the train in trouble: it keeps its platform track (force), stays longer (hold, s) or runs
    longer in the tunnel between the two stations (slow, s)."""
    inc = inc or {}
    k = tr['kind']; s1, s2 = tr['s1'], tr['s2']; run = tr['a2'] - tr['d1'] + inc.get('slow', 0.0)
    stop1 = D.STOP_MIN[k] * 60; stop2 = D.STOP_MIN[k] * 60; cl = D.clear(k)
    o1 = [tr['trk1']] + ([] if inc.get('force') == 1 else [o for o in D.options(s1, 'in', k) if o != tr['trk1']])
    o2 = [tr['trk2']] + ([] if inc.get('force') == 2 else [o for o in D.options(s2, 'out', k) if o != tr['trk2']])
    h1 = inc.get('hold1', 0.0); h2 = inc.get('hold2', 0.0)
    key_in, key_tun, key_out = L.TRACK_INTO[(s1, tr['from'])], L.TRACK_FROM[(s1, s2)], L.TRACK_FROM[(s2, tr['to'])]
    a1 = ready
    while a1 <= ready + max_wait:
        if world.tunnel_ok(key_in, a1, k):
            for t1 in o1:
                if not world.fan_ok(s1, 'in', 'arr', a1, tr['from'], k, t1): continue
                d1 = max(a1 + stop1, tr['d1'] if a1 <= tr['a1'] else a1 + stop1)
                if h1: d1 = max(d1, tr['d1'] + h1)
                while world.plat_ok((s1, 'in', t1), a1, d1 + cl) and d1 <= a1 + stop1 + h1 + 1800:
                    if world.tunnel_ok(key_tun, d1, k) and world.fan_ok(s1, 'in', 'dep', d1, s2, k, t1):
                        a2 = d1 + run
                        for t2 in o2:
                            if not world.fan_ok(s2, 'out', 'arr', a2, s1, k, t2): continue
                            d2 = max(a2 + stop2, tr['d2'] if a2 <= tr['a2'] else a2 + stop2)
                            if h2: d2 = max(d2, a2 + (tr['d2'] - tr['a2']) + h2)
                            while world.plat_ok((s2, 'out', t2), a2, d2 + cl) and d2 <= a2 + stop2 + h2 + 1800:
                                if world.tunnel_ok(key_out, d2, k) and world.fan_ok(s2, 'out', 'dep', d2, tr['to'], k, t2):
                                    return a1, d1, a2, d2, t1, t2
                                d2 += D.STEP
                    d1 += D.STEP
        a1 += D.STEP
    return None


def simulate(trains, need, W, delays, inc=None):
    """First come, first served (D.simulate 'fcfs') with one incident. Returns per train (planned index): (a1, d1, a2, d2, t1, t2) or None."""
    world = World(need, W); inc = inc or {}
    for key, b in inc.get('blocks', {}).items(): world.block[key] = list(b)
    order = sorted(range(len(trains)), key=lambda i: (trains[i]['a1'] + delays[i], trains[i]['a1']))
    out = [None] * len(trains)
    for i in order:
        tr = trains[i]; r = route(world, tr, tr['a1'] + delays[i], MAX_WAIT, inc.get('train', {}).get(i))
        if r is None: continue
        D.put(world, tr, *r); out[i] = r
    return out


def make_incident(trains, kind, where, t0, T, lab):
    """The incident: which train is in trouble, what it does, which tunnel tracks are blocked, which trains are late (branch)."""
    if kind == 'platform':
        st, half, trk = where
        # the train standing on that track at t0, or the next to arrive there
        cands = []
        for i, tr in enumerate(trains):
            if half == 'in' and tr['s1'] == st and tr['trk1'] == trk: cands.append((tr['a1'], tr['d1'], i, 1))
            if half == 'out' and tr['s2'] == st and tr['trk2'] == trk: cands.append((tr['a2'], tr['d2'], i, 2))
        cands.sort(); pick = next((c for c in cands if c[1] > t0), None)
        if pick is None: return None
        a, d, i, side = pick
        st0 = max(t0, a)
        return {'train': {i: {'force': side, ('hold%d' % side): 60.0 * T}}, 'who': i, 'start': st0, 'end': st0 + 60.0 * T, 'extra': {}}
    if kind == 'tunnel':
        key = where; cands = []
        for i, tr in enumerate(trains):
            for kk, t, role in ((L.TRACK_INTO[(tr['s1'], tr['from'])], tr['a1'], 'in'), (L.TRACK_FROM[(tr['s1'], tr['s2'])], tr['d1'], 'tun'),
                                (L.TRACK_FROM[(tr['s2'], tr['to'])], tr['d2'], 'out')):
                if kk == key and t >= t0: cands.append((t, i, role))
        if not cands: return None
        t, i, role = min(cands)
        blocks = {key: [(t, t + 60.0 * T + 120.0)]}
        e = t + 60.0 * T
        if role == 'in': return {'train': {}, 'who': i, 'start': t, 'end': e, 'blocks': blocks, 'extra': {i: 60.0 * T}}
        if role == 'tun': return {'train': {i: {'slow': 60.0 * T}}, 'who': i, 'start': t, 'end': e, 'blocks': blocks, 'extra': {}}
        return {'train': {}, 'who': i, 'start': t, 'end': e, 'blocks': blocks, 'extra': {}}
    if kind == 'branch':
        line, br = where
        late = {i: 60.0 * T for i, tr in enumerate(trains) if tr['kind'] == 'tgv' and tr['from'] == line and lab[i]['in'] == br and t0 <= tr['a1'] < t0 + 3600}
        if not late: return None
        return {'train': {}, 'who': None, 'start': t0, 'end': max(trains[i]['a1'] + e for i, e in late.items()), 'extra': late}
    raise ValueError(kind)


def measure(trains, base, hit, inc, delays):
    """Compare the day with the incident to the same day without."""
    who = inc.get('who'); t0 = inc['start']; extra = inc.get('extra', {})
    knock, added, lost, late_out = [], 0.0, 0, []
    how = collections.Counter()
    for i, tr in enumerate(trains):
        b, h = base[i], hit[i]
        if b is None: continue
        if h is None:
            if i != who: lost += 1
            continue
        own = extra.get(i, 0.0)
        dd = (h[3] - b[3]) - own        # the delay the incident adds besides the train's own late start
        if i == who or i in extra:
            dd = (h[3] - b[3]) - (extra.get(i, 0.0) if i in extra else 0.0)
            if i in extra and dd > FELT * 60: added += dd / 60.0; knock.append(dd)
            if i in extra and dd < -FELT * 60: how['won back'] += 1
            continue
        if dd > FELT * 60:
            knock.append(dd); added += dd / 60.0
            if h[4] != b[4] or h[5] != b[5]: how['other platform track'] += 1
            if (h[1] - h[0]) < (b[1] - b[0]) - 30 or (h[3] - h[2]) < (b[3] - b[2]) - 30: how['shortened stop'] += 1
            if h[0] - b[0] > 60: how['held before Paris'] += 1
            else: how['held at a platform'] += 1
        if dd > BACK * 60: late_out.append(h[3])
    # back to normal: the last train leaving Paris more than BACK minutes later than without the incident, before a GAP with none (a
    # later one, after such a gap, is the chance meeting of two ordinary delays, not the incident)
    last = inc['end']
    for t in sorted(late_out):
        if t - last > GAP * 60: break
        last = max(last, t)
    return {'hit': len(knock), 'added_min': added, 'max_min': max(knock) / 60.0 if knock else 0.0, 'back_min': (last - inc['end']) / 60.0,
            'from_start_min': (last - t0) / 60.0, 'lost': lost, 'how': dict(how)}


def agg(rows):
    n = len(rows); backs = sorted(r['back_min'] for r in rows); how = collections.Counter()
    for r in rows: how.update(r['how'])
    return {'runs': n, 'hit': sum(r['hit'] for r in rows) / n, 'added_min': sum(r['added_min'] for r in rows) / n,
            'max_min': max(r['max_min'] for r in rows), 'back_p50': backs[n // 2], 'back_p90': backs[int(0.9 * n)], 'back_max': backs[-1],
            'in_hour': sum(1 for r in rows if r['in_hour']) / n, 'back15': sum(1 for r in rows if r['back_min'] <= 15 and r['lost'] == 0) / n,
            'lost': sum(r['lost'] for r in rows) / n, 'how': {k: v / n for k, v in how.items()}}


def cases(trains, lab):
    out = []
    for st in ('NE', 'MP', 'LY'):
        for half in ('in', 'out'):
            pos, _ = L.side_rank(st, half)
            for trk in sorted(k for k in pos if k[0] == 'tgv'):
                out.append(('platform', (st, half, trk)))
    keys = sorted({k for k in L.TRACK_INTO.values()} | {k for k in L.TRACK_FROM.values()}, key=str)
    for key in keys: out.append(('tunnel', key))
    brs = sorted({(trains[i]['from'], lab[i]['in']) for i in lab if trains[i]['kind'] == 'tgv'})
    for b in brs: out.append(('branch', b))
    return out


def name(kind, where):
    if kind == 'platform': return '%s %s %s%d' % (where[0], where[1], where[2][0], where[2][1])
    if kind == 'tunnel': return where[1]
    return '%s: %s' % where


CTX = {}


def one_place(case):
    """Every duration and start of one incident place, on the quiet day and the ordinary days (run in a worker)."""
    kind, where = case; c = CTX; out = {}
    for T in DURATIONS[kind]:
        rows = {'quiet': [], 'day': []}
        for m in STARTS:
            t0 = 3600.0 + 60.0 * m
            inc = make_incident(c['trains'], kind, where, t0, T, c['lab'])
            if inc is None: continue
            for tag, dd, b in [('quiet', c['zero'], c['base0'])] + [('day', d, bb) for d, bb in zip(c['days'], c['base'])]:
                delays = list(dd)
                for i, e in inc.get('extra', {}).items(): delays[i] = delays[i] + e
                r = measure(c['trains'], b, simulate(c['trains'], c['need'], c['W'], delays, inc), inc, delays)
                r['in_hour'] = (r['back_min'] if kind == 'branch' else r['from_start_min']) <= 60 and r['lost'] == 0
                rows[tag].append(r)
        if rows['quiet']: out[str(T)] = {tag: agg(rr) for tag, rr in rows.items()}
    return out


LEVER_STOPS = {'tgv': 4.0, 'ter': 3.0}     # minutes: the shortest stop of a late train if the stations allow it (ASSUMPTION; SNCF's norm is 3)


def one_lever(case):
    """A train stuck in a tunnel, quiet day, with shorter stops allowed for late trains (LEVER_STOPS)."""
    kind, where, T = case; c = CTX; keep = dict(D.STOP_MIN); D.STOP_MIN.update(LEVER_STOPS); rows = []
    try:
        for m in STARTS:
            inc = make_incident(c['trains'], kind, where, 3600.0 + 60.0 * m, T, c['lab'])
            if inc is None: continue
            delays = list(c['zero'])
            for i, e in inc.get('extra', {}).items(): delays[i] += e
            r = measure(c['trains'], c['base0'], simulate(c['trains'], c['need'], c['W'], delays, inc), inc, delays)
            r['in_hour'] = r['from_start_min'] <= 60 and r['lost'] == 0
            rows.append(r)
    finally:
        D.STOP_MIN.clear(); D.STOP_MIN.update(keep)
    return agg(rows)


def main():
    Hh = L.setup(); D.apply_layout(); ter = json.load(open(os.path.join(HERE, 'inputs', 'ter_timetable.json'))); D.TER_GAP = ter['params']['gap']
    need = L.need_table('rule', 'rule'); W = L.windows('rule', 'rule')
    hour = Hh['full']; trains = D.trains_of(hour, HOURS)
    sil = read_sillons(); lab = label_branches(trains, sil); lw = laws(); inc_today = incidents()
    draws = {line: drawer(lw[line]) for line in lw}
    for line in lw: lw[line]['tail_mean_over60'] = draws[line][1]
    rng = random.Random(11)
    days = [[draws[tr['from']][0](rng) for tr in trains] for _ in range(DAYS)]
    base = [simulate(trains, need, W, d) for d in days]
    res = {}
    allc = cases(trains, lab)
    zero = [0.0] * len(trains); base0 = simulate(trains, need, W, zero)
    CTX.update(trains=trains, need=need, W=W, lab=lab, days=days, base=base, zero=zero, base0=base0)
    import multiprocessing as mp
    with mp.get_context('fork').Pool(int(os.environ.get('JOBS', os.cpu_count() or 1))) as pool:
        for (kind, where), got in zip(allc, pool.imap(one_place, allc)):
            if got: res.setdefault(kind, {})[name(kind, where)] = got
            print(kind, name(kind, where), {T: (round(v['quiet']['in_hour'], 2), round(v['day']['in_hour'], 2), round(v['day']['back_p50']), round(v['day']['hit'], 1))
                                            for T, v in got.items()}, flush=True)
        lev = []          # the lever of shorter stops is gone: 7 minutes is the least stop of a TGV (Charles, 11 Dec 2026)
        levers = {}
        for (k, w, T), got in zip(lev, pool.imap(one_lever, lev)): levers.setdefault(str(T), {})[name(k, w)] = got
    lever_sum = {}
    for T, places in levers.items():
        runs = sum(v['runs'] for v in places.values()); w = lambda f: sum(v[f] * v['runs'] for v in places.values()) / runs
        lever_sum[T] = {'in_hour': w('in_hour'), 'hit': w('hit'), 'added_min': w('added_min'), 'back_p50': sorted(v['back_p50'] for v in places.values())[len(places) // 2]}
    summ = {}
    for kind, places in res.items():
        for T in DURATIONS[kind]:
            for tag in ('quiet', 'day'):
                vs = [(nm, p[str(T)][tag]) for nm, p in places.items() if str(T) in p]
                if not vs: continue
                runs = sum(v['runs'] for _, v in vs); w = lambda f: sum(v[f] * v['runs'] for _, v in vs) / runs
                summ.setdefault(kind, {}).setdefault(str(T), {})[tag] = {
                    'places': len(vs), 'runs': runs, 'in_hour': w('in_hour'), 'back15': w('back15'), 'hit': w('hit'), 'added_min': w('added_min'), 'lost': w('lost'),
                    'back_p50': sorted(v['back_p50'] for _, v in vs)[len(vs) // 2], 'back_worst_p90': max(v['back_p90'] for _, v in vs),
                    'worst': max((v['back_p90'], nm) for nm, v in vs)[1], 'all_in_hour': sum(1 for _, v in vs if v['in_hour'] >= 0.999) / len(vs),
                    'how': {k: sum(v['how'].get(k, 0) * v['runs'] for _, v in vs) / runs for k in ('other platform track', 'shortened stop', 'held before Paris', 'held at a platform', 'won back')}}
    branches = collections.Counter((trains[i]['from'], lab[i]['in']) for i in lab if trains[i]['kind'] == 'tgv' and trains[i]['h'] == 0)
    out = {'params': {'hours': HOURS, 'days': DAYS, 'starts': STARTS, 'back': BACK, 'gap': GAP, 'felt': FELT, 'max_wait': MAX_WAIT, 'durations': DURATIONS, 'small': SMALL,
                      'years': YEARS, 'stop_min': D.STOP_MIN, 'layout': D.LAYOUT, 'trains_per_hour': len(trains) // HOURS, 'sillons_date': sil['date'], 'peak': PEAK},
           'laws': lw, 'fit': fit(sil, hour), 'branches': {'%s: %s' % k: v for k, v in sorted(branches.items())},
           'today_incidents': inc_today, 'results': res, 'summary': summ,
           'lever': {'stops': LEVER_STOPS, 'tunnel': lever_sum}}
    json.dump(out, open(OUT, 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(summ, indent=1))


if __name__ == '__main__':
    main()
