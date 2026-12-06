"""How much new TGV traffic the end of the change of station in Paris brings, under three published rules, and what each does to the
economic return. The rule is the only thing that changes between the cases; everything else is the plan as french.py counts it.

  changes  (the plan's count)  every change of vehicle removed gives back the passengers it loses: 37% each (British ticket data, Wheat and
                                Wardman 2017), two or three changes on a trip across Paris today (nordest.TRANSFERS)
  bypass                        the gain counted for the Paris bypass line against the case without it: 57% on direct trains
                                (nordest.UPLIFT_DIRECT_HIGH), the time model for the others
  time                          the time saved alone, with the study's elasticity to door-to-door time (estimate.ELAST)

Run: python3 model/crossing_range.py  ->  outputs/crossing_range.json   (about two minutes; then python3 model/intermodal.py)"""
import json, os
import nordest as N, french as FR

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = {'changes': {}, 'bypass': dict(method='single', evidence=N.UPLIFT_DIRECT_HIGH), 'time': dict(method='single', evidence=0)}
_connecting = N.connecting


def case(rule):
    def conn(c=None, evidence=N.UPLIFT_DIRECT, tag='eq', direct_share=N.DIRECT_SHARE, weights='official', method='changes', keep=N.STATION_KEEP, pen=None):
        kw = dict(evidence=evidence, tag=tag, direct_share=direct_share, weights=weights, method=method, keep=keep, pen=pen); kw.update(RULES[rule])
        return _connecting(c, **kw)
    N.connecting = conn
    try:
        m = FR.model_figures(); k = N.connecting(); s = FR.study_method(m, 1)
        out = dict(growth=k['uplift'], base=k['base'], new=k['new'], after=k['base'] + k['new'], tgv_new=m['tgv_new'], yearly=s['benefit_total'], cover=s['cover'])
        for L, lab in ((0, 'low'), (1, 'central'), (2, 'high')):
            e = FR.evaluate(m, L); out[lab] = dict(npv=e['npv'], ratio=e['ratio'], irr=e['irr'], pv_benefits=e['pv_benefits'])
    finally:
        N.connecting = _connecting
    return out


def main():
    out = {r: case(r) for r in RULES}
    out['_note'] = 'New TGV journeys across Paris under three rules, and the economic return of each. model/crossing_range.py'
    out['changes_per_trip'] = dict(min=min(N.TRANSFERS.values()), max=max(N.TRANSFERS.values()), lost=N.UPLIFT_DIRECT, bypass=N.UPLIFT_DIRECT_HIGH, elast=-N.ELAST)
    json.dump(out, open(os.path.join(HERE, 'outputs', 'crossing_range.json'), 'w'), indent=1)
    for r in RULES:
        v = out[r]; print(f"{r:8s} growth +{v['growth']:.0%}  new {v['new']:.1f}M  NPV {v['central']['npv']:+.1f} ({v['low']['npv']:+.1f} to {v['high']['npv']:+.1f})  ratio {v['central']['ratio']:.2f}  yearly cover {v['cover']:.0%}")


if __name__ == '__main__':
    main()
