"""The underground stations in three dimensions, placed on the real map: one model of each station of the plan, with its levels,
platforms, points, approach tunnels and ways down, drawn among the tracks, halls, RER and metro tunnels that are there today, with a
check of the clearance between every pair of tunnels.

    python3 model/stations3d.py        # -> src/data/stations3d.json (about half a minute)

Where things are. The plan positions of every existing track, platform, tunnel and station building come from OpenStreetMap
(model/inputs/osm/, downloaded 7 Dec 2026). OpenStreetMap gives no depth: depths of existing structures are estimated from the order
of their layers (model/geo3d.py), except the few that are published. Each new station is placed under the track field or the hall of
today's station, its platforms parallel to the existing ones, and deep enough to pass under everything there.

Why two levels. model/throat.py shows that where two tunnels meet at the end of a station, an arriving train from one tunnel and a
departing train to the other need the same crossing 18 times in the busiest hour if everything is on one level. Each TGV station is
therefore built as two halves, one for each direction, side by side and at two depths: every crossing of an arriving track and a
departing track is then one tunnel passing over another, never a crossing on the level.

What comes from the plan: the platform tracks of each station and their lengths (model/nordest.py), the length of the fans of points
(model/throat.py), the halls kept as entrances. Benchmarks: the underground station of the new Marseille line (LNPCA), 406 m by 46 m for
four tracks on two island platforms [lnpca_station]. What is a design choice of this file, marked ASSUMPTION: distances between tracks,
heights of the levels, the depths, the diameters of the tubes, the least radius of the curves, the place of the ways down.

Coordinates: x along the platforms, y to the left of x, z height (m, 0 = street level), centred on the middle of the platforms.
"""
import json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geo3d as G


def S_row_top(r, xe, xfar, e):
    import stations_spec
    return stations_spec.row_top(r, xe, xfar, e)

NE_JSON = os.path.join(HERE, 'outputs', 'nordest.json')
THROAT_JSON = os.path.join(HERE, '..', 'src', 'data', 'throat.json')
OUT = os.path.join(HERE, '..', 'src', 'data', 'stations3d.json')

# --- design choices (ASSUMPTION unless a source is named) -------------------------------------------------------------------------------
EDGE = 1.70          # m from the centre of a track to the edge of its platform (French loading gauge; the exact offset is set by EN 15273)
PAIR = 4.50          # m between the centres of two tracks with no platform between them
WALL = 2.30          # m from the centre of an outer track to the inside face of the wall (walkway, signals, cables)
ISLAND = 14.0        # m, width of a platform between two tracks, as at the new underground station of Marseille: 46 m for four tracks [lnpca_station]
SIDE = 10.0          # m, width of a platform along a wall
WALL_T = 1.2         # m, thickness of the walls of the box (diaphragm walls)
PLAT_H = 0.55        # m, platform height above the rail: one of the two heights of the European rules (550 or 760 mm) [tsi]
CLEAR = 7.5          # m from the rail to the underside of the slab above: 25 kV overhead line, smoke extraction, lighting
SLAB = 1.5           # m, roof slab of a box
TRACKBED = 1.0       # m from the rail to the top of the bottom slab (slab track)
BASE = 2.0           # m, bottom slab (holds the water pressure)
HALL_H = 6.0         # m, clear height of an exchange hall
GRADE_MAX = 0.035    # the steepest gradient of the European rules for new lines for passenger trains only [tsi]
R_TGV = 300.0        # m, least radius of curve of the TGV and TER approaches: 80 km/h with 150 mm of cant and 100 mm of deficiency
R_RER = 250.0        # m, least radius of the RER approaches: 70 km/h on the same rule
TUBE_R = 4.75        # m, outer radius of a single-track tube (about 8.5 m inside, for 25 kV at 100 km/h)
BORE_R = 6.25        # m, outer radius of a two-track tunnel (about 11 m inside)
TUBE_UP = 3.0        # m from the rail to the centre of a tube
GAP_OWN = 4.0        # m, least ground between two new tunnels where one passes over the other: to be set by the civil engineers
GAP_OLD = 5.0        # m, least ground under an existing tunnel or station (Charles, 7 Dec 2026: 'at least 5 m below Magenta')
MERGE = 220.0        # m (also in stations_spec.py), length of the chamber where the two single-track tubes of one tunnel join into one two-track tunnel
ESC_SLOPE = 30.0     # degrees, slope of an escalator
GAP_BOX = 12.0       # m of ground between two boxes side by side
LEN = {'TGV': 400.0, 'TER': 350.0, 'TGV/TER': 400.0, 'RER G': 225.0, 'RER F': 225.0, 'RER D': 225.0}   # replaced by the plan's figures in main()
MAGENTA = {'length': 225.0, 'width': 54.0, 'height': 13.5, 'depth': 30.0}   # [magenta] (also src/sections/stations/data.json)

T = lambda en, fr: {'en': en, 'fr': fr}


def num(x, lang, d=0):
    s = f'{x:,.{d}f}'
    return s.replace(',', ' ').replace('.', ',') if lang == 'fr' else s


def mtxt(x, d=0):
    return T(num(x, 'en', d) + ' m', num(x, 'fr', d) + ' m')


def ztxt(z, en, fr):
    d = 0 if abs(z - round(z)) < 0.05 else 1
    return T(f'{num(z, "en", d).replace("-", "−")} m  {en}', f'{num(z, "fr", d).replace("-", "−")} m  {fr}')


def lay(seq):
    """Positions across a box of the tracks and platforms of one level, from a sequence such as ['TGV', 'P', 'TGV', 'TER', 'P', 'TER']
    ('P' an island platform, 'S' a platform along the wall). Returns the inside width, the tracks [(kind, y)] and the platforms [(y0, y1)]."""
    y, prev, tracks, plats = 0.0, None, [], []
    for tok in seq:
        if tok in ('P', 'S'):
            if prev == 'T': y += EDGE
            w = ISLAND if tok == 'P' else SIDE
            plats.append([y, y + w]); y += w; prev = 'P'
        else:
            y += WALL if prev is None else EDGE if prev == 'P' else PAIR
            tracks.append([tok, y]); prev = 'T'
    if prev == 'T': y += WALL
    return y, tracks, plats


def fan_len(throat, n, tunnels):
    """Length of the fan of points between the n platform tracks of one direction and the tunnel tracks: model/throat.py, points of
    0.085 (60 to 70 km/h on the turning track); one tunnel or two."""
    if n >= 4:
        f = throat['fan']['p085']['t%d' % min(5, n)]['two' if tunnels == 2 else 'one']
    elif n > 1:
        f = (n - 1) / 2.0 * throat['track_gap'] / 0.085 + 40.0 + (throat['tunnel_gap'] / 0.085 + 40.0 if tunnels == 2 else 0)
    else:
        f = (ISLAND + 2 * EDGE - PAIR) / 2.0 / 0.05
    return round(f / 5.0) * 5.0


def kind_key(k):
    return {'TGV': 'tgv', 'TER': 'ter', 'TGV/TER': 'tgv', 'RER G': 'rerg', 'RER F': 'rerf', 'RER D': 'rerd'}[k]


class Model:
    def __init__(self):
        self.p = []

    def box(self, x, y, z, k, layer, name=None):
        self.p.append({'t': 'box', 'x': [round(v, 2) for v in x], 'y': [round(v, 2) for v in y], 'z': [round(v, 2) for v in z], 'k': k, 'l': layer, **({'n': name} if name else {})})

    def prism(self, poly, z, k, layer, name=None):
        self.p.append({'t': 'prism', 'p': [[round(a, 1), round(b, 1)] for a, b in poly], 'z': [round(v, 2) for v in z], 'k': k, 'l': layer, **({'n': name} if name else {})})

    def tube(self, c, r, k, layer, name=None):
        self.p.append({'t': 'tube', 'c': [[round(float(v), 1) for v in q] for q in c], 'r': r, 'k': k, 'l': layer, **({'n': name} if name else {})})

    def ramp(self, a, b, w, k, layer, name=None):
        self.p.append({'t': 'ramp', 'a': [round(v, 2) for v in a], 'b': [round(v, 2) for v in b], 'w': w, 'k': k, 'l': layer, **({'n': name} if name else {})})

    def line(self, c, k, layer, name=None):
        self.p.append({'t': 'line', 'c': [[round(float(v), 1) for v in q] for q in c], 'k': k, 'l': layer, **({'n': name} if name else {})})

    def dim(self, a, b, txt, off, layer='dims', only=None):
        self.p.append({'t': 'dim', 'a': [round(v, 2) for v in a], 'b': [round(v, 2) for v in b], 'o': off, 'txt': txt, 'l': layer, **({'only': only} if only else {})})

    def label(self, at, txt, layer='labels', cls='', dx=0, dy=0, only=None):
        self.p.append({'t': 'label', 'at': [round(float(v), 2) for v in at], 'txt': txt, 'l': layer, 'c': cls, 'dx': dx, 'dy': dy, **({'only': only} if only else {})})


# ---- the platform levels ------------------------------------------------------------------------------------------------------------
def level(M, lv, throat):
    """One platform level: its box, platforms, tracks and the fans of points at both ends; returns its geometry and its exits (the
    start of each tunnel track, in the order of lv['ends'][end], from +y to -y)."""
    width, tracks, plats = lay(lv['seq'])
    rail, layer = lv['rail'], lv['layer']
    floor, ceil = rail - TRACKBED, rail + CLEAR
    half = max(LEN[k] for k, _ in tracks) / 2.0
    xm = lv.get('x', 0.0)
    xa, xb = xm - half, xm + half
    y0 = lv['yc'] - width / 2.0
    M.box([xa, xb], [y0 - WALL_T, y0 + width + WALL_T], [floor - BASE, ceil + SLAB], 'shell', layer, lv['name'])
    for p0, p1 in plats:
        ks = [k for k, yy in tracks if abs(yy - p0 + EDGE) < 0.01 or abs(yy - p1 - EDGE) < 0.01]
        L = max(LEN[k] for k in ks) / 2.0
        M.box([xm - L, xm + L], [y0 + p0, y0 + p1], [floor, rail + PLAT_H], 'platform', layer)
    for k, yy in tracks:
        M.line([[xa, y0 + yy, rail], [xb, y0 + yy, rail]], 'track_' + kind_key(k), layer)
    g = {'id': lv['id'], 'width_in': width, 'width_out': width + 2 * WALL_T, 'tracks': [[k, y0 + yy] for k, yy in tracks],
         'plats': [[y0 + a, y0 + b] for a, b in plats], 'x': [xa, xb], 'rail': rail, 'floor': floor, 'ceil': ceil, 'y': [y0 - WALL_T, y0 + width + WALL_T],
         'yc': lv['yc'], 'fans': {}, 'exits': {}, 'name': lv['name'], 'layer': layer, 'kind': lv.get('kind', 'tgv')}
    for end, names in lv['ends'].items():
        sgn = -1 if end == 'lo' else 1
        xe = xa if sgn < 0 else xb
        n, k = len(tracks) // lv.get('dirs', 1), len(names)
        F = fan_len(throat, n, k)
        gap = 2 * TUBE_R + 6.0 if not (lv.get('dirs', 1) == 2 and len(names) == 2) else 2 * BORE_R + GAP_OWN + 1.5
        ys = [lv['yc']] if k == 1 else [lv['yc'] + gap / 2.0, lv['yc'] - gap / 2.0]
        r_out = BORE_R if lv.get('dirs', 1) == 2 else TUBE_R
        wf = (k - 1) * gap + 2 * r_out + 2 * WALL_T
        xf = xe + sgn * F
        M.prism([[xe, y0 - WALL_T], [xf, lv['yc'] - wf / 2], [xf, lv['yc'] + wf / 2], [xe, y0 + width + WALL_T]], [floor - BASE, ceil + SLAB], 'fan', layer)
        for kk, yy in tracks:
            yt = min(ys, key=lambda v: abs(v - (y0 + yy)))
            M.line([[xe, y0 + yy, rail], [xe + sgn * F * 0.45, y0 + yy + (yt - y0 - yy) * 0.25, rail], [xf, yt, rail]], 'track_' + kind_key(kk), layer)
        g['fans'][end] = {'len': F, 'x_end': xf, 'ys': ys, 'w_end': wf}
        for nm, yy in zip(names, ys):
            g['exits'][nm] = {'p': (xf, yy, rail), 'sgn': sgn}
    return g


# ---- tunnels ----------------------------------------------------------------------------------------------------------------------
def to_xy(F, p):
    if p[0] == 'll': return F.xy(p[1], p[2])
    return (p[1], p[2])


def route(F, tun, start, sgn, R):
    """Plan and profile of one tunnel from its start (x, y, z) heading sgn along x."""
    pts = [start[:2], (start[0] + sgn * tun.get('lead', 120.0), start[1])] + [to_xy(F, p) for p in tun['via']]
    ss, xs, ys, rmin = G.fillet(pts, R)
    z, gmax = G.profile(ss, [(0.0, start[2])] + tun['prof'])
    return {'s': ss, 'x': xs, 'y': ys, 'z': z, 'rmin': rmin, 'gmax': gmax}


def tunnels(F, M, sp, exits):
    """Every tunnel of the station: single-track tubes from the fans, joining two by two into two-track tunnels where the spec says
    so. Returns the list of tunnels with their centre lines, for the checks."""
    out, merges = {}, {}
    for t in sp['tunnels']:                                    # two-track tunnels first: where they start fixes the end of their tubes
        if 'merge' not in t: continue
        m = to_xy(F, t['at'])
        d = np.array([1.0 if m[0] > 0 else -1.0, 0.0])        # the chamber runs along the station; the two-track tunnel turns after it
        merges[t['id']] = {'m': m, 'd': d, 'z': t['z'], 'tubes': t['merge']}
    for t in sp['tunnels']:
        kind, R = t['kind'], (R_TGV if t['kind'] == 'tgv' else R_RER)
        if 'merge' in t:
            mg = merges[t['id']]
            pts = [mg['m'], tuple(np.array(mg['m']) + mg['d'] * t.get('lead', 120.0))] + [to_xy(F, p) for p in t['via']]
            ss, xs, ys, rmin = G.fillet(pts, R)
            z, gmax = G.profile(ss, [(0.0, mg['z'])] + t['prof'])
            r = {'s': ss, 'x': xs, 'y': ys, 'z': z, 'rmin': rmin, 'gmax': gmax}
            r.update(bore=True, rad=BORE_R)
        else:
            ex = exits[t['from']]
            tt = dict(t)
            for mid, mg in merges.items():                     # a tube that joins a two-track tunnel ends beside its start
                if t['id'] in mg['tubes']:
                    other = [o for o in mg['tubes'] if o != t['id']][0]
                    side = 1.0 if ex['p'][1] > exits[exits_from(sp, other)]['p'][1] else -1.0
                    perp = np.array([-mg['d'][1], mg['d'][0]])
                    if perp[1] < 0: perp = -perp                 # the tube that starts more to the left (+y) stays on the +y side
                    e = np.array(mg['m']) + perp * 2.25 * side
                    pre = np.array(mg['m']) + perp * (TUBE_R + GAP_OWN / 2 + 0.6) * side - mg['d'] * MERGE
                    tt['via'] = list(t['via']) + [('xy', float(pre[0]), float(pre[1])), ('xy', float(e[0]), float(e[1]))]
                    tt['prof'] = list(t['prof']) + [(-MERGE, mg['z']), (-0.0001, mg['z'])]
                    tt['joins'] = mid
            r = route(F, tt, ex['p'], ex['sgn'], R)
            r.update(bore=bool(t.get('bore')), rad=BORE_R if t.get('bore') else TUBE_R, joins=tt.get('joins'))
        r.update(id=t['id'], kind=kind, name=t['name'], end=t.get('end'))
        r['c'] = np.stack([r['x'], r['y'], r['z'] + TUBE_UP], 1)
        out[t['id']] = r
        # draw: the tube every 20 m, its tracks, its name at the far end
        idx = list(range(0, len(r['s']), 4)) + ([len(r['s']) - 1] if (len(r['s']) - 1) % 4 else [])
        M.tube([r['c'][i] for i in idx], r['rad'], ('bore_' if r['bore'] else 'tube_') + kind, 'tunnels', t['name'])
        if r['bore']:
            dx, dy = np.gradient(r['x']), np.gradient(r['y']); nn = np.hypot(dx, dy) + 1e-9
            for off in (-2.25, 2.25):
                M.line([[r['x'][i] - dy[i] / nn[i] * off, r['y'][i] + dx[i] / nn[i] * off, r['z'][i]] for i in idx], 'track_' + kind, 'tunnels')
        else:
            M.line([[r['x'][i], r['y'][i], r['z'][i]] for i in idx], 'track_' + kind, 'tunnels')
        if t.get('label', True) and not r.get('joins'):
            M.label([r['x'][-1], r['y'][-1], r['z'][-1] + 10], t['name'], 'labels', 'tun')
    return out


def exits_from(sp, tid):
    return [t for t in sp['tunnels'] if t['id'] == tid][0]['from']


def checks(tun, old, boxes):
    """Clearance between every pair of new tunnels, and between every new tunnel and every existing tunnel and station."""
    ids = list(tun)
    own, olds = [], []
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            a, b = tun[ids[i]], tun[ids[j]]
            ca, cb = a['c'], b['c']
            # the two tubes of one tunnel inside the chamber where they join, and a tube against the start of its own two-track tunnel
            if a.get('joins') and a.get('joins') == b.get('joins'):
                ca, cb = ca[:max(1, len(ca) - int(MERGE / 5) - 4)], cb[:max(1, len(cb) - int(MERGE / 5) - 4)]
            if a.get('joins') == b['id']: ca, cb = ca[:max(1, len(ca) - int(MERGE / 5) - 4)], cb[12:]
            if b.get('joins') == a['id']: cb, ca = cb[:max(1, len(cb) - int(MERGE / 5) - 4)], ca[12:]
            g, ia, ib = G.min_gap(ca, a['rad'], cb, b['rad'])
            crosses = G.plan_cross(np.stack([a['x'], a['y']], 1), np.stack([b['x'], b['y']], 1))
            xs = []
            for (p, q) in crosses:
                if a.get('joins') and (a.get('joins') == b.get('joins') or a['joins'] == b['id']): continue
                if b.get('joins') == a['id']: continue
                xs.append({'at': [round(float(a['x'][p])), round(float(a['y'][p]))], 'za': round(float(a['z'][p]), 1), 'zb': round(float(b['z'][q]), 1),
                           'over': ids[i] if a['z'][p] > b['z'][q] else ids[j]})
            if g < 40 or xs:
                own.append({'a': ids[i], 'b': ids[j], 'gap': round(g, 1), 'cross': xs,
                            'at': [round(float(ca[ia][0])), round(float(ca[ia][1])), round(float(ca[ia][2]))] if ia is not None else None,
                            'ok': g >= GAP_OWN - 0.05})
    for k in ids:
        a = tun[k]
        worst = {}
        for o in old:
            c = o['dense']
            ca = a['c']
            if a.get('joins_old') and any(j in o['name'] for j in a['joins_old']):
                ca = ca[:max(1, len(ca) - 60)]               # a branch that joins this existing tunnel: its last 300 m meet it on purpose
            g, ia, ib = G.min_gap(ca, a['rad'], c, o['r'])
            if g < 15:
                key = o['name']
                if key not in worst or g < worst[key]['gap']:
                    worst[key] = {'t': k, 'old': o['name'], 'kind': o['kind'], 'gap': round(g, 1), 'z_old': round(float(c[ib][2] - G.OLD_UP), 1),
                                  'z_new': round(float(a['z'][ia]), 1), 'at': [round(float(c[ib][0])), round(float(c[ib][1]))], 'ok': g >= GAP_OLD - 0.05, 'note': o['note']}
        olds.extend(worst.values())
    for o in old:                                             # existing tunnels near a box or a fan of the new station
        c = o['dense']
        for b in boxes:
            x0, x1, y0, y1, z0, z1 = b['bb']
            dx = np.maximum(np.maximum(x0 - c[:, 0], c[:, 0] - x1), 0)
            dy = np.maximum(np.maximum(y0 - c[:, 1], c[:, 1] - y1), 0)
            dz = np.maximum(np.maximum(z0 - c[:, 2], c[:, 2] - z1), 0)
            d = np.sqrt(dx ** 2 + dy ** 2 + dz ** 2) - o['r']
            i = int(np.argmin(d)); g = float(d[i])
            if g < GAP_OLD:
                olds.append({'t': b['id'], 'old': o['name'], 'kind': o['kind'], 'gap': round(g, 1), 'z_old': round(float(c[i][2] - G.OLD_UP), 1),
                             'z_new': round(z1, 1), 'at': [round(float(c[i][0])), round(float(c[i][1]))], 'ok': False, 'note': o['note'], 'box': True})
    return own, olds


# ---- one station ------------------------------------------------------------------------------------------------------------------------
def station(key, sp, throat):
    F = G.Frame(sp['origin'][0], sp['origin'][1], sp['brg'])
    M = Model()
    levels = [level(M, lv, throat) for lv in sp['levels']]
    exits = {}
    for g in levels: exits.update(g['exits'])
    tun = tunnels(F, M, sp, exits)
    for t in sp['tunnels']:
        if t.get('joins_old') and t['id'] in tun: tun[t['id']]['joins_old'] = t['joins_old']

    # the extent of the model, for the map of what is there
    xs = np.concatenate([t['x'] for t in tun.values()]); ys = np.concatenate([t['y'] for t in tun.values()])
    ext = (float(xs.min()) - 150, float(xs.max()) + 150, float(ys.min()) - 150, float(ys.max()) + 150)
    E = G.existing(F, G.load_osm(sp['osm']), ext, sp.get('depths', []))
    old = []
    for o in E['old']:
        d = G.densify(o['pts'], 5.0)
        d[:, 2] += G.OLD_UP
        o['dense'] = d; old.append(o)
        M.line(o['pts'], 'old_' + o['kind'], 'existing', T(o['name'] + (' (depth estimated)' if o['note'] == 'layer' else ''), o['name'] + (' (profondeur estimée)' if o['note'] == 'layer' else '')))
        if o['kind'] == 'rail' and len(o['pts']) > 1:       # RER and main-line tunnels drawn as tubes, so that one is seen above the other
            M.tube([[q[0], q[1], q[2] + G.OLD_UP] for q in o['pts']], G.R_OLD_RAIL, 'old_tube', 'existing',
                   T(G.line_name(o['name']) + (' tunnel (depth estimated)' if o['note'] == 'layer' else ' tunnel'), 'Tunnel ' + G.line_name(o['name']) + (' (profondeur estimée)' if o['note'] == 'layer' else '')))
            M.p[-1]['up'] = G.OLD_UP
    for p in E['plat']:
        M.prism(p['poly'], [p['z'], p['z'] + PLAT_H + 0.3], 'old_platform', 'existing', T(p.get('name_en') or p['name'] or 'platform', p.get('name_fr') or p['name'] or 'quai'))
    for w in E.get('walk', []):
        M.line([[a, b, w['z']] for a, b in w['pts']], 'old_walk', 'existing', T('Underground passage of today’s station (' + ('stairs' if w['kind'] == 'steps' else 'corridor') + ', depth estimated)',
               'Passage souterrain de la gare actuelle (' + ('escalier' if w['kind'] == 'steps' else 'couloir') + ', profondeur estimée)'))
    for s in E['surf']:
        M.line([[a, b, 0.05] for a, b in s], 'surface', 'street')
    for h in E['halls']:
        M.prism(h['poly'], [0.0, sp.get('hall_h', {}).get(h['name'], 14.0)], 'hall', 'street', T(h['name'] or 'station building', h['name'] or 'bâtiment de la gare'))
    for e in sp.get('existing_boxes', []):
        M.box(e['x'], e['y'], e['z'], 'existing', 'existing', e['name'])
        M.label([sum(e['x']) / 2, e['y'][1], e['z'][1]], e['name'], 'labels', 'old')
        old.append({'name': e['name']['en'], 'kind': 'station', 'r': 0.0, 'note': 'published',
                    'dense': np.array([[x, y, z] for x in np.arange(e['x'][0], e['x'][1] + 1, 6.0) for y in np.arange(e['y'][0], e['y'][1] + 1, 6.0) for z in (e['z'][0], e['z'][1])])})

    # exchange halls across the boxes, ways down, escalators from the street
    y_lo = min(g['y'][0] for g in levels); y_hi = max(g['y'][1] for g in levels)
    halls = []
    if sp.get('xhall_full'):                                 # one exchange hall over the whole length of the platforms (Charles 8 Dec 2026)
        xf = sp['xhall_full']
        x0h = min(g['x'][0] for g in levels) + xf.get('trim', [0.0, 0.0])[0]; x1h = max(g['x'][1] for g in levels) - xf.get('trim', [0.0, 0.0])[1]
        sp['xhalls'] = [dict(xf, x=[x0h, x1h])] + sp.get('xhalls', [])
    for hx in sp['xhalls']:
        zf = hx['floor']; hy = hx.get('y', [y_lo, y_hi])
        M.box([hx['x'][0], hx['x'][1]], hy, [zf - SLAB, zf], 'slab', 'concourse')
        M.box([hx['x'][0], hx['x'][1]], hy, [zf, zf + HALL_H], 'concourse', 'concourse', hx['name'])
        halls.append(hx)
    n_esc = 0
    runs = {}
    for g in levels:
        rise = halls[0]['floor'] - (g['rail'] + PLAT_H)
        g['xways'] = []
        run = rise / math.tan(math.radians(ESC_SLOPE)); runs[g['id']] = (rise, run)
        for hx in halls:
            if hx['x'][1] < g['x'][0] + 20 or hx['x'][0] > g['x'][1] - 20: continue
            if g['y'][1] < hx.get('y', [-1e9, 1e9])[0] or g['y'][0] > hx.get('y', [-1e9, 1e9])[1]: continue
            rise_h = hx['floor'] - (g['rail'] + PLAT_H); run_x = rise_h / math.tan(math.radians(ESC_SLOPE))
            a0, a1 = max(hx['x'][0], g['x'][0]), min(hx['x'][1], g['x'][1])
            n_up = hx.get('ups', 1)
            xcs = [a0 + (a1 - a0) * (i + 0.5) / n_up for i in range(n_up)]
            per = hx.get('per', 3)
            for xc0 in xcs:
                xc = min(max(xc0, g['x'][0] + run_x / 2 + 15), g['x'][1] - run_x / 2 - 15)
                for p0, p1 in g['plats']:
                    if p1 - p0 < SIDE - 0.1: continue
                    yc = (p0 + p1) / 2
                    hy = hx.get('y', [-1e9, 1e9])
                    dys = (-3.2, 0.0, 3.2) if per == 3 else (-1.6, 1.6)
                    yl = [yc + dy for dy in dys if hy[0] + 0.7 <= yc + dy <= hy[1] - 0.7]
                    if not yl: continue
                    for yy in yl:
                        M.ramp([xc - run_x / 2, yy, g['rail'] + PLAT_H], [xc + run_x / 2, yy, hx['floor']], 1.4, 'esc', 'access', T('Escalator up from the platform to the exchange hall', 'Escalier mécanique du quai vers la salle d’échanges'))
                        n_esc += 1
                    yc = yl[len(yl) // 2] if len(yl) < 3 else yc
                    M.box([xc + run_x / 2 + 4, xc + run_x / 2 + 7], [yc - 1.5, yc + 1.5], [g['rail'] + PLAT_H, hx['floor'] + HALL_H], 'lift', 'access', T('Lift', 'Ascenseur'))
                g['xways'].append(round(xc))
    # the historic train shed of the station: every way down starts inside it (Charles, 8 Dec 2026)
    shed = None
    if sp.get('shed'):
        shed = G.shed_polys(F, G.load_osm(sp['osm']), sp['shed'])
        sxe, sxf, e_in = G.shed_frame(shed, sp['shed']['entry'])
        for P in shed:
            M.line([[a, b, 0.4] for a, b in list(P) + [P[0]]], 'shed', 'street', T('Today’s train shed: every way down starts inside it', 'Halle actuelle : toutes les descentes partent de l’intérieur'))
    box_in = lambda xa, xb, ya, yb: shed is None or all(G.inside(shed, x, y) for x in (xa, xb) for y in (ya, yb))
    n_out = 0
    # the ways in: rows of escalators from the hall at the street straight down to every platform, without stopping at the exchange hall
    n_direct = 0
    row_fig = []
    for row in sp.get('rows', []):
        if 'start' in row: x_top, dr = row['start'], row.get('dir', 1)
        else: x_top, dr = S_row_top(row, sxe, sxf, e_in), (-e_in if row['dir'] == 'back' else e_in)
        rf = {'top': round(x_top, 1), 'dir': row.get('dir'), 'land': {}}
        for g in levels:
            if row.get('levels') and g['id'] not in row['levels']: continue
            zp = g['rail'] + PLAT_H; run_d = -zp / math.tan(math.radians(ESC_SLOPE))
            land = x_top + dr * run_d
            if not (g['x'][0] + 10 <= land <= g['x'][1] - 10): continue
            for p0, p1 in g['plats']:
                if p1 - p0 < SIDE - 0.1: continue
                # the pair of escalators in the middle of the platform, or moved across it so that its top stays inside the shed
                yc = next((c for c in [(p0 + p1) / 2 + dy for dy in (0.0, -1.5, 1.5, -3.0, 3.0)] if p0 + 4.0 <= c <= p1 - 4.0 and
                           box_in(min(x_top, x_top + dr * 8.0), max(x_top, x_top + dr * 8.0), c - 4.0, c + 4.0)), None)
                if yc is None:
                    n_out += 1; os.environ.get('ST3_DBG') and print('OUT', key, g['id'], round((p0 + p1) / 2, 1), round(x_top)); continue   # its top would lie outside the shed: this platform is reached through the exchange hall
                for yy in (yc - 1.6, yc + 1.6):
                    M.ramp([x_top, yy, 0.0], [land, yy, zp], 1.4, 'esc', 'access', T('Escalator down from the hall at the street straight to the platform', 'Escalier mécanique du hall au niveau de la rue directement jusqu’au quai'))
                    n_direct += 1
                M.box(sorted([x_top, x_top + dr * 8.0]), [yc - 4.0, yc + 4.0], [-0.3, 0.05], 'opening', 'street', T('Way down to the platform', 'Descente vers le quai'))
                if row.get('lift', True):                        # a lift beside the top of the row, inside the shed, straight down to the platform
                    for yl in (yc + 4.3, yc - 4.3):
                        if p0 + 0.3 <= yl - 1.5 and yl + 1.5 <= p1 - 0.3 and box_in(x_top - 1.5, x_top + 1.5, yl - 1.5, yl + 1.5):
                            M.box([x_top - 1.5, x_top + 1.5], [yl - 1.5, yl + 1.5], [zp, 0.0], 'lift', 'access', T('Lift from the street hall to the platform', 'Ascenseur du hall de la rue au quai'))
                            break
            rf['land'][g['id']] = round(land, 1)
        row_fig.append(rf)
    zf0 = halls[0]['floor']
    run_h = -zf0 / math.tan(math.radians(ESC_SLOPE))
    n_street = 0
    for nt in sp.get('notes', []):
        M.label(nt['at'], nt['txt'], 'labels', 'hall')
    for o in sp.get('exits', []):                            # banks of escalators, both ways, between the exchange hall and the shed
        x0, yc, nb = sxe + e_in * o['at'], o['y'], o['n']
        xb = x0 + e_in * run_h                               # the bottom lies further in from the entrance: going up, passengers face the way out
        hw = nb * 1.6 + 0.4
        hx0 = halls[0]
        assert box_in(min(x0 - e_in, x0 + e_in * 8), max(x0 - e_in, x0 + e_in * 8), yc - hw, yc + hw), f'{key}: exit at {o} starts outside the shed'
        assert hx0['x'][0] <= xb <= hx0['x'][1] and hx0.get('y', [y_lo, y_hi])[0] <= yc - hw and yc + hw <= hx0.get('y', [y_lo, y_hi])[1], f'{key}: exit at {o} lands outside the exchange hall'
        M.box(sorted([x0 - e_in * 1.0, x0 + e_in * 8.0]), [yc - hw, yc + hw], [-0.3, 0.05], 'opening', 'street', T('Way up from the exchange hall', 'Montée depuis la salle d’échanges'))
        for i in range(nb):
            yy = yc + (i - (nb - 1) / 2) * 3.2
            M.ramp([x0, yy, 0.0], [xb, yy, zf0], 1.4, 'esc', 'access', T('Escalator between the exchange hall and the shed', 'Escalier mécanique entre la salle d’échanges et la halle')); n_street += 1
    for o in sp.get('openings', []):                         # banks of escalators from the hall at the street down to the exchange hall
        x0, yc, nb = o['x'], o['y'], o['n']
        M.box([x0 - 2, x0 + run_h + 2], [yc - nb * 1.7 - 1, yc + nb * 1.7 + 1], [-0.3, 0.05], 'opening', 'street')
        for i in range(nb):
            yy = yc + (i - (nb - 1) / 2) * 3.2
            M.ramp([x0, yy, 0.0], [x0 + run_h, yy, zf0], 1.4, 'esc', 'access'); n_street += 1
    for c in sp.get('links', []):
        M.box(c['x'], c['y'], c['z'], 'link', 'concourse', c['name'])
        M.label([sum(c['x']) / 2, sum(c['y']) / 2, c['z'][1]], c['name'], 'labels', 'conc')

    # trains for scale
    for g in levels:
        if not g['tracks']: continue
        k, yy = g['tracks'][-1]
        L = LEN[k] - 4
        M.box([-L / 2, L / 2], [yy - 1.45, yy + 1.45], [g['rail'] + 0.3, g['rail'] + 4.1], 'train_' + ('rer' if 'RER' in k else 'ter' if k == 'TER' else 'tgv'), 'trains')

    # boxes for the check of existing structures
    boxes = []
    for g in levels:
        boxes.append({'id': g['id'], 'bb': (g['x'][0], g['x'][1], g['y'][0], g['y'][1], g['floor'] - BASE, g['ceil'] + SLAB)})
        for end, f in g['fans'].items():
            xe = g['x'][0] if end == 'lo' else g['x'][1]
            boxes.append({'id': g['id'] + ' fan', 'bb': (min(xe, f['x_end']), max(xe, f['x_end']), g['y'][0], g['y'][1], g['floor'] - BASE, g['ceil'] + SLAB)})
    for hx in halls:
        hy = hx.get('y', [y_lo, y_hi])
        boxes.append({'id': 'hall', 'bb': (hx['x'][0], hx['x'][1], hy[0], hy[1], hx['floor'] - SLAB, hx['floor'] + HALL_H + SLAB)})
    own, olds = checks(tun, old, boxes)

    # labels and dimensions
    for g in levels:
        M.label([g['x'][1] - 40, g['y'][1], g['ceil'] + SLAB], g['name'], 'labels', 'lvlname')
        M.dim([g['x'][0], g['y'][1], g['rail'] + PLAT_H], [g['x'][1], g['y'][1], g['rail'] + PLAT_H], mtxt(g['x'][1] - g['x'][0]), [0, 12, 0])
        for p0, p1 in g['plats']:
            M.dim([sp['xs'], p0, g['rail'] + PLAT_H], [sp['xs'], p1, g['rail'] + PLAT_H], mtxt(p1 - p0), [0, 0, 3.2], only='across')
        for kk, yy in g['tracks']:
            M.label([sp['xs'], yy, g['rail'] + 4.6], T(kk, kk), 'labels', 'trk', 0, 0, only='across')
        M.dim([sp['xs'], g['y'][0], g['ceil'] + SLAB + 1], [sp['xs'], g['y'][1], g['ceil'] + SLAB + 1], mtxt(g['y'][1] - g['y'][0], 1), [0, 0, 4], only='across')
    xr = max(g['x'][1] for g in levels) + 15
    zs = sorted({0.0, zf0} | {g['rail'] for g in levels}, reverse=True)
    for a, b in zip(zs[:-1], zs[1:]):
        M.dim([xr, y_lo, a], [xr, y_lo, b], mtxt(a - b, 0 if abs((a - b) - round(a - b)) < 0.05 else 1), [0, -14, 0])
    for z, en, fr in [(0.0, 'street', 'rue'), (zf0, 'exchange hall', 'salle d’échanges')] + [(g['rail'], 'rails, ' + g['short']['en'], 'rails, ' + g['short']['fr']) for g in [dict(gg, short=lv['short']) for gg, lv in zip(levels, sp['levels'])]]:
        M.label([xr + 6, y_lo - 4, z], ztxt(z, en, fr), 'dims', 'lvl')
        M.label([sp['xs'] + 1, y_lo - 40, z], ztxt(z, en, fr), 'dims', 'lvl', 0, 4, only='across')
    for a, b in zip(zs[:-1], zs[1:]):
        M.dim([sp['xs'], y_lo - 20, a], [sp['xs'], y_lo - 20, b], mtxt(a - b, 0 if abs((a - b) - round(a - b)) < 0.05 else 1), [0, -6, 0], only='across')
    for hx in halls:
        M.label([(hx['x'][0] + hx['x'][1]) / 2, y_hi, hx['floor'] + HALL_H], hx['name'], 'labels', 'conc')
    for h in E['halls']:
        if h['name'] in sp.get('hall_h', {}):
            c = np.mean(np.array(h['poly']), 0)
            M.label([c[0], c[1], sp['hall_h'][h['name']]], T(h['name'], h['name']), 'labels', 'hall')
    for lab in sp.get('old_labels', []):
        M.label([lab['at'][0], lab['at'][1], lab['at'][2]], lab['name'], 'labels', 'old')
    # north arrow on the street
    nx, ny = F.en2xy(0, 1)
    xa0, ya0 = ext[1] - 120, ext[3] - 120
    M.line([[xa0, ya0, 0.2], [xa0 + nx * 80, ya0 + ny * 80, 0.2]], 'north', 'street')
    M.label([xa0 + nx * 95, ya0 + ny * 95, 0.2], T('N', 'N'), 'labels', 'north')

    # figures
    vol = 0.0
    for g in levels:
        H = (g['ceil'] + SLAB) - (g['floor'] - BASE)
        vol += (g['x'][1] - g['x'][0]) * g['width_out'] * H
        for f in g['fans'].values():
            vol += f['len'] * (g['width_out'] + f['w_end']) / 2 * H
    for hx in halls:
        vol += (hx['x'][1] - hx['x'][0]) * (y_hi - y_lo) * (HALL_H + 2 * SLAB)
    length = max(g['x'][1] + g['fans']['hi']['len'] for g in levels if 'hi' in g['fans']) - min(g['x'][0] - g['fans']['lo']['len'] for g in levels if 'lo' in g['fans'])
    tub = {k: {'name': t['name'], 'kind': t['kind'], 'bore': t['bore'], 'len': round(float(t['s'][-1])), 'rmin': round(t['rmin']), 'gmax': round(t['gmax'] * 1000, 1),
               'z0': round(float(t['z'][0]), 1), 'z1': round(float(t['z'][-1]), 1), 'zmin': round(float(t['z'].min()), 1), 'joins': t.get('joins')} for k, t in tun.items()}
    fig = {'levels': [lvl_fig(g) for g in levels], 'hall_floor': zf0, 'width': y_hi - y_lo, 'length': length,
           'vol': vol, 'vol_vs_magenta': vol / (MAGENTA['length'] * MAGENTA['width'] * MAGENTA['height']),
           'esc_plat': n_esc, 'esc_street': n_street, 'esc_direct': n_direct, 'run_hall': run_h, 'rise_hall': -zf0, 'runs': runs,
           'platform_tracks': sum(len(g['tracks']) for g in levels), 'tunnels': tub,
           'own': own, 'old': olds, 'n_old': len(old), 'n_surf': len(E['surf']),
           'deepest_rail': min(g['rail'] for g in levels), 'north_yaw': F.north_yaw(), 'brg': sp['brg'], 'surface_closes': bool(sp.get('surface_closes'))}
    byid = {g['id']: g for g in levels}
    fig['rail_up'] = (byid.get('A') or levels[0])['rail']
    fig['rail_low'] = (byid.get('B') or byid.get('A') or levels[0])['rail']
    fig['bottom'] = min(g['floor'] - BASE for g in levels)
    fig['n_cross'] = sum(len(c['cross']) for c in own)
    fig['min_own'] = min([c['gap'] for c in own] or [0])
    fig['min_old'] = min([c['gap'] for c in olds] or [0])
    fig['rows'] = row_fig
    fig['rows_outside_shed'] = n_out
    if shed is not None:
        fig['shed_len'] = round(abs(sxf - sxe))
        fig['shed_x'] = [round(min(sxe, sxf)), round(max(sxe, sxf))]
    fig['fan_max'] = max(f for g in fig['levels'] for f in g['fans'].values())
    return M, fig


def lvl_fig(g):
    kinds = {}
    for k, _ in g['tracks']: kinds[k] = kinds.get(k, 0) + 1
    return {'id': g['id'], 'name': g['name'], 'rail': g['rail'], 'tracks': len(g['tracks']), 'kinds': kinds, 'width_in': g['width_in'],
            'width_out': g['width_out'], 'length': g['x'][1] - g['x'][0], 'platforms': len(g['plats']),
            'plat_w': [round(b - a, 1) for a, b in g['plats']], 'fans': {e: f['len'] for e, f in g['fans'].items()}}


def place(widths_seq, gap=GAP_BOX):
    """Centres across (y) of boxes laid side by side from +y to -y, centred on the middle of the whole."""
    ws = [lay(s)[0] + 2 * WALL_T for s in widths_seq]
    tot = sum(ws) + gap * (len(ws) - 1)
    y, out = tot / 2, []
    for w in ws:
        out.append(y - w / 2); y -= w + gap
    return out


from stations_spec import specs   # noqa: E402  (the five stations, in their own file)


def main():
    N = json.load(open(NE_JSON))
    throat = json.load(open(THROAT_JSON))
    LEN.update({'TGV': float(N['len']['hs']), 'TGV/TER': float(N['len']['hs']), 'TER': float(N['len']['ter']), 'RER G': float(N['len']['sub']), 'RER F': float(N['len']['sub']), 'RER D': float(N['len']['sub'])})
    S = specs(N)
    only = os.environ.get('ST3_ONLY')
    out = {'params': {'edge': EDGE, 'pair': PAIR, 'wall': WALL, 'island': ISLAND, 'side': SIDE, 'wall_t': WALL_T, 'plat_h': PLAT_H, 'clear': CLEAR,
                      'slab': SLAB, 'trackbed': TRACKBED, 'base': BASE, 'hall_h': HALL_H, 'grade_max': GRADE_MAX, 'r_tgv': R_TGV, 'r_rer': R_RER,
                      'tube_d': 2 * TUBE_R, 'bore_d': 2 * BORE_R, 'gap_own': GAP_OWN, 'gap_old': GAP_OLD, 'merge': MERGE, 'esc_slope': ESC_SLOPE,
                      'magenta_vol': MAGENTA['length'] * MAGENTA['width'] * MAGENTA['height'], 'layer_z': {str(k): v for k, v in G.LAYER_Z.items()}},
           'stations': {}}
    for key, sp in S.items():
        if only and key != only: continue
        M, fig = station(key, sp, throat)
        fig['xs'] = sp['xs']
        out['stations'][key] = {'name': sp['name'], 'prims': M.p, 'fig': fig, **({'variant_of': sp['variant_of']} if sp.get('variant_of') else {})}
        bad_own = [c for c in fig['own'] if not c['ok']]; bad_old = [c for c in fig['old'] if not c['ok']]
        print(f"{key:13s} levels {[(l['id'], l['rail'], l['tracks'], round(l['width_out'], 1)) for l in fig['levels']]} length {fig['length']:.0f} "
              f"vol {fig['vol']/1e3:.0f}k = {fig['vol_vs_magenta']:.1f} Magenta; prims {len(M.p)}; own conflicts {len(bad_own)}, old conflicts {len(bad_old)}")
        for t, v in fig['tunnels'].items():
            print(f"   {t:8s} len {v['len']:5d} rmin {v['rmin']:4d} gmax {v['gmax']:5.1f} z {v['z0']} -> {v['zmin']} -> {v['z1']}")
        for c in fig['own']:
            print('   own', c['a'], c['b'], 'gap', c['gap'], 'OK' if c['ok'] else 'CONFLICT', c['at'], [(x['over'], x['za'], x['zb'], x['at']) for x in c['cross']])
        for c in fig['old']:
            print('   old', c['t'], '|', c['old'], c['kind'], 'gap', c['gap'], 'OK' if c['ok'] else 'CONFLICT', 'z old', c['z_old'], 'new', c['z_new'], c['at'], c['note'])
    if only: return out
    base = [s for s in out['stations'].values() if not s.get('variant_of')]   # the plan's five stations; variants are shown apart
    tot = sum(s['fig']['vol'] for s in base)
    out['total_vol'] = tot
    out['total_vs_magenta'] = tot / out['params']['magenta_vol']
    F5 = [s['fig'] for s in base]
    out['total_esc_street'] = sum(f['esc_street'] for f in F5)
    out['total_esc_plat'] = sum(f['esc_plat'] for f in F5)
    out['total_esc_direct'] = sum(f['esc_direct'] for f in F5)
    out['total_cross'] = sum(f['n_cross'] for f in F5)
    out['total_old_checked'] = sum(f['n_old'] for f in F5)
    out['min_own'] = min(f['min_own'] for f in F5 if f['own'])
    out['min_old'] = min(f['min_old'] for f in F5)
    json.dump(out, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
    print('total', round(tot / 1e6, 2), 'million m3 =', round(out['total_vs_magenta'], 1), 'Magentas ->', os.path.relpath(OUT))
    return out


if __name__ == '__main__':
    main()
