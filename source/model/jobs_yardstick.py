"""The plan on the yardstick of the Grand Paris Express (annex G, page on jobs).

The appraisal of the Grand Paris Express counts 115,000 extra jobs in 2030 and 138,000 from 2035 for the whole programme (lines 14,
15, 16, 17 and 18), placed by a land-use model that is not public. This script does not run that model. It measures, with one tool
and one census, what the programme and the plan each change in the jobs that the region's workers can reach by public transport, and
gives the plan the share of the 138,000 jobs that its change represents.

  networks   inputs/regiontimes/<name>.npz, written by regiontimes.py (station-to-station minutes on the timetable of 3 November 2026):
             before_gpe (today, line 14 cut back to Mairie de Saint-Ouen and Olympiades), future (today with lines 15 to 18), plan and
             its parts. The programme is the step before_gpe -> future; the plan is the step future -> plan.
  towns      the 1,285 communes and arrondissements of Ile-de-France, door to door, with the stations each uses (weights.npz).
  census     INSEE, journeys to work 2022 (MOBPRO): jobs at the place of work, workers at home, those who go by public transport.
  access     for a town i, the jobs reachable A_i = sum over towns j of jobs_j x exp(-beta x minutes_ij). beta is fitted so that the
             choice of workplace it implies gives the average journey of today's public-transport commuters.
  measures   (1) access: sum over towns of public-transport workers x relative rise of A_i;
             (2) hours: commuters' minutes saved on the census journeys, both ways;
             (3) density: jobs x share arriving by public transport x relative rise of the effective density (jobs / minutes).
  jobs       plan jobs = 138,000 x (plan measure / programme measure), for each measure.

Run: python3 model/jobs_yardstick.py --mobpro <mobpro_flows.csv.gz>   ->  inputs/job_yardstick.json   (about two minutes)
The census file is not in the repository (5 MB; columns COMMUNE, DCLT, TRANS, SUM_IPONDI, as written for model/flows.py)."""
import json, os, sys, numpy as np
import regiontimes as RT

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'inputs', 'job_yardstick.json')
NETS = ('before_gpe', 'today', 'future', 'plan', 'plan_rer_f', 'plan_rer_g', 'plan_ter')
GPE_JOBS = {'2030': 115000, '2035': 138000}     # extra jobs counted by the programme's appraisal (counter-expertise of lines 15 East and West, January 2021, p. 24)
EXAMPLES = ['Versailles', 'Épinay-sur-Seine', 'Deuil-la-Barre', 'Sarcelles', 'Clamart', 'Argenteuil', 'Guyancourt', 'Meaux', 'Rambouillet', 'Persan', 'Saint-Denis', 'Créteil']
DEPS = {'75': 'Paris', '77': 'Seine-et-Marne', '78': 'Yvelines', '91': 'Essonne', '92': 'Hauts-de-Seine', '93': 'Seine-Saint-Denis', '94': 'Val-de-Marne', '95': "Val-d'Oise"}


def town_times(name, Z):
    """Minutes door to door between every pair of towns in the network 'name', by the quickest pair of stations (the rule of
    regiontimes.journeys: the five nearest stations of today, and every new station within reach)."""
    near0, acc = Z['near'], Z['acc'].astype(np.float64)
    old = Z['old'][np.maximum(near0, 0)] & (near0 >= 0)
    near0 = np.where((near0 >= 0) & (~old | (np.cumsum(old, axis=1) <= RT.ACCESS_N)), near0, -1)
    V = RT.load(name); M = V['minutes'].astype(np.float64); pos = {s: i for i, s in enumerate(V['ids'])}
    col = np.array([pos.get(s, -1) for s in Z['near_ids']]); near = np.where(near0 >= 0, col[np.maximum(near0, 0)], -1)
    nz = len(Z['zone']); T = np.full((nz, nz), np.inf); okj = near >= 0
    for i in range(nz):
        oki = near[i] >= 0
        if not oki.any(): continue
        m = M[np.maximum(near[i], 0)][:, np.maximum(near, 0)] + acc[i][:, None, None] + acc[None, :, :]
        T[i] = np.where(oki[:, None, None] & okj[None, :, :] & np.isfinite(m), m, np.inf).min(axis=(0, 2))
    np.fill_diagonal(T, 0.0)
    return T


def census(path, zone):
    """Jobs at the place of work, workers at home and those who go by public transport, by town."""
    import pandas as pd
    pos = {z: i for i, z in enumerate(zone)}; n = len(zone)
    df = pd.read_csv(path, dtype={'COMMUNE': str, 'DCLT': str}); df['w'] = df.SUM_IPONDI.astype(float); pt = df[df.TRANS.astype(str) == '6']
    def by(col, d):
        v = np.zeros(n)
        for c, x in d.groupby(col).w.sum().items():
            if c in pos: v[pos[c]] = x
        return v
    return by('DCLT', df), by('DCLT', pt), by('COMMUNE', df), by('COMMUNE', pt)


def main(mobpro):
    Z = np.load(os.path.join(RT.RES, 'weights.npz')); zone = [str(z) for z in Z['zone']]; names = [str(z) for z in Z['zname']]; nz = len(zone)
    E, Ept, R, Rpt = census(mobpro, zone)
    T = {n: town_times(n, Z) for n in NETS}
    I, J, W = Z['i'], Z['j'], Z['t'].astype(np.float64)
    # the decay: a choice of workplace in proportion to jobs x exp(-beta x minutes) must give today's average journey
    t0 = T['today'][I, J]; ok = np.isfinite(t0); tbar = float((t0[ok] * W[ok]).sum() / W[ok].sum())
    Tt = T['today'].copy(); np.fill_diagonal(Tt, np.inf); orig = np.bincount(I[ok], W[ok], nz); fin = np.where(np.isfinite(Tt), Tt, 0.0)
    def mean_t(b):
        F = E[None, :] * np.exp(-b * Tt); P = F / np.maximum(F.sum(1, keepdims=True), 1e-300)
        return (orig[:, None] * P * fin).sum() / orig.sum()
    lo, hi = 0.001, 0.3
    for _ in range(50):
        beta = (lo + hi) / 2
        if mean_t(beta) > tbar: lo = beta
        else: hi = beta
    A = {n: (E[None, :] * np.exp(-beta * t)).sum(1) for n, t in T.items()}
    def density(t):
        x = np.maximum(t, 5.0); np.fill_diagonal(x, np.inf); return (E[None, :] / x).sum(1)
    D = {n: density(t.copy()) for n, t in T.items()}
    reach = lambda n, i, c: float(E[T[n][i] <= c].sum())
    shw = np.where(E > 0, Ept / np.maximum(E, 1), 0.0); dep = np.array([z[:2] for z in zone])

    def step(a, b):
        dA = np.where(A[a] > 0, A[b] / np.maximum(A[a], 1e-9) - 1, 0.0); dD = np.where(D[a] > 0, D[b] / np.maximum(D[a], 1e-9) - 1, 0.0)
        ta, tb = T[a][I, J], T[b][I, J]; k = np.isfinite(ta) & np.isfinite(tb)
        top = np.argsort(-(dA * Rpt))[:12]
        return {'access': float((dA * Rpt).sum()), 'access_rise': float((dA * Rpt).sum() / Rpt.sum()), 'hours': float(((ta[k] - tb[k]) * W[k]).sum() / 60.0 * 2),
                'density': float((dD * shw * E).sum()), 'access_by_dep': {d: float((dA * Rpt)[dep == d].sum()) for d in DEPS},
                'top': [{'town': names[i], 'rise': float(dA[i]), 'workers': float(Rpt[i])} for i in top]}

    prog = step('before_gpe', 'future'); out = {'programme': prog, 'lines_15_18': step('today', 'future')}
    for key, net in (('plan', 'plan'), ('rer_f', 'plan_rer_f'), ('rer_g', 'plan_rer_g'), ('ter', 'plan_ter')):
        s = step('future', net); j = GPE_JOBS['2035']
        s['share'] = {m: s[m] / prog[m] for m in ('access', 'hours', 'density')}
        s['jobs'] = {m: j * s['share'][m] for m in ('access', 'hours', 'density')}
        s['jobs_by_dep'] = {d: j * s['access_by_dep'][d] / prog['access'] for d in DEPS}
        out[key] = s
    out.update(
        _note='The plan on the yardstick of the Grand Paris Express: job access, hours and density changed by the programme and by the plan, same tool, same census. model/jobs_yardstick.py',
        gpe_jobs=GPE_JOBS, jobs_per_access=GPE_JOBS['2035'] / prog['access'], beta=beta, mean_trip_min=tbar, towns=nz, jobs_region=float(E.sum()), workers_region=float(R.sum()),
        pt_workers=float(Rpt.sum()), deps=DEPS,
        examples=[{'town': n, 'r45': [reach(v, names.index(n), 45) for v in ('today', 'future', 'plan')], 'r60': [reach(v, names.index(n), 60) for v in ('today', 'future', 'plan')]}
                  for n in EXAMPLES if n in names])
    json.dump(out, open(OUT, 'w'), indent=1, ensure_ascii=False)
    p = out['plan']
    print(f"beta {beta:.4f} per minute, average journey {tbar:.1f} min; programme: access +{prog['access_rise']:.1%}, {prog['hours']:,.0f} hours a day; jobs per unit of access {out['jobs_per_access']:.3f}")
    print(f"lines 15 to 18 alone: access +{out['lines_15_18']['access_rise']:.1%}, {out['lines_15_18']['hours']:,.0f} hours")
    for key in ('plan', 'rer_f', 'rer_g', 'ter'):
        s = out[key]; print(f"{key:6s} access +{s['access_rise']:.2%}  hours {s['hours']:,.0f}  shares " + ' '.join(f"{m} {s['share'][m]:.1%}" for m in s['share']) + '  jobs ' + ' '.join(f"{s['jobs'][m]:,.0f}" for m in s['jobs']))
    print('plan jobs by departement:', {DEPS[d]: round(v) for d, v in p['jobs_by_dep'].items()})


if __name__ == '__main__':
    if '--mobpro' not in sys.argv: sys.exit(__doc__)
    main(sys.argv[sys.argv.index('--mobpro') + 1])
