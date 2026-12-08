"""The timetable replayed on the stations as they are drawn in three dimensions: every train, block by block, on the real depths and
slopes of the tunnels, through the fans of points of the two platform levels of each station.

    python3 model/levels.py        # -> src/data/levels.json and model/inputs/level_windows.json (about three minutes)

model/headway.py checks two trains that follow each other on one tunnel track, with straight approach slopes and level tunnels between
the stations; model/throat.py checks the ends of the stations as if each were drawn on one level. Since 7 December 2026 the stations are
drawn (model/stations_spec.py, model/stations3d.py): each TGV station has two platform levels, one for each direction of travel, and
each tunnel between two stations, and each approach tunnel, is two single-track tubes that leave the two levels and join into one
two-track tunnel in a chamber further on. So, by construction:
- an arriving train and a departing train never use the same piece of track at a station end: they are on two levels, and where their
  tubes cross, one passes over the other (model/stations3d.py checks at least 4 m of ground between them);
- on one level, trains of two tunnels only join (arrivals: the two tubes meet in the fan of points that spreads them over the platform
  tracks) or part (departures). Two such trains are in conflict only when the platform track of one lies on the other's side of the level:
  their routes then cross inside the fan. This script takes the side of each tube and the order of the tracks from the drawing.

What this script does, for each of the three hours of the timetable (model/table_timetable.py for the TGVs, model/ter_timetable.py for
the regional trains):
1. builds the rail level along every tunnel track, each way, from the drawing: the platforms and the fan of points level, the tube to the
   chamber, the two-track tunnel, and a straight grade between the drawn parts (to the surface at the mouth of an approach tunnel);
2. runs every kind of train metre by metre on it, with gravity on the slopes (model/headway.py's method and trains), and checks the six
   minutes between two stations with the running-time margin of the plan;
3. replays the hour on the 14 tunnel tracks, block by block (blocking times, UIC code 406): the least time each pair of trains needs,
   against the time the timetable gives it; and the share of the hour each track is taken;
4. replays the hour on the fans of points of every level: for each pair of trains of two tunnels whose routes cross, the time each holds
   the crossing, and whether the two overlap;
5. writes the times each kind of train holds each crossing (model/inputs/level_windows.json): model/ter_timetable.py reads them, so the
   regional trains are placed where they cross nothing.
Every figure that is not from the model, the drawing or a source is marked ASSUMPTION.
"""
import contextlib, io, json, math, os
import numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import headway as H
    import stations3d as S3
    import nordest as N
    from stations_spec import specs

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'src', 'data', 'levels.json')
WIN = os.path.join(HERE, 'inputs', 'level_windows.json')

KEY = {'NE': 'nordest', 'MP': 'montparnasse', 'LY': 'lyon'}
# which drawn level takes the trains that come from outside Paris ('in' in the timetable) at each station: the names in stations_spec
# ('upper half: trains towards Montparnasse and Gare de Lyon' at Nord-Est...)
IN_LEVEL = {'NE': 'A', 'MP': 'B', 'LY': 'B'}
OUTER_TUBE = {'N': 'N', 'E': 'E', 'A': 'AT', 'S': 'SE'}          # the tube of each line beyond Paris, as named in the drawing
# Steepest straight grade allowed between the chamber of an approach tunnel and its mouth (ASSUMPTION; the drawing keeps 35 per mille in
# its tubes, high-speed lines go up to 35 (LGV Sud-Est), 25 is common on approaches where trains brake to stop). When the plan's length of
# an approach tunnel (nordest.CORRIDOR_KM) is too short for it at the drawn depth, the mouth moves further out and the extra length is counted.
APPROACH_GRADE = 0.025
ZONE = 100.0                    # m of track a crossing in a fan of points takes (as model/throat.py; ASSUMPTION)
CASES = (('central', 'auto'), ('central', 'long'), ('rule', 'rule'), ('cautious', 'auto'))
ENVELOPE = ('rule_rule', 'central_auto', 'central_long')
# Running-time margins published for French lines: + 5 % of the running time on high-speed lines, + 4.5 minutes per 100 km on classic
# lines (FNAUT 2017, from SNCF's rules); SBB and SNCF Réseau 5 to 7 % (Elie Arnal, SMA, 18 Nov 2026). The plan keeps 7 % on the 6-minute
# runs (model/timetable.py MARGIN), the top of that range.
MARGINS = {'lgv': 0.05, 'classic_min_per_100km': 4.5, 'range': (0.05, 0.07), 'plan': H.MARGIN - 1.0}


# --- 1. the drawing ---------------------------------------------------------------------------------------------------------------------
def drawing():
    """The three TGV stations as drawn: for each, its levels (rail depth, tracks from -y to +y) and its tubes (rail level along the
    tube from the fan of points outwards, the side of the level they leave from, the two-track tunnel they join)."""
    nej = json.load(open(S3.NE_JSON)); th = json.load(open(S3.THROAT_JSON))
    S3.LEN.update({'TGV': float(nej['len']['hs']), 'TGV/TER': float(nej['len']['hs']), 'TER': float(nej['len']['ter']), 'RER G': float(nej['len']['sub']),
                   'RER F': float(nej['len']['sub']), 'RER D': float(nej['len']['sub'])})
    sp = specs(nej); keep = S3.tunnels; got = {}
    def spy(F, M, s, exits):
        r = keep(F, M, s, exits); got['tun'] = r; got['exits'] = exits; return r
    S3.tunnels = spy
    out = {}
    try:
        for st, key in KEY.items():
            with contextlib.redirect_stdout(io.StringIO()):
                _, fig = S3.station(key, sp[key], th)
            levels = {}
            for lv in sp[key]['levels']:
                if lv['id'] not in ('A', 'B'): continue
                _, tracks, _ = S3.lay(lv['seq'])
                levels[lv['id']] = {'rail': lv['rail'], 'tracks': [k for k, _ in tracks], 'ends': lv['ends']}
            tubes = {}
            for tid, t in got['tun'].items():
                if t.get('bore') and tid not in [x.get('joins') for x in got['tun'].values()]: continue
                tubes[tid] = {'s': [float(x) for x in t['s']], 'z': [float(x) for x in t['z']], 'joins': t.get('joins'), 'bore': bool(t.get('bore')),
                              'y': float(got['exits'][tid]['p'][1]) if tid in got['exits'] else None, 'gmax': float(t['gmax'])}
            out[st] = {'levels': levels, 'tubes': tubes, 'fig': {k: fig[k] for k in ('rail_up', 'rail_low', 'n_cross', 'min_own', 'min_old', 'fan_max')}}
    finally:
        S3.tunnels = keep
    return out


def level_of(st, half): return IN_LEVEL[st] if half == 'in' else ('B' if IN_LEVEL[st] == 'A' else 'A')


def tube_name(st, half, stem):
    """The drawn tube of a train of one half of a station, towards or from stem (another station, or a line beyond Paris)."""
    return level_of(st, half) + '_' + OUTER_TUBE.get(stem, stem)


def chain(D, st, tid, outward_from, bore=True):
    """Points (x, z) of the drawn part near one station, x along the run: outward_from is the x where the tube leaves the fan of points,
    sign +1 if the run goes away from the station, -1 if it comes towards it. bore: add the drawn two-track tunnel after the tube (not
    for an approach tunnel: its drawn part ends where the drawing ends, not at the mouth, so the grade from the chamber to the mouth is
    taken straight)."""
    x0, sgn = outward_from
    t = DRAW[st]['tubes'][tid]; pts = [(x0 + sgn * s, z) for s, z in zip(t['s'], t['z'])]
    if t['joins'] and bore:
        b = DRAW[st]['tubes'][t['joins']]; xe = pts[-1][0]
        pts += [(xe + sgn * s, z) for s, z in zip(b['s'][1:], b['z'][1:])]
    return pts


def level_profile(track):
    """Rail level z(x) along one tunnel track, each way: (key, way) as model/headway.py names them. Returns (D, xs, zs)."""
    (tube, use), way = track
    D = H.TUBES[tube] * 1000.0; th = H.THROAT[H.V_THROAT]; arr_end = D - H.LEN['tgv'] - H.STOP_CLEAR - th
    if use in ('in', 'out') and APPROACH_GRADE:
        st = way.split()[1] if use == 'in' else way.split()[0]; line = way.split()[0] if use == 'in' else way.split()[1]
        t = DRAW[st]['tubes'][tube_name(st, use, line)]
        need = H.LEN['tgv'] + H.STOP_CLEAR + th + t['s'][-1] + abs(t['z'][-1]) / APPROACH_GRADE
        if need > D: D = need; arr_end = D - H.LEN['tgv'] - H.STOP_CLEAR - th
    pts = []
    if use == 'tun':
        a, b = way.split()
        ra, rb = DRAW[a]['levels'][level_of(a, 'in')]['rail'], DRAW[b]['levels'][level_of(b, 'out')]['rail']
        near = chain(D, a, tube_name(a, 'in', b), (th, 1)); far = chain(D, b, tube_name(b, 'out', a), (arr_end, -1))
        pts = [(0.0, ra), (th, ra)] + near + far[::-1] + [(arr_end, rb), (D, rb)]
    elif use == 'in':
        line, st = way.split(); r = DRAW[st]['levels'][level_of(st, 'in')]['rail']
        far = chain(D, st, tube_name(st, 'in', line), (arr_end, -1), bore=False)
        pts = [(0.0, 0.0)] + far[::-1] + [(arr_end, r), (D, r)]
    else:
        st, line = way.split(); r = DRAW[st]['levels'][level_of(st, 'out')]['rail']
        near = chain(D, st, tube_name(st, 'out', line), (th, 1), bore=False)
        pts = [(0.0, r), (th, r)] + near + [(D, 0.0)]
    pts.sort(key=lambda p: p[0])
    xs = np.array([p[0] for p in pts]); zs = np.array([p[1] for p in pts])
    keep = np.concatenate([[True], np.diff(xs) > 0.5]); xs, zs = xs[keep], zs[keep]
    return D, xs, zs


def slopes(D, xs, zs, step=20.0):
    """The rail level as slopes [(from m, to m, rise per m)] every `step` metres, positive when the train climbs."""
    g = np.arange(0.0, D + step, step); z = np.interp(g, xs, zs); out = []
    for i in range(len(g) - 1):
        out.append((g[i], min(g[i + 1], D), (z[i + 1] - z[i]) / step))
    return out


# --- 2. the runs --------------------------------------------------------------------------------------------------------------------
def run(track, kind, perf, vmax=None):
    """One kind of train on one tunnel track, each way, on the drawn rail levels: model/headway.py's between / arriving / leaving with
    the slopes of the drawing instead of straight ones. Returns the profile (and, between two stations, the fastest run)."""
    (tube, use), way = track
    D, xs, zs = PROF[track]; sl = SLOPES[track]
    acc, brk = H.PERF[perf][kind]; L = H.LEN[kind]; th = H.THROAT[H.V_THROAT]; v = H.V_THROAT / 3.6
    if use == 'tun':
        caps = lambda top: [(0, th + L, v), (D - H.LEN['tgv'] - H.STOP_CLEAR - th, D, v), (0, D, top)]
        fast = H.profile(D, acc, brk, 0.0, 0.0, caps(H.V_LINE), sl)
        if fast['t'][-1] >= H.RUN: return fast, fast['t'][-1]
        lo, hi = 20 / 3.6, H.V_LINE
        for _ in range(30):
            mid = (lo + hi) / 2
            if H.profile(D, acc, brk, 0.0, 0.0, caps(mid), sl)['t'][-1] > H.RUN: lo = mid
            else: hi = mid
        p = H.profile(D, acc, brk, 0.0, 0.0, caps(hi), sl); p['cruise'] = hi
        return p, fast['t'][-1]
    va = H.V_APPROACH / 3.6; r = D - H.LEN['tgv'] - H.STOP_CLEAR - th
    if use == 'in': return H.profile(D, acc, brk, va, 0.0, [(r, D, v), (0, D, va)], sl), None
    return H.profile(D, acc, brk, 0.0, va, [(0, th + L, v), (0, D, va)], sl), None


_runs = {}
def prof(track, kind, perf):
    k = (track, kind, perf)
    if k not in _runs: _runs[k] = run(track, kind, perf)
    return _runs[k]


# --- 3. the tunnel tracks, block by block -------------------------------------------------------------------------------------------
def tracks_of(hours):
    out = set()
    for hour in hours.values():
        for k, w in H.events(hour): out.add((tuple(k.rsplit('_', 1)), w))
    return sorted(out)


def need_table(perf, sig):
    """Least seconds between two trains, by tunnel track and way, and by kind of the first and of the second."""
    out = {}
    for track in TRACKS:
        (tube, use), way = track; km = PROF[track][0] / 1000.0; row = {}
        for a in ('tgv', 'ter'):
            for b in ('tgv', 'ter'):
                pa, pb = prof(track, a, perf)[0], prof(track, b, perf)[0]
                if use == 'tun': h, where = H.least(pa, pb, (a, b), perf, sig, H.blocks(km, sig, H.V_THROAT, True, True), 'start')
                elif use == 'in': h, where = H.least(pa, pb, (a, b), perf, sig, H.blocks(km, sig, H.V_THROAT, False, True), 'stop')
                else: h, where = H.least(pa, pb, (a, b), perf, sig, H.blocks(km, sig, H.V_THROAT, True, False), 'start')
                row[a + '_' + b] = {'s': h, 'at': where}
        out[track] = row
    return out


def replay(hour, table):
    rows = []
    for (key, way), lst in sorted(H.events(hour).items()):
        lst = sorted(lst); n = len(lst); taken = 0.0; worst = None; short = 0
        tube, use = key.rsplit('_', 1)
        for i in range(n):
            (t1, k1), (t2, k2) = lst[i], lst[(i + 1) % n]
            gap = (t2 - t1) % 3600 or 3600.0
            need = table[((tube, use), way)][k1 + '_' + k2]['s']; taken += need
            if gap < need - 1e-6: short += 1
            if worst is None or gap - need < worst['spare']: worst = {'gap': gap, 'need': need, 'spare': gap - need, 'first': k1, 'second': k2, 'minute': t1 / 60.0}
        rows.append({'tube': tube, 'use': use, 'way': way, 'trains': n, 'taken': taken / 3600.0, 'short': short, 'worst': worst})
    return rows


# --- 4. the fans of points of each level --------------------------------------------------------------------------------------------
def hold(move, st, stem, kind, perf, sig, u0, u1):
    """Seconds (from the stop for an arrival, from the start for a departure) during which a train holds the piece of track u0 to u1
    metres beyond the end of the platforms: model/throat.py's hold, on the drawn slopes."""
    react = H.SIGNAL[sig]['react']; L = H.LEN[kind]
    if move == 'arr':
        track = TRACK_INTO[(st, stem)]; p = prof(track, kind, perf)[0]; D = PROF[track][0]
        xd = D - H.LEN['tgv'] - H.STOP_CLEAR; end = p['t'][-1]
        return (H.needs(p, xd - u1) - react - end, H.at(p, xd - u0 + L) - end + H.T_SYS)
    track = TRACK_FROM[(st, stem)]; p = prof(track, kind, perf)[0]
    return (-(H.T_SYS + H.T_POINTS), H.at(p, u1 + L) + H.T_SYS)


def windows(perf, sig):
    """For every station, level end and tube: the seconds each kind of train holds the crossing in the middle of the fan of points."""
    th = H.THROAT[H.V_THROAT]; u0, u1 = th / 2 - ZONE / 2, th / 2 + ZONE / 2; out = {}
    for (st, stem), track in TRACK_INTO.items():
        for kind in ('tgv', 'ter'): out['%s arr %s %s' % (st, stem, kind)] = hold('arr', st, stem, kind, perf, sig, u0, u1)
    for (st, stem), track in TRACK_FROM.items():
        for kind in ('tgv', 'ter'): out['%s dep %s %s' % (st, stem, kind)] = hold('dep', st, stem, kind, perf, sig, u0, u1)
    return out


def side_rank(st, half):
    """Positions across the level (from -y to +y) of its tracks, named as the timetable names them ((kind, number)), and the side of
    each tube at each end: +1 if the tube leaves from the +y side of the level, -1 from the -y side, 0 if it is alone at its end."""
    lv = DRAW[st]['levels'][level_of(st, half)]
    kinds = lv['tracks']; pos = {}; n = {'TGV': 0, 'TER': 0}
    for i, k in enumerate(kinds):
        kk = 'TGV' if k.startswith('TGV') and k != 'TGV/TER' else ('TER' if k == 'TER' else 'TGV/TER')
        if kk == 'TGV/TER':
            pos[('ter', 0)] = i; n['TGV'] += 1; pos[('tgv', n['TGV'])] = i          # Gare de Lyon: the fourth track takes the TER
        elif kk == 'TER': pos[('ter', n['TER'])] = i; n['TER'] += 1
        else: n['TGV'] += 1; pos[('tgv', n['TGV'])] = i
    ters = [v for k, v in pos.items() if k[0] == 'ter']
    if st == 'NE' and ters:                     # a third TER track (the option of the hour 'max'): beside the other two, on the outside
        pos[('ter', 2)] = max(pos.values()) + 1 if max(ters) == max(pos.values()) else min(pos.values()) - 1
    side = {}
    for end, names in lv['ends'].items():
        for i, nm in enumerate(names): side[nm] = 0 if len(names) == 1 else (1 if i == 0 else -1)
    return pos, side


def moves(hour):
    """Every train at every station: (station, half) -> [(arrival s, departure s, kind, from, to, track)]."""
    out = {}
    for kind, trains in hour.items():
        for t in trains:
            a, b = t['stops']; s1, s2 = a['st'], b['st']
            ka = ('tgv', a['tgv_track']) if 'tgv_track' in a else (kind, a['track'])        # a TER on a free place of a TGV track
            kb = ('tgv', b['tgv_track']) if 'tgv_track' in b else (kind, b['track'])
            out.setdefault((s1, 'in'), []).append((a['arr_abs'] * 60, a['dep_abs'] * 60, kind, t['from'], s2, ka))
            out.setdefault((s2, 'out'), []).append((b['arr_abs'] * 60, b['dep_abs'] * 60, kind, s1, t['to'], kb))
    return out


def gap(a, b):
    """Seconds in hand between two blocking times in an hour that repeats (negative: they overlap)."""
    best = 1e9
    for k in (-3600, 0, 3600):
        best = min(best, max(b[0] + k - a[1], a[0] - b[1] - k))
    return best


def fan_conflicts(hour, W):
    """Every pair of trains of two tunnels whose routes cross in a fan of points of one level, and the seconds in hand between them."""
    res = []
    for (st, half), lst in sorted(moves(hour).items()):
        pos, side = side_rank(st, half); lvl = level_of(st, half)
        for move in ('arr', 'dep'):
            for i, m in enumerate(lst):
                for n in lst[i + 1:]:
                    sm, sn = (m[3], n[3]) if move == 'arr' else (m[4], n[4])
                    if sm == sn: continue
                    ta, tb = tube_name(st, half, sm), tube_name(st, half, sn)
                    ya, yb = side.get(ta, 0), side.get(tb, 0)
                    if ya == 0 or yb == 0: continue
                    pa, pb = pos[m[5]], pos[n[5]]
                    if pa == pb: continue
                    cross = (ya > yb and pa < pb) or (ya < yb and pa > pb)
                    if not cross: continue
                    wm = W['%s %s %s %s' % (st, move, sm, m[2])]; wn = W['%s %s %s %s' % (st, move, sn, n[2])]
                    tm, tn = (m[0], n[0]) if move == 'arr' else (m[1], n[1])
                    g = gap((tm + wm[0], tm + wm[1]), (tn + wn[0], tn + wn[1]))
                    res.append({'st': st, 'level': lvl, 'half': half, 'move': move, 'a': {'t': tm / 60, 'kind': m[2], 'tube': ta, 'track': list(m[5])},
                                'b': {'t': tn / 60, 'kind': n[2], 'tube': tb, 'track': list(n[5])}, 'hand': g})
    return res


# --- main ---------------------------------------------------------------------------------------------------------------------------
DRAW = PROF = SLOPES = TRACKS = TRACK_INTO = TRACK_FROM = None


def setup():
    global DRAW, PROF, SLOPES, TRACKS, TRACK_INTO, TRACK_FROM
    DRAW = drawing(); Hh = H.hours(); TRACKS = tracks_of(Hh)
    PROF = {t: level_profile(t) for t in TRACKS}; SLOPES = {t: slopes(*PROF[t]) for t in TRACKS}
    TRACK_INTO, TRACK_FROM = {}, {}
    for track in TRACKS:
        (tube, use), way = track; a, b = way.split()
        if use == 'tun': TRACK_FROM[(a, b)] = track; TRACK_INTO[(b, a)] = track
        elif use == 'in': TRACK_INTO[(b, a)] = track
        else: TRACK_FROM[(a, b)] = track
    return Hh


def approaches():
    """Each approach tunnel, each way: the corridor's length (nordest.CORRIDOR_KM), the steepest grade the drawn depth asks at that length,
    and the length at APPROACH_GRADE; the extra length and what it costs at the study's rates (nordest.RATE, with design, client, land
    and risk as for every other item)."""
    global APPROACH_GRADE
    keep = APPROACH_GRADE; out = {}
    for track in TRACKS:
        (tube, use), way = track
        if use == 'tun': continue
        was = H.TUBES[tube]; H.TUBES[tube] = N.CORRIDOR_KM[tube]          # the corridor's length before the approaches were lengthened
        APPROACH_GRADE = None; D0, xs, zs = level_profile(track); g0 = max(abs(g) for a, b, g in slopes(D0, xs, zs))
        APPROACH_GRADE = keep; D1, xs, zs = level_profile(track); g1 = max(abs(g) for a, b, g in slopes(D1, xs, zs))
        H.TUBES[tube] = was
        out[use + ' ' + way] = {'tube': tube, 'use': use, 'plan_km': D0 / 1000.0, 'grade_at_plan': g0, 'km': D1 / 1000.0, 'grade': g1, 'extra_km': (D1 - D0) / 1000.0}
    APPROACH_GRADE = keep
    by_tube = {}
    for v in out.values(): by_tube[v['tube']] = max(by_tube.get(v['tube'], 0.0), v['extra_km'])
    f = (1 + N.RATE['design'] + N.RATE['client'] + N.RATE['land']) * (1 + N.RATE['risk'])
    rate = N.RATE['tunnel_civil'] + N.RATE['tunnel_systems']
    return {'tracks': out, 'by_tube': by_tube, 'extra_km': sum(by_tube.values()), 'rate_bn_km': rate, 'gross_up': f,
            'counted_km': dict(N.APPROACH_EXTRA_KM), 'counted_total_km': sum(N.APPROACH_EXTRA_KM.values()),
            'counted': all(N.APPROACH_EXTRA_KM.get(t, 0.0) >= v - 0.01 for t, v in by_tube.items()),
            'cost_bn': sum(by_tube.values()) * rate * f, 'grade': APPROACH_GRADE, 'steepest_at_plan': max(v['grade_at_plan'] for v in out.values())}


def main():
    Hh = setup()
    out = {'params': {'zone': ZONE, 'in_level': IN_LEVEL, 'margins': MARGINS, 'throat': H.THROAT[H.V_THROAT], 'v_approach': H.V_APPROACH},
           'drawing': {}, 'tracks': {}, 'runs': {}, 'cases': {}, 'fans': {}}
    for st, d in DRAW.items():
        out['drawing'][st] = {'levels': {k: {'rail': v['rail'], 'tracks': v['tracks'], 'ends': v['ends']} for k, v in d['levels'].items()},
                              'tubes': {k: {'gmax': round(1000 * v['gmax'], 1), 'y': v['y'], 'joins': v['joins'], 'len': round(v['s'][-1])} for k, v in d['tubes'].items()},
                              'fig': d['fig']}
    for track in TRACKS:
        (tube, use), way = track; D, xs, zs = PROF[track]; sl = SLOPES[track]
        down = [-g for a, b, g in sl]; up = [g for a, b, g in sl]
        # steepest descent within the last 1.5 km before the stop (where trains brake), and overall
        brake_zone = [-g for a, b, g in sl if use != 'out' and b > D - 1500.0]
        out['tracks'][use + ' ' + way] = {'tube': tube, 'use': use, 'way': way, 'km': D / 1000.0, 'deepest': float(zs.min()),
                                          'steepest_down': 1000 * max(down + [0]), 'steepest_up': 1000 * max(up + [0]),
                                          'steepest_down_braking': 1000 * max(brake_zone + [0]),
                                          'z': [[round(float(x)), round(float(z), 1)] for x, z in zip(np.arange(0, D + 1, 100.0), np.interp(np.arange(0, D + 1, 100.0), xs, zs))]}
    for perf in ('central', 'cautious', 'rule'):
        out['runs'][perf] = {}
        for track in TRACKS:
            (tube, use), way = track
            if use != 'tun': continue
            for k in ('tgv', 'ter'):
                p, fast = prof(track, k, perf)
                out['runs'][perf][way + ' ' + k] = {'fastest': fast, 'with_margin': fast * H.MARGIN, 'holds': fast * H.MARGIN <= H.RUN + 1e-6,
                                                    'with_lgv_margin': fast * (1 + MARGINS['lgv']), 'spare_s': H.RUN - fast * H.MARGIN,
                                                    'cruise_kmh': p.get('cruise', H.V_LINE) * 3.6}
    for perf, sig in CASES:
        table = need_table(perf, sig); c = {'need': {}, 'hours': {}}
        vals = [(x['s'], tr, k) for tr, row in table.items() for k, x in row.items()]
        c['need']['max'] = max(v[0] for v in vals); c['need']['min'] = min(v[0] for v in vals)
        w = max(vals, key=lambda v: v[0]); c['need']['worst'] = {'s': w[0], 'track': w[1][0][1] + ' ' + w[1][1], 'pair': w[2]}
        c['need']['tgv_second'] = max(row[p]['s'] for row in table.values() for p in ('tgv_tgv', 'ter_tgv'))
        c['need']['ter_second'] = max(row[p]['s'] for row in table.values() for p in ('tgv_ter', 'ter_ter'))
        c['table'] = {tr[0][1] + ' ' + tr[1]: {k: round(x['s'], 1) for k, x in row.items()} for tr, row in table.items()}
        for sc, hour in Hh.items():
            rows = replay(hour, table); wst = min(rows, key=lambda r: r['worst']['spare']); top = max(rows, key=lambda r: r['taken'])
            c['hours'][sc] = {'short': sum(r['short'] for r in rows), 'pairs': sum(r['trains'] for r in rows), 'spare_min': wst['worst']['spare'],
                              'spare_at': dict(wst['worst'], use=wst['use'], way=wst['way']), 'taken_max': top['taken'],
                              'taken_at': {'use': top['use'], 'way': top['way'], 'trains': top['trains']},
                              'over_uic': sum(1 for r in rows if r['taken'] > H.UIC_PEAK + 1e-9), 'rows': rows if (perf + '_' + sig) in ENVELOPE else None}
        W = windows(perf, sig); c['fans'] = {}
        for sc, hour in Hh.items():
            fc = fan_conflicts(hour, W)
            c['fans'][sc] = {'pairs': len(fc), 'conflicts': sum(1 for f in fc if f['hand'] < -1e-6), 'least': min([f['hand'] for f in fc] or [None]),
                             'list': [f for f in fc if f['hand'] < 15.0]}
        c['windows'] = {k: [round(a, 1), round(b, 1)] for k, (a, b) in W.items()}
        out['cases'][perf + '_' + sig] = c
    out['approaches'] = approaches()
    S = {}                                                    # the figures the pages quote, under short names
    for c in ENVELOPE + ('cautious_auto',):
        cc = out['cases'][c]
        S[c] = {'need_max': cc['need']['max'], 'tgv_second': cc['need']['tgv_second'],
                'short': sum(h['short'] for h in cc['hours'].values()), 'pairs': sum(h['pairs'] for h in cc['hours'].values()),
                'spare_min': min(h['spare_min'] for h in cc['hours'].values()), 'taken_max': max(h['taken_max'] for h in cc['hours'].values()),
                'fan_conflicts': sum(f['conflicts'] for f in cc['fans'].values()), 'fan_pairs': sum(f['pairs'] for f in cc['fans'].values())}
    S['runs_max'] = max(v['with_margin'] for v in out['runs']['central'].values()); S['runs_fastest_max'] = max(v['fastest'] for v in out['runs']['central'].values())
    S['runs_min'] = min(v['fastest'] for v in out['runs']['central'].values())
    S['runs_rule_max'] = max(v['with_margin'] for v in out['runs']['rule'].values()); S['runs_cautious_max'] = max(v['with_margin'] for v in out['runs']['cautious'].values())
    S['deepest'] = min(v['deepest'] for v in out['tracks'].values())
    S['steepest_braking'] = max(v['steepest_down_braking'] for v in out['tracks'].values())
    S['n_cross'] = sum(d['fig']['n_cross'] for d in DRAW.values()); S['min_own'] = min(d['fig']['min_own'] for d in DRAW.values())
    corr = {}                                                 # share of the hour each tunnel is taken, its busier direction, full hour, case rule
    for r in out['cases']['rule_rule']['hours']['full']['rows']:
        corr[r['tube']] = max(corr.get(r['tube'], 0.0), r['taken'])
    S['corridor_taken'] = corr
    for c in ENVELOPE:
        cc = {}
        for r in out['cases'][c]['hours']['full']['rows']: cc[r['tube']] = max(cc.get(r['tube'], 0.0), r['taken'])
        S[c]['corridor_taken'] = cc
    out['summary'] = S
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, 'w'), indent=1)
    # the windows the regional timetable must respect: for each crossing, the earliest start and the latest end over the three cases of
    # signalling and braking that hold 2 minutes (the rule's braking with a driver, automatic driving, long blocks)
    env = {k: [min(out['cases'][c]['windows'][k][0] for c in ENVELOPE), max(out['cases'][c]['windows'][k][1] for c in ENVELOPE)] for k in out['cases']['rule_rule']['windows']}
    out['windows_envelope'] = env
    json.dump({'_note': 'Written by model/levels.py: seconds each kind of train holds the crossing in the middle of the fan of points of its '
                        'level, counted from its stop (arrivals) or its start (departures): the earliest start and latest end over the cases '
                        + ', '.join(ENVELOPE) + '. Read by model/ter_timetable.py.', 'in_level': IN_LEVEL,
               'windows': env, 'sides': {st: {half: dict(zip(('pos', 'side'), [{'%s %d' % k: v for k, v in side_rank(st, half)[0].items()}, side_rank(st, half)[1]]))
                                                         for half in ('in', 'out')} for st in DRAW}},
              open(WIN, 'w'), indent=1)
    for name, c in out['cases'].items():
        print(name.ljust(16), 'need', round(c['need']['min']), 'to', round(c['need']['max']), 's; TGV second', round(c['need']['tgv_second']), '|',
              ' | '.join(f"{sc}: short {h['short']}/{h['pairs']} spare {round(h['spare_min'])} s taken {round(100 * h['taken_max'])}% fans {c['fans'][sc]['conflicts']}/{c['fans'][sc]['pairs']} least {c['fans'][sc]['least'] and round(c['fans'][sc]['least'])}"
                        for sc, h in c['hours'].items()))
    for perf, r in out['runs'].items(): print('runs', perf, {k: (round(v['fastest']), round(v['with_margin']), v['holds']) for k, v in r.items()})
    for k, v in out['tracks'].items(): print('track', k.ljust(10), 'deepest', round(v['deepest']), 'down', round(v['steepest_down'], 1), 'down braking', round(v['steepest_down_braking'], 1), 'up', round(v['steepest_up'], 1))
    for f in out['cases']['rule_rule']['fans']['full']['list']: print('fan', f)


if __name__ == '__main__':
    main()
