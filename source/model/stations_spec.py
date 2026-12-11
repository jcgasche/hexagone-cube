"""The five underground stations of the plan for model/stations3d.py: where each one lies on the map, its levels and boxes, and the
alignment of every tunnel that leaves it. Every number here is a design choice (ASSUMPTION) unless a source is named; the reasons are
written beside them. Points of tunnels are given in the station frame ('xy', x, y) or as a place on the map ('ll', lat, lon)."""
import math
import geo3d as G
MERGE = 220.0   # = stations3d.MERGE

T = lambda en, fr: {'en': en, 'fr': fr}

# --- places on the map (OpenStreetMap, model/inputs/osm/) --------------------------------------------------------------------------------
MONTPARNASSE = (48.8395, 2.3184)
LYON = (48.8435, 2.3762)
NORD = (48.8800, 2.3560)
SAINT_LAZARE = (48.8766, 2.3252)
CHATELET = (48.8616, 2.3466)
ROSA_PARKS = (48.8965, 2.3741)
PANTIN = (48.8950, 2.3950)              # direction of the Est lines towards Pantin, for line P

# depth of the rails of existing structures where a figure is published, before the estimate from their OSM layer (geo3d.LAYER_Z)
EOLE = lambda t: 'EOLE' in (t.get('name') or '') and 'Raccordement' not in (t.get('name') or '')
DEPTHS_NORD = [(EOLE, -30.0)]          # Magenta 'built at a depth of 30 m' [magenta]; the tunnels on to Haussmann taken at the same depth


def ll_from(frame_ll, brg, en):
    """Latitude and longitude of the point en = (east, north) metres from frame_ll."""
    lat0, lon0 = frame_ll
    kx, ky = 111320.0 * math.cos(math.radians(lat0)), 110540.0
    return lat0 + en[1] / ky, lon0 + en[0] / kx


def origin(anchor_ll, anchor_en, brg, x0, y0):
    """The middle of the platforms, placed so that the point anchor_en (east, north from anchor_ll) has station coordinates (x0, y0)."""
    b = math.radians(brg)
    xh, yh = (math.sin(b), math.cos(b)), (-math.cos(b), math.sin(b))
    e = anchor_en[0] - x0 * xh[0] - y0 * yh[0]
    n = anchor_en[1] - x0 * xh[1] - y0 * yh[1]
    return ll_from(anchor_ll, brg, (e, n))


def on_shed(anchor_ll, anchor_en, brg, x0, y0, osm, shed, rows):
    """The origin that centres the platforms between the first row of escalators (pointing back towards the entrance) and the last row
    (pointing away from it), whose tops lie inside the shed: the landings of these two rows are then the same distance from the two ends
    of every platform, whatever the depth of the level (Charles, 8 Dec 2026)."""
    o = origin(anchor_ll, anchor_en, brg, x0, y0)
    F = G.Frame(o[0], o[1], brg)
    xe, xfar, e = G.shed_frame(G.shed_polys(F, G.load_osm(osm), shed), shed['entry'])
    tops = [row_top(r, xe, xfar, e) for r in rows]
    c = (tops[0] + tops[-1]) / 2
    return origin(anchor_ll, anchor_en, brg, x0 - c, y0)


def row_top(r, xe, xfar, e):
    """x of the top of a row of escalators: 'at' metres in from the entrance end of the shed, or 'from_far' metres from its far end."""
    return xe + e * r['at'] if 'at' in r else xfar - e * r['from_far']


def toward(frm_xy, F, ll, dist):
    """The point dist metres from frm_xy towards the place ll, in the station frame."""
    tx, ty = F.xy(*ll)
    d = math.hypot(tx - frm_xy[0], ty - frm_xy[1])
    return ('xy', frm_xy[0] + (tx - frm_xy[0]) * dist / d, frm_xy[1] + (ty - frm_xy[1]) * dist / d)


def end_two(xf, sgn, yA, yB, up, low, P, Q, zP, zQ, names, via_P, via_Q, gap=7.6, m_at=710.0, hold_q=200.0):
    """A station end where two tunnels meet, for two halves A (upper, at +y) and B (lower): each half has a tube to P (on its +y side)
    and to Q (on its -y side). The upper tube to Q passes over the lower tube to P in an S-curve; each pair then joins in a chamber.
    yA, yB: the y of the tubes of A and B ([P, Q]); names: {id: T(...)}."""
    d = lambda v: xf + sgn * v
    return [
        {'id': 'A_' + P, 'from': 'A_' + P, 'kind': 'tgv', 'name': names['A_' + P], 'via': [], 'prof': [(60, up), (-MERGE, zP)]},
        {'id': 'B_' + P, 'from': 'B_' + P, 'kind': 'tgv', 'lead': 60.0, 'name': names['B_' + P],
         'via': [('xy', d(290.0), yA[0] - 2 * gap)], 'prof': [(300, low), (-MERGE, zP)]},
        {'id': P, 'merge': ['A_' + P, 'B_' + P], 'kind': 'tgv', 'at': ('xy', d(m_at), yA[0] - gap), 'z': zP, 'name': names[P], **via_P},
        {'id': 'A_' + Q, 'from': 'A_' + Q, 'kind': 'tgv', 'lead': 60.0, 'name': names['A_' + Q],
         'via': [('xy', d(290.0), yB[1] + 2 * gap)], 'prof': [(hold_q, up), (-MERGE, zQ)]},
        {'id': 'B_' + Q, 'from': 'B_' + Q, 'kind': 'tgv', 'name': names['B_' + Q], 'via': [], 'prof': [(250, low), (-MERGE, zQ)]},
        {'id': Q, 'merge': ['A_' + Q, 'B_' + Q], 'kind': 'tgv', 'at': ('xy', d(m_at), yB[1] + gap), 'z': zQ, 'name': names[Q], **via_Q},
    ]


def end_one(xf, sgn, yA, yB, up, low, P, zP, names, via_P, gap=7.6):
    """A station end with one tunnel: the tube of each half moves towards the other and they join in a chamber."""
    d = lambda v: xf + sgn * v
    ym = (yA + yB) / 2
    return [
        {'id': 'A_' + P, 'from': 'A_' + P, 'kind': 'tgv', 'lead': 60.0, 'name': names['A_' + P], 'via': [('xy', d(330.0), ym + gap)], 'prof': [(120, up), (-MERGE, zP)]},
        {'id': 'B_' + P, 'from': 'B_' + P, 'kind': 'tgv', 'lead': 60.0, 'name': names['B_' + P], 'via': [('xy', d(330.0), ym - gap)], 'prof': [(120, low), (-MERGE, zP)]},
        {'id': P, 'merge': ['A_' + P, 'B_' + P], 'kind': 'tgv', 'at': ('xy', d(760.0), ym), 'z': zP, 'name': names[P], **via_P},
    ]


def exits_y(ys_c, gap=2 * 4.75 + 6.0):
    return [ys_c + gap / 2, ys_c - gap / 2]


def specs(N):
    import stations3d as S
    D = N['cost']['detail']
    assert D['Paris Nord-Est'] == {'hs': 8, 'ter': 4, 'sub': 6} and D['Montparnasse'] == {'hs': 8, 'ter': 4, 'sub': 2} and D['Gare de Lyon']['hs'] == 10, \
        'the platform tracks of the plan changed: redraw the sequences of tracks below'
    assert N['sub_tracks']['Saint-Lazare'] == {'h': 4} and N['sub_tracks']['Châtelet-Les Halles'] == {'n': 2}
    five = ['S', 'TER', 'TER', 'P', 'TGV', 'TGV', 'P', 'TGV', 'TGV', 'S']   # four TGV and two TER tracks of one direction, every one 400 m (the
    # fourth TGV track, along a platform by the wall, is the reserve that keeps a disrupted hour within reach of normal: annex I1, 11 Dec 2026)
    # the same with the TER tracks on the +y side, the side of the tubes of the TER's own tunnels (north and Montparnasse at Nord-Est, Nord-Est
    # at Montparnasse): a TER then never crosses the route of a TGV of the other tunnel in the fan of points (model/levels.py, 8 Dec 2026)
    five = five[::-1]
    four = ['S', 'TGV', 'TGV', 'P', 'TGV', 'TGV', 'P', 'TGV/TER']     # Gare de Lyon: four TGV tracks and the fifth shared with the TER
    rerf4 = ['RER F', 'P', 'RER F', 'RER F', 'P', 'RER F']
    rerg2 = ['RER G', 'P', 'RER G']
    out = {}

    # ===================================================================== Paris Nord-Est, under the hall of Gare du Nord
    # The platforms run parallel to the RER B and D platforms of Gare du Nord (bearing 14 degrees, OpenStreetMap), on their west side,
    # under the west part of the hall and of the track field, where nothing is built underground today. From west to east: RER F, the
    # upper TGV half (trains towards Montparnasse and Gare de Lyon), the lower TGV half (trains towards the north and the east), RER G.
    # The east wall of the RER G box keeps 15 m from the west edge of the RER B and D platforms.
    brg = 14.0
    ys = S.place([rerf4, five, five, rerg2])
    y_east = ys[3] - (S.lay(rerg2)[0] + 2 * S.WALL_T) / 2
    # Charles 8 Dec 2026: every way down starts inside the historic train shed of the Gare du Nord. Entering from the south facade, the
    # first row of escalators points back to the south, the next two to the north; the platforms are centred between the landings of the
    # first and the last row, which puts them about 300 m further south than in the first model, mostly under the shed and the streets south of it.
    SHED = {'way': 63197091, 'entry': 'lo'}
    ROWS = [{'at': 45.0, 'dir': 'back', 'lift': False}, {'at': 80.0, 'dir': 'fwd'}, {'from_far': 22.0, 'dir': 'fwd'}]   # tops spread over the shed
    o = on_shed(NORD, (56.0, 70.0), brg, -130.0, y_east - 15.0, 'nordest', SHED, ROWS)  # (56, 70): south-west corner of the RER B/D platforms, tracks 41 and 43
    F = G.Frame(o[0], o[1], brg)
    UP, LOW, RER = -47.0, -59.0, -43.0
    xs_lo, xs_hi = -540.0, 540.0
    out['nordest'] = {
        'name': T('Paris Nord-Est', 'Paris Nord-Est'), 'osm': 'nordest', 'surface_closes': True, 'origin': o, 'brg': brg, 'xs': -110.0, 'depths': DEPTHS_NORD,
        'levels': [
            {'id': 'F', 'seq': rerf4, 'rail': RER, 'yc': ys[0], 'layer': 'suburban', 'dirs': 2, 'kind': 'rerf',
             'name': T('RER F, −43 m: both directions', 'RER F, −43 m : les deux sens'), 'short': T('RER F', 'RER F'),
             'ends': {'lo': ['F_SL'], 'hi': ['F_N']}},
            {'id': 'A', 'seq': five, 'rail': UP, 'yc': ys[1], 'layer': 'upper',
             'name': T('Upper half, −47 m: trains towards Montparnasse and Gare de Lyon', 'Moitié haute, −47 m : trains vers Montparnasse et la gare de Lyon'),
             'short': T('upper half', 'moitié haute'), 'ends': {'lo': ['A_MP', 'A_LY'], 'hi': ['A_N', 'A_E']}},
            {'id': 'B', 'seq': five, 'rail': LOW, 'yc': ys[2], 'layer': 'lower',
             'name': T('Lower half, −59 m: trains towards the north and the east', 'Moitié basse, −59 m : trains vers le Nord et l’Est'),
             'short': T('lower half', 'moitié basse'), 'ends': {'lo': ['B_MP', 'B_LY'], 'hi': ['B_N', 'B_E']}},
            {'id': 'G', 'seq': rerg2, 'rail': RER, 'yc': ys[3], 'layer': 'suburban', 'dirs': 2, 'kind': 'rerg',
             'name': T('RER G, −43 m: both directions', 'RER G, −43 m : les deux sens'), 'short': T('RER G', 'RER G'),
             'ends': {'lo': ['G_CH'], 'hi': ['G_P']}},
        ],
        'xhall_full': {'floor': -35.0, 'ups': 3, 'per': 2, 'name': T('Exchange hall over the whole length of the platforms, −35 m: ways out and changes', 'Salle d’échanges sur toute la longueur des quais, −35 m : sorties et correspondances')},
        'xhalls': [],
        'shed': SHED, 'rows': ROWS,           # three rows of escalators from the shed straight to the TGV and TER platforms
        'hall_h': {'Gare du Nord': 30.0},
        # banks of escalators, both ways, between the exchange hall and the shed, between the rows: RER F and RER G are reached this way,
        # their platforms lying outside the width of the shed
        # (placed from the east wall, which keeps its 15 m from the RER B and D platforms: y_east + 113.55 was 0 with three TGV tracks a level)
        'exits': [{'at': a, 'y': y + y_east + 113.55, 'n': n} for a in (25.0, 125.0) for y, n in ((32.0, 3), (11.1, 3), (-13.0, 4), (-40.1, 3), (-61.0, 3))],
        'tunnels': [
            # south end. The two tubes of the upper half go down to pass at least 5 m under the RER E tunnel to Haussmann; the upper tube to
            # Gare de Lyon passes over the lower tube from Montparnasse; the Montparnasse pair joins at -50 m, the Gare de Lyon pair at -63 m
            # so that RER G can pass over it
            {'id': 'A_MP', 'from': 'A_MP', 'kind': 'tgv', 'name': T('upper tube to Montparnasse', 'tube haut vers Montparnasse'),
             'via': [], 'prof': [(40, UP), (-MERGE, -55.0)]},
            {'id': 'B_MP', 'from': 'B_MP', 'kind': 'tgv', 'lead': 330.0, 'name': T('lower tube from Montparnasse', 'tube bas depuis Montparnasse'),
             'via': [('xy', -1100.0, ys[1] + 7.75 - 2 * 7.6)], 'prof': [(150, LOW), (380, -66.0), (520, -66.0), (-MERGE, -55.0)]},
            {'id': 'MP', 'merge': ['A_MP', 'B_MP'], 'kind': 'tgv', 'at': ('xy', -1660.0, ys[1] + 7.75 - 7.6), 'z': -55.0,
             'name': T('to Montparnasse, 6 km', 'vers Montparnasse, 6 km'),
             'via': [('xy', -1850.0, ys[1] + 7.75 - 7.6 + 40.0), toward((-1850.0, ys[1] + 7.75 - 7.6 + 40.0), F, MONTPARNASSE, 400.0)], 'prof': [(-1, -55.0)]},
            {'id': 'A_LY', 'from': 'A_LY', 'kind': 'tgv', 'lead': 330.0, 'name': T('upper tube to Gare de Lyon', 'tube haut vers la gare de Lyon'),
             'via': [('xy', -1100.0, ys[2] - 7.75 + 2 * 7.6)], 'prof': [(40, UP), (280, -51.0), (480, -51.0), (-MERGE, -67.0)]},
            {'id': 'B_LY', 'from': 'B_LY', 'kind': 'tgv', 'name': T('lower tube from Gare de Lyon', 'tube bas depuis la gare de Lyon'),
             'via': [], 'prof': [(200, LOW), (-MERGE, -67.0)]},
            {'id': 'LY', 'merge': ['A_LY', 'B_LY'], 'kind': 'tgv', 'at': ('xy', -1830.0, ys[2] - 7.75 + 7.6), 'z': -67.0,
             'name': T('to Gare de Lyon, 5 km', 'vers la gare de Lyon, 5 km'),
             'via': [('xy', -2100.0, ys[2] - 7.75 + 7.6 - 60.0), toward((-2100.0, ys[2] - 7.75 + 7.6 - 60.0), F, LYON, 400.0)], 'prof': [(-1, -67.0)]},
            {'id': 'F_SL', 'from': 'F_SL', 'kind': 'rerf', 'bore': True, 'name': T('RER F to Saint-Lazare', 'RER F vers Saint-Lazare'),
             'via': [('xy', -560.0, ys[0]), toward((-560.0, ys[0]), F, SAINT_LAZARE, 1000.0)], 'prof': [(80, RER), (450, -50.0), (-1, -50.0)]},
            {'id': 'G_CH', 'from': 'G_CH', 'kind': 'rerg', 'bore': True, 'name': T('RER G to Châtelet-Les Halles', 'RER G vers Châtelet-Les Halles'),
             'via': [('xy', -1650.0, ys[3]), toward((-1650.0, ys[3]), F, CHATELET, 500.0)], 'prof': [(60, RER), (360, -50.0), (700, -50.0), (1400, -46.0), (-1, -44.0)]},
            # north end: the upper tube from the east passes over the lower tube to the north; the north pair joins at -50 m, the east pair at -48 m
            {'id': 'A_N', 'from': 'A_N', 'kind': 'tgv', 'name': T('upper tube from the north', 'tube haut depuis le Nord'),
             'via': [], 'prof': [(150, UP), (-MERGE, -55.0)]},
            {'id': 'B_N', 'from': 'B_N', 'kind': 'tgv', 'lead': 60.0, 'name': T('lower tube to the north', 'tube bas vers le Nord'),
             'via': [('xy', 830.0, ys[1] + 7.75 - 2 * 7.6)], 'prof': [(60, LOW), (180, -62.5), (260, -62.5), (-MERGE, -55.0)]},   # dips under the upper tube from the east
            {'id': 'NO', 'merge': ['A_N', 'B_N'], 'kind': 'tgv', 'at': ('xy', 1310.0, ys[1] + 7.75 - 7.6), 'z': -55.0,
             'name': T('north lines, towards the ring road', 'lignes du Nord, vers le périphérique'),
             'via': [('xy', 1450.0, ys[1] + 7.75 - 7.6 + 20.0), ('xy', 1900.0, 100.0)], 'prof': [(-1, -38.0)]},
            {'id': 'A_E', 'from': 'A_E', 'kind': 'tgv', 'lead': 60.0, 'name': T('upper tube from the east', 'tube haut depuis l’Est'),
             'via': [('xy', 830.0, ys[2] - 7.75 + 2 * 7.6)], 'prof': [(200, UP), (-MERGE, -53.0)]},
            {'id': 'B_E', 'from': 'B_E', 'kind': 'tgv', 'name': T('lower tube to the east', 'tube bas vers l’Est'),
             'via': [], 'prof': [(160, LOW), (-MERGE, -53.0)]},
            {'id': 'EA', 'merge': ['A_E', 'B_E'], 'kind': 'tgv', 'at': ('xy', 1250.0, ys[2] - 7.75 + 7.6), 'z': -53.0,
             'name': T('east lines, towards Rosa Parks', 'lignes de l’Est, vers Rosa Parks'),
             'lead': 175.0, 'via': [('xy', 1620.0, -330.0), ('ll',) + ROSA_PARKS], 'prof': [(-1, -30.0)]},
            {'id': 'F_N', 'from': 'F_N', 'kind': 'rerf', 'bore': True, 'name': T('RER F to lines H and K, rising further north', 'RER F vers les lignes H et K, remonte plus au nord'),
             'via': [('xy', 1000.0, ys[0] + 15.0), ('xy', 1700.0, ys[0] + 70.0)], 'prof': [(100, RER), (-1, RER)]},
            {'id': 'G_P', 'from': 'G_P', 'kind': 'rerg', 'bore': True, 'name': T('RER G to line P', 'RER G vers la ligne P'),
             'via': [('xy', 800.0, ys[3]), toward((800.0, ys[3]), F, PANTIN, 1000.0)], 'prof': [(100, RER), (500, -46.0), (-1, -30.0)]},
        ],
        'existing_boxes': [],
    }

    # ===================================================================== Montparnasse, under the platforms of today's station
    # Platforms parallel to today's covered platforms (bearing 33 degrees), from under Hall 1 towards the south-west. From north-west to
    # south-east: the upper half (trains towards the Atlantic lines), the lower half (trains towards Paris Nord-Est and Gare de Lyon), RER G.
    # Nothing deep here: metro 4, 6, 12 and 13 are shallower than 20 m, so the levels are 5 m higher than at Nord-Est.
    brg = 33.0
    ys = S.place([five, five, rerg2])
    # Charles 8 Dec 2026: every way down starts inside Hall 1 or the 180 m of covered platforms south of it, freed of their tracks. Entering
    # from Hall 1, the first row points back to the north, the next two to the south; the platforms are centred between the first and
    # the last row; the station also moves 30 m south-east, so that the platforms lie under the width of Hall 1.
    SHED = {'way': 80292544, 'entry': 'hi', 'll': [[(48.839668, 2.319982), (48.840434, 2.320733), (48.841301, 2.318718), (48.840535, 2.317968)]]}
    ROWS = [{'at': 50.0, 'dir': 'back', 'lift': False}, {'at': 85.0, 'dir': 'fwd'}, {'from_far': 12.0, 'dir': 'fwd'}]
    o = on_shed((48.8400, 2.3180), (-40.0, -120.0), brg, -120.0, 30.0, 'montparnasse', SHED, ROWS)
    F = G.Frame(o[0], o[1], brg)
    UP, LOW, RER = -35.0, -50.0, -35.0
    yA, yB = exits_y(ys[0]), exits_y(ys[1])
    names = {'A_NE': T('upper tube from Paris Nord-Est', 'tube haut depuis Paris Nord-Est'), 'B_NE': T('lower tube to Paris Nord-Est', 'tube bas vers Paris Nord-Est'),
             'NE': T('to Paris Nord-Est, 6 km', 'vers Paris Nord-Est, 6 km'),
             'A_LY': T('upper tube from Gare de Lyon', 'tube haut depuis la gare de Lyon'), 'B_LY': T('lower tube to Gare de Lyon', 'tube bas vers la gare de Lyon'),
             'LY': T('to Gare de Lyon, 5 km, under the Seine', 'vers la gare de Lyon, 5 km, sous la Seine'),
             'A_AT': T('upper tube to the Atlantic lines', 'tube haut vers l’Atlantique'), 'B_AT': T('lower tube from the Atlantic lines', 'tube bas depuis l’Atlantique'),
             'AT': T('Atlantic lines, up to the surface before Porte de Vanves', 'lignes de l’Atlantique, remontée avant la porte de Vanves')}
    out['montparnasse'] = {
        'name': T('Montparnasse', 'Montparnasse'), 'osm': 'montparnasse', 'surface_closes': True, 'origin': o, 'brg': brg, 'xs': -110.0, 'depths': [],
        'levels': [
            {'id': 'A', 'seq': five, 'rail': UP, 'yc': ys[0], 'layer': 'upper',
             'name': T('Upper half, −35 m: trains towards the Atlantic lines', 'Moitié haute, −35 m : trains vers l’Atlantique'),
             'short': T('upper half', 'moitié haute'), 'ends': {'lo': ['A_AT'], 'hi': ['A_NE', 'A_LY']}},
            {'id': 'B', 'seq': five, 'rail': LOW, 'yc': ys[1], 'layer': 'lower',
             'name': T('Lower half, −50 m: trains towards Paris Nord-Est and Gare de Lyon', 'Moitié basse, −50 m : trains vers Paris Nord-Est et la gare de Lyon'),
             'short': T('lower half', 'moitié basse'), 'ends': {'lo': ['B_AT'], 'hi': ['B_NE', 'B_LY']}},
            {'id': 'G', 'seq': rerg2, 'rail': RER, 'yc': ys[2], 'layer': 'suburban', 'dirs': 2, 'kind': 'rerg',
             'name': T('RER G, −35 m: both directions', 'RER G, −35 m : les deux sens'), 'short': T('RER G', 'RER G'),
             'ends': {'lo': ['G_N'], 'hi': ['G_CH']}},
        ],
        'xhall_full': {'floor': -25.5, 'ups': 3, 'per': 2, 'trim': [0.0, 90.0], 'y': [-86.0, 200.0], 'name': T('Exchange hall over the length of the platforms, −25.5 m: ways out and changes', 'Salle d’échanges sur la longueur des quais, −25,5 m : sorties et correspondances')},
        'xhalls': [],
        'shed': SHED, 'rows': ROWS,
        'hall_h': {'Gare Montparnasse - Hall 1': 20.0, 'Gare Montparnasse 2 - Hall Pasteur': 12.0, 'Gare Montparnasse Hall 3': 12.0},
        'exits': [{'at': a, 'y': y, 'n': n} for a in (20.0, 125.0) for y, n in ((10.0, 3), (-12.5, 4), (-36.0, 3))],
        'tunnels': end_two(540.0, 1, yA, yB, UP, LOW, 'NE', 'LY', -50.0, -52.0, names,
                           {'via': [('xy', 1900.0, yA[0] - 7.6 + 20.0)], 'prof': [(-1, -50.0)]},
                           {'via': [('xy', 1800.0, yB[1] + 7.6 - 110.0), toward((1800.0, yB[1] + 7.6 - 110.0), F, LYON, 500.0)], 'prof': [(-1, -52.0)]}, m_at=950.0, hold_q=160.0) +
                   end_one(-455.0, -1, yA[0], yB[0], UP, LOW, 'AT', -42.0, names, {'via': [('xy', -1700.0, (yA[0] + yB[0]) / 2)], 'prof': [(-1, -30.0)]}) + [
            {'id': 'G_CH', 'from': 'G_CH', 'kind': 'rerg', 'bore': True, 'name': T('RER G to Châtelet-Les Halles', 'RER G vers Châtelet-Les Halles'),
             'via': [('xy', 900.0, ys[2]), toward((900.0, ys[2]), F, CHATELET, 700.0)], 'prof': [(100, RER), (-1, -35.0)]},
            {'id': 'G_N', 'from': 'G_N', 'kind': 'rerg', 'bore': True, 'name': T('RER G to lines N, up to the surface', 'RER G vers les lignes N, remontée'),
             'via': [('xy', -1500.0, ys[2])], 'prof': [(100, RER), (950, -32.0), (-1, -22.0)]},
        ],
        'existing_boxes': [],
    }

    # ===================================================================== Gare de Lyon, under the hall and the track field
    # Platforms parallel to the surface tracks (bearing 122 degrees), north-east of the RER A and D station; their north-west end lies
    # under the hall. From north-east to south-west: the upper half (trains towards the south-east), the lower half (trains towards Paris
    # Nord-Est and Montparnasse), next to the RER A and D station, 20 m under it.
    brg = 122.0
    ys = S.place([four, four])
    # Charles 8 Dec 2026: every way down starts inside the hall of Gare de Lyon. Entering from the west, the first row points back to
    # the west, the next two to the east, the last close to the east end of the hall; the platforms are centred between the first and the last row.
    SHED = {'way': 1161318094, 'entry': 'lo'}
    ROWS = [{'at': 40.0, 'dir': 'back', 'lift': False}, {'at': 80.0, 'dir': 'fwd'}, {'from_far': 28.0, 'dir': 'fwd'}]
    o = on_shed((48.8440, 2.3740), (140.0, -17.0), brg, 75.0, 0.0, 'lyon', SHED, ROWS)
    F = G.Frame(o[0], o[1], brg)
    UP, LOW = -42.0, -57.0
    yA, yB = exits_y(ys[0]), exits_y(ys[1])
    names = {'A_NE': T('upper tube from Paris Nord-Est', 'tube haut depuis Paris Nord-Est'), 'B_NE': T('lower tube to Paris Nord-Est', 'tube bas vers Paris Nord-Est'),
             'NE': T('to Paris Nord-Est, 5 km', 'vers Paris Nord-Est, 5 km'),
             'A_MP': T('upper tube from Montparnasse', 'tube haut depuis Montparnasse'), 'B_MP': T('lower tube to Montparnasse', 'tube bas vers Montparnasse'),
             'MP': T('to Montparnasse, 5 km, under the Seine', 'vers Montparnasse, 5 km, sous la Seine'),
             'A_SE': T('upper tube to the south-east lines', 'tube haut vers le Sud-Est'), 'B_SE': T('lower tube from the south-east lines', 'tube bas depuis le Sud-Est'),
             'SE': T('south-east lines, up to the surface before Porte de Charenton', 'lignes du Sud-Est, remontée avant la porte de Charenton')}
    out['lyon'] = {
        'name': T('Gare de Lyon', 'Gare de Lyon'), 'osm': 'lyon', 'surface_closes': True, 'origin': o, 'brg': brg, 'xs': -110.0, 'depths': [(lambda t: 'Métro 14' in (t.get('name') or ''), -24.0, 'estimated')],
        'levels': [
            {'id': 'A', 'seq': four, 'rail': UP, 'yc': ys[0], 'layer': 'upper',
             'name': T('Upper half, −42 m: trains towards the south-east', 'Moitié haute, −42 m : trains vers le Sud-Est'),
             'short': T('upper half', 'moitié haute'), 'ends': {'lo': ['A_NE', 'A_MP'], 'hi': ['A_SE']}},
            {'id': 'B', 'seq': four, 'rail': LOW, 'yc': ys[1], 'layer': 'lower',
             'name': T('Lower half, −57 m: trains towards Paris Nord-Est and Montparnasse', 'Moitié basse, −57 m : trains vers Paris Nord-Est et Montparnasse'),
             'short': T('lower half', 'moitié basse'), 'ends': {'lo': ['B_NE', 'B_MP'], 'hi': ['B_SE']}},
        ],
        'xhall_full': {'floor': -32.5, 'ups': 3, 'per': 2, 'trim': [85.0, 0.0], 'y': [-44.0, 60.0], 'name': T('Exchange hall over the length of the platforms, −32.5 m: ways out and changes', 'Salle d’échanges sur la longueur des quais, −32,5 m : sorties et correspondances')},
        'xhalls': [],
        'shed': SHED, 'rows': ROWS,
        'hall_h': {'Gare de Lyon': 25.0},
        'exits': [{'at': a, 'y': y, 'n': n} for a in (15.0, 135.0) for y, n in ((29.2, 3), (0.0, 4), (-29.2, 3))],
        'tunnels': end_two(-485.0, -1, yA, yB, UP, LOW, 'NE', 'MP', -60.0, -50.0, names,
                           {'via': [('xy', -1720.0, yA[0] - 7.6 + 60.0), toward((-1720.0, yA[0] - 7.6 + 60.0), F, NORD, 500.0)], 'prof': [(-1, -60.0)]},
                           {'via': [('xy', -1700.0, yB[1] + 7.6 - 60.0), toward((-1700.0, yB[1] + 7.6 - 60.0), F, MONTPARNASSE, 500.0)], 'prof': [(-1, -50.0)]}, m_at=900.0) +
                   end_one(400.0, 1, yA[0], yB[0], UP, LOW, 'SE', -47.0, names, {'via': [('xy', 1700.0, (yA[0] + yB[0]) / 2)], 'prof': [(-1, -34.0)]}),
        'existing_boxes': [],
    }

    # ===================================================================== Saint-Lazare, RER F under the station building
    # RER F under the building of Saint-Lazare, along the surface tracks (bearing 337 degrees): from the south-south-east end the tunnel turns
    # east towards Paris Nord-Est, passing under metro 14 and alongside RER E; from the north end it rises to the surface tracks of line L.
    brg = 337.0
    o = origin((48.8760, 2.3260), (-110.0, 110.0), brg, 0.0, 0.0)
    F = G.Frame(o[0], o[1], brg)
    RER = -46.0
    out['stlazare'] = {
        'name': T('Saint-Lazare', 'Saint-Lazare'), 'osm': 'stlazare', 'origin': o, 'brg': brg, 'xs': -60.0, 'depths': DEPTHS_NORD + [(lambda t: 'Métro 14' in (t.get('name') or ''), -25.0, 'estimated')],
        'levels': [
            {'id': 'F', 'seq': rerf4, 'rail': RER, 'yc': 0.0, 'layer': 'suburban', 'dirs': 2, 'kind': 'rerf',
             'name': T('RER F, −46 m: both directions', 'RER F, −46 m : les deux sens'), 'short': T('RER F', 'RER F'),
             'ends': {'lo': ['F_NE'], 'hi': ['F_L']}},
        ],
        'xhalls': [{'x': [-40.0, 10.0], 'floor': -35.5, 'name': T('Exchange hall, −35.5 m, linked to RER E and metro 14', 'Salle d’échanges, −35,5 m, reliée au RER E et au métro 14')},
                   {'x': [60.0, 110.0], 'floor': -35.5, 'name': T('North exchange hall, −35.5 m', 'Salle d’échanges nord, −35,5 m')}],
        'hall_h': {'Gare Saint-Lazare': 20.0},
        'openings': [],     # Charles 8 Dec 2026: the street above is still the surface track field of Saint-Lazare; where the station comes up is to be decided
        'notes': [{'at': [-15.0, 0.0, 2.0], 'txt': T('Access from the street: to be decided (the surface tracks of Saint-Lazare stay)', 'Accès depuis la rue : à définir (les voies de surface de Saint-Lazare restent)')}],
        'tunnels': [
            {'id': 'F_NE', 'from': 'F_NE', 'kind': 'rerf', 'bore': True, 'name': T('RER F to Paris Nord-Est, 2.6 km', 'RER F vers Paris Nord-Est, 2,6 km'),
             'lead': 60.0, 'via': [('xy', -620.0, 0.0), toward((-620.0, 0.0), F, NORD, 900.0)], 'prof': [(-1, RER)]},
            {'id': 'F_L', 'from': 'F_L', 'kind': 'rerf', 'bore': True, 'name': T('RER F to line L, rising to the surface further on', 'RER F vers la ligne L, remonte plus loin'),
             'via': [('xy', 1500.0, 0.0)], 'prof': [(150, RER), (1050, -40.0), (-1, -34.0)]},
        ],
        'existing_boxes': [],
    }

    # ===================================================================== Châtelet-Les Halles, RER G under the Forum des Halles
    # RER G under the west part of the Forum des Halles, parallel to the RER A, B and D tunnels and west of them, deeper than every line
    # there (metro 14, RER A, B and D).
    brg = 10.0
    o = origin((48.8610, 2.3470), (-200.0, 80.0), brg, 0.0, 0.0)
    F = G.Frame(o[0], o[1], brg)
    RER = -44.0
    out['chatelet'] = {
        'name': T('Châtelet-Les Halles', 'Châtelet-Les Halles'), 'osm': 'chatelet', 'origin': o, 'brg': brg, 'xs': -60.0, 'depths': [(lambda t: 'Métro 14' in (t.get('name') or ''), -24.0, 'estimated')],
        'levels': [
            {'id': 'G', 'seq': rerg2, 'rail': RER, 'yc': 0.0, 'layer': 'suburban', 'dirs': 2, 'kind': 'rerg',
             'name': T('RER G, −44 m: one platform track each way', 'RER G, −44 m : une voie à quai par sens'), 'short': T('RER G', 'RER G'),
             'ends': {'lo': ['G_MP'], 'hi': ['G_NE']}},
        ],
        'xhalls': [{'x': [-110.0, -65.0], 'floor': -33.5, 'name': T('Exchange hall, −33.5 m, linked to the RER A, B and D station', 'Salle d’échanges, −33,5 m, reliée à la gare RER A, B et D')},
                   {'x': [30.0, 80.0], 'floor': -33.5, 'name': T('North exchange hall, −33.5 m', 'Salle d’échanges nord, −33,5 m')}],
        'hall_h': {},
        'openings': [{'x': -150.0, 'y': 0.0, 'n': 4}],
        'tunnels': [
            {'id': 'G_NE', 'from': 'G_NE', 'kind': 'rerg', 'bore': True, 'name': T('RER G to Paris Nord-Est, 2.3 km', 'RER G vers Paris Nord-Est, 2,3 km'),
             'via': [toward((250.0, 0.0), F, NORD, 900.0)], 'prof': [(-1, RER)]},
            {'id': 'G_MP', 'from': 'G_MP', 'kind': 'rerg', 'bore': True, 'name': T('RER G to Montparnasse, under the Seine', 'RER G vers Montparnasse, sous la Seine'),
             'via': [toward((-250.0, 0.0), F, MONTPARNASSE, 900.0)], 'prof': [(-1, RER)]},
        ],
        'existing_boxes': [],
    }

    # ===================================================================== variant: RER D in the RER G tunnel at Châtelet (Charles 8 Dec 2026)
    # The RER G station moves 150 m north. A new deep RER D tunnel from Gare de Lyon (where it joins today's RER D tracks) passes under
    # the RER A, B and D station and enters the south end of the station: four platform tracks, RER G on the west island, RER D on the
    # east one. North of the station RER G and RER D share the new tunnel to Paris Nord-Est, where RER D can go back to its own tracks:
    # two ways through the centre for RER D, so that one can be closed for works.
    o = origin((48.8610, 2.3470), (-200.0, 80.0), brg, -150.0, 0.0)
    F = G.Frame(o[0], o[1], brg)
    gd4 = ['RER G', 'P', 'RER G', 'RER D', 'P', 'RER D']
    out['chatelet_d'] = {
        'name': T('Châtelet-Les Halles, with RER D', 'Châtelet-Les Halles, avec le RER D'), 'osm': 'chatelet', 'origin': o, 'brg': brg, 'xs': -60.0,
        'depths': [(lambda t: 'Métro 14' in (t.get('name') or ''), -24.0, 'estimated')], 'variant_of': 'chatelet',
        'levels': [
            {'id': 'G', 'seq': gd4, 'rail': RER, 'yc': 0.0, 'layer': 'suburban', 'dirs': 2, 'kind': 'rerg',
             'name': T('RER G and RER D, −44 m: four platform tracks', 'RER G et RER D, −44 m : quatre voies à quai'), 'short': T('RER G and D', 'RER G et D'),
             'ends': {'lo': ['G_MP', 'D_LY'], 'hi': ['GD_NE']}},
        ],
        'xhall_full': {'floor': -33.5, 'ups': 2, 'per': 2, 'name': T('Exchange hall, −33.5 m, linked to the RER A, B and D station', 'Salle d’échanges, −33,5 m, reliée à la gare RER A, B et D')},
        'xhalls': [],
        'hall_h': {},
        'openings': [{'x': -40.0, 'y': 0.0, 'n': 4}],
        'tunnels': [
            {'id': 'GD_NE', 'from': 'GD_NE', 'kind': 'rerg', 'bore': True, 'name': T('RER G and RER D to Paris Nord-Est, one tunnel', 'RER G et RER D vers Paris Nord-Est, un seul tunnel'),
             'via': [toward((250.0, 0.0), F, NORD, 900.0)], 'prof': [(-1, RER)]},
            {'id': 'G_MP', 'from': 'G_MP', 'kind': 'rerg', 'bore': True, 'name': T('RER G to Montparnasse, under the Seine', 'RER G vers Montparnasse, sous la Seine'),
             'via': [toward((-350.0, 0.0), F, MONTPARNASSE, 900.0)], 'prof': [(-1, RER)]},
            {'id': 'D_LY', 'from': 'D_LY', 'kind': 'rerd', 'bore': True, 'lead': 160.0,
             'name': T('New RER D tunnel to Gare de Lyon, deep, where it joins today’s RER D', 'Nouveau tunnel du RER D vers la gare de Lyon, profond, où il rejoint le RER D actuel'),
             'via': [('xy', -700.0, -330.0), toward((-700.0, -330.0), F, LYON, 700.0)], 'prof': [(-1, RER)]},
        ],
        'existing_boxes': [],
    }
    return out
