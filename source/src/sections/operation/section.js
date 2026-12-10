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

PTS.section('operation', function (root) {
  'use strict';
  /* Every incident place and duration (model/resilience.py -> src/data/resilience.json): back to normal within the hour on a quiet day
     and on ordinary days, the time to be back after the incident ends, the other trains delayed and the minutes added. */
  const R = PTS.data.resilience, F = PTS.fmt, h = PTS.h;
  const host = root.querySelector('#op-incidents');
  if (!host || !R) return;
  const STATION = { NE: 'Nord-Est', MP: 'Montparnasse', LY: 'Gare de Lyon' };
  const LINE = { N: 'North approach', E: 'East approach', A: 'Atlantic approach', S: 'South-east approach' };
  const name = function (kind, nm) {
    if (kind === 'platform') {
      const p = nm.split(' ');
      return PTS.tr(STATION[p[0]]) + ', ' + PTS.tr(p[1] === 'in' ? 'level for trains coming in' : 'level for trains leaving') + ', ' + PTS.tr('TGV track') + ' ' + p[2].replace('tgv', '');
    }
    if (kind === 'tunnel') {
      const w = nm.split(' ');
      if (LINE[w[0]]) return PTS.tr(LINE[w[0]]) + ', ' + PTS.tr('arriving');
      if (LINE[w[1]]) return PTS.tr(LINE[w[1]]) + ', ' + PTS.tr('leaving');
      return PTS.tr(STATION[w[0]]) + ' → ' + PTS.tr(STATION[w[1]]);
    }
    const b = nm.split(': ');
    return PTS.tr(BRANCH_LINE[b[0]]) + ': ' + PTS.tr(b[1]);
  };
  const BRANCH_LINE = { N: 'North', E: 'East', A: 'Atlantic', S: 'South-east' };
  const state = { kind: 'tunnel', T: '20' };
  const ctl = h('div', { class: 'op-ctl' }), durs = h('div', { class: 'op-ctl' }), tbl = h('div');
  host.appendChild(h('h3', { text: 'Every place and every duration' }));
  host.appendChild(ctl); host.appendChild(durs); host.appendChild(tbl);
  function draw() {
    const places = R.results[state.kind] || {};
    const rows = Object.keys(places).filter(function (k) { return places[k][state.T]; }).map(function (k) { return [k, places[k][state.T]]; });
    rows.sort(function (a, b) { return b[1].day.back_p50 - a[1].day.back_p50 || b[1].day.added_min - a[1].day.added_min; });
    PTS.clear(tbl);
    tbl.appendChild(h('div', { class: 'tbl-wrap' }, h('table', { class: 'tbl op-rows' },
      h('thead', null, h('tr', null,
        h('th', { text: 'Where' }), h('th', { class: 'num', text: 'Back within the hour, quiet day' }), h('th', { class: 'num', text: 'Back within the hour, ordinary day' }),
        h('th', { class: 'num', text: 'Time to be back after the end, median (min)' }), h('th', { class: 'num', text: '9 cases in 10 back within (min)' }),
        h('th', { class: 'num', text: 'Other trains delayed' }), h('th', { class: 'num', text: 'Minutes added' }))),
      h('tbody', null, rows.map(function (r) {
        const q = r[1].quiet, d = r[1].day;
        return h('tr', { class: d.in_hour < 0.5 ? 'op-bad' : null },
          h('th', { text: name(state.kind, r[0]) }),
          h('td', { class: 'num', text: F.pct(q.in_hour) }), h('td', { class: 'num', text: F.pct(d.in_hour) }),
          h('td', { class: 'num', text: F.n(d.back_p50) }), h('td', { class: 'num', text: F.n(d.back_p90) }),
          h('td', { class: 'num', text: F.n(d.hit) }), h('td', { class: 'num', text: F.n(d.added_min) }));
      })))));
    tbl.appendChild(h('p', { class: 'note', text: 'Ordinary days: delays drawn from SNCF\'s published punctuality of each line. Rows in red: back within the hour in fewer than half the cases.' }));
  }
  function durations() {
    PTS.clear(durs);
    const ds = R.params.durations[state.kind].map(String);
    if (ds.indexOf(state.T) < 0) state.T = ds[Math.min(2, ds.length - 1)];
    PTS.seg(durs, ds.map(function (t) { return [t, t + ' min']; }), state.T, function (v) { state.T = v; draw(); }, 'Duration');
  }
  PTS.seg(ctl, [['platform', 'Train held at a platform'], ['tunnel', 'Train stopped in a tunnel'], ['branch', 'A branch late for an hour']], state.kind,
    function (v) { state.kind = v; durations(); draw(); }, 'Incident');
  durations(); draw();
});
