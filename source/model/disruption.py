"""Late trains and disrupted days on the drawn stations: what a late train does to the others, what it costs itself, and what the plan
does when a line beyond Paris or a tunnel of the triangle is closed.

    python3 model/disruption.py        # -> src/data/disruption.json (about two minutes)

It runs on model/levels.py: the same drawn stations, the same least times between two trains on each tunnel track (block by block),
the same crossings in the fans of points of each level, and the timetable of the 'full' hour (model/table_timetable.py,
model/ter_timetable.py).

1. Late trains (a simulation, many days drawn at random). Five hours of the timetable in a row. Each train coming from outside Paris
   is given a delay drawn from what SNCF publishes for its long-distance trains (SNCF below). The rule of operation retained is the
   one of a through station with no reserve tracks to park a late train: first come, first served. Every train, on time or late, in the
   order it reaches Paris, takes the earliest time at which its whole path is free: the approach tunnel, a platform track of its kind on
   its level of the first station (a TER may take a free TGV place at Nord-Est), the crossings of the fans of points, the tunnel to the
   second station, a platform track there, its fans, the approach tunnel out. Every train stands STOP_MIN, never less; a late train may
   run between the two stations faster than timed, down to its fastest run (fast_run), if it keeps its spacing to the trains in the
   tunnel; a train on time keeps its departure unless a train ahead holds its path. What each train waits beyond its own delay is the
   delay Paris adds (it is negative when a late train wins time back in the tunnel). The other rule, 'protect' (trains on time first, late trains in
   the paths left), is run too for comparison: it delays the late trains far more and is not retained.
2. Disrupted days (counted from the timetable, no drawing of chance): a line beyond Paris closed; a tunnel of the triangle closed. With
   one level per direction, no train can turn back inside a station: a train that cannot go on runs out to the yard beyond the mouth
   of an approach tunnel (YARDS), turns there and comes back in the paths the closure has left free. The script counts the trains
   concerned and the share of the hour the tracks they need are then taken.
Every figure that is not from the model or a source is marked ASSUMPTION.
"""
import contextlib, io, json, math, os, random
with contextlib.redirect_stdout(io.StringIO()):
    import levels as L
    H = L.H
    import table_timetable as TT

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'src', 'data', 'disruption.json')

# What SNCF Voyageurs publishes for its domestic TGVs ('Rapport qualité de l'offre longue distance 2023-2024', table A p. 4, published
# under EU regulation 1371/2007): 88.2 % on time in 2024 (87.8 % in 2023) by the French rule (late = more than 5, 10 or 15 minutes by
# length of trip), late by more than 60 minutes 1.8 %, more than 120 minutes 0.5 %, average delay of a late train 40.7 minutes.
SNCF = {'on_time': 0.882, 'over60': 0.018, 'over120': 0.005, 'late_mean': 40.7, 'year': 2024}
# How those figures are turned into a delay for each train reaching Paris (ASSUMPTION): late trains (11.8 %) late by 10 minutes or more,
# the excess beyond 10 minutes drawn from a lognormal fitted to the share over 60 and over 120 minutes; of the trains on time by the
# rule, a share SMALL is still 1 to 9 minutes late (no published figure: an ASSUMPTION, tested from 10 to 40 %). TER: the same law (no
# published figure for the TER of these lines that splits delays this way: ASSUMPTION).
SMALL = 0.25
THRESHOLD = 10.0
DAYS = 40                  # days drawn for each case
HOURS = 5                   # hours of the 'full' timetable in a row; the trains entering in the three middle hours are counted
STEP = 15.0                 # s, the steps in which a late train looks for its path
# Yards beyond the mouths of the approach tunnels where TGVs are serviced today (SNCF technicentres) and where a train that cannot go on
# can turn: km from the mouth (read from maps; ASSUMPTION) and minutes to turn (driver walks to the other cab, brake test: ASSUMPTION).
YARDS = {'N': {'name': 'Le Landy', 'km': 2.0}, 'E': {'name': 'Ourcq (Pantin)', 'km': 2.5}, 'A': {'name': 'Châtillon', 'km': 3.5}, 'S': {'name': 'Villeneuve-Saint-Georges (Conflans)', 'km': 9.0}}
TURN_MIN = 15.0
YARD_KMH = 60.0
# Working on one track when one track of a two-track tunnel between two stations is blocked (a failed train): scissors crossovers in the
# two-track tunnel just beyond each chamber (a design addition this script proposes; ASSUMPTION), trains in batches each way.
XOVER_KMH = 60.0            # km/h through the crossovers (points of tangent 0.085 run at 60 to 70: model/throat.py)
BATCH = 3                   # trains a batch, each way


def lognormal_fit():
    """mu, sigma of the excess delay (minutes beyond THRESHOLD) of a late train, so that the shares of late trains over 60 and over 120
    minutes are SNCF's."""
    late = 1 - SNCF['on_time']; p60, p120 = SNCF['over60'] / late, SNCF['over120'] / late
    z = lambda p: math.sqrt(2) * erfinv(1 - 2 * p)
    a, b = math.log(60 - THRESHOLD), math.log(120 - THRESHOLD)
    sig = (b - a) / (z(p120) - z(p60)); mu = a - sig * z(p60)
    return mu, sig


def erfinv(y):
    lo, hi = -6.0, 6.0
    for _ in range(80):
        m = (lo + hi) / 2
        if math.erf(m) < y: lo = m
        else: hi = m
    return (lo + hi) / 2


def draw(rng, mu, sig, late_scale=1.0):
    """One train's delay in seconds on reaching Paris."""
    late = (1 - SNCF['on_time']) * late_scale; u = rng.random()
    if u < late: return 60.0 * (THRESHOLD + rng.lognormvariate(mu, sig))
    if u < late + SMALL * (1 - late): return 60.0 * rng.uniform(1.0, 9.0)
    return 0.0


# --- the simulation ---------------------------------------------------------------------------------------------------------------------
def trains_of(hour, n_hours):
    """Every train of n_hours repeats of one hour, with its path: [(kind of event, resource, time s)]."""
    out = []
    for h in range(n_hours):
        for kind, lst in hour.items():
            for t in lst:
                a, b = t['stops']; s1, s2 = a['st'], b['st']; o = 3600.0 * h
                ka = ('tgv', a['tgv_track']) if 'tgv_track' in a else (kind, a['track'])
                kb = ('tgv', b['tgv_track']) if 'tgv_track' in b else (kind, b['track'])
                out.append({'kind': kind, 'h': h, 'from': t['from'], 'to': t['to'], 's1': s1, 's2': s2,
                            'a1': o + a['arr_abs'] * 60, 'd1': o + a['dep_abs'] * 60, 'a2': o + b['arr_abs'] * 60, 'd2': o + b['dep_abs'] * 60,
                            'trk1': ka, 'trk2': kb})
    return out


class World:
    """What the trains already placed hold: tunnel tracks (times and kinds), platform tracks (busy intervals), fans (holds)."""
    def __init__(self, need, W):
        self.need, self.W = need, W; self.tun = {}; self.plat = {}; self.fan = {}; self.tex = {}

    def tunnel_ok(self, key, t, kind):
        tab = self.need[key]
        for (u, k) in self.tun.get(key, []):
            if u <= t and t - u < tab[k + '_' + kind]['s'] - 1e-6: return False
            if u > t and u - t < tab[kind + '_' + k]['s'] - 1e-6: return False
        return True

    def exit_ok(self, key, t0, t1, kind):
        """A train entering the tunnel `key` at t0 and leaving it at t1 keeps, at the exit too, the least spacing to every train in it."""
        tab = self.need[key]
        for (u, e, k) in self.tex.get(key, []):
            if u <= t0 and t1 - e < tab[k + '_' + kind]['s'] - 1e-6: return False
            if u > t0 and e - t1 < tab[kind + '_' + k]['s'] - 1e-6: return False
        return True

    def plat_ok(self, key, a, d):
        for (x, y) in self.plat.get(key, []):
            if a < y and x < d: return False
        return True

    def fan_ok(self, st, half, move, t, stem, kind, trk):
        pos, side = L.side_rank(st, half); ys = side.get(L.tube_name(st, half, stem), 0)
        if ys == 0: return True
        w = self.W['%s %s %s %s' % (st, move, stem, kind)]; me = (t + w[0], t + w[1])
        for (o_stem, o_ys, o_pos, o_win) in self.fan.get((st, half, move), []):
            if o_stem == stem or o_ys == 0 or o_pos == pos[trk]: continue
            if (ys > o_ys and pos[trk] < o_pos) or (ys < o_ys and pos[trk] > o_pos):
                if me[0] < o_win[1] and o_win[0] < me[1]: return False
        return True

    def place(self, tr, dt, trk1, trk2):
        a1, d1, a2, d2 = tr['a1'] + dt, tr['d1'] + dt, tr['a2'] + dt, tr['d2'] + dt; k = tr['kind']
        for key, t in self.keys(tr, a1, d1, d2): self.tun.setdefault(key, []).append((t, k))
        self.tex.setdefault(L.TRACK_FROM[(tr['s1'], tr['s2'])], []).append((d1, a2, k))
        for st, half, a, d, trk in ((tr['s1'], 'in', a1, d1, trk1), (tr['s2'], 'out', a2, d2, trk2)):
            self.plat.setdefault((st, half, trk), []).append((a, d + clear(k)))
        for st, half, move, t, stem, trk in self.moves(tr, a1, d1, a2, d2, trk1, trk2):
            pos, side = L.side_rank(st, half); w = self.W['%s %s %s %s' % (st, move, stem, k)]
            self.fan.setdefault((st, half, move), []).append((stem, side.get(L.tube_name(st, half, stem), 0), pos[trk], (t + w[0], t + w[1])))

    @staticmethod
    def keys(tr, a1, d1, d2):
        s1, s2 = tr['s1'], tr['s2']
        return [(L.TRACK_INTO[(s1, tr['from'])], a1), (L.TRACK_FROM[(s1, s2)], d1), (L.TRACK_FROM[(s2, tr['to'])], d2)]

    @staticmethod
    def moves(tr, a1, d1, a2, d2, trk1, trk2):
        s1, s2 = tr['s1'], tr['s2']
        return [(s1, 'in', 'arr', a1, tr['from'], trk1), (s1, 'in', 'dep', d1, s2, trk1), (s2, 'out', 'arr', a2, s1, trk2), (s2, 'out', 'dep', d2, tr['to'], trk2)]

    def fits(self, tr, dt, trk1, trk2):
        a1, d1, a2, d2 = tr['a1'] + dt, tr['d1'] + dt, tr['a2'] + dt, tr['d2'] + dt; k = tr['kind']
        for key, t in self.keys(tr, a1, d1, d2):
            if not self.tunnel_ok(key, t, k): return False
        if not self.plat_ok((tr['s1'], 'in', trk1), a1, d1 + clear(k)) or not self.plat_ok((tr['s2'], 'out', trk2), a2, d2 + clear(k)): return False
        for st, half, move, t, stem, trk in self.moves(tr, a1, d1, a2, d2, trk1, trk2):
            if not self.fan_ok(st, half, move, t, stem, k, trk): return False
        return True


CLEAR_COUNT = float(os.environ.get('CLEAR_MIN', 2.0))
# minutes from a departure to the next arrival at the stop on the same platform track, as counted in these runs: the leaving train's tail
# clears the platform and its overlap in 48 s (400 m set, 0.4 m/s2, 60 km/h over the points: model/headway.py), the route is set again in
# 10 s, and the next train runs in from the platform's entry signal in 41 s (already rolling at 60 km/h) to 80 s (held at the signal before
# the points): 1.6 to 2.3 minutes, so 2 (the timetable's place keeps 3: model/table_timetable.py G_B).


def clear_physics():
    """Minutes from a departure to the next arrival at the stop on the same platform track, from the train runs of model/headway.py:
    the leaving TGV's tail clears the platform and the overlap, the route is set again (T_SYS), and the next train runs in to its stop,
    either already rolling at the speed over the points (least) or from rest at the signal before the points (most)."""
    acc, brk = H.PERF['central']['tgv']; Lt = H.LEN['tgv']; vt = H.V_THROAT / 3.6
    leave = H.profile(Lt + H.OVERLAP + 5, acc, brk, 0.0, 99.0, [(0, Lt + H.OVERLAP + 5, vt)])['t'][int(Lt + H.OVERLAP)]
    best = H.profile(Lt, acc, brk, vt, 0.0, [(0, Lt, vt)])['t'][-1]
    worst = H.profile(Lt + H.THROAT[H.V_THROAT], acc, brk, 0.0, 0.0, [(0, Lt + H.THROAT[H.V_THROAT], vt)])['t'][-1]
    return [(leave + H.T_SYS + best) / 60.0, (leave + H.T_SYS + worst) / 60.0]


def clear(kind):
    """Seconds a platform track stays empty after a departure (CLEAR_COUNT); regional trains as model/ter_timetable.py if shorter."""
    return 60.0 * (CLEAR_COUNT if kind == 'tgv' else min(CLEAR_COUNT, TER_GAP))


FAST_VMAX = float(os.environ.get('FAST_VMAX', 100))     # km/h, the most a late train runs between two stations (the tunnels as drawn)
FAST_VT = int(os.environ.get('FAST_VT', 60))            # km/h over the points (model/headway.py THROAT: 60 or 80)
_FAST = {}


def fast_run(s1, s2, kind):
    """Seconds of the fastest run from a stop at s1 to a stop at s2 (model/headway.py: the drawn tunnel, the train's acceleration and
    braking, FAST_VT over the points, FAST_VMAX in the tunnel), with no regularity margin: what a late train may win back on the timed 6
    minutes. A train never runs faster than needed to be on time."""
    key = (frozenset((s1, s2)), kind)
    if key not in _FAST:
        km = H.TUBES[H.BETWEEN[frozenset((s1, s2))]]
        _FAST[key] = H.between(kind, km, 'central', FAST_VT, FAST_VMAX / 3.6)[0]['t'][-1]
    return _FAST[key]


def run_time(tr, d1):
    """Seconds from d1 to the arrival at the second station: the timed run, or less for a late train, down to the fastest run."""
    timed = tr['a2'] - tr['d1']
    return max(min(timed, fast_run(tr['s1'], tr['s2'], tr['kind'])), tr['a2'] - d1)


LAYOUT = os.environ.get('STATION_LAYOUT', 'mixed')    # the platforms of each level (model/dispatch.py LAYOUTS). The plan, as drawn ('mixed', Charles's
# choice of 11 Dec 2026): three TGV tracks a level (four at Gare de Lyon, one shared with regional trains), every track 400 m and open to every
# train. 'plain': the same, each kind on its own tracks. 'extra' and 'both' (a fourth TGV track a level, tried in annex I1) need the drawing of
# 11 Dec 2026 with four TGV tracks a level (commit c8c630c: model/stations_spec.py 'five' and 'four').
MIXED = False
TGV_PER_LEVEL = {'plain': 3, 'mixed': 3, 'extra': 4, 'both': 4}


def apply_layout(layout=None):
    """After L.setup(): as many TGV platform tracks a level as the layout has (the drawn ones beyond are taken out), and every track open to
    every train ('mixed', 'both')."""
    global MIXED
    layout = layout or LAYOUT; want = TGV_PER_LEVEL[layout]
    for st in ('NE', 'MP', 'LY'):
        for lv in L.DRAW[st]['levels'].values():
            if 'tracks' in lv:
                tr = list(lv['tracks'])
                if tr.count('TGV') < want:
                    raise ValueError('layout %r needs %d TGV tracks a level; the stations are drawn with %d' % (layout, want, tr.count('TGV')))
                while tr.count('TGV') > want:
                    i = max(i for i, t in enumerate(tr) if t == 'TGV') if tr[0] != 'TGV' else tr.index('TGV')
                    del tr[i]
                lv['tracks'] = tr
    MIXED = layout in ('mixed', 'both')
    return layout


def options(st, half, kind):
    """Platform tracks a train of this kind may take on its level: TGV its TGV tracks; TER its TER tracks and, at Nord-Est, the TGV ones;
    with MIXED every track of the level, its own kind first."""
    pos, _ = L.side_rank(st, half)
    if MIXED:
        tg = sorted(k for k in pos if k[0] == 'tgv'); te = sorted(k for k in pos if k[0] == 'ter' and k not in tg); seen = set(); out = []
        for k in (tg + te if kind == 'tgv' else te + tg):
            if pos[k] not in seen: seen.add(pos[k]); out.append(k)
        return out
    tg = sorted(k for k in pos if k[0] == 'tgv'); te = sorted(k for k in pos if k[0] == 'ter' and k[1] < BASE_TRACKS[st])
    return tg if kind == 'tgv' else te + (tg if st in SHARE else [])


STOP_MIN = {'tgv': float(os.environ.get('DWELL_TGV', 8)), 'ter': float(os.environ.get('DWELL_TER', 6))}
# minutes a train actually stands at a platform, at least: a TGV is timed 7 minutes, the absolute minimum to get off and on, and is counted
# 8, one minute of margin (Charles, 11 Dec 2026); a regional train timed 5 is counted 6. With CLEAR_COUNT this leaves 2 minutes of each
# 12-minute place free, where a train may stay longer if it must. A train never leaves before its time.


def route(world, tr, ready, max_wait):
    """The earliest path of one train that reaches Paris at `ready` (s): arrival at the first station as early as its approach track,
    a platform track and the fan allow; then it waits at the platform, after its shortest stop, for the first departure that finds the
    tunnel, a platform track at the second station and the fans free; the same again out of Paris. Returns the times and tracks, or None."""
    k = tr['kind']; s1, s2 = tr['s1'], tr['s2']; run = tr['a2'] - tr['d1']
    stop1 = max(STOP_MIN[k] * 60, 0.0); stop2 = STOP_MIN[k] * 60; cl = clear(k)
    o1 = [tr['trk1']] + [o for o in options(s1, 'in', k) if o != tr['trk1']]
    o2 = [tr['trk2']] + [o for o in options(s2, 'out', k) if o != tr['trk2']]
    key_in, key_tun, key_out = L.TRACK_INTO[(s1, tr['from'])], L.TRACK_FROM[(s1, s2)], L.TRACK_FROM[(s2, tr['to'])]
    a1 = ready
    while a1 <= ready + max_wait:
        if world.tunnel_ok(key_in, a1, k):
            for t1 in o1:
                if not world.fan_ok(s1, 'in', 'arr', a1, tr['from'], k, t1): continue
                d1 = max(a1 + stop1, tr['d1'] if a1 <= tr['a1'] else a1 + stop1)   # a train on time keeps its departure
                while world.plat_ok((s1, 'in', t1), a1, d1 + cl) and d1 <= a1 + stop1 + 1800:
                    a2 = d1 + run_time(tr, d1)
                    if world.tunnel_ok(key_tun, d1, k) and world.exit_ok(key_tun, d1, a2, k) and world.fan_ok(s1, 'in', 'dep', d1, s2, k, t1):
                        for t2 in o2:
                            if not world.fan_ok(s2, 'out', 'arr', a2, s1, k, t2): continue
                            d2 = max(a2 + stop2, tr['d2'] if a2 <= tr['a2'] else a2 + stop2)
                            while world.plat_ok((s2, 'out', t2), a2, d2 + cl) and d2 <= a2 + stop2 + 1800:
                                if world.tunnel_ok(key_out, d2, k) and world.fan_ok(s2, 'out', 'dep', d2, tr['to'], k, t2):
                                    return a1, d1, a2, d2, t1, t2
                                d2 += STEP
                    d1 += STEP
        a1 += STEP
    return None


def put(world, tr, a1, d1, a2, d2, t1, t2):
    k = tr['kind']; s1, s2 = tr['s1'], tr['s2']
    for key, t in ((L.TRACK_INTO[(s1, tr['from'])], a1), (L.TRACK_FROM[(s1, s2)], d1), (L.TRACK_FROM[(s2, tr['to'])], d2)): world.tun.setdefault(key, []).append((t, k))
    world.tex.setdefault(L.TRACK_FROM[(s1, s2)], []).append((d1, a2, k))
    for st, half, a, d, trk in ((s1, 'in', a1, d1, t1), (s2, 'out', a2, d2, t2)): world.plat.setdefault((st, half, trk), []).append((a, d + clear(k)))
    for st, half, move, t, stem, trk in World.moves(tr, a1, d1, a2, d2, t1, t2):
        pos, side = L.side_rank(st, half); w = world.W['%s %s %s %s' % (st, move, stem, k)]
        world.fan.setdefault((st, half, move), []).append((stem, side.get(L.tube_name(st, half, stem), 0), pos[trk], (t + w[0], t + w[1])))


def simulate(trains, need, W, delays, policy='protect', max_wait=5400.0):
    """Places the trains on the drawn stations. policy 'protect' (the rule of operation of the plan): the trains on time keep their
    paths; then each late train, in the order it reaches Paris, takes the earliest path left (route). 'fcfs': every train, on time or
    late, in the order it reaches Paris, takes the earliest path (a late train ahead can then hold a train on time). Returns, for each
    train, (its delay on reaching Paris, the delay Paris adds to it on leaving, its kind, its hour), and the trains with no path."""
    world = World(need, W); order = list(range(len(trains)))
    if policy == 'protect':
        for i, tr in enumerate(trains):
            if delays[i] <= 0: world.place(tr, 0.0, tr['trk1'], tr['trk2'])
        order = [i for i in order if delays[i] > 0]
    order.sort(key=lambda i: (trains[i]['a1'] + delays[i], trains[i]['a1']))
    res = []; lost = 0
    for i in order:
        tr = trains[i]; d = delays[i]; r = route(world, tr, tr['a1'] + d, max_wait)
        if r is None: lost += 1; continue
        put(world, tr, *r)
        res.append((d, r[3] - tr['d2'] - d, tr['kind'], tr['h'], r[3] - tr['d2']))
    if policy == 'protect': res += [(0.0, 0.0, trains[i]['kind'], trains[i]['h'], 0.0) for i in range(len(trains)) if delays[i] <= 0]
    return res, lost


def stats(xs):
    xs = sorted(xs); n = len(xs)
    q = lambda p: xs[min(n - 1, int(p * n))] if n else None
    return {'n': n, 'mean': sum(xs) / n if n else None, 'p50': q(0.5), 'p90': q(0.9), 'p99': q(0.99), 'max': xs[-1] if n else None,
            'zero': sum(1 for x in xs if x <= 1e-6) / n if n else None, 'over2': sum(1 for x in xs if x > 120) / n if n else None,
            'over5': sum(1 for x in xs if x > 300) / n if n else None}


def run_case(trains, need, W, mu, sig, late_scale, small, seed, policy='fcfs'):
    global SMALL
    keep = SMALL; SMALL = small; rng = random.Random(seed); rows = []; lost = 0; n_count = 0; n_late = 0
    for day in range(DAYS):
        delays = [draw(rng, mu, sig, late_scale) for _ in trains]
        res, lo = simulate(trains, need, W, delays, policy); lost += lo
        mid = [r for r in res if 1 <= r[3] <= HOURS - 2]
        rows += mid; n_count += sum(1 for t in trains if 1 <= t['h'] <= HOURS - 2); n_late += sum(1 for i, t in enumerate(trains) if 1 <= t['h'] <= HOURS - 2 and delays[i] > 0)
    SMALL = keep
    waits = [r[1] for r in rows]; ontime_w = [r[1] for r in rows if r[0] <= 0]; small_w = [r[1] for r in rows if r[0] < THRESHOLD * 60]; big_w = [r[1] for r in rows if r[0] >= THRESHOLD * 60]
    return {'trains': n_count, 'late': n_late, 'late_share': n_late / n_count, 'lost': lost, 'wait': stats(waits), 'wait_ontime': stats(ontime_w), 'wait_small': stats(small_w), 'wait_big': stats(big_w),
            'wait_tgv': stats([r[1] for r in rows if r[2] == 'tgv']), 'wait_ter': stats([r[1] for r in rows if r[2] == 'ter']),
            'added_min_per_train': sum(waits) / 60.0 / n_count, 'exit_late': stats([r[4] for r in rows if r[0] > 0]), 'entry_late': stats([r[0] for r in rows if r[0] > 0]),
            'exit_over5': sum(1 for r in rows if r[4] > 300) / len(rows), 'entry_over5': sum(1 for r in rows if r[0] > 300) / len(rows),
            'exit_over15': sum(1 for r in rows if r[4] > 900) / len(rows), 'entry_over15': sum(1 for r in rows if r[0] > 900) / len(rows)}


# --- disrupted days -----------------------------------------------------------------------------------------------------------------
def closures(hour, need):
    """A line beyond Paris closed, or a tunnel of the triangle closed: the trains concerned and where they go."""
    out = {'lines': {}, 'tunnels': {}}
    trains = [(k, t) for k, lst in hour.items() for t in lst]
    for line, y in YARDS.items():
        inb = [x for x in trains if x[1]['from'] == line]; outb = [x for x in trains if x[1]['to'] == line]
        # trains that should go out to the closed line run out empty to the yard beyond the mouth and come back in the paths of the cancelled
        # trains of that line: the paths are there (the same number each way), the time to turn decides how soon they serve again
        D = H.TUBES[{'N': 'north', 'E': 'east', 'A': 'atlantic', 'S': 'southeast'}[line]]
        cycle = 2 * (y['km'] / YARD_KMH * 60.0) + TURN_MIN
        out['lines'][line] = {'yard': y['name'], 'trains_in': len(inb), 'trains_out': len(outb), 'turn_cycle_min': cycle, 'paths_back': len(inb),
                              'fits': len(outb) <= len(inb), 'sets_at_yard': math.ceil(len(outb) * cycle / 60.0)}
    for pair in (('NE', 'MP'), ('NE', 'LY'), ('MP', 'LY')):
        hit = [x for x in trains if {x[1]['stops'][0]['st'], x[1]['stops'][1]['st']} == set(pair)]
        # a train that cannot take the closed tunnel goes on to the third station: it arrives on that station's level for trains leaving
        # Paris, so it must run out to the yard of that station's line, turn, come back on the level for trains coming in, and leave for its
        # destination. The extra trains on that station's approach tunnel, each way, against the 2-minute paths left free
        third = ({'NE', 'MP', 'LY'} - set(pair)).pop(); line = {'NE': 'N', 'MP': 'A', 'LY': 'S'}[third]
        key_out = L.TRACK_FROM.get((third, line)); key_in = L.TRACK_INTO.get((third, line))
        loads = {}
        for nm, key in (('out', key_out), ('in', key_in)):
            if key is None: continue
            base = sum(1 for k, t in trains if (nm == 'out' and t['stops'][1]['st'] == third and t['to'] == line) or (nm == 'in' and t['stops'][0]['st'] == third and t['from'] == line))
            loads[nm] = {'trains': base, 'extra': len(hit), 'share_2min': (base + len(hit)) * 2.0 / 60.0}
        y = YARDS[line]; detour = 6.0 + 2 * (y['km'] / YARD_KMH * 60.0 + H.TUBES[{'N': 'north', 'A': 'atlantic', 'S': 'southeast'}[line]] / YARD_KMH * 60.0) + TURN_MIN + 7.0 + 6.0
        out['tunnels']['-'.join(pair)] = {'trains': len(hit), 'via': third, 'yard': y['name'], 'loads': loads, 'extra_min': detour - 6.0,
                                         'fits_uic': all(v['share_2min'] <= H.UIC_PEAK for v in loads.values()),
                                         'fits_all': all(v['share_2min'] <= 1.0 for v in loads.values()),
                                         'max_through': min([int(H.UIC_PEAK * 30) - v['trains'] for v in loads.values()] + [len(hit)])}
    # one track of a tunnel of the triangle blocked: the other track carries both ways between the two crossovers
    for pair, tube in ((('NE', 'MP'), 'nemont'), (('NE', 'LY'), 'nelyon'), (('MP', 'LY'), 'link')):
        km = H.TUBES[tube]
        bore = km - sum(L.DRAW[st]['tubes'][L.tube_name(st, 'in', o)]['s'][-1] / 1000.0 + (H.LEN['tgv'] + H.STOP_CLEAR + H.THROAT[H.V_THROAT]) / 1000.0
                        for st, o in ((pair[0], pair[1]), (pair[1], pair[0])))
        cross = (bore + H.LEN['tgv'] / 1000.0) / (XOVER_KMH if bore < 1.5 else H.V_LINE * 3.6 * 0.8) * 60.0 + 1.0       # minutes for one train to clear the single track
        cycle = 2 * (cross + (BATCH - 1) * H.N.PATH_MIN)
        each = BATCH * 60.0 / cycle
        need = max(sum(1 for k, lst in hour.items() for t in lst if (t['stops'][0]['st'], t['stops'][1]['st']) == d) for d in (pair, pair[::-1]))
        out['tunnels']['-'.join(pair)]['single_track'] = {'bore_km': bore, 'clear_min': cross, 'cycle_min': cycle, 'per_hour_each_way': each, 'needed_each_way': need, 'share': min(1.0, each / need)}
    return out


BASE_TRACKS = {'NE': 2, 'MP': 2, 'LY': 1}
SHARE = {'NE'}
TER_GAP = 2.0


def main():
    global TER_GAP
    Hh = L.setup(); apply_layout(); ter = json.load(open(os.path.join(HERE, 'inputs', 'ter_timetable.json'))); TER_GAP = ter['params']['gap']
    need = L.need_table('rule', 'rule'); W = L.windows('rule', 'rule')
    mu, sig = lognormal_fit(); hour = Hh['full']; trains = trains_of(hour, HOURS)
    out = {'params': {'sncf': SNCF, 'small': SMALL, 'threshold': THRESHOLD, 'days': DAYS, 'hours': HOURS, 'step': STEP, 'mu': mu, 'sigma': sig,
                      'yards': YARDS, 'turn_min': TURN_MIN, 'yard_kmh': YARD_KMH, 'stop_min': STOP_MIN, 'clear_min': CLEAR_COUNT, 'clear_physics': clear_physics(), 'fast_vmax': FAST_VMAX, 'fast_vt': FAST_VT, 'layout': LAYOUT, 'batch': BATCH, 'xover_kmh': XOVER_KMH, 'case': 'rule', 'hour': 'full', 'trains_per_hour': len(trains) // HOURS},
           'cases': {}}
    cases = {'normal': (1.0, SMALL), 'more_small': (1.0, 0.40), 'bad_day': (2.0, 0.40), 'very_bad_day': (3.0, 0.50)}
    for name, (scale, small) in cases.items():
      for policy in ('fcfs', 'protect'):
        out['cases'][name + '_' + policy] = dict(run_case(trains, need, W, mu, sig, scale, small, 7, policy), late_scale=scale, small=small, policy=policy)
        c = out['cases'][name + '_' + policy]
        print(name, policy, 'late', round(100 * c['late_share'], 1), '% | wait mean', round(c['wait']['mean'], 1), 's p90', c['wait']['p90'], 'p99', c['wait']['p99'], 'max', c['wait']['max'],
              '| zero', round(100 * c['wait']['zero']), '% over5', round(100 * c['wait']['over5'], 1), '% | lost', c['lost'], '| min/train', round(c['added_min_per_train'], 3), '| >5 in/out', round(100 * c['entry_over5'], 1), round(100 * c['exit_over5'], 1), '| >15 in/out', round(100 * c['entry_over15'], 1), round(100 * c['exit_over15'], 1))
    out['closures'] = closures(hour, need)
    print(json.dumps(out['closures'], indent=1))
    json.dump(out, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
