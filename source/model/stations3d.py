"""The underground stations in three dimensions: one model of each station of the plan, with its levels, platforms, points, tunnels and
ways down, and the dimensions that follow from the plan's figures and from a few stated design choices.

    python3 model/stations3d.py        # -> src/data/stations3d.json (a second)

Why two levels. model/throat.py shows that at the four ends of station where two tunnels meet (both ends of Paris Nord-Est, the triangle
end of Montparnasse and of Gare de Lyon), an arriving train from one tunnel and a departing train to the other need the same crossing
18 times in the busiest hour if everything is on one level. Each TGV station is therefore drawn on two platform levels, one for each
direction: the trains that run one way stop on the upper level, those that run the other way on the lower level. Every arriving track
then reaches its platforms without cutting any departing track, at all four ends, and each half of the station is the 'half' that
model/throat.py and the timetable already use (three TGV platform tracks and those of the regional trains of that direction).

What comes from the plan: the platform tracks of each station and their lengths (model/nordest.py), the length of the fans of points
(model/throat.py), the halls kept as entrances, the 35 m depth of the model's illustration (now the mean of the two levels), Magenta's
width per track. What is a design choice of this file, marked ASSUMPTION: platform widths, distances between tracks, heights of the
levels, the gradient where the two tracks of a tunnel part in height, the diameters of the tubes, the place of the ways down. Positions
of the existing structures drawn beside the stations (Magenta, RER A and D, Haussmann-Saint-Lazare) are indicative: no survey was used.

Coordinates: x along the tracks (m), y across (m), z height (m, 0 = street level). Every station is centred on the middle of its platforms.
"""
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
NE_JSON = os.path.join(HERE, 'outputs', 'nordest.json')
THROAT_JSON = os.path.join(HERE, '..', 'src', 'data', 'throat.json')
OUT = os.path.join(HERE, '..', 'src', 'data', 'stations3d.json')

# --- design choices (ASSUMPTION unless a source is named) -------------------------------------------------------------------------------
EDGE = 1.70          # m from the centre of a track to the edge of its platform (French loading gauge; the exact offset is set by EN 15273)
PAIR = 4.50          # m between the centres of two tracks with no platform between them
WALL = 2.30          # m from the centre of an outer track to the inside face of the wall (walkway, signals, cables)
ISLAND = 10.0        # m, width of a platform between two tracks: two escalators and a stair side by side (about 4 m) and 3 m free each side
SIDE = 8.0           # m, width of a platform along a wall
WALL_T = 1.2         # m, thickness of the walls of the box (diaphragm walls)
PLAT_H = 0.55        # m, platform height above the rail: one of the two heights of the European rules (550 or 760 mm) [tsi]
CLEAR = 7.5          # m from the rail to the underside of the slab above: 25 kV overhead line, smoke extraction, lighting
SLAB = 1.5           # m, slab between two levels, and the roof slab
TRACKBED = 1.0       # m from the rail to the top of the slab below (slab track)
BASE = 2.0           # m, bottom slab (holds the water pressure)
CONC_H = 5.0         # m, clear height of the concourse over the platforms
RAIL_UP, RAIL_LOW = -30.0, -40.0   # m, rails of the upper and lower platform levels: 10 m apart, their mean is the model's illustration of 35 m
GRADE = 0.025        # rise per metre where the two tracks of a tunnel part in height; the European rules allow up to 0.035 [tsi]
TUBE_R = 4.75        # m, outer radius of a single-track tube (about 8.5 m inside, for 25 kV at 100 km/h)
BORE_R = 6.25        # m, outer radius of a two-track tunnel (about 11 m inside)
TUBE_UP = 3.0        # m from the rail to the centre of a tube
CORE_FROM_MID = 100.0  # m: ways down at 100 m each side of the middle of a 400 m platform, so no coach is more than 100 m from one
XS = None
ESC_SLOPE = 30.0     # degrees, slope of an escalator
SUB_GAP = 12.0       # m between the box of the TGV platforms and the box of the suburban platforms beside it
LEN = {'TGV': 400.0, 'TER': 350.0, 'TGV/TER': 400.0, 'RER G': 225.0, 'RER F': 225.0}   # replaced by the plan's figures below
TUNNEL_OUT = 250.0   # m of approach tunnel drawn beyond the place where the two tracks of a tunnel meet again
MAGENTA = {'length': 225.0, 'width': 54.0, 'height': 13.5, 'depth': 30.0}   # [magenta] (also src/sections/stations/data.json)

T = lambda en, fr: {'en': en, 'fr': fr}


def num(x, lang, d=0):
    s = f'{x:,.{d}f}'
    return s.replace(',', ' ').replace('.', ',') if lang == 'fr' else s


def mtxt(x, d=0):
    return T(num(x, 'en', d) + ' m', num(x, 'fr', d) + ' m')


def lay(seq):
    """Positions across the box of the tracks and platforms of one level, from a sequence such as ['TGV', 'P', 'TGV', 'TER', 'P', 'TER']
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
    """Length of the fan of points between the platform tracks of one level and its tunnel tracks: model/throat.py, points of 0.085
    (60 to 70 km/h on the turning track); one tunnel or two."""
    if n >= 4:
        f = throat['fan']['p085']['t%d' % min(5, n)]['two' if tunnels == 2 else 'one']
    elif n > 1:
        f = (n - 1) / 2.0 * throat['track_gap'] / 0.085 + 40.0 + (throat['tunnel_gap'] / 0.085 + 40.0 if tunnels == 2 else 0)
    else:                                   # one platform track each way: no points, the two tracks only part round the island platform
        f = (ISLAND + 2 * EDGE - PAIR) / 2.0 / 0.05
    return round(f / 5.0) * 5.0


class Model:
    def __init__(self):
        self.p, self.dims, self.notes = [], [], []

    def box(self, x, y, z, k, layer, name=None):
        self.p.append({'t': 'box', 'x': [round(v, 2) for v in x], 'y': [round(v, 2) for v in y], 'z': [round(v, 2) for v in z], 'k': k, 'l': layer, **({'n': name} if name else {})})

    def prism(self, poly, z, k, layer, name=None):
        self.p.append({'t': 'prism', 'p': [[round(a, 2), round(b, 2)] for a, b in poly], 'z': [round(v, 2) for v in z], 'k': k, 'l': layer, **({'n': name} if name else {})})

    def tube(self, c, r, k, layer, name=None):
        self.p.append({'t': 'tube', 'c': [[round(v, 2) for v in q] for q in c], 'r': r, 'k': k, 'l': layer, **({'n': name} if name else {})})

    def ramp(self, a, b, w, k, layer, name=None):
        self.p.append({'t': 'ramp', 'a': [round(v, 2) for v in a], 'b': [round(v, 2) for v in b], 'w': w, 'k': k, 'l': layer, **({'n': name} if name else {})})

    def line(self, c, k, layer):
        self.p.append({'t': 'line', 'c': [[round(v, 2) for v in q] for q in c], 'k': k, 'l': layer})

    def dim(self, a, b, txt, off, layer='dims', only=None):
        self.p.append({'t': 'dim', 'a': [round(v, 2) for v in a], 'b': [round(v, 2) for v in b], 'o': off, 'txt': txt, 'l': layer, **({'only': only} if only else {})})

    def label(self, at, txt, layer='labels', cls='', dx=0, dy=0, only=None):
        self.p.append({'t': 'label', 'at': [round(v, 2) for v in at], 'txt': txt, 'l': layer, 'c': cls, 'dx': dx, 'dy': dy, **({'only': only} if only else {})})


def section_dims(M, levels, conc_floor, top, bottom, y_side, x=None):
    """Dimensions shown in the cross-section (view 'across', cut just beyond the ways down nearest the end): the widths of every
    platform and of each box, and the chain of heights from the street to the bottom slab, on the right of the section."""
    x = XS if x is None else x
    for g in levels:
        for p0, p1 in g['plats']:
            M.dim([x, p0, g['rail'] + PLAT_H], [x, p1, g['rail'] + PLAT_H], mtxt(p1 - p0, 0), [0, 0, 3.2], only='across')
        for k, yy in g['tracks']:
            M.label([x, yy, g['rail'] + 4.6], T(k, k), 'labels', 'trk', 0, 0, only='across')
    chain = [(0.0, conc_floor), (conc_floor, levels[0]['rail'])] + ([(levels[0]['rail'], levels[1]['rail'])] if len(levels) > 1 and levels[1]['rail'] != levels[0]['rail'] else []) + \
            [(min(l['rail'] for l in levels), bottom)]
    for a, b in chain:
        M.dim([x, y_side, a], [x, y_side, b], mtxt(abs(a - b), 0 if abs(a - b) == int(abs(a - b)) else 1), [0, 6, 0], only='across')
    for z, en, fr in ((0.0, 'street', 'rue'), (conc_floor, 'concourse floor', 'sol de la salle d’échanges'), (top, 'top of the box', 'haut de la boîte'), (bottom, 'bottom of the box', 'fond de la boîte')):
        M.label([x, y_side + 16, z], T(f'{num(z, "en", 0 if z == int(z) else 1).replace("-", "−")} m  {en}', f'{num(z, "fr", 0 if z == int(z) else 1).replace("-", "−")}\u00a0m  {fr}'), 'dims', 'lvl', 0, 4, only='across')


def level_geometry(M, lvl, x_mid, y0, ends, throat, conc_floor):
    """One platform level: its box, platforms, tracks, fans of points at both ends and, beyond them, the tubes of its tracks."""
    width, tracks, plats = lay(lvl['seq'])
    rail, layer = lvl['rail'], lvl['layer']
    floor, ceil = rail - TRACKBED, rail + CLEAR
    half = max(LEN[k] for k, _ in tracks) / 2.0
    xa, xb = x_mid - half, x_mid + half
    yi0, yi1 = y0, y0 + width
    M.box([xa, xb], [yi0 - WALL_T, yi1 + WALL_T], [floor - (BASE if lvl.get('bottom') else SLAB), ceil], 'shell', layer, lvl['name'])
    for p0, p1 in plats:
        ks = [k for k, yy in tracks if abs(yy - p0 + EDGE) < 0.01 or abs(yy - p1 - EDGE) < 0.01]
        L = max(LEN[k] for k in ks) / 2.0
        M.box([x_mid - L, x_mid + L], [y0 + p0, y0 + p1], [floor, rail + PLAT_H], 'platform', layer)
    out = {'width_in': width, 'width_out': width + 2 * WALL_T, 'tracks': [[k, round(y0 + yy, 2)] for k, yy in tracks],
           'plats': [[round(y0 + a, 2), round(y0 + b, 2)] for a, b in plats], 'x': [xa, xb], 'rail': rail, 'floor': floor, 'ceil': ceil, 'fans': {}}
    for side, end in ends.items():
        sgn = -1 if side == 'W' else 1
        xe = xa if sgn < 0 else xb
        n, tun = len(tracks) // lvl.get('dirs', 1), end['tunnels']      # tracks of one direction, which one tunnel track spreads over
        F = end.get('fan') or fan_len(throat, n, tun)
        ym = y0 + width / 2.0
        gap = 2 * TUBE_R + 6.0
        ys = [ym] if tun == 1 else [ym - gap / 2.0, ym + gap / 2.0]
        wf = (tun - 1) * gap + 2 * TUBE_R + 2 * WALL_T
        xf = xe + sgn * F
        M.prism([[xe, yi0 - WALL_T], [xf, ym - wf / 2], [xf, ym + wf / 2], [xe, yi1 + WALL_T]], [floor - SLAB, ceil], 'fan', layer)
        for k, yy in tracks:                                           # each platform track runs on to the fan and joins its tunnel track
            yt = min(ys, key=lambda v: abs(v - (y0 + yy)))
            M.line([[xe, y0 + yy, rail], [xe + sgn * F * 0.45, y0 + yy + (yt - y0 - yy) * 0.25, rail], [xf, yt, rail]], 'track_' + kind_key(k), layer)
        for k, yy in tracks:
            M.line([[xa, y0 + yy, rail], [xb, y0 + yy, rail]], 'track_' + kind_key(k), layer)
        out['fans'][side] = {'len': F, 'x_end': xf, 'ys': ys, 'tunnels': tun}
    return out


def kind_key(k):
    return {'TGV': 'tgv', 'TER': 'ter', 'TGV/TER': 'tgv', 'RER G': 'rerg', 'RER F': 'rerf'}[k]


def approach(M, lv_up, lv_low, side, heading, names, kind='tgv'):
    """Beyond the fans: for each tunnel, its upper tube (one direction) and its lower tube (the other) meet again in height at the mean
    depth, then run on as one two-track tunnel."""
    fu, fl = lv_up['fans'][side], lv_low['fans'][side]
    sgn = -1 if side == 'W' else 1
    rail_mid = (lv_up['rail'] + lv_low['rail']) / 2.0
    L = (lv_up['rail'] - rail_mid) / GRADE
    res = []
    for j, yj in enumerate(fu['ys']):
        a = math.radians(heading[j])
        dx, dy = sgn * math.cos(a), math.sin(a)
        x0 = fu['x_end']
        mx, my = x0 + dx * L, yj + dy * L
        ex, ey = mx + dx * TUNNEL_OUT, my + dy * TUNNEL_OUT
        for lv, off in ((lv_up, -2.25), (lv_low, 2.25)):
            r0 = lv['rail']
            M.tube([[x0, yj, r0 + TUBE_UP], [x0 + dx * L * 0.15, yj + dy * L * 0.15, r0 + TUBE_UP], [mx, my + off * sgn, rail_mid + TUBE_UP]], TUBE_R, 'tube_' + kind, 'tunnels')
            M.line([[x0, yj, r0], [mx, my + off * sgn, rail_mid]], 'track_' + kind, 'tunnels')
            M.line([[mx, my + off * sgn, rail_mid], [ex, ey + off * sgn, rail_mid]], 'track_' + kind, 'tunnels')
        M.tube([[mx, my, rail_mid + TUBE_UP], [ex, ey, rail_mid + TUBE_UP]], BORE_R, 'bore_' + kind, 'tunnels')
        M.label([ex, ey, rail_mid + 10], names[j], 'labels', 'tun')
        res.append({'sep_len': L, 'mid': [mx, my]})
    return res


def cores(M, lv_up, lv_low, conc_floor, x_mid, plen):
    """Ways down on every island platform at two points: escalators from the upper platforms to the concourse, and from the lower
    platforms to the upper ones, beside a lift that serves the three floors."""
    run_up = (conc_floor - (lv_up['rail'] + PLAT_H)) / math.tan(math.radians(ESC_SLOPE))
    n = 0
    xs = [x_mid - CORE_FROM_MID, x_mid + CORE_FROM_MID] if plen >= 300 else [x_mid - plen / 4.0, x_mid + plen / 4.0]
    for p0, p1 in lv_up['plats']:
        if p1 - p0 < ISLAND - 0.1: continue
        yc = (p0 + p1) / 2
        for i, xc in enumerate(xs):
            s = -1 if i == 0 else 1
            M.ramp([xc - s * run_up / 2, yc - 1.0, lv_up['rail'] + PLAT_H], [xc + s * run_up / 2, yc - 1.0, conc_floor], 2.4, 'esc', 'access')
            M.box([xc - 1.5, xc + 1.5], [yc + 1.6, yc + 4.2], [lv_low['rail'] + PLAT_H if lv_low else lv_up['rail'] + PLAT_H, conc_floor + CONC_H], 'lift', 'access')
            n += 1
    run_low = 0
    if lv_low:
        run_low = ((lv_up['rail'] + PLAT_H) - (lv_low['rail'] + PLAT_H)) / math.tan(math.radians(ESC_SLOPE))
        for p0, p1 in lv_low['plats']:
            if p1 - p0 < ISLAND - 0.1: continue
            yc = (p0 + p1) / 2
            for i, xc in enumerate(xs):
                s = -1 if i == 0 else 1
                x1 = xc - s * (run_up / 2 + 6)
                M.ramp([x1 - s * run_low, yc - 1.0, lv_low['rail'] + PLAT_H], [x1, yc - 1.0, lv_up['rail'] + PLAT_H], 2.4, 'esc', 'access')
    return {'run_up': run_up, 'run_low': run_low, 'n': n, 'xs': xs}


def train(M, x_mid, y, rail, length, k, layer, units=1):
    """A train standing at a platform, for scale: TGV sets of 200 m, regional and suburban trains as one block."""
    w, h = 2.9, 4.1
    if units == 2:
        M.box([x_mid - length / 2, x_mid - 1], [y - w / 2, y + w / 2], [rail + 0.3, rail + h], k, 'trains')
        M.box([x_mid + 1, x_mid + length / 2], [y - w / 2, y + w / 2], [rail + 0.3, rail + h], k, 'trains')
    else:
        M.box([x_mid - length / 2, x_mid + length / 2], [y - w / 2, y + w / 2], [rail + 0.3, rail + h], k, 'trains')


def street(M, x0, x1, y0, y1):
    M.box([x0, x1], [y0, y1], [-0.6, 0.0], 'ground', 'street')


def tgv_station(N, throat, spec):
    """A TGV station: two platform levels, one per direction, a concourse on top, the suburban box beside if there is one."""
    M = Model()
    up = dict(spec['up'], rail=RAIL_UP, layer='upper')
    low = dict(spec['low'], rail=RAIL_LOW, layer='lower', bottom=True)
    w_up = lay(up['seq'])[0]
    y0 = -w_up / 2.0
    lu = level_geometry(M, up, 0.0, y0, spec['ends'], throat, None)
    ll = level_geometry(M, low, 0.0, y0, spec['ends'], throat, None)
    conc_floor = lu['ceil'] + SLAB
    top = conc_floor + CONC_H + SLAB
    sub = None
    ymax = lu['plats'][-1][1] + WALL + WALL_T
    if spec.get('sub'):
        s = dict(spec['sub'], rail=RAIL_UP, layer='suburban', dirs=2)
        ys = y0 + w_up + WALL_T * 2 + SUB_GAP
        sub = level_geometry(M, s, spec['sub'].get('x', 0.0), ys, spec['sub']['ends'], throat, None)
        for side, end in spec['sub']['ends'].items():
            f = sub['fans'][side]; sg = -1 if side == 'W' else 1
            for j, yj in enumerate(f['ys']):
                a = math.radians(end['heading'][j]); dx, dy = sg * math.cos(a), math.sin(a)
                ex, ey = f['x_end'] + dx * (TUNNEL_OUT + 200), yj + dy * (TUNNEL_OUT + 200)
                M.tube([[f['x_end'], yj, RAIL_UP + TUBE_UP], [ex, ey, RAIL_UP + TUBE_UP]], BORE_R, 'bore_' + end['kind'], 'tunnels')
                M.line([[f['x_end'], yj - 2.25, RAIL_UP], [ex, ey - 2.25, RAIL_UP]], 'track_' + end['kind'], 'tunnels')
                M.line([[f['x_end'], yj + 2.25, RAIL_UP], [ex, ey + 2.25, RAIL_UP]], 'track_' + end['kind'], 'tunnels')
                M.label([ex, ey, RAIL_UP + 10], end['names'][j], 'labels', 'tun')
        ymax = sub['plats'][-1][1] + WALL + WALL_T
    # concourse: over the platforms of both boxes, and on to the halls
    cx0, cx1 = spec.get('conc_x', [-210.0, 210.0])
    yc0, yc1 = y0 - WALL_T, ymax
    M.box([cx0, cx1], [yc0, yc1], [conc_floor - SLAB, conc_floor], 'slab', 'concourse')
    M.box([cx0, cx1], [yc0, yc1], [conc_floor, conc_floor + CONC_H], 'concourse', 'concourse', spec['conc_name'])
    # the approaches
    apps = {}
    for side, end in spec['ends'].items():
        apps[side] = approach(M, lu, ll, side, end['heading'], end['names'])
    # ways down
    c = cores(M, lu, ll, conc_floor, 0.0, LEN['TGV'])
    cs = cores(M, sub, None, conc_floor, spec['sub'].get('x', 0.0), LEN['RER G']) if sub else None
    # halls at the street and their escalators down to the concourse
    run_h = (0.0 - conc_floor) / math.tan(math.radians(ESC_SLOPE))
    for h in spec['halls']:
        M.box([h['x'] - h['len'] / 2, h['x'] + h['len'] / 2], [h['y'][0], h['y'][1]], [0.0, h['h']], 'hall', 'street', h['name'])
        yy = (max(h['y'][0], yc0) + min(h['y'][1], yc1)) / 2
        for dy in (-6, 0, 6):
            M.ramp([h['x'] - run_h / 2, yy + dy, conc_floor], [h['x'] + run_h / 2, yy + dy, 0.0], 3.6, 'esc', 'access')
    # trains for scale
    t_up = [k for k in lu['tracks'] if k[0] in ('TGV', 'TGV/TER')]
    train(M, 0.0, t_up[0][1], RAIL_UP, LEN['TGV'] - 4, 'train_tgv', 'trains', units=2)
    t_low = [k for k in ll['tracks'] if k[0] in ('TER',)] or [k for k in ll['tracks']][-1:]
    train(M, 0.0, t_low[0][1], RAIL_LOW, 330.0 if t_low[0][0] == 'TER' else LEN['TGV'] - 4, 'train_ter' if t_low[0][0] == 'TER' else 'train_tgv', 'trains')
    t_low2 = [k for k in ll['tracks'] if k[0] == 'TGV']
    train(M, 0.0, t_low2[1][1], RAIL_LOW, LEN['TGV'] - 4, 'train_tgv', 'trains', units=2)
    if sub:
        train(M, spec['sub'].get('x', 0.0), sub['tracks'][0][1], RAIL_UP, 224.0, 'train_rer', 'trains')
    # existing structures (indicative)
    for e in spec.get('existing', []):
        if e['t'] == 'box': M.box(e['x'], e['y'], e['z'], 'existing', 'existing', e['name'])
        else: M.tube(e['c'], e['r'], 'existing', 'existing', e['name'])
    # ground, cut open
    xs = [p for q in M.p if q['t'] in ('box', 'prism') for p in (q['x'] if q['t'] == 'box' else [a for a, _ in q['p']])]
    gx0, gx1 = min(xs) - 40, max(xs) + 40
    street(M, gx0, gx1, min(yc0, -60) - 60, max(yc1, 60) + 60)
    # dimensions and labels
    xa, xb = lu['x']
    yo = lu['plats'][0][0]
    M.dim([xa, y0 - WALL_T, RAIL_UP + PLAT_H], [xb, y0 - WALL_T, RAIL_UP + PLAT_H], mtxt(xb - xa), [0, -14, 0])
    M.dim([xa, y0 - WALL_T, conc_floor + CONC_H + SLAB], [xa, y0 + w_up + WALL_T, conc_floor + CONC_H + SLAB], mtxt(w_up + 2 * WALL_T, 1), [0, 0, 8])
    for side in spec['ends']:
        f = lu['fans'][side]; xe = xa if side == 'W' else xb
        M.dim([xe, y0 - WALL_T, RAIL_UP + CLEAR], [f['x_end'], y0 - WALL_T, RAIL_UP + CLEAR], mtxt(f['len']), [0, -10, 4])
        sep = apps[side][0]['sep_len']; sg = -1 if side == 'W' else 1
        M.dim([f['x_end'], f['ys'][0], RAIL_LOW - 6], [f['x_end'] + sg * sep, f['ys'][0], RAIL_LOW - 6], T(f'{num(sep, "en")} m at {num(GRADE * 1000, "en")} mm/m', f'{num(sep, "fr")} m à {num(GRADE * 1000, "fr")} mm/m'), [0, 0, -4])
    xv = xb + 30
    for z, en, fr in ((0.0, 'street', 'rue'), (conc_floor, 'concourse', 'salle d’échanges'), (RAIL_UP, 'upper rails', 'rails du niveau haut'), (RAIL_LOW, 'lower rails', 'rails du niveau bas')):
        M.label([xb + 8, y0 - WALL_T - 2, z], T(f'{num(z, "en", 0 if z == int(z) else 1).replace("-", "−")} m  {en}', f'{num(z, "fr", 0 if z == int(z) else 1).replace("-", "−")} m  {fr}'), 'dims', 'lvl')
    M.dim([xb + 4, y0 - WALL_T, 0.0], [xb + 4, y0 - WALL_T, RAIL_LOW], mtxt(-RAIL_LOW), [0, -16, 0])
    M.dim([xb + 4, y0 - WALL_T, RAIL_LOW], [xb + 4, y0 - WALL_T, RAIL_UP], mtxt(RAIL_UP - RAIL_LOW), [0, -26, 0])
    M.label([xa + 60, y0 - WALL_T, RAIL_UP + CLEAR], up['name'], 'labels', 'lvlname', 0, -4)
    M.label([xb - 60, y0 - WALL_T, RAIL_LOW + 1], low['name'], 'labels', 'lvlname', 0, 18)
    M.label([(cx0 + cx1) / 2, yc1, conc_floor + CONC_H], spec['conc_name'], 'labels', 'conc')
    for h in spec['halls']: M.label([h['x'], h['y'][1], h['h']], h['name'], 'labels', 'hall')
    for e in spec.get('existing', []):
        at = [sum(e['x']) / 2, e['y'][1], e['z'][1]] if e['t'] == 'box' else e['c'][-1]
        M.label(at, e['name'], 'labels', 'old')
    if sub:
        M.label([sub['x'][1] - 30, sub['plats'][-1][1] + WALL + WALL_T, RAIL_UP + CLEAR], spec['sub']['name'], 'labels', 'lvlname')
        M.dim([sub['x'][0], sub['plats'][-1][1] + WALL + WALL_T, RAIL_UP + PLAT_H], [sub['x'][1], sub['plats'][-1][1] + WALL + WALL_T, RAIL_UP + PLAT_H], mtxt(sub['x'][1] - sub['x'][0]), [0, 14, 0])
    section_dims(M, [lu, ll] + ([sub] if sub else []), conc_floor, top, RAIL_LOW - TRACKBED - BASE, ymax + 6)
    for g, nm in ((lu, up['name']), (ll, low['name'])):
        M.label([XS, g['plats'][0][0] - WALL, g['ceil'] - 0.5], nm, 'labels', 'lvlL', 4, 14, only='across')
    # figures
    H = top - (RAIL_LOW - TRACKBED - BASE)
    vol_box = (xb - xa) * (w_up + 2 * WALL_T) * H
    vol_fans = 0.0
    for side in spec['ends']:
        f = lu['fans'][side]; n_t = f['tunnels']; gap = 2 * TUBE_R + 6.0
        wf = (n_t - 1) * gap + 2 * TUBE_R + 2 * WALL_T
        vol_fans += f['len'] * (w_up + 2 * WALL_T + wf) / 2 * (lu['ceil'] - (RAIL_LOW - TRACKBED - SLAB))
    vol_sub = ((sub['x'][1] - sub['x'][0]) * sub['width_out'] * (top - (RAIL_UP - TRACKBED - BASE)) + sum(sub['fans'][s]['len'] * sub['width_out'] * 0.6 * (sub['ceil'] - sub['floor'] + SLAB) for s in sub['fans'])) if sub else 0.0
    length = (xb - xa) + sum(lu['fans'][s]['len'] for s in spec['ends']) + sum(apps[s][0]['sep_len'] for s in spec['ends'])
    fig = {'levels': [lvl_fig(up, lu), lvl_fig(low, ll)] + ([lvl_fig(dict(spec['sub'], rail=RAIL_UP), sub)] if sub else []),
           'conc_floor': conc_floor, 'top': top, 'bottom': RAIL_LOW - TRACKBED - BASE, 'height': H,
           'box_len': xb - xa, 'box_w': w_up + 2 * WALL_T, 'conc_len': cx1 - cx0, 'fan': {s: lu['fans'][s]['len'] for s in spec['ends']},
           'sep': {s: apps[s][0]['sep_len'] for s in spec['ends']}, 'length': length,
           'tunnels_at': {s: spec['ends'][s]['tunnels'] for s in spec['ends']},
           'vol': {'box': vol_box, 'fans': vol_fans, 'sub': vol_sub, 'total': vol_box + vol_fans + vol_sub},
           'vol_vs_magenta': (vol_box + vol_fans + vol_sub) / (MAGENTA['length'] * MAGENTA['width'] * MAGENTA['height']),
           'cores': c['n'] + (cs['n'] if cs else 0), 'run_up': c['run_up'], 'run_low': c['run_low'], 'run_hall': run_h,
           'rise_hall': -conc_floor, 'rise_up': conc_floor - (RAIL_UP + PLAT_H), 'rise_low': RAIL_UP - RAIL_LOW,
           'platform_tracks': len(lu['tracks']) + len(ll['tracks']) + (len(sub['tracks']) if sub else 0)}
    return M, fig


def lvl_fig(spec, g):
    kinds = {}
    for k, _ in g['tracks']: kinds[k] = kinds.get(k, 0) + 1
    return {'name': spec['name'], 'rail': g['rail'], 'tracks': len(g['tracks']), 'kinds': kinds, 'width_in': g['width_in'],
            'width_out': g['width_out'], 'length': g['x'][1] - g['x'][0], 'platforms': len(g['plats']),
            'plat_w': [round(b - a, 1) for a, b in g['plats']]}


def sub_station(N, throat, spec):
    """A suburban through station on one level (Saint-Lazare, Châtelet-Les Halles): both directions side by side, one two-track tunnel
    at each end, so no track crosses another."""
    M = Model()
    lvl = dict(spec['lvl'], layer='suburban', bottom=True, dirs=2)
    w = lay(lvl['seq'])[0]
    y0 = -w / 2.0
    g = level_geometry(M, lvl, 0.0, y0, spec['ends'], throat, None)
    conc_floor = g['ceil'] + SLAB
    top = conc_floor + CONC_H + SLAB
    M.box([-130.0, 130.0], [y0 - WALL_T, y0 + w + WALL_T], [conc_floor - SLAB, conc_floor], 'slab', 'concourse')
    M.box([-130.0, 130.0], [y0 - WALL_T, y0 + w + WALL_T], [conc_floor, conc_floor + CONC_H], 'concourse', 'concourse', spec['conc_name'])
    for side, end in spec['ends'].items():
        f = g['fans'][side]; sg = -1 if side == 'W' else 1
        for j, yj in enumerate(f['ys']):
            a = math.radians(end['heading'][j]); dx, dy = sg * math.cos(a), math.sin(a)
            pts = [[f['x_end'], yj, lvl['rail'] + TUBE_UP]]
            L = end.get('run', TUNNEL_OUT + 200); dz = end.get('climb', 0.0)
            ex, ey = f['x_end'] + dx * L, yj + dy * L
            M.tube([[f['x_end'], yj, lvl['rail'] + TUBE_UP], [ex, ey, lvl['rail'] + dz + TUBE_UP]], BORE_R, 'bore_' + end['kind'], 'tunnels')
            for off in (-2.25, 2.25):
                M.line([[f['x_end'], yj + off, lvl['rail']], [ex, ey + off, lvl['rail'] + dz]], 'track_' + end['kind'], 'tunnels')
            M.label([ex, ey, lvl['rail'] + dz + 10], end['names'][j], 'labels', 'tun')
    c = cores(M, g, None, conc_floor, 0.0, LEN['RER G'])
    run_h = (0.0 - conc_floor) / math.tan(math.radians(ESC_SLOPE))
    for h in spec['halls']:
        M.box([h['x'] - h['len'] / 2, h['x'] + h['len'] / 2], [h['y'][0], h['y'][1]], [0.0, h['h']], 'hall', 'street', h['name'])
        for dy in (-6, 0, 6):
            M.ramp([h['x'] - run_h / 2, dy, conc_floor], [h['x'] + run_h / 2, dy, 0.0], 3.6, 'esc', 'access')
        M.label([h['x'], h['y'][1], h['h']], h['name'], 'labels', 'hall')
    train(M, 0.0, g['tracks'][0][1], lvl['rail'], 224.0, 'train_rer', 'trains')
    for e in spec.get('existing', []):
        if e['t'] == 'box': M.box(e['x'], e['y'], e['z'], 'existing', 'existing', e['name'])
        else: M.tube(e['c'], e['r'], 'existing', 'existing', e['name'])
        at = [sum(e['x']) / 2, e['y'][1], e['z'][1]] if e['t'] == 'box' else e['c'][-1]
        M.label(at, e['name'], 'labels', 'old')
    street(M, -620.0, 620.0, -140.0, 140.0)
    xa, xb = g['x']
    M.dim([xa, y0 - WALL_T, lvl['rail'] + PLAT_H], [xb, y0 - WALL_T, lvl['rail'] + PLAT_H], mtxt(xb - xa), [0, -14, 0])
    M.dim([xa, y0 - WALL_T, top], [xa, y0 + w + WALL_T, top], mtxt(w + 2 * WALL_T, 1), [0, 0, 8])
    for side in spec['ends']:
        f = g['fans'][side]; xe = xa if side == 'W' else xb
        M.dim([xe, y0 - WALL_T, lvl['rail'] + CLEAR], [f['x_end'], y0 - WALL_T, lvl['rail'] + CLEAR], mtxt(f['len']), [0, -10, 4])
    M.dim([xb + 4, y0 - WALL_T, 0.0], [xb + 4, y0 - WALL_T, lvl['rail']], mtxt(-lvl['rail']), [0, -16, 0])
    for z, en, fr in ((0.0, 'street', 'rue'), (conc_floor, 'concourse', 'salle d’échanges'), (lvl['rail'], 'rails', 'rails')):
        M.label([xb + 8, y0 - WALL_T - 2, z], T(f'{num(z, "en", 0 if z == int(z) else 1).replace("-", "−")} m  {en}', f'{num(z, "fr", 0 if z == int(z) else 1).replace("-", "−")} m  {fr}'), 'dims', 'lvl')
    M.label([0.0, y0 - WALL_T, lvl['rail'] + CLEAR - 1], lvl['name'], 'labels', 'lvlname', 0, -8)
    M.label([0.0, y0 + w + WALL_T, conc_floor + CONC_H], spec['conc_name'], 'labels', 'conc')
    section_dims(M, [g], conc_floor, top, lvl['rail'] - TRACKBED - BASE, y0 + w + WALL_T + 6, LEN['RER G'] / 4 + 10)
    H = top - (lvl['rail'] - TRACKBED - BASE)
    vol_box = (xb - xa) * (w + 2 * WALL_T) * H
    vol_fans = sum(g['fans'][s]['len'] * (w + 2 * WALL_T + 2 * BORE_R) / 2 * (g['ceil'] - g['floor'] + BASE) for s in spec['ends'])
    fig = {'levels': [lvl_fig(lvl, g)], 'conc_floor': conc_floor, 'top': top, 'bottom': lvl['rail'] - TRACKBED - BASE, 'height': H,
           'box_len': xb - xa, 'box_w': w + 2 * WALL_T, 'fan': {s: g['fans'][s]['len'] for s in spec['ends']}, 'sep': {},
           'length': (xb - xa) + sum(g['fans'][s]['len'] for s in spec['ends']), 'tunnels_at': {s: 1 for s in spec['ends']},
           'vol': {'box': vol_box, 'fans': vol_fans, 'sub': 0.0, 'total': vol_box + vol_fans},
           'vol_vs_magenta': (vol_box + vol_fans) / (MAGENTA['length'] * MAGENTA['width'] * MAGENTA['height']),
           'cores': c['n'], 'run_up': c['run_up'], 'run_low': 0.0, 'run_hall': run_h, 'rise_hall': -conc_floor,
           'rise_up': conc_floor - (lvl['rail'] + PLAT_H), 'rise_low': 0.0, 'platform_tracks': len(g['tracks'])}
    return M, fig


def magenta_box(x, y_far, name, z_mid=None):
    zm = -MAGENTA['depth'] if z_mid is None else z_mid
    return {'t': 'box', 'x': [x - MAGENTA['length'] / 2, x + MAGENTA['length'] / 2], 'y': [y_far - MAGENTA['width'], y_far],
            'z': [zm - MAGENTA['height'] / 2, zm + MAGENTA['height'] / 2], 'name': name}


def specs(N):
    D = N['cost']['detail']
    assert D['Paris Nord-Est'] == {'hs': 6, 'ter': 4, 'sub': 6} and D['Montparnasse'] == {'hs': 6, 'ter': 4, 'sub': 2} and D['Gare de Lyon']['hs'] == 8, \
        'the platform tracks of the plan changed: redraw the sequences of tracks below'
    assert N['sub_tracks']['Saint-Lazare'] == {'h': 4} and N['sub_tracks']['Châtelet-Les Halles'] == {'n': 2}
    five = ['S', 'TER', 'TER', 'P', 'TGV', 'TGV', 'P', 'TGV']          # three TGV and two TER tracks of one direction
    five_r = ['TGV', 'P', 'TGV', 'TGV', 'P', 'TER', 'TER', 'S']        # the same, mirrored, so the regional platforms lie on the same side
    four = ['TGV', 'P', 'TGV', 'TGV', 'P', 'TGV/TER']                  # Gare de Lyon: three TGV tracks and the fourth shared with the TER
    return {
        'nordest': {
            'name': T('Paris Nord-Est', 'Paris Nord-Est'),
            'up': {'seq': five, 'name': T('Upper level, −30 m: trains towards Montparnasse and Gare de Lyon', 'Niveau haut, −30 m : trains vers Montparnasse et la gare de Lyon')},
            'low': {'seq': five, 'name': T('Lower level, −40 m: trains towards the north and the east', 'Niveau bas, −40 m : trains vers le Nord et l’Est')},
            'ends': {'W': {'tunnels': 2, 'heading': [-12, 12], 'names': [T('to Montparnasse, 6 km', 'vers Montparnasse, 6 km'), T('to Gare de Lyon, 5 km', 'vers la gare de Lyon, 5 km')]},
                     'E': {'tunnels': 2, 'heading': [-10, 14], 'names': [T('north lines, portal at Porte de la Chapelle', 'lignes du Nord, tête à la porte de la Chapelle'), T('east lines, portal at Rosa Parks', 'lignes de l’Est, tête à Rosa Parks')]}},
            'sub': {'seq': ['TER' if False else 'RER G', 'P', 'RER G', 'RER F', 'P', 'RER F', 'RER F', 'P', 'RER F'], 'x': 0.0,
                    'name': T('Suburban level, −30 m: RER G and RER F', 'Niveau banlieue, −30 m : RER G et RER F'),
                    'ends': {'W': {'tunnels': 2, 'heading': [-20, 8], 'kind': 'rerg', 'names': [T('RER G to Châtelet', 'RER G vers Châtelet'), T('RER F to Saint-Lazare', 'RER F vers Saint-Lazare')]},
                             'E': {'tunnels': 2, 'heading': [-4, 16], 'kind': 'rerf', 'names': [T('RER G to lines P', 'RER G vers les lignes P'), T('RER F to lines H and K', 'RER F vers les lignes H et K')]}}},
            'conc_x': [-280.0, 280.0], 'conc_name': T('Concourse linking the two halls, 560 m', 'Salle d’échanges entre les deux halles, 560 m'),
            'halls': [{'x': -250.0, 'y': [-70.0, 20.0], 'len': 60.0, 'h': 26.0, 'name': T('Gare du Nord hall', 'Halle de la gare du Nord')},
                      {'x': 250.0, 'y': [-30.0, 60.0], 'len': 60.0, 'h': 22.0, 'name': T('Gare de l’Est hall', 'Halle de la gare de l’Est')}],
            'existing': [dict(magenta_box(0.0, -45.0, T('Magenta, RER E, 1999 (position indicative)', 'Magenta, RER E, 1999 (position indicative)')))],
        },
        'montparnasse': {
            'name': T('Montparnasse', 'Montparnasse'),
            'up': {'seq': five, 'name': T('Upper level, −30 m: trains towards the Atlantic lines', 'Niveau haut, −30 m : trains vers l’Atlantique')},
            'low': {'seq': five, 'name': T('Lower level, −40 m: trains towards Paris Nord-Est and Gare de Lyon', 'Niveau bas, −40 m : trains vers Paris Nord-Est et la gare de Lyon')},
            'ends': {'W': {'tunnels': 1, 'heading': [0], 'names': [T('Atlantic lines, portal at Porte de Vanves', 'lignes de l’Atlantique, tête à la porte de Vanves')]},
                     'E': {'tunnels': 2, 'heading': [-12, 12], 'names': [T('to Paris Nord-Est, 6 km', 'vers Paris Nord-Est, 6 km'), T('to Gare de Lyon, 5 km', 'vers la gare de Lyon, 5 km')]}},
            'sub': {'seq': ['RER G', 'P', 'RER G'], 'x': 0.0, 'name': T('RER G, −30 m', 'RER G, −30 m'),
                    'ends': {'W': {'tunnels': 1, 'heading': [6], 'kind': 'rerg', 'names': [T('RER G to lines N', 'RER G vers les lignes N')]},
                             'E': {'tunnels': 1, 'heading': [10], 'kind': 'rerg', 'names': [T('RER G to Châtelet', 'RER G vers Châtelet')]}}},
            'conc_x': [-210.0, 210.0], 'conc_name': T('Concourse over the platforms', 'Salle d’échanges au-dessus des quais'),
            'halls': [{'x': 170.0, 'y': [-40.0, 60.0], 'len': 70.0, 'h': 14.0, 'name': T('Montparnasse station hall', 'Halle de la gare Montparnasse')}],
            'existing': [],
        },
        'lyon': {
            'name': T('Gare de Lyon', 'Gare de Lyon'),
            'up': {'seq': four, 'name': T('Upper level, −30 m: trains towards the south-east', 'Niveau haut, −30 m : trains vers le Sud-Est')},
            'low': {'seq': four, 'name': T('Lower level, −40 m: trains towards Paris Nord-Est and Montparnasse', 'Niveau bas, −40 m : trains vers Paris Nord-Est et Montparnasse')},
            'ends': {'W': {'tunnels': 2, 'heading': [-12, 12], 'names': [T('to Montparnasse, 5 km, under the Seine', 'vers Montparnasse, 5 km, sous la Seine'), T('to Paris Nord-Est, 5 km', 'vers Paris Nord-Est, 5 km')]},
                     'E': {'tunnels': 1, 'heading': [0], 'names': [T('south-east lines, portal at Porte de Charenton', 'lignes du Sud-Est, tête à la porte de Charenton')]}},
            'conc_x': [-210.0, 210.0], 'conc_name': T('Concourse over the platforms', 'Salle d’échanges au-dessus des quais'),
            'halls': [{'x': -170.0, 'y': [-40.0, 40.0], 'len': 60.0, 'h': 22.0, 'name': T('Gare de Lyon, Hall 1', 'Gare de Lyon, halle 1')}],
            'existing': [{'t': 'box', 'x': [-157.5, 157.5], 'y': [-80.0, -39.0], 'z': [-28.0, -6.0], 'name': T('RER A and D station, five levels, 315 m × 41 m (position indicative)', 'Gare RER A et D, cinq niveaux, 315 m × 41 m (position indicative)')}],
        },
        'stlazare': {
            'name': T('Saint-Lazare', 'Saint-Lazare'),
            'lvl': {'seq': ['RER F', 'P', 'RER F', 'RER F', 'P', 'RER F'], 'rail': -30.0, 'name': T('RER F, −30 m: both directions on one level', 'RER F, −30 m : les deux sens sur un niveau')},
            'ends': {'E': {'tunnels': 1, 'heading': [0], 'kind': 'rerf', 'names': [T('to Paris Nord-Est, 2.6 km', 'vers Paris Nord-Est, 2,6 km')]},
                     'W': {'tunnels': 1, 'heading': [0], 'kind': 'rerf', 'run': 1200.0, 'climb': 30.0, 'names': [T('back to the surface in 1.2 km, then line L tracks to La Défense', 'remonte en 1,2 km, puis voies de la ligne L vers La Défense')]}},
            'conc_name': T('Concourse, linked to the station above', 'Salle d’échanges, reliée à la gare au-dessus'),
            'halls': [{'x': 60.0, 'y': [-50.0, 50.0], 'len': 70.0, 'h': 20.0, 'name': T('Saint-Lazare station, kept in use', 'Gare Saint-Lazare, toujours en service')}],
            'existing': [magenta_box(0.0, -40.0, T('Haussmann-Saint-Lazare, RER E (position indicative)', 'Haussmann-Saint-Lazare, RER E (position indicative)'))],
        },
        'chatelet': {
            'name': T('Châtelet-Les Halles', 'Châtelet-Les Halles'),
            'lvl': {'seq': ['RER G', 'P', 'RER G'], 'rail': -32.0, 'name': T('RER G, −32 m: one platform track each way', 'RER G, −32 m : une voie à quai par sens')},
            'ends': {'E': {'tunnels': 1, 'heading': [0], 'kind': 'rerg', 'names': [T('to Paris Nord-Est', 'vers Paris Nord-Est')]},
                     'W': {'tunnels': 1, 'heading': [0], 'kind': 'rerg', 'names': [T('to Montparnasse, under the Seine', 'vers Montparnasse, sous la Seine')]}},
            'conc_name': T('Passage to the RER A, B and D station', 'Passage vers la gare RER A, B et D'),
            'halls': [{'x': -40.0, 'y': [-40.0, 40.0], 'len': 50.0, 'h': 8.0, 'name': T('Forum des Halles exits', 'Sorties du Forum des Halles')}],
            'existing': [{'t': 'box', 'x': [-160.0, 160.0], 'y': [22.0, 92.0], 'z': [-24.0, -12.0], 'name': T('RER A, B and D station (size and depth indicative)', 'Gare RER A, B et D (taille et profondeur indicatives)')}],
        },
    }


def main():
    N = json.load(open(NE_JSON))
    throat = json.load(open(THROAT_JSON))
    global XS
    XS = CORE_FROM_MID + 10
    LEN.update({'TGV': float(N['len']['hs']), 'TGV/TER': float(N['len']['hs']), 'TER': float(N['len']['ter']), 'RER G': float(N['len']['sub']), 'RER F': float(N['len']['sub'])})
    S = specs(N)
    out = {'params': {'edge': EDGE, 'pair': PAIR, 'wall': WALL, 'island': ISLAND, 'side': SIDE, 'wall_t': WALL_T, 'plat_h': PLAT_H, 'clear': CLEAR,
                      'slab': SLAB, 'trackbed': TRACKBED, 'base': BASE, 'conc_h': CONC_H, 'rail_up': RAIL_UP, 'rail_low': RAIL_LOW,
                      'level': RAIL_UP - RAIL_LOW, 'mean_depth': -(RAIL_UP + RAIL_LOW) / 2, 'grade': GRADE, 'tube_d': 2 * TUBE_R, 'bore_d': 2 * BORE_R,
                      'core_from_mid': CORE_FROM_MID, 'xs': XS, 'xs_sub': LEN['RER G'] / 4 + 10, 'esc_slope': ESC_SLOPE, 'magenta_vol': MAGENTA['length'] * MAGENTA['width'] * MAGENTA['height']},
           'stations': {}}
    for key in ('nordest', 'montparnasse', 'lyon', 'stlazare', 'chatelet'):
        sp = S[key]
        M, fig = (tgv_station if 'up' in sp else sub_station)(N, throat, sp)
        out['stations'][key] = {'name': sp['name'], 'prims': M.p, 'fig': fig}
        print(f"{key:13s} levels {[ (l['tracks'], round(l['width_out'],1)) for l in fig['levels']]}  length {fig['length']:.0f} m  height {fig['height']:.1f} m  "
              f"volume {fig['vol']['total']/1e3:.0f}k m3 = {fig['vol_vs_magenta']:.1f} Magenta  fans {fig['fan']}  prims {len(M.p)}")
    tot = sum(s['fig']['vol']['total'] for s in out['stations'].values())
    out['total_vol'] = tot
    out['total_vs_magenta'] = tot / out['params']['magenta_vol']
    json.dump(out, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
    print('total', round(tot / 1e6, 2), 'million m3 =', round(out['total_vs_magenta'], 1), 'Magentas ->', os.path.relpath(OUT))


if __name__ == '__main__':
    main()
