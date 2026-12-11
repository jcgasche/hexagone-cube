"""Punctuality of the plan against today's network, per passenger group (annex I1, part recovery.today).

Reads src/data/dispatch_fair.json (ordinary days on the plan's stations, model/dispatch.py --fair) and today's published TGV delays
(src/data/dispatch.json 'today', from model/resilience.py). Writes src/data/punctuality.json.

Groups, a year:
- passengers boarding a TGV in Paris: today their train leaves a terminal, {leave_late} of TGVs late by {leave_late_mean} min on average;
  in the plan their train comes through and may carry its own late arrival ('leave_mean' of dispatch_fair, Paris's own delay included);
- passengers crossing Paris: today they arrive late with their first train, miss the connection when it is later than the slack and wait
  for the next train (one headway), and leave with the second train's own delay; in the plan they stay on board: inbound delay plus what
  Paris adds ('mean' of dispatch_fair);
- passengers getting off in Paris: the same arrival delay in both cases (left out).
With a spare train (dispatch_fair 'standby'): a train later than the threshold ends its trip in Paris and a spare leaves on time in its
place; its crossing passengers change to it and wait half a headway on average (ASSUMPTION).
The slack and headway of today's connections are ASSUMPTIONS; the three pairs give the range. Minutes are valued at the study's value of
time for long-distance trips, unweighted (no extra weight for lateness)."""
import json, os, random, sys, contextlib, io
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
with contextlib.redirect_stdout(io.StringIO()):
    import resilience as R
    import estimate as E
DATA = os.path.join(HERE, '..', 'src', 'data')
CASES = ((15, 60), (20, 60), (30, 90))      # today's connection: slack before it is missed, minutes to the next train (ASSUMPTIONS)
CENTRAL = (20, 60)


def main():
    fair = json.load(open(os.path.join(DATA, 'dispatch_fair.json')))
    stop = max(fair['by_stop'], key=float); F = fair['by_stop'][stop]['both']
    today = json.load(open(os.path.join(DATA, 'dispatch.json')))['today']
    nd = json.load(open(os.path.join(HERE, 'outputs', 'nordest.json')))
    lw = R.laws(); w = {l: v['trains'] for l, v in lw.items()}; tw = sum(w.values())
    rng = random.Random(7); xs = []
    for l, v in lw.items():
        dr = R.drawer(v); xs += [max(dr[0](rng) / 60.0, 0.0) for _ in range(int(40000 * w[l] / tw))]
    N = len(xs); mean_in = sum(xs) / N
    dep_today = today['leave_late'] * today['leave_late_mean']
    c = nd['connecting']['central']; cross0, cross1 = c['base'], c['base'] + c['new']
    board = (E.HS_TERMINALS - 2 * cross0) / 2
    out = {'params': {'stop_min': float(stop), 'cases': CASES, 'central': CENTRAL, 'vot': E.VOT_LD},
           'board_M': board, 'cross_today_M': cross0, 'cross_plan_M': cross1, 'mean_in': mean_in, 'dep_today': dep_today, 'cases': {}}
    for slack, head in CASES:
        miss = sum(1 for x in xs if x > slack) / N
        cross_today = mean_in + miss * head + dep_today
        for sb in ('none', '30', '15'):
            th = 1e9 if sb == 'none' else float(sb)
            board_plan = F['leave_mean'] if sb == 'none' else F['standby'][sb]['leave_mean']
            cr = sum((x + F['mean'] if x <= th else x + head * 0.5 + dep_today) for x in xs) / N
            db, dc = board_plan - dep_today, cr - cross_today
            r = {'miss_today': miss, 'board_min': db, 'cross_min': dc,
                 'net_Mh': (board * db + cross0 * dc) / 60.0, 'net_Mh_plan_cross': (board * db + cross1 * dc) / 60.0,
                 'late5': F['leave_late5'] if sb == 'none' else F['standby'][sb]['leave_late5'],
                 'spares_per_hour': 0.0 if sb == 'none' else F['standby'][sb]['per_hour']}
            r['eur_bn_year'] = r['net_Mh'] * E.VOT_LD / 1000.0; r['eur_bn_year_plan_cross'] = r['net_Mh_plan_cross'] * E.VOT_LD / 1000.0
            out['cases']['%d_%d_%s' % (slack, head, sb)] = r
    for sb in ('none', '30', '15'):
        ks = ['%d_%d_%s' % (s, h, sb) for s, h in CASES]
        out['range_' + sb] = {k: [min(out['cases'][x][k] for x in ks), max(out['cases'][x][k] for x in ks)] for k in ('net_Mh', 'net_Mh_plan_cross', 'eur_bn_year', 'eur_bn_year_plan_cross', 'cross_min')}
        out['central_' + sb] = out['cases']['%d_%d_%s' % (CENTRAL + (sb,))]
    json.dump(out, open(os.path.join(DATA, 'punctuality.json'), 'w'), indent=1)
    for k in ('central_none', 'central_30', 'central_15'):
        print(k, {a: round(b, 3) for a, b in out[k].items()})
    for k in ('range_none', 'range_30', 'range_15'):
        print(k, {a: [round(x, 3) for x in b] for a, b in out[k].items()})


if __name__ == '__main__':
    main()
