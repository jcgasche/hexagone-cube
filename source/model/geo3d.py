"""Helpers of model/stations3d.py: a local metric frame on the OpenStreetMap data of each station area, the existing tunnels and
underground stations read from it with an estimated depth, smooth tunnel alignments (straight lines joined by circular arcs, a
gradient profile with vertical curves), and the clearance check between every pair of tunnels.

OpenStreetMap gives the position in plan of every track, platform and station building, very precisely, but no depth: its 'layer'
and 'level' tags only give the order of the structures from the top. The depths used here are therefore ESTIMATED from those tags
(table LAYER_Z), with the few depths that are published (Magenta, 30 m) put in by name. Every clearance with an existing structure
is an estimate to be checked against the owners' survey drawings (RATP, SNCF Réseau).
"""
import json, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OSM_DIR = os.path.join(HERE, 'inputs', 'osm')

# rail level (m, 0 = street) estimated from the lowest OSM layer or level of a way: ASSUMPTION, see the docstring
LAYER_Z = {0: 0.0, -1: -8.0, -2: -12.0, -3: -18.0, -4: -22.0, -5: -26.0, -6: -28.0, -7: -30.0, -8: -32.0}
R_OLD_RAIL = 4.0      # m around the centre line of each existing main-line or RER track: a two-track tunnel about 12 m wide [eole_dossier]
R_OLD_METRO = 3.2     # m around each metro track: a two-track metro tunnel about 9 m wide
OLD_UP = 2.5          # m from the rail to the centre of an existing tunnel


def lowest(s):
    vals = []
    for v in str(s).replace(',', ';').split(';'):
        try: vals.append(float(v))
        except ValueError: pass
    return min(vals) if vals else None


class Frame:
    """Station frame: x along the platforms (towards the bearing `brg`, degrees from north), y to the left of x, z up, metres; origin
    at the middle of the platforms, at street level."""
    def __init__(self, lat0, lon0, brg):
        self.lat0, self.lon0, self.b = lat0, lon0, math.radians(brg)
        self.kx, self.ky = 111320.0 * math.cos(math.radians(lat0)), 110540.0

    def en(self, lat, lon):
        return (lon - self.lon0) * self.kx, (lat - self.lat0) * self.ky

    def xy(self, lat, lon):
        e, n = self.en(lat, lon)
        return self.en2xy(e, n)

    def en2xy(self, e, n):
        sb, cb = math.sin(self.b), math.cos(self.b)
        return e * sb + n * cb, -e * cb + n * sb

    def north_yaw(self):
        """Yaw of the viewer that puts north at the top of the screen in the view from above."""
        return 90.0 - math.degrees(self.b)


def load_osm(name):
    return json.load(open(os.path.join(OSM_DIR, name + '.json')))['elements']


def simplify(pts, tol=2.0):
    """Douglas-Peucker on a list of (x, y); a closed ring is cut at its farthest point first."""
    if len(pts) < 3: return pts
    if np.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-6:
        k = int(np.argmax([np.hypot(p[0] - pts[0][0], p[1] - pts[0][1]) for p in pts]))
        if k == 0: return pts[:1]
        return simplify(pts[:k + 1], tol)[:-1] + simplify(pts[k:], tol)
    a, b = np.array(pts[0]), np.array(pts[-1])
    d = b - a; L = np.hypot(*d) or 1.0
    dist = [abs(d[0] * (p[1] - a[1]) - d[1] * (p[0] - a[0])) / L for p in pts]
    i = int(np.argmax(dist))
    if dist[i] <= tol: return [pts[0], pts[-1]]
    return simplify(pts[:i + 1], tol)[:-1] + simplify(pts[i:], tol)


def existing(frame, elements, box, overrides):
    """The structures of the area, in the station frame, inside box = (x0, x1, y0, y1):
    'old': existing tunnels [{name, kind ('rail'|'metro'), pts [(x, y, z_rail)], r, z_note}], 'plat': underground platforms,
    'surf': surface tracks [(x, y)], 'halls': station buildings [{name, poly}]. `overrides` (list of (test, z)) set the depth of
    ways whose name and tags match, before the layer table."""
    x0, x1, y0, y1 = box
    inb = lambda p: x0 <= p[0] <= x1 and y0 <= p[1] <= y1
    out = {'old': [], 'plat': [], 'surf': [], 'halls': []}
    for e in elements:
        t, g = e.get('tags', {}), e.get('geometry')
        if e['type'] != 'way' or not g: continue
        pts = [frame.xy(p['lat'], p['lon']) for p in g]
        if not any(inb(p) for p in pts): continue
        rw = t.get('railway')
        lay = lowest(t.get('layer', '')); lev = lowest(t.get('level', ''))
        low = min(v for v in (lay, lev, 0.0) if v is not None)
        under = t.get('tunnel') in ('yes', 'covered') or low < 0
        if rw in ('rail', 'subway', 'light_rail') and under:
            z, note = LAYER_Z.get(int(low), -32.0), 'layer'
            for ov in overrides:
                if ov[0](t): z, note = ov[1], (ov[2] if len(ov) > 2 else 'published'); break
            out['old'].append({'name': t.get('name') or ('metro' if rw == 'subway' else 'rail'), 'kind': 'metro' if rw == 'subway' else 'rail',
                               'pts': [(p[0], p[1], z) for p in simplify(pts, 2.0)], 'r': R_OLD_METRO if rw == 'subway' else R_OLD_RAIL, 'note': note, 'id': e['id']})
        elif rw in ('rail', 'light_rail', 'tram') and not under:
            out['surf'].append(simplify(pts, 1.5))
        elif (rw == 'platform' or t.get('public_transport') == 'platform') and under and len(pts) > 2:
            z = LAYER_Z.get(int(low), -32.0)
            for ov in overrides:
                if ov[0](t): z = ov[1]; break
            out['plat'].append({'name': t.get('name') or '', 'poly': simplify(pts, 1.0), 'z': z,
                                'mode': 'metro' if t.get('subway') == 'yes' else 'rail' if t.get('train') == 'yes' else None})
        elif (t.get('indoor') in ('corridor', 'area', 'room') or t.get('highway') in ('footway', 'steps', 'corridor')) and low < 0 and len(pts) > 1:
            # underground passages of today's stations: the map gives their floor number only; 5 m a floor is our estimate
            out.setdefault('walk', []).append({'pts': simplify(pts, 1.0), 'z': 5.0 * low, 'kind': t.get('highway') or t.get('indoor')})
        elif t.get('building') == 'train_station' and len(pts) > 3:
            out['halls'].append({'name': t.get('name') or '', 'poly': simplify(pts, 1.5)})
    name_platforms(frame, elements, out)
    return out


def line_name(n):
    """'RER B - Ligne de Sceaux;RER D - ...' -> 'RER B / RER D'; 'Métro 4' stays; an SNCF line name stays as it is."""
    parts = [q.split(' - ')[0].strip() for q in (n or '').split(';') if q.strip()]
    return ' / '.join(dict.fromkeys(parts)) or n


def name_platforms(frame, elements, out):
    """Give each underground platform the line(s) whose tracks run along it and the name of its stop (the platform's own name,
    else the nearest named station or stop of the map within 250 m), so that line 4 at Châtelet and at Les Halles are told apart."""
    stops = []
    for e in elements:
        t = e.get('tags', {})
        if e['type'] == 'node' and t.get('name') and (t.get('railway') in ('station', 'stop', 'halt') or t.get('public_transport') in ('station', 'stop_position')):
            stops.append((np.array(frame.xy(e['lat'], e['lon'])), t['name']))
    segs = []
    for o in out['old']:
        P = np.array([q[:2] for q in o['pts']], float)
        for i in range(len(P) - 1): segs.append((P[i], P[i + 1], line_name(o['name']), o['pts'][i][2], o['kind']))
    for p in out['plat']:
        poly = np.array(p['poly'], float); c = poly.mean(axis=0)
        near, any_ = {}, {}
        for a, b, nm, zt, kd in segs:
            if nm in ('rail', 'metro') or (p.get('mode') and kd != p['mode']): continue
            d = b - a; L2 = float(d @ d) or 1.0
            dist = min(float(np.linalg.norm(a + max(0.0, min(1.0, float((q - a) @ d) / L2)) * d - q)) for q in list(poly) + [c])
            if dist >= 9.0: continue
            any_[nm] = min(any_.get(nm, 1e9), dist)
            if abs(zt - p['z']) <= 3.0: near[nm] = min(near.get(nm, 1e9), dist)
        lines = sorted(near, key=near.get)[:2] or sorted(any_, key=any_.get)[:1]
        stop = p['name']
        if not stop and stops:
            ds = [(float(np.linalg.norm(q - c)), n) for q, n in stops]
            dmin, n = min(ds)
            if dmin < 250: stop = n
        ln = ' / '.join(lines)
        p['name_en'] = 'Platform' + (', ' + ln if ln else '') + (', ' + stop if stop else '')
        p['name_fr'] = 'Quai' + (', ' + ln.replace('Métro', 'métro') if ln else '') + (', ' + stop if stop else '')


# ---- alignments -----------------------------------------------------------------------------------------------------------------------
def fillet(pts, R, ds=5.0):
    """A plan alignment through the points pts [(x, y)]: straight lines joined at every inner point by a circular arc of radius R,
    or less where two bends are too close (the radius actually used is returned). Returns samples every ds metres and the least radius."""
    P = [np.array(p, float) for p in pts]
    n = len(P)
    tl, phi = [0.0] * n, [0.0] * n
    for i in range(1, n - 1):
        u1, u2 = P[i - 1] - P[i], P[i + 1] - P[i]
        u1 /= np.linalg.norm(u1); u2 /= np.linalg.norm(u2)
        ang = math.acos(max(-1.0, min(1.0, float(u1 @ u2))))           # inner angle at the point
        phi[i] = math.pi - ang                                          # deflection
        tl[i] = R * math.tan(phi[i] / 2) if phi[i] > 1e-4 else 0.0
    for i in range(n - 1):                                              # two bends sharing a straight: shrink them to fit
        L = float(np.linalg.norm(P[i + 1] - P[i]))
        need = (tl[i] if i > 0 else 0) + (tl[i + 1] if i + 1 < n - 1 else 0)
        if need > L * 0.98:
            f = L * 0.98 / need
            if i > 0: tl[i] *= f
            if i + 1 < n - 1: tl[i + 1] *= f
    rmin = R
    out = [P[0]]
    for i in range(1, n - 1):
        if tl[i] <= 0: out.append(P[i]); continue
        r = tl[i] / math.tan(phi[i] / 2); rmin = min(rmin, r)
        u1, u2 = (P[i - 1] - P[i]) / np.linalg.norm(P[i - 1] - P[i]), (P[i + 1] - P[i]) / np.linalg.norm(P[i + 1] - P[i])
        t1, t2 = P[i] + u1 * tl[i], P[i] + u2 * tl[i]
        bis = u1 + u2; bis /= np.linalg.norm(bis)
        c = P[i] + bis * r / math.cos(phi[i] / 2)
        a1, a2 = math.atan2(*(t1 - c)[::-1]), math.atan2(*(t2 - c)[::-1])
        da = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
        m = max(2, int(abs(da) * r / ds))
        out.append(t1)
        for k in range(1, m): a = a1 + da * k / m; out.append(c + r * np.array([math.cos(a), math.sin(a)]))
        out.append(t2)
    out.append(P[-1])
    # resample every ds
    seg = [0.0] + [float(np.linalg.norm(out[i + 1] - out[i])) for i in range(len(out) - 1)]
    s = np.cumsum(seg)
    ss = np.arange(0.0, s[-1] + 1e-6, ds)
    xs = np.interp(ss, s, [p[0] for p in out]); ys = np.interp(ss, s, [p[1] for p in out])
    if ss[-1] < s[-1] - 0.5:
        ss = np.append(ss, s[-1]); xs = np.append(xs, out[-1][0]); ys = np.append(ys, out[-1][1])
    else:
        xs[-1], ys[-1] = out[-1][0], out[-1][1]
    return ss, xs, ys, rmin


def profile(ss, ctrl, vc=120.0):
    """Rail level along the alignment: straight grades between the control points ctrl [(s, z)] (s < 0 counts from the end), rounded
    by vertical curves over about vc metres (a moving average). Returns z and the steepest grade (per metre)."""
    L = ss[-1]
    cs = sorted((L + s if s < 0 else min(s, L), z) for s, z in ctrl)
    z = np.interp(ss, [c[0] for c in cs], [c[1] for c in cs])
    ds = ss[1] - ss[0] if len(ss) > 1 else 5.0
    w = max(1, int(vc / ds))
    if w > 1 and len(z) > w:
        pad = np.concatenate([np.full(w, z[0]), z, np.full(w, z[-1])])
        k = np.ones(w) / w
        z = np.convolve(pad, k, mode='same')[w:-w]
    g = np.abs(np.diff(z)) / np.maximum(np.diff(ss), 1e-6) if len(z) > 1 else np.array([0.0])
    return z, float(g.max())


def plan_cross(a, b):
    """Points where two sampled plan lines cross: [(i, j)] sample indices."""
    res = []
    A, B = np.stack([a[:, 0], a[:, 1]], 1), np.stack([b[:, 0], b[:, 1]], 1)
    for i in range(len(A) - 1):
        p, r = A[i], A[i + 1] - A[i]
        q, s = B[:-1], B[1:] - B[:-1]
        den = r[0] * s[:, 1] - r[1] * s[:, 0]
        ok = np.abs(den) > 1e-9
        qp = q - p
        t = np.where(ok, (qp[:, 0] * s[:, 1] - qp[:, 1] * s[:, 0]) / np.where(ok, den, 1), -1)
        u = np.where(ok, (qp[:, 0] * r[1] - qp[:, 1] * r[0]) / np.where(ok, den, 1), -1)
        for j in np.nonzero(ok & (t >= 0) & (t <= 1) & (u >= 0) & (u <= 1))[0]:
            res.append((i, int(j)))
    return res


def min_gap(a, ra, b, rb):
    """Least clear distance (m) between two tubes given by their centre lines a, b (n x 3 arrays) and radii, and the samples where."""
    best = (1e9, None, None)
    if len(a) == 0 or len(b) == 0: return best
    for i0 in range(0, len(a), 300):
        A = a[i0:i0 + 300]
        d = np.sqrt(((A[:, None, :] - b[None, :, :]) ** 2).sum(-1)) - ra - rb
        k = np.unravel_index(np.argmin(d), d.shape)
        if d[k] < best[0]: best = (float(d[k]), i0 + int(k[0]), int(k[1]))
    return best


def densify(pts, step=5.0):
    out = []
    for i in range(len(pts) - 1):
        a, b = np.array(pts[i], float), np.array(pts[i + 1], float)
        n = max(1, int(np.linalg.norm(b[:2] - a[:2]) / step))
        for k in range(n): out.append(a + (b - a) * k / n)
    out.append(np.array(pts[-1], float))
    return np.array(out)


# ---- the historic train shed of a station: every way down to the new platforms starts inside it (Charles, 8 Dec 2026) -------------------
def shed_polys(frame, elements, shed):
    """Polygons [(x, y)] in the station frame of the shed: the OpenStreetMap building `way`, plus any polygon given on the map ('ll')."""
    polys = []
    for e in elements:
        if e['type'] == 'way' and e['id'] == shed['way'] and e.get('geometry'):
            polys.append(simplify([frame.xy(p['lat'], p['lon']) for p in e['geometry']], 1.0))
    assert polys, 'shed way %s not in the OpenStreetMap extract' % shed['way']
    for poly in shed.get('ll', []):
        polys.append([frame.xy(a, b) for a, b in poly])
    return polys


def inside(polys, x, y):
    """True when the point (x, y) lies inside one of the polygons (ray casting)."""
    for P in polys:
        c = False
        for i in range(len(P)):
            (x1, y1), (x2, y2) = P[i], P[i - 1]
            if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1): c = not c
        if c: return True
    return False


def shed_frame(polys, entry):
    """The x of the entrance end of the shed and of its far end, and the direction e (+1 when the shed runs towards +x from the entrance)."""
    xs = [p[0] for P in polys for p in P]
    return (min(xs), max(xs), 1) if entry == 'lo' else (max(xs), min(xs), -1)
