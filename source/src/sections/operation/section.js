PTS.section('operation', function (root) {
  'use strict';
  /* Every tunnel track, on the stations as drawn: the closest pair of trains of the hour and the share of the hour the track is taken,
     block by block (model/levels.py -> src/data/levels.json). */
  const D = PTS.data.levels, U = PTS.data.headway.params.uic_peak, F = PTS.fmt, h = PTS.h;
  const host = root.querySelector('#op-tracks');
  if (!host || !D) return;
  const state = { hour: 'full', c: 'rule_rule' };
  const APPROACH = { north: 'North approach', east: 'East approach', southeast: 'South-east approach', atlantic: 'Atlantic approach' };
  const STATION = { NE: 'Nord-Est', MP: 'Montparnasse', LY: 'Gare de Lyon' };
  const PAIR = { tgv_tgv: 'TGV behind a TGV', ter_tgv: 'TGV behind a TER', tgv_ter: 'TER behind a TGV', ter_ter: 'TER behind a TER' };
  const order = ['north', 'east', 'southeast', 'atlantic'];
  const name = function (r) {
    if (r.use === 'tun') { const w = r.way.split(' '); return PTS.tr(STATION[w[0]]) + ' → ' + PTS.tr(STATION[w[1]]); }
    return PTS.tr(APPROACH[r.tube]) + ', ' + PTS.tr(r.use === 'in' ? 'arriving' : 'leaving');
  };
  const line = function (r) {
    const w = r.worst || {};
    return h('tr', { class: (r.short ? 'op-bad ' : '') + (r.taken > U ? 'op-over' : '') || null },
      h('th', { text: name(r) }),
      h('td', { class: 'num', text: F.n(r.trains) }),
      h('td', { text: w.first ? PAIR[w.first + '_' + w.second] : '' }),
      h('td', { class: 'num', text: w.gap == null ? '' : F.n(w.gap) }),
      h('td', { class: 'num', text: w.need == null ? '' : F.n(w.need) }),
      h('td', { class: 'num op-spare', text: w.spare == null ? '' : F.n(w.spare) }),
      h('td', { class: 'num', text: F.n(r.short) }),
      h('td', { class: 'num op-taken' },
        h('span', { class: 'op-bar', 'aria-hidden': 'true' }, h('i', { style: { width: Math.min(100, r.taken * 100) + '%' } }), h('b', { style: { left: U * 100 + '%' } })),
        F.pct(r.taken)));
  };
  const ctl = h('div', { class: 'op-ctl' }), tbl = h('div');
  host.appendChild(h('h3', { text: 'Every tunnel track, hour by hour' }));
  host.appendChild(ctl); host.appendChild(tbl);
  function draw() {
    const rows = D.cases[state.c].hours[state.hour].rows;
    const by = function (u) { return rows.filter(function (r) { return r.use === u; }).sort(function (a, b) { return order.indexOf(a.tube) - order.indexOf(b.tube); }); };
    const group = function (label, list) { return [h('tr', { class: 'op-group' }, h('th', { colspan: 8, text: label }))].concat(list.map(line)); };
    PTS.clear(tbl);
    tbl.appendChild(h('div', { class: 'tbl-wrap' }, h('table', { class: 'tbl op-rows' },
      h('thead', null, h('tr', null,
        h('th', { text: 'Track' }), h('th', { class: 'num', text: 'Trains an hour' }), h('th', { text: 'Closest pair' }),
        h('th', { class: 'num', text: 'Time the timetable gives it (s)' }), h('th', { class: 'num', text: 'Least time it needs (s)' }),
        h('th', { class: 'num', text: 'In hand (s)' }), h('th', { class: 'num', text: 'Pairs too close' }), h('th', { class: 'num', text: 'Share of the hour taken' }))),
      h('tbody', null, group('Approach tunnels, towards the station', by('in')), group('The triangle', by('tun')), group('Approach tunnels, away from the station', by('out'))))));
    tbl.appendChild(h('p', { class: 'note', text: 'The mark on each bar is the limit planners keep in the busiest hour.' }));
  }
  PTS.seg(ctl, [['today', 'About today'], ['full', 'Southern lines full'], ['max', 'Nord-Est filled too']], state.hour, function (v) { state.hour = v; draw(); }, 'Hour shown');
  PTS.seg(ctl, [['rule_rule', 'Braking of the rule, a driver'], ['central_auto', 'Central trains, automatic driving'], ['central_long', 'Blocks of 400 m, a driver'], ['cautious_auto', 'Cautious braking']], state.c, function (v) { state.c = v; draw(); }, 'Trains and signalling');
  draw();
});
