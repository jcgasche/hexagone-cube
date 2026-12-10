"""Today's train paths at the four Paris stations of the plan, read from SNCF's published timetable: every TGV, OUIGO, ICE and Lyria,
and every regional express train (TER) of the four lines, on one ordinary weekday, with the branch it runs on beyond Paris.

    python3 model/sillons.py <folder of the SNCF GTFS export> [YYYYMMDD]     -> model/inputs/sillons/paris_<date>.json

The timetable is SNCF's open data 'Horaires SNCF' (Export_OpenData_SNCF_GTFS_NewTripId.zip, data.gouv.fr / eu.ftp.opendatasoft.com,
feed of 9 December 2026; not kept in the repository, about 100 MB unzipped). A published commercial timetable is the passenger side of the
paths (sillons) SNCF Réseau allots: each train's minute at Paris is its path's minute at the buffer stop. Eurostar (Paris-Brussels-
Amsterdam-London) is not in SNCF's file. The output keeps, for each train, its minute at Paris, the first or last stop outside Paris and
its minute there, and the branch beyond Paris (BRANCH, from the names of the stops the train serves).
"""
import csv, collections, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PARIS = {'87271007': 'N', '87113001': 'E', '87686006': 'S', '87391003': 'A'}     # Nord, Est, Lyon, Montparnasse -> the plan's lines
HIGH = ('TGV INOUI', 'OUIGO', 'ICE', 'Lyria')
# The branch of each line beyond Paris: the first rule whose words appear among the train's stops (in order). The branches are where
# the lines part, so where a late series on one branch meets the trains of another (Atlantic: Courtalain; south-east: Pasilly and
# Saint-Florentin, Mâcon, Lyon; east: Vaires, Baudrecourt; north: Gonesse, Arras).
BRANCH = {
    'A': [('Bordeaux and Toulouse', ('Bordeaux', 'Poitiers', 'Saint-Pierre-des-Corps', 'St-Pierre-des-Corps', 'Tours', 'Futuroscope', 'Angoulême', 'Vendôme', 'Châtellerault')),
          ('Brittany and Nantes', ('Le Mans', 'Rennes', 'Nantes', 'Angers', 'Laval', 'Sablé', 'Brest', 'Quimper', 'Vannes', 'Lorient', 'Saint-Malo', 'St-Malo')),
          ('Chartres line', ('Chartres', 'Versailles', 'Dreux', 'Nogent', 'Rambouillet', 'Granville', 'Argentan'))],
    'S': [('Switzerland and Italy', ('Genève', 'Lausanne', 'Bâle', 'Zurich', 'Milano', 'Torino', 'Chambéry', 'Modane', 'Bern')),
          ('Mediterranean', ('Marseille', 'Montpellier', 'Nîmes', 'Avignon', 'Toulon', 'Nice', 'Perpignan', 'Valence', 'Aix', 'Béziers', 'Narbonne', 'Barcelona', 'Toulouse')),
          ('Alps', ('Grenoble', 'Annecy', 'Bourg-St-Maurice', 'Évian', 'Saint-Gervais', 'Aix-les-Bains')),
          ('Lyon and Saint-Étienne', ('Lyon', 'Saint-Étienne', 'St-Étienne', 'Mâcon', 'Le Creusot')),
          ('Burgundy and Franche-Comté', ('Dijon', 'Besançon', 'Mulhouse', 'Belfort', 'Montbard', 'Laroche', 'Sens', 'Auxerre', 'Montereau', 'Melun', 'Nevers', 'Clermont'))],
    'E': [('Germany', ('Frankfurt', 'Stuttgart', 'München', 'Karlsruhe', 'Mannheim', 'Saarbrücken', 'Kaiserslautern', 'Freiburg')),
          ('Alsace', ('Strasbourg', 'Colmar', 'Mulhouse', 'Saverne')),
          ('Lorraine', ('Metz', 'Nancy', 'Luxembourg', 'Thionville', 'Épinal', 'Remiremont', 'Lorraine TGV', 'Bar-le-Duc')),
          ('Champagne and Ardennes', ('Reims', 'Champagne', 'Charleville', 'Sedan', 'Épernay', 'Châlons', 'Château-Thierry', 'Troyes', 'Belfort', 'Provins', 'Meaux'))],
    'N': [('Lille and the coast', ('Lille', 'Dunkerque', 'Calais', 'Boulogne', 'Tourcoing', 'Roubaix', 'Hazebrouck')),
          ('Arras, Douai, Valenciennes', ('Arras', 'Douai', 'Valenciennes', 'Cambrai', 'Lens', 'Béthune', 'Maubeuge')),
          ('Picardy', ('Amiens', 'Beauvais', 'Creil', 'Compiègne', 'Saint-Quentin', 'St-Quentin', 'Laon', 'Abbeville', 'Persan', 'Crépy', 'Chantilly'))]}


def branch(line, names):
    for b, words in BRANCH[line]:
        if any(w.lower() in n.lower() for n in names for w in words): return b
    return 'other'


def minutes(hms):
    h, m, s = map(int, hms.split(':')); return h * 60 + m + s / 60.0


def main(folder, date):
    svc = {r['service_id'] for r in csv.DictReader(open(f'{folder}/calendar_dates.txt')) if r['date'] == date and r['exception_type'] == '1'}
    trips = {r['trip_id']: r for r in csv.DictReader(open(f'{folder}/trips.txt')) if r['service_id'] in svc}
    names = {r['stop_id']: r['stop_name'] for r in csv.DictReader(open(f'{folder}/stops.txt'))}
    seq = collections.defaultdict(list)
    for r in csv.DictReader(open(f'{folder}/stop_times.txt')):
        if r['trip_id'] in trips: seq[r['trip_id']].append((int(r['stop_sequence']), r['stop_id'], r['arrival_time'], r['departure_time']))
    out = []
    for tid, s in seq.items():
        s.sort(); kind = s[0][1].split('-')[0].replace('StopPoint:OCE', '')
        if kind not in HIGH + ('Train TER',): continue
        for end, i, nb in (('in', -1, -2), ('out', 0, 1)):
            uic = s[i][1].split('-')[-1]
            if uic not in PARIS or len(s) < 2: continue
            line = PARIS[uic]; other = [names.get(x[1], '') for x in s if x[1].split('-')[-1] not in PARIS]
            out.append({'train': trips[tid]['trip_headsign'], 'kind': 'ter' if kind == 'Train TER' else 'tgv', 'brand': kind, 'line': line, 'dir': end,
                        'paris': round(minutes(s[i][2] if end == 'in' else s[i][3]), 2), 'next': names.get(s[nb][1], ''),
                        'next_min': round(minutes(s[nb][3] if end == 'in' else s[nb][2]), 2), 'far': names.get(s[0 if end == 'in' else -1][1], ''),
                        'branch': branch(line, other)})
    # two trains coupled in one set (a TGV for Quimper and one for Saint-Malo, split at Rennes) leave or reach Paris at the same minute
    # on the same line: one path, kept once, with both numbers
    paths = {}
    for x in sorted(out, key=lambda x: (x['line'], x['dir'], x['kind'], x['paris'], x['train'])):
        k = (x['line'], x['dir'], x['kind'], x['paris'])
        if k in paths:
            p = paths[k]; p['train'] += '+' + x['train']; p['far'] += ' + ' + x['far']; p['coupled'] = True
            if x['branch'] != p['branch'] and p['branch'] == 'other': p['branch'] = x['branch']
        else: paths[k] = dict(x, coupled=False)
    out = sorted(paths.values(), key=lambda x: (x['line'], x['dir'], x['paris']))
    meta = {'_note': f'SNCF timetable (open data, GTFS "Horaires SNCF"), {date[:4]}-{date[4:6]}-{date[6:]}: every TGV, OUIGO, ICE, Lyria and TER '
                     'arriving at or leaving Paris Nord, Est, Lyon and Montparnasse. paris = minute after midnight at Paris; next = the first stop '
                     'outside Paris (out) or the last one before Paris (in). Two trains coupled in one set are one path (coupled). Eurostar is not in SNCF\'s file.', 'date': date, 'source': 'sncf_gtfs_2026', 'trains': out}
    os.makedirs(os.path.join(HERE, 'inputs', 'sillons'), exist_ok=True)
    path = os.path.join(HERE, 'inputs', 'sillons', f'paris_{date}.json')
    json.dump(meta, open(path, 'w'), indent=0, ensure_ascii=False)
    c = collections.Counter((x['line'], x['dir'], x['kind'], x['branch']) for x in out)
    for k, v in sorted(c.items()): print(k, v)
    print(path, len(out), 'paths,', sum(1 for x in out if x['coupled']), 'with two coupled trains')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else '20270119')
