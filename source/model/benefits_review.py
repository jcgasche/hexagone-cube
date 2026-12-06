"""Review of the benefits (annex G, work in progress): the same plan counted under four rules for the new TGV journeys across Paris, and
what the carbon and road items are worth in each, with cars decarbonised by 2050 (the official reference) or not.

  changes  (the study's count)  each change of vehicle removed gives back 37% (Wheat and Wardman 2017), compounded over the changes
  second                        the same, but changes after the first weigh less: n changes count as n**0.7 (same paper: two changes
                                are valued 62% more than one)
  bypass                        57% on direct trains (Paris bypass line), the time model for the others
  time                          the time saved alone

Run: python3 model/benefits_review.py  ->  outputs/benefits_review.json   (about four minutes; then python3 model/intermodal.py)"""
import json, os
import nordest as N, french as FR

HERE = os.path.dirname(os.path.abspath(__file__))
POWER = 0.7                     # Wheat and Wardman 2017: the penalty grows as the number of changes to the power 0.7
RULES = {'changes': {}, 'second': {}, 'bypass': dict(method='single', evidence=N.UPLIFT_DIRECT_HIGH), 'time': dict(method='single', evidence=0)}
ENV = [FR.CARBON_CAR, FR.ROADS, FR.AIR_CO2, FR.CAR_FRANCE, FR.BUILD_CO2]
_connecting, _transfers = N.connecting, dict(N.TRANSFERS)
LITRES_100KM = 6.5              # ASSUMPTION: motorway consumption of an average car, litres per 100 km


def case(rule):
    def conn(c=None, evidence=N.UPLIFT_DIRECT, tag='eq', direct_share=N.DIRECT_SHARE, weights='official', method='changes', keep=N.STATION_KEEP, pen=None):
        kw = dict(evidence=evidence, tag=tag, direct_share=direct_share, weights=weights, method=method, keep=keep, pen=pen); kw.update(RULES[rule])
        return _connecting(c, **kw)
    N.connecting = conn
    if rule == 'second': N.TRANSFERS.update({k: v ** POWER for k, v in _transfers.items()})
    FR._CACHE.clear() if hasattr(FR, '_CACHE') else None
    try:
        m = FR.model_figures(); k = N.connecting(); s = FR.study_method(m, 1)
        out = dict(growth=k['uplift'], base=k['base'], new=k['new'], after=k['base'] + k['new'], tgv_new=m['tgv_new'], yearly=s['benefit_total'], cover=s['cover'])
        for L, lab in ((0, 'low'), (1, 'central'), (2, 'high')):
            e = FR.evaluate(m, L); out[lab] = dict(npv=e['npv'], ratio=e['ratio'], pv_benefits=e['pv_benefits'])
            if L == 1:
                out['env'] = {x: e['pv'][x] for x in ENV}
                a = FR.evaluate(m, L, o=dict(ame=True)); out['env_ame'] = {x: a['pv'][x] for x in ENV}; out['pv_benefits_ame'] = a['pv_benefits']
        fr = FR.france(1)
        car_km = m['tgv_new'] * 1e6 * FR.CAR_SHARE * FR.TRIP_KM / FR.OCC + fr['car_km']
        out['car_km'] = car_km; out['car_t'] = car_km * FR.OCC * FR.KG_PKM / 1000; out['air_t'] = fr['air_t']
        out['litres'] = car_km * LITRES_100KM / 100
    finally:
        N.connecting = _connecting; N.TRANSFERS.update(_transfers)
    return out


def main():
    out = {r: case(r) for r in RULES}
    out['_note'] = 'The plan under four rules for new TGV journeys across Paris; carbon and road items. model/benefits_review.py'
    out['par'] = dict(lost=N.UPLIFT_DIRECT, power=POWER, bypass=N.UPLIFT_DIRECT_HIGH, elast=-N.ELAST, car_share=FR.CAR_SHARE, kg_pkm=FR.KG_PKM, occ=FR.OCC,
                      trip_km=FR.TRIP_KM, litres_100km=LITRES_100KM, changes_min=min(_transfers.values()), changes_max=max(_transfers.values()))
    json.dump(out, open(os.path.join(HERE, 'outputs', 'benefits_review.json'), 'w'), indent=1)
    for r in RULES:
        v = out[r]
        print(f"{r:8s} +{v['growth']:.0%} new {v['new']:.1f}M  PVB {v['central']['pv_benefits']:.1f} ({v['low']['pv_benefits']:.1f}-{v['high']['pv_benefits']:.1f}) yearly {v['yearly']:.2f} NPV {v['central']['npv']:+.1f} | env {sum(v['env'].values()):.2f} ame {sum(v['env_ame'].values()):.2f} PVB ame {v['pv_benefits_ame']:.1f} | car Mkm {v['car_km']/1e6:.0f} kt {v['car_t']/1e3:.0f} air kt {v['air_t']/1e3:.0f} ML {v['litres']/1e6:.0f}")
        if r == 'changes': print({k[:40]: (round(v['env'][k], 2), round(v['env_ame'][k], 2)) for k in ENV})


if __name__ == '__main__':
    main()
