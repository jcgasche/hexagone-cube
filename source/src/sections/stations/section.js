// ================================================================ the stations in three dimensions (model/stations3d.py -> src/data/stations3d.json)
// A function of its own, so that the same viewer is shown in the chapter on the stations and on the presentation page (Charles, 8 Dec 2026).
PTS.st3view = function (host, opts) {
  'use strict';
  opts = opts || {};
  const F = PTS.fmt, h = PTS.h, s = PTS.s;
  {
    const G = PTS.data.stations3d;
    if (!G || !host || host.dataset.st3) return;
    host.dataset.st3 = '1';
    if (!G || !host) return;
    const FR = PTS.lang === 'fr', tr = PTS.tr || function (t) { return t; };
    const say = function (t) { return t && typeof t === 'object' ? (FR ? t.fr : t.en) : t; };
    const COL = {
      shell: ['rgba(120,170,230,.055)', 'rgba(150,195,255,.42)'], fan: ['rgba(120,170,230,.05)', 'rgba(150,195,255,.30)'],
      slab: ['rgba(200,214,232,.07)', 'rgba(200,214,232,.22)'], concourse: ['rgba(255,214,140,.10)', 'rgba(255,214,140,.55)'],
      platform: ['#ced8e5', 'rgba(255,255,255,.35)'], hall: ['rgba(225,214,192,.10)', 'rgba(243,233,214,.75)'],
      existing: ['rgba(180,180,190,.07)', 'rgba(205,205,215,.55)'], ground: ['rgba(52,64,86,.10)', 'rgba(255,255,255,.07)'],
      tube_tgv: ['rgba(78,163,255,.07)', 'rgba(78,163,255,.22)'], bore_tgv: ['rgba(78,163,255,.08)', 'rgba(78,163,255,.25)'],
      bore_rerg: ['rgba(63,224,165,.08)', 'rgba(63,224,165,.25)'], bore_rerf: ['rgba(255,194,75,.08)', 'rgba(255,194,75,.25)'], bore_rerd: ['rgba(143,209,79,.08)', 'rgba(143,209,79,.25)'],
      esc: ['rgba(68,215,255,.85)', 'rgba(170,240,255,.9)'], lift: ['rgba(68,215,255,.40)', 'rgba(170,240,255,.7)'],
      train_tgv: ['#e9f6ff', '#7cc8f0'], train_ter: ['#ffe1cf', '#e8946a'], train_rer: ['#d4f7e6', '#4cc794'],
      old_platform: ['rgba(120,200,140,.35)', 'rgba(150,230,170,.6)'], old_tube: ['rgba(150,185,230,.10)', 'rgba(150,185,230,.3)'], opening: ['rgba(10,18,34,.9)', '#44d7ff'], link: ['rgba(255,214,140,.08)', 'rgba(255,214,140,.45)']
    };
    const LINE = { track_tgv: '#4ea3ff', track_ter: '#ff8a4c', track_rerg: '#3fe0a5', track_rerf: '#ffc24b', surface: 'rgba(210,210,220,.28)',
      old_rail: 'rgba(150,185,230,.85)', old_metro: 'rgba(240,110,110,.85)', old_walk: 'rgba(235,225,200,.55)', north: '#ffe9a0', track_rerd: '#8fd14f', shed: '#ffd166' };
    const LW = { surface: 0.7, old_rail: 2.2, old_metro: 2.2, old_walk: 0.9, north: 2, shed: 2.6 };
    const OPAQUE = { platform: 1, esc: 1, train_tgv: 1, train_ter: 1, train_rer: 1 };
    const GROUPS = [
      ['RER', [['rer_plat', 'RER platforms'], ['rer_tun', 'RER tunnels'], ['rer_trains', 'RER trains']]],
      ['TGV and TER', [['upper', 'Upper half'], ['lower', 'Lower half'], ['tgv_tun', 'TGV and TER tunnels'], ['tgv_trains', 'TGV and TER trains']]],
      ['Infrastructure and the rest', [['street', 'Streets and station halls'], ['concourse', 'Exchange halls'], ['access', 'Escalators and lifts'],
        ['ex_rail', 'Existing train tracks'], ['ex_metro', 'Existing metro lines'], ['ex_plat', 'Existing RER and metro platforms'], ['ex_walk', 'Existing underground passages'], ['dims', 'Dimensions'], ['labels', 'Names']]]];
    const LAYERS = [].concat.apply([], GROUPS.map(function (g) { return g[1]; }));
    // the layer a part is shown in: the model's layers split by kind of train and by what already exists
    const eff = function (l, k) {
      if (l === 'suburban') return 'rer_plat';
      if (l === 'tunnels') return /rer/.test(k || '') ? 'rer_tun' : 'tgv_tun';
      if (l === 'trains') return k === 'train_rer' ? 'rer_trains' : 'tgv_trains';
      if (l === 'existing') return k === 'old_metro' ? 'ex_metro' : k === 'old_platform' ? 'ex_plat' : k === 'old_walk' ? 'ex_walk' : 'ex_rail';   // old_rail and old_tube
      return l;
    };
    const VARIANT = {}; Object.keys(G.stations).forEach(function (k) { if (G.stations[k].variant_of) VARIANT[G.stations[k].variant_of] = k; });
    const STATIONS = [['nordest', 'Paris Nord-Est'], ['montparnasse', 'Montparnasse'], ['lyon', 'Gare de Lyon'], ['stlazare', 'Saint-Lazare'], ['chatelet', 'Châtelet-Les Halles']].filter(function (s) { return G.stations[s[0]]; });
    const VIEWS = { iso: [-38, 32], above: [0, 90], side: [0, 0], across: [-90, 0], section: [-62, 22] };
    const view = function (v) { const ny = G.stations[cur()].fig.north_yaw || 0; return v === 'above' ? [ny, 90] : v === 'iso' ? [ny - 35, 34] : VIEWS[v]; };
    const st = { key: 'nordest', yaw: -38, pitch: 32, zoom: 1, panx: 0, pany: 0, ez: 1, on: {}, cut: 1, slice: 0, view: 'iso', mode: 'project', variant: 'base' };
    const cur = function () { return st.variant === 'd' && VARIANT[st.key] ? VARIANT[st.key] : st.key; };
    LAYERS.forEach(function (l) { st.on[l[0]] = true; });
    // on the presentation page (Charles, 14 Dec 2026): at first no dimensions and only the names of what exists (the stations of today, north);
    // the 'Names' chip brings back every name
    if (opts.compact) { st.on.dims = false; st.on.labels = false; }
    const FEW = function (q) { return q.c === 'north' || (q.c === 'hall' && !/:/.test(say(q.txt) || '')); };
    (function () { const vv = view('iso'); st.yaw = vv[0]; st.pitch = vv[1]; })();

    // ---- meshes
    const V = function (a, b) { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; };
    const X = function (a, b) { return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; };
    const N = function (a) { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
    function boxFaces(c, k, l, n) {            // c: 8 corners, 0-3 bottom, 4-7 top
      return [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]].map(function (f) { return { p: f.map(function (i) { return c[i]; }), k: k, l: l, n: n }; });
    }
    function build(key) {
      const faces = [], lines = [], marks = [];
      G.stations[key].prims.forEach(function (q0) {
        const q = Object.assign({}, q0, { l: q0.t === 'dim' || q0.t === 'label' ? q0.l : eff(q0.l, q0.k) });
        const n = q.n ? say(q.n) : null;
        if (q.t === 'box') {
          const x = q.x, y = q.y, z = q.z;
          faces.push.apply(faces, boxFaces([[x[0], y[0], z[0]], [x[1], y[0], z[0]], [x[1], y[1], z[0]], [x[0], y[1], z[0]], [x[0], y[0], z[1]], [x[1], y[0], z[1]], [x[1], y[1], z[1]], [x[0], y[1], z[1]]], q.k, q.l, n));
        } else if (q.t === 'prism') {
          const lo = q.p.map(function (p) { return [p[0], p[1], q.z[0]]; }), hi = q.p.map(function (p) { return [p[0], p[1], q.z[1]]; });
          faces.push({ p: lo, k: q.k, l: q.l, n: n }, { p: hi, k: q.k, l: q.l, n: n });
          for (let i = 0; i < lo.length; i++) { const j = (i + 1) % lo.length; faces.push({ p: [lo[i], lo[j], hi[j], hi[i]], k: q.k, l: q.l, n: n }); }
        } else if (q.t === 'ramp') {
          const d = V(q.b, q.a), ac = N(X(d, [0, 0, 1])), up = N(X(ac, d)), hw = q.w / 2, th = 1.2;
          const c = [];
          [[0, -1], [1, -1], [1, 1], [0, 1]].forEach(function (s) { const o = s[0] ? q.b : q.a; c.push([o[0] + ac[0] * hw * s[1], o[1] + ac[1] * hw * s[1], o[2] + ac[2] * hw * s[1]]); });
          const top = c.map(function (p) { return [p[0] + up[0] * th, p[1] + up[1] * th, p[2] + up[2] * th]; });
          faces.push.apply(faces, boxFaces(c.concat(top), q.k, q.l, n));
        } else if (q.t === 'tube') {
          const M = 12, rings = [];
          for (let i = 0; i < q.c.length; i++) {
            const a = q.c[Math.max(0, i - 1)], b = q.c[Math.min(q.c.length - 1, i + 1)];
            const d = N(V(b, a)), s1 = N(X(d, [0, 0, 1])), s2 = N(X(s1, d)), ring = [];
            for (let m = 0; m < M; m++) { const t = m / M * 2 * Math.PI, cs = Math.cos(t) * q.r, sn = Math.sin(t) * q.r; ring.push([q.c[i][0] + s1[0] * cs + s2[0] * sn, q.c[i][1] + s1[1] * cs + s2[1] * sn, q.c[i][2] + s1[2] * cs + s2[2] * sn]); }
            rings.push(ring);
          }
          for (let i = 0; i + 1 < rings.length; i++) {
            const a = q.c[i], b = q.c[i + 1], run = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
            const g = (b[2] - a[2]) / run * 1000, zr = (a[2] + b[2]) / 2 - (q.up == null ? 3 : q.up);
            for (let m = 0; m < M; m++) { const o = (m + 1) % M; faces.push({ p: [rings[i][m], rings[i][o], rings[i + 1][o], rings[i + 1][m]], k: q.k, l: q.l, n: n, tube: 1, g: g, zr: zr }); }
          }
          if (q.k !== 'old_tube') lines.push({ c: q.c, k: q.k, l: q.l, axis: 1 });
        } else if (q.t === 'line') lines.push({ c: q.c, k: q.k, l: q.l, n: n });
        else marks.push(q);
      });
      return { faces: faces, lines: lines, marks: marks };
    }
    let mesh = build(cur());

    // ---- the canvas and its controls
    const wrap = h('div', { class: 'st3-wrap' }), cv = h('canvas', { class: 'st3-canvas', tabindex: '0', role: 'img' }), ui = h('div', { class: 'st3-ui' });
    const bar = h('div', { class: 'st3-bar' }), keys = h('div', { class: 'st3-layers' }), foot = h('div', { class: 'st3-foot' });
    const card = h('div', { class: 'st3-card' }), panel = h('div', { class: 'st3-panel' });
    const hintOv = h('div', { class: 'st3-hint-ov', text: tr('Drag to move · Shift + drag to rotate · Scroll to zoom') });
    host.appendChild(card); card.appendChild(bar); wrap.appendChild(cv); wrap.appendChild(ui); wrap.appendChild(hintOv); card.appendChild(wrap); card.appendChild(panel); panel.appendChild(keys); panel.appendChild(foot);
    PTS.seg(bar, STATIONS.map(function (s) { return [s[0], s[1]]; }), st.key, function (v) { st.key = v; mesh = build(cur()); present(); varRow.style.display = VARIANT[v] ? '' : 'none'; setView(st.view); table(); }, tr('Station'));
    const modeRow = h('div', { class: 'st3-modes' }); bar.appendChild(modeRow);
    PTS.seg(modeRow, [['today', tr('Today')], ['project', tr('With the project')]], 'project', function (v) { st.mode = v; present(); draw(); }, tr('Situation'));
    const varRow = h('div', { class: 'st3-variant' }); modeRow.appendChild(varRow);
    PTS.seg(varRow, [['base', tr('The plan')], ['d', tr('With RER D in the RER G tunnel')]], 'base', function (v) { st.variant = v; mesh = build(cur()); present(); fit(); draw(); table(); }, tr('Variant of the project'));
    varRow.style.display = VARIANT[st.key] ? '' : 'none';
    function setView(v) {
      st.view = v; const vv = view(v); st.yaw = vv[0]; st.pitch = vv[1];
      st.slice = v === 'across' ? 30 : 0;
      if (v === 'section' || v === 'across') { const b = bounds(), xs = v === 'across' ? G.stations[cur()].fig.xs + 5 : 0; cutSl.set(Math.max(0.05, Math.min(1, (xs - b.x0) / (b.x1 - b.x0))), true); st.cut = cutSl.get(); }
      else { cutSl.set(1, true); st.cut = 1; }
      fit(); draw();
    }
    const viewSeg = PTS.seg(bar, [['iso', tr('3D')], ['section', tr('Cut open')], ['above', tr('From above, north up')], ['side', tr('Along')], ['across', tr('Across')]], 'iso', setView, tr('View'));
    PTS.seg(bar, [[1, tr('True scale')], [3, tr('Depth × 3')]], 1, function (v) { st.ez = +v; fit(); draw(); }, tr('Heights'));
    const zb = function (t, f, lab) { return h('button', { type: 'button', class: 'st3-btn', text: t, 'aria-label': tr(lab), title: tr(lab), onclick: f }); };
    ui.appendChild(zb('+', function () { st.zoom *= 1.4; draw(); }, 'Zoom in'));
    ui.appendChild(zb('−', function () { st.zoom /= 1.4; draw(); }, 'Zoom out'));
    ui.appendChild(zb('⟲', function () { fit(); draw(); }, 'Back to the platforms'));
    ui.appendChild(zb('⤢', function () { fit(true); draw(); }, 'The whole station with its tunnels'));
    const groupsEl = h('div', { class: 'st3-groups' }), chips = {};
    keys.appendChild(groupsEl);
    GROUPS.forEach(function (g) {
      const col = h('div', { class: 'st3-group' }), list = h('div', { class: 'st3-chips' });
      col.appendChild(h('div', { class: 'st3-gname', text: tr(g[0]) })); col.appendChild(list); groupsEl.appendChild(col);
      g[1].forEach(function (l) {
        const b = h('button', { type: 'button', class: 'st3-chip', 'aria-pressed': String(!!st.on[l[0]]), 'data-l': l[0], text: tr(l[1]), onclick: function () { st.on[l[0]] = !st.on[l[0]]; b.setAttribute('aria-pressed', String(st.on[l[0]])); draw(); } });
        chips[l[0]] = b; list.appendChild(b);
      });
    });
    function present() {        // grey out the layers this station does not have
      const has = {};
      mesh.faces.forEach(function (f) { has[f.l] = 1; }); mesh.lines.forEach(function (f) { has[f.l] = 1; }); mesh.marks.forEach(function (f) { has[f.l] = 1; });
      Object.keys(chips).forEach(function (l) { const off = !has[l] || (st.mode === 'today' && !TODAY[l]); chips[l].disabled = off; chips[l].title = !has[l] ? tr('Not in this station') : off ? tr('Not built today') : ''; });
    }
    const sliderRow = h('div', { class: 'st3-sliderrow' }); keys.appendChild(sliderRow);
    const cutSl = PTS.slider(sliderRow, { label: tr('Cut along the station'), min: 0.05, max: 1, step: 0.01, value: 1, format: function (v) { return v >= 1 ? tr('whole station') : Math.round(v * 100) + ' %'; } }, function (v) { st.cut = v; draw(); });
    foot.appendChild(h('span', { class: 'st3-hint', text: tr('Drag to move the model; hold Shift and drag to rotate it; scroll or pinch to zoom. On a touch screen, drag with two fingers to rotate. Hover a part for its name.') }));
    foot.appendChild(h('button', { type: 'button', class: 'st3-dl', text: tr('Download this model (.obj, metres)'), onclick: obj }));

    // ---- projection
    let W = 600, Hh = 420, dpr = 1, k = 1, ox = 0, oy = 0;
    function rot(p) {
      const a = st.yaw * Math.PI / 180, b = st.pitch * Math.PI / 180, z = p[2] * st.ez;
      const u = p[0] * Math.cos(a) - p[1] * Math.sin(a), v = p[0] * Math.sin(a) + p[1] * Math.cos(a);
      return [u, z * Math.cos(b) + v * Math.sin(b), v * Math.cos(b) - z * Math.sin(b)];   // screen x, screen up, depth (away)
    }
    function P(p) { const r = rot(p); return [ox + st.panx + r[0] * k * st.zoom, oy + st.pany - r[1] * k * st.zoom, r[2]]; }
    const TODAY = { street: 1, buildings: 1, ex_rail: 1, ex_metro: 1, ex_plat: 1, ex_walk: 1, labels: 1 };
    function visible(l) { return st.on[l] && (st.mode === 'project' || TODAY[l]); }
    function shown(f) {          // with the project, the surface tracks of a station whose surface field closes are gone
      if (f.k === 'surface' && st.mode === 'project' && G.stations[cur()].fig.surface_closes) return false;
      if (f.k === 'opening' && st.mode === 'today') return false;
      // the covered platforms of a terminal under a slab (OpenStreetMap layer -1) close with its surface tracks
      if ((f.k === 'old_platform' || f.k === 'old_rail' || f.k === 'old_tube') && st.mode === 'project' && G.stations[cur()].fig.surface_closes) {
        const pts = f.p || f.c;
        if (pts && Math.max.apply(null, pts.map(function (q) { return q[2]; })) > (f.k === 'old_tube' ? -6 : -9.5)) return false;
      }
      return visible(f.l);
    }
    function cutX() { const b = bounds(); return b.x0 + (b.x1 - b.x0) * st.cut; }
    function bounds() {
      let x0 = 1e9, x1 = -1e9;
      mesh.faces.forEach(function (f) { if (f.l === 'street') return; f.p.forEach(function (p) { x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]); }); });
      return { x0: x0, x1: x1 };
    }
    const CORE = { upper: 1, lower: 1, rer_plat: 1, concourse: 1 };
    function fit(all) {
      let a = [1e9, 1e9], b = [-1e9, -1e9];
      mesh.faces.forEach(function (f) { if (f.l === 'street' || !visible(f.l) || (!all && (!CORE[f.l] || f.k === 'fan'))) return; (st.cut < 1 ? clip(f.p, cutX()) || [] : f.p).forEach(function (p) { const r = rot(p); a = [Math.min(a[0], r[0]), Math.min(a[1], r[1])]; b = [Math.max(b[0], r[0]), Math.max(b[1], r[1])]; }); });
      if (st.slice) mesh.marks.forEach(function (q) {
        if (q.only !== 'across' || !visible(q.l)) return;
        (q.t === 'dim' ? [q.a, q.b, [q.a[0] + q.o[0], q.a[1] + q.o[1], q.a[2] + q.o[2] / st.ez]] : [q.at]).forEach(function (p) { const r = rot(p); a = [Math.min(a[0], r[0]), Math.min(a[1], r[1])]; b = [Math.max(b[0], r[0]), Math.max(b[1], r[1])]; });
      });
      k = Math.min((W - (st.slice ? 240 : 40)) / Math.max(1, b[0] - a[0]), (Hh - 70) / Math.max(1, b[1] - a[1]));
      ox = W / 2 - (a[0] + b[0]) / 2 * k - (st.slice ? 50 : 0); oy = Hh / 2 + (a[1] + b[1]) / 2 * k; st.zoom = 1; st.panx = st.pany = 0;
      if (spin.on) st.zoom = 0.72;
    }
    // the slow turn of the presentation page: round the middle of the platforms, stopped for good by any touch, click, scroll or key
    const spin = { on: !!opts.spin, t: 0, raf: 0 };
    function centre() {
      let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9, z0 = 1e9, z1 = -1e9;
      mesh.faces.forEach(function (f) { if (!CORE[f.l] || f.k === 'fan') return; f.p.forEach(function (p) { x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]); y0 = Math.min(y0, p[1]); y1 = Math.max(y1, p[1]); z0 = Math.min(z0, p[2]); z1 = Math.max(z1, p[2]); }); });
      return [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2];
    }
    function turn(now) {
      spin.raf = 0; if (!spin.on) return;
      const dt = spin.t ? Math.min(100, now - spin.t) : 0; spin.t = now;
      const r = wrap.getBoundingClientRect(), seen = r.bottom > 0 && r.top < innerHeight && r.width > 0 && !document.hidden;
      if (seen && dt) {
        const c = centre(), a = P(c);
        st.yaw = (st.yaw + dt * 0.006) % 360;                 // 6 degrees a second: a full turn in a minute
        const b = P(c); st.panx += a[0] - b[0]; st.pany += a[1] - b[1]; draw();
      }
      spin.raf = requestAnimationFrame(turn);
    }
    function stopSpin() { if (!spin.on) return; spin.on = false; if (spin.raf) cancelAnimationFrame(spin.raf); spin.raf = 0; }
    if (spin.on) {
      ['pointerdown', 'wheel', 'keydown', 'touchstart'].forEach(function (ev) { card.addEventListener(ev, stopSpin, { capture: true, passive: true }); });
      spin.raf = requestAnimationFrame(turn);
    }
    const LIGHT = N([-0.4, -0.6, 0.8]);
    function shade(col, f) {
      const nrm = N(X(V(f.p[1], f.p[0]), V(f.p[2], f.p[0])));
      const t = 0.62 + 0.38 * Math.abs(nrm[0] * LIGHT[0] + nrm[1] * LIGHT[1] + nrm[2] * LIGHT[2]);
      const m = /^#(..)(..)(..)$/.exec(col);
      if (!m) return col;
      return 'rgb(' + [m[1], m[2], m[3]].map(function (x) { return Math.round(parseInt(x, 16) * t); }).join(',') + ')';
    }
    let drawn = [];
    function draw() {
      const ctx = cv.getContext('2d'); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.fillStyle = '#0b1424'; ctx.fillRect(0, 0, W, Hh);
      const xc = st.cut < 1 ? cutX() : Infinity, items = [];
      mesh.faces.forEach(function (f) {
        if (!shown(f)) return;
        const poly = xc < Infinity && f.k !== 'ground' ? clip(f.p, xc) : f.p;
        if (!poly) return;
        const pp = poly.map(P); let d = 0; pp.forEach(function (q) { d += q[2]; });
        items.push({ f: f, pp: pp, d: d / pp.length, cut: poly !== f.p });
      });
      mesh.lines.forEach(function (ln) {
        if (!shown(ln)) return;
        for (let i = 0; i + 1 < ln.c.length; i++) {
          let a3 = ln.c[i], b3 = ln.c[i + 1];
          if (a3[0] > xc && b3[0] > xc) continue;
          if (st.slice && a3[0] < xc - st.slice && b3[0] < xc - st.slice) continue;
          if (a3[0] > xc || b3[0] > xc) { const t = (xc - a3[0]) / (b3[0] - a3[0]), m = [xc, a3[1] + t * (b3[1] - a3[1]), a3[2] + t * (b3[2] - a3[2])]; if (a3[0] > xc) a3 = m; else b3 = m; }
          const a = P(a3), b = P(b3); items.push({ ln: ln, pp: [a, b], d: (a[2] + b[2]) / 2 - 0.5 });
        }
      });
      items.sort(function (a, b) { return b.d - a.d; });
      drawn = items;
      items.forEach(function (it) {
        ctx.beginPath(); it.pp.forEach(function (q, i) { if (i) ctx.lineTo(q[0], q[1]); else ctx.moveTo(q[0], q[1]); });
        if (it.ln) {
          ctx.setLineDash(it.ln.axis ? [6, 5] : []);
          if (it.ln.k === 'old_rail') ctx.setLineDash([7, 4]);
          ctx.strokeStyle = it.ln.axis ? 'rgba(160,200,255,.25)' : (LINE[it.ln.k] || '#fff'); ctx.lineWidth = it.ln.axis ? 1 : (LW[it.ln.k] || 1.6); ctx.stroke(); ctx.setLineDash([]); return;
        }
        ctx.closePath();
        const c = COL[it.f.k] || ['rgba(255,255,255,.1)', 'rgba(255,255,255,.3)'];
        ctx.fillStyle = OPAQUE[it.f.k] && c[0].charAt(0) === '#' ? shade(c[0], it.f) : c[0];
        ctx.fill();
        if (!it.f.tube) { ctx.strokeStyle = c[1]; ctx.lineWidth = it.f.k === 'existing' ? 1 : 0.8; if (it.f.k === 'existing') ctx.setLineDash([5, 4]); ctx.stroke(); ctx.setLineDash([]); }
      });
      // dimensions and names on top
      placed = [];
      ctx.font = '12px ' + getComputedStyle(document.body).getPropertyValue('--body');
      ctx.lineJoin = 'round';
      mesh.marks.forEach(function (q) {
        if (!visible(q.l) && !(opts.compact && q.l === 'labels' && st.on.labels === false && FEW(q) && (st.mode === 'project' || TODAY.labels))) return;
        if (st.mode === 'today' && !(q.c === 'hall' || q.c === 'old' || q.c === 'north')) return;
        if (q.only && q.only !== (st.slice ? 'across' : '')) return;
        if (!q.only && st.slice) return;
        if (xc < Infinity && (q.t === 'dim' ? Math.max(q.a[0], q.b[0]) : q.at[0]) > xc + 1) return;
        if (q.t === 'dim') {
          const sh = function (p) { return P([p[0] + q.o[0], p[1] + q.o[1], p[2] + q.o[2] / st.ez]); };
          const a = P(q.a), b = P(q.b), a2 = sh(q.a), b2 = sh(q.b);
          ctx.strokeStyle = 'rgba(255,233,160,.55)'; ctx.lineWidth = 1;
          ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(a2[0], a2[1]); ctx.moveTo(b[0], b[1]); ctx.lineTo(b2[0], b2[1]); ctx.stroke();
          ctx.strokeStyle = '#ffe9a0'; ctx.beginPath(); ctx.moveTo(a2[0], a2[1]); ctx.lineTo(b2[0], b2[1]); ctx.stroke();
          [a2, b2].forEach(function (p) { ctx.beginPath(); ctx.arc(p[0], p[1], 2.2, 0, 2 * Math.PI); ctx.fillStyle = '#ffe9a0'; ctx.fill(); });
          if (Math.hypot(b2[0] - a2[0], b2[1] - a2[1]) < 18) return;
          text(ctx, say(q.txt), (a2[0] + b2[0]) / 2, (a2[1] + b2[1]) / 2 - 5, '#ffe9a0', 'center');
        } else {
          const p = P(q.at), col = { tun: '#9fd2ff', old: '#d0d4dc', hall: '#f3e9d6', conc: '#ffd68c', lvl: '#ffe9a0', lvlname: '#ffffff', lvlL: '#ffffff', trk: '#9fd2ff', north: '#ffe9a0' }[q.c] || '#fff';
          text(ctx, say(q.txt), p[0] + (q.dx || 0), p[1] + (q.dy || 0) - 6, col, q.c === 'lvl' || q.c === 'lvlL' ? 'left' : 'center', q.c === 'lvlname' || q.c === 'lvlL');
        }
      });
      compass(ctx);
      cv.setAttribute('aria-label', say(G.stations[cur()].name) + ': ' + tr('three-dimensional model of the station'));
    }
    // a small compass in the corner, turned and tilted with the model: the street plane as a disc, north in red
    function compass(ctx) {
      const b = (G.stations[cur()].fig.brg || 0) * Math.PI / 180, R = 30, cx = W - 52, cy = Hh - 56;
      const dir = function (e, n, z) { const r = rot([e * Math.sin(b) + n * Math.cos(b), -e * Math.cos(b) + n * Math.sin(b), (z || 0) / st.ez]); return [cx + r[0] * R, cy - r[1] * R, r[2]]; };
      ctx.save();
      ctx.beginPath();
      for (let i = 0; i <= 48; i++) { const t = i / 48 * 2 * Math.PI, q = dir(Math.cos(t), Math.sin(t)); if (i) ctx.lineTo(q[0], q[1]); else ctx.moveTo(q[0], q[1]); }
      ctx.fillStyle = 'rgba(20,34,58,.85)'; ctx.fill(); ctx.strokeStyle = 'rgba(200,220,255,.55)'; ctx.lineWidth = 1; ctx.stroke();
      const up = dir(0, 0, 0.9 * st.ez); ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(up[0], up[1]); ctx.strokeStyle = 'rgba(200,220,255,.35)'; ctx.setLineDash([2, 2]); ctx.stroke(); ctx.setLineDash([]);
      const arrow = function (e, n, col) {
        const tip = dir(e * 0.95, n * 0.95), l = dir(-n * 0.18, e * 0.18), r = dir(n * 0.18, -e * 0.18);
        ctx.beginPath(); ctx.moveTo(tip[0], tip[1]); ctx.lineTo(l[0], l[1]); ctx.lineTo(r[0], r[1]); ctx.closePath(); ctx.fillStyle = col; ctx.fill();
      };
      arrow(0, -1, 'rgba(225,232,245,.85)'); arrow(0, 1, '#ff5a5a');
      ctx.font = '600 11px ' + (getComputedStyle(document.body).getPropertyValue('--body') || 'sans-serif'); ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      [[0, 1.32, FR ? 'N' : 'N', '#ff8080'], [0, -1.32, 'S', '#dfe6f2'], [1.32, 0, FR ? 'E' : 'E', '#dfe6f2'], [-1.32, 0, FR ? 'O' : 'W', '#dfe6f2']].forEach(function (a) {
        const q = dir(a[0], a[1]); ctx.lineWidth = 3; ctx.strokeStyle = 'rgba(11,20,36,.9)'; ctx.strokeText(a[2], q[0], q[1]); ctx.fillStyle = a[3]; ctx.fillText(a[2], q[0], q[1]);
      });
      ctx.restore(); ctx.textBaseline = 'alphabetic';
    }
    function clip(pts, xc) {
      const one = clip1(pts, xc, 1);
      return one && st.slice ? clip1(one, xc - st.slice, -1) : one;
    }
    function clip1(pts, xc, sg) {
      if (pts.every(function (p) { return sg * p[0] <= sg * xc; })) return pts;
      const out = [];
      for (let i = 0; i < pts.length; i++) {
        const a = pts[i], b = pts[(i + 1) % pts.length], ai = sg * a[0] <= sg * xc, bi = sg * b[0] <= sg * xc;
        if (ai) out.push(a);
        if (ai !== bi) { const t = (xc - a[0]) / (b[0] - a[0]); out.push([xc, a[1] + t * (b[1] - a[1]), a[2] + t * (b[2] - a[2])]); }
      }
      return out.length >= 3 ? out : null;
    }
    let placed = [];
    function text(ctx, t, x, y, col, align, bold) {
      ctx.font = (bold ? '600 ' : '') + '12px ' + (getComputedStyle(document.body).getPropertyValue('--body') || 'sans-serif');
      const w = ctx.measureText(t).width, x0 = align === 'left' ? x : x - w / 2;
      for (let n = 0; n < 8; n++) {
        if (!placed.some(function (r) { return x0 < r[2] && x0 + w > r[0] && y - 11 < r[3] && y + 3 > r[1]; })) break;
        y += 14;
      }
      placed.push([x0, y - 11, x0 + w, y + 3]);
      ctx.font = (bold ? '600 ' : '') + '12px ' + (getComputedStyle(document.body).getPropertyValue('--body') || 'sans-serif');
      ctx.textAlign = align || 'center'; ctx.lineWidth = 3.5; ctx.strokeStyle = 'rgba(11,20,36,.92)'; ctx.strokeText(t, x, y); ctx.fillStyle = col; ctx.fillText(t, x, y);
    }
    function inside(pt, poly) {
      let c = false;
      for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
        if (((poly[i][1] > pt[1]) !== (poly[j][1] > pt[1])) && (pt[0] < (poly[j][0] - poly[i][0]) * (pt[1] - poly[i][1]) / (poly[j][1] - poly[i][1]) + poly[i][0])) c = !c;
      }
      return c;
    }

    // ---- interaction
    let drag = null; const touches = new Map();
    cv.addEventListener('pointerdown', function (e) { cv.setPointerCapture(e.pointerId); touches.set(e.pointerId, [e.clientX, e.clientY]); drag = { x: e.clientX, y: e.clientY, d0: null, m0: null }; });
    cv.addEventListener('pointermove', function (e) {
      if (!drag) { hover(e); return; }
      const prev = touches.get(e.pointerId); touches.set(e.pointerId, [e.clientX, e.clientY]);
      if (touches.size === 2) {         // two fingers: pinch to zoom, move together to rotate
        const p = Array.from(touches.values()), d = Math.hypot(p[0][0] - p[1][0], p[0][1] - p[1][1]), mid = [(p[0][0] + p[1][0]) / 2, (p[0][1] + p[1][1]) / 2];
        if (drag.d0) st.zoom *= d / drag.d0;
        if (drag.m0) { st.yaw = (st.yaw + (mid[0] - drag.m0[0]) * 0.4) % 360; st.pitch = Math.max(0, Math.min(90, st.pitch + (mid[1] - drag.m0[1]) * 0.3)); }
        drag.d0 = d; drag.m0 = mid; draw(); return;
      }
      if (!prev) return;
      const dx = e.clientX - prev[0], dy = e.clientY - prev[1];
      if (e.shiftKey || (e.buttons & 2)) { st.yaw = (st.yaw + dx * 0.4) % 360; st.pitch = Math.max(0, Math.min(90, st.pitch + dy * 0.3)); }
      else { st.panx += dx; st.pany += dy; }
      draw();
    });
    const end = function (e) { touches.delete(e.pointerId); if (!touches.size) drag = null; };
    cv.addEventListener('pointerup', end); cv.addEventListener('pointercancel', end);
    cv.addEventListener('contextmenu', function (e) { e.preventDefault(); });
    cv.addEventListener('wheel', function (e) {          // zoom towards the cursor
      e.preventDefault();
      const r = cv.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
      const f = Math.exp(-Math.max(-120, Math.min(120, e.deltaY * (e.deltaMode === 1 ? 33 : 1))) * 0.0022);
      const cx = ox + st.panx, cy = oy + st.pany;
      st.panx += (mx - cx) * (1 - f); st.pany += (my - cy) * (1 - f); st.zoom *= f; draw();
    }, { passive: false });
    cv.addEventListener('keydown', function (e) { if (e.key === 'Shift') wrap.classList.add('st3-rotating'); });
    cv.addEventListener('keyup', function (e) { if (e.key === 'Shift') wrap.classList.remove('st3-rotating'); });
    cv.addEventListener('keydown', function (e) {
      const m = { ArrowLeft: [-5, 0], ArrowRight: [5, 0], ArrowUp: [0, 4], ArrowDown: [0, -4] }[e.key];
      if (m) { e.preventDefault(); st.yaw += m[0]; st.pitch = Math.max(0, Math.min(90, st.pitch + m[1])); draw(); }
      if (e.key === '+' || e.key === '=') { st.zoom *= 1.2; draw(); } if (e.key === '-') { st.zoom /= 1.2; draw(); }
    });
    cv.addEventListener('pointerleave', function () { PTS.tip.hide && PTS.tip.hide(); });
    function hover(e) {
      const r = cv.getBoundingClientRect(), pt = [e.clientX - r.left, e.clientY - r.top];
      for (let i = drawn.length - 1; i >= 0; i--) {
        const it = drawn[i];
        if (it.ln) {
          if (!it.ln.n) continue;
          const a = it.pp[0], b = it.pp[1], dx = b[0] - a[0], dy = b[1] - a[1], L2 = dx * dx + dy * dy || 1;
          const t = Math.max(0, Math.min(1, ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / L2));
          if (Math.hypot(a[0] + t * dx - pt[0], a[1] + t * dy - pt[1]) < 4) { PTS.tip.show('<b>' + PTS.esc(it.ln.n) + '</b>', e); return; }
          continue;
        }
        if (!it.f.n) continue;
        if (inside(pt, it.pp)) {
          let more = '';
          if (it.f.g != null) more = '<br>' + tr('Slope') + ' ' + F.n(Math.abs(it.f.g), 1) + ' ‰ ' + (Math.abs(it.f.g) < 0.5 ? tr('(level)') : it.f.g > 0 ? tr('rising away from the station') : tr('falling away from the station')) + '<br>' + tr('Rails at') + ' ' + F.n(-it.f.zr, 1) + ' m';
          PTS.tip.show('<b>' + PTS.esc(it.f.n) + '</b>' + more, e); return;
        }
      }
      if (PTS.tip.hide) PTS.tip.hide();
    }
    PTS.esc = PTS.esc || function (t) { return String(t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };

    // ---- the figures of the station shown, under the model
    const tbl = h('div', { class: 'st3-table' }); host.appendChild(tbl); if (opts.compact) tbl.hidden = true;
    function table() {
      const f = G.stations[cur()].fig, m = function (x, d) { return F.n(x, d || 0) + (FR ? ' m' : ' m'); };
      const rows = f.levels.map(function (l) {
        const kinds = Object.keys(l.kinds).map(function (kk) { return l.kinds[kk] + ' ' + tr(kk); }).join(', ');
        const nm = say(l.name), cut = nm.indexOf(':');
        return { a: cut > 0 ? nm.slice(0, cut).replace(/[\s\u00a0]+$/, '') : nm, g: cut > 0 ? nm.slice(cut + 1).trim() : '', b: m(l.rail, 0).replace('-', '−'), c: kinds, d: m(l.length), e: m(l.width_out, 1), f: l.plat_w.map(function (x) { return F.n(x, 0); }).join(' + ') + (FR ? ' m' : ' m') };
      });
      PTS.clear(tbl);
      PTS.table(tbl, [{ key: 'a', label: tr('Level') }, { key: 'g', label: tr('Trains') }, { key: 'b', label: tr('Rails'), num: 1 }, { key: 'c', label: tr('Platform tracks') }, { key: 'd', label: tr('Length of the box'), num: 1 }, { key: 'e', label: tr('Width of the box'), num: 1 }, { key: 'f', label: tr('Widths of the platforms'), num: 1 }], rows);
      tbl.appendChild(h('ul', { class: 'st3-facts' },
        h('li', { text: tr('Length from the first to the last point of the station:') + ' ' + m(f.length) + (FR ? ' ; ' : '; ') + tr('width of all the boxes side by side:') + ' ' + m(f.width) }),
        h('li', { text: tr('Exchange hall:') + ' ' + m(-f.hall_floor, 1) + ' ' + tr('below the street,') + ' ' + f.esc_street + ' ' + tr('escalators between the exchange hall and the street, both ways') + (FR ? ' ; ' : '; ') + f.esc_plat + ' ' + tr('escalators between the exchange hall and the platforms') }),
        h('li', { text: tr('Ways in:') + ' ' + (f.esc_direct ? f.esc_direct + ' ' + tr('escalators straight from the hall at the street to the platforms, in three rows, all starting inside today’s train shed') : tr('from the exchange hall')) }),
        h('li', { text: tr('Excavated volume of the boxes, fans and halls:') + ' ' + F.n(f.vol / 1e3, 0) + (FR ? ' 000 m³' : ',000 m³') + ', ' + F.n(f.vol_vs_magenta, 1) + tr(' times the cavern of Magenta') })));
      const tn = f.tunnels, ids = Object.keys(tn);
      tbl.appendChild(h('h4', { class: 'st3-h', text: tr('The tunnels leaving the station, as drawn') }));
      const t1 = h('div'); tbl.appendChild(t1);
      PTS.table(t1, [{ key: 'a', label: tr('Tunnel') }, { key: 'b', label: tr('Drawn length'), num: 1 }, { key: 'c', label: tr('Least radius'), num: 1 }, { key: 'd', label: tr('Steepest gradient'), num: 1 }, { key: 'e', label: tr('Rails, from the station to the end drawn'), num: 1 }],
        ids.map(function (k) { const t = tn[k]; return { a: say(t.name) + (t.joins ? ' → ' + say(tn[t.joins].name) : ''), b: m(t.len), c: m(t.rmin), d: F.n(t.gmax, 1) + ' ‰', e: [t.z0, t.zmin, t.z1].map(function (z) { return F.n(z, 0).replace('-', '−'); }).filter(function (z, i, a) { return i === 0 || z !== a[i - 1]; }).join(' → ') + ' m' }; }));
      const xs = []; f.own.forEach(function (c) { c.cross.forEach(function (x) { xs.push({ c: c, x: x }); }); });
      tbl.appendChild(h('h4', { class: 'st3-h', text: tr('Where one tunnel passes over another') }));
      const t2 = h('div'); tbl.appendChild(t2);
      PTS.table(t2, [{ key: 'a', label: tr('Above') }, { key: 'b', label: tr('Below') }, { key: 'c', label: tr('Rails, above / below'), num: 1 }, { key: 'd', label: tr('Ground between the two tubes'), num: 1 }],
        xs.map(function (q) { const up = q.x.over, dn = up === q.c.a ? q.c.b : q.c.a, za = up === q.c.a ? q.x.za : q.x.zb, zb = up === q.c.a ? q.x.zb : q.x.za;
          return { a: say(tn[up].name), b: say(tn[dn].name), c: F.n(za, 1).replace('-', '−') + ' / ' + F.n(zb, 1).replace('-', '−') + ' m', d: m(q.c.gap, 1) + (q.c.ok ? '' : ' ⚠') }; }));
      tbl.appendChild(h('h4', { class: 'st3-h', text: tr('Closest existing tunnels and stations') }));
      const t3 = h('div'); tbl.appendChild(t3);
      const old = f.old.slice().sort(function (a, b) { return a.gap - b.gap; }).slice(0, 10);
      PTS.table(t3, [{ key: 'a', label: tr('Existing') }, { key: 'b', label: tr('New tunnel') }, { key: 'c', label: tr('Rails, existing / new'), num: 1 }, { key: 'd', label: tr('Ground between'), num: 1 }],
        old.map(function (o) { return { a: o.old + (o.note === 'layer' ? ' *' : ''), b: tn[o.t] ? say(tn[o.t].name) : o.t, c: F.n(o.z_old, 0).replace('-', '−') + ' / ' + F.n(o.z_new, 0).replace('-', '−') + ' m', d: m(o.gap, 1) + (o.ok ? '' : ' ⚠') }; }));
      tbl.appendChild(h('p', { class: 'st3-note', text: tr('* depth estimated from the order of the layers in OpenStreetMap, to be checked against the survey of the owner.') }));
    }

    // ---- export as a Wavefront .obj file, in metres, z up
    function obj() {
      const out = ['# ' + say(G.stations[cur()].name) + ' - Hexagone3, model/stations3d.py. Metres; x along the tracks, y across, z up (0 = street).'];
      let nv = 0; const groups = {};
      mesh.faces.forEach(function (f) { (groups[f.l + '_' + f.k] = groups[f.l + '_' + f.k] || []).push(f); });
      Object.keys(groups).forEach(function (g) {
        out.push('o ' + g);
        groups[g].forEach(function (f) { f.p.forEach(function (p) { out.push('v ' + p[0].toFixed(2) + ' ' + p[1].toFixed(2) + ' ' + p[2].toFixed(2)); }); out.push('f ' + f.p.map(function (_, i) { return nv + i + 1; }).join(' ')); nv += f.p.length; });
      });
      const a = h('a', { href: URL.createObjectURL(new Blob([out.join('\n')], { type: 'text/plain' })), download: 'hexagone3-' + st.key + '.obj' });
      document.body.appendChild(a); a.click(); a.remove();
    }

    PTS.onResize(wrap, function (w) {
      W = Math.max(280, w); Hh = Math.round(Math.max(320, Math.min(620, W * 0.62))); dpr = window.devicePixelRatio || 1;
      cv.width = W * dpr; cv.height = Hh * dpr; cv.style.width = W + 'px'; cv.style.height = Hh + 'px';
      fit(); draw();
    });
    present(); table();
  }
};

PTS.section('stations', function (root) {
  'use strict';
  const D = PTS.data.model, S = PTS.data.stations, F = PTS.fmt, h = PTS.h, s = PTS.s;
  const $ = function (sel) { return root.querySelector(sel); };
  const LEN = D.len, C = D.cost, COL = { hs: 'var(--s1)', ter: 'var(--s2)', n: 'var(--s3)', h: 'var(--s4)' };
  const state = { step: 3, depth: S.walk.depth };
  const drawings = [];                                       // every drawing registers a function that redraws it at its current width
  const redrawAll = function () { drawings.forEach(function (f) { f(); }); };
  function mount(sel, fn, maxW) {                            // draw at the real pixel width, again when the width or the layout changes
    const host = $(sel); let w = 0;
    const run = function () { if (w) { PTS.clear(host).appendChild(fn(w)); } };
    drawings.push(run);
    PTS.onResize(host, function (nw) { w = Math.min(nw, maxW || 620); run(); });
  }
  function note(el, label, tip) {                            // a mark that can be hovered or reached with the keyboard
    el.setAttribute('tabindex', '0'); el.setAttribute('role', 'img'); el.setAttribute('aria-label', label); el.classList.add('hot');
    PTS.tip.bind(el, tip);
    return el;
  }
  // platform groups of one station: TGV tracks (three each way), regional express, suburban line N, suburban line H
  function groups(name) {
    const det = C.detail[name], sub = D.sub_tracks[name] || {}, g = [];
    if (det.hs) g.push({ k: 'hs', label: 'TGV', tracks: det.hs, len: LEN.hs, color: COL.hs, note: (det.hs / 2) + ' tracks each way' });
    if (det.ter) g.push({ k: 'ter', label: 'Regional express', tracks: det.ter, len: LEN.ter, color: COL.ter });
    if (sub.n) g.push({ k: 'n', label: 'RER G', tracks: sub.n, len: LEN.sub, color: COL.n, sub: true });
    if (sub.h) g.push({ k: 'h', label: 'RER F', tracks: sub.h, len: LEN.sub, color: COL.h, sub: true });
    return g;
  }

  // ================================================================ plans: the platforms of each station, all to one scale
  const PLAN = {
    'Paris Nord-Est': { halls: ['Gare du Nord', 'Gare de l’Est'], from: ['to the north and the east', 'north, east'], to: ['to Gare de Lyon and Montparnasse', 'Lyon, Montparnasse'], arrow: ['to Lyon, Montparnasse, Saint-Lazare', 'south, west'], magenta: { name: 'Magenta', where: 'It lies between the two halls.' }, london: S.london },
    'Gare de Lyon': { halls: ['Hall'], from: ['to Paris Nord-Est', 'Nord-Est'], to: ['to the south-east', 'south-east'], link: 'Montparnasse', shared: 'The fourth track each way also takes the regional express trains (TER) that run through to Paris Nord-Est: busy ' + F.n(D.ter_paths.platforms.lyon_4th.used, 0) + ' of ' + F.n(D.ter_paths.platforms.lyon_4th.avail, 0) + ' minutes in the peak hour' },
    'Montparnasse': { halls: ['Hall'], from: ['to Paris Nord-Est', 'Nord-Est'], to: ['to the Atlantic', 'Atlantic'], link: 'Gare de Lyon' },
    'Saint-Lazare': { halls: ['Hall'], from: ['to Paris Nord-Est', 'Nord-Est'], to: ['to Pont-Cardinet and the west', 'west'], magenta: { name: 'Haussmann-Saint-Lazare', where: 'It lies close to the station.' } }
  };
  function plan(W, name) {
    const cfg = PLAN[name], two = cfg.halls.length === 2, narrow = W < 430, pad = narrow ? 8 : 14, sc = (W - 2 * pad) / S.halls_apart, X = function (m) { return pad + m * sc; };
    const gs = groups(name), M = S.magenta, pitch = 2 * M.width / M.tracks * sc;      // one island platform with its two tracks
    const bw = narrow ? 82 : 96, x0 = X(50), x1 = X(450), pas = [150, 350];
    let y = 96; const rowsY = [];
    gs.forEach(function (g) { g.y = y + 17; g.n = g.tracks / 2; y = g.y + g.n * pitch + 6; rowsY.push(g); });
    const fieldBottom = y, magY = fieldBottom + 44, magH = M.width * sc, H = Math.round(cfg.magenta ? magY + Math.max(magH, 50) + 34 : fieldBottom + (cfg.link ? 74 : 52)), MG = cfg.magenta;
    const svg = s('svg', { class: 'draw', viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img',
      'aria-label': 'Plan of the ' + name + ' station: ' + C.tracks[name] + ' platform tracks' + (two ? ' between the halls of Gare du Nord and Gare de l’Est' : ', entered from the hall at one end') + (cfg.link ? ', with the junction towards the link to ' + cfg.link + ' at the city end' : '') + (MG ? ', with the ' + MG.name + ' station of RER line E drawn to the same scale' : '') });
    const hall = function (x, label, tip) {
      const g = s('g', null, s('rect', { class: 'struct', x: x, y: 8, width: bw, height: 30, rx: 3 }), s('text', { class: 'st-b', x: x + bw / 2, y: 28, 'text-anchor': 'middle', text: label }));
      return note(g, label + (two ? ' hall' : ''), tip);
    };
    if (two) {
      svg.appendChild(s('path', { class: 'st-dim', d: 'M' + (pad + bw + 6) + ',23H' + (W - pad - bw - 6) + 'M' + (pad + bw + 6) + ',18v10M' + (W - pad - bw - 6) + ',18v10' }));
      svg.appendChild(s('text', { class: 'st-b', x: W / 2, y: 17, 'text-anchor': 'middle', text: S.halls_apart + ' m' }));
    }
    // passage above the platforms, with a way down to every platform at two points
    const lastOpen = rowsY[rowsY.length - 1], pasBottom = lastOpen.y + lastOpen.n * pitch - pitch * 0.3;
    const pg = s('g', null, s('path', { class: 'st-pass', d: 'M' + (pad + bw / 2) + ',38V62H' + (two ? (W - pad - bw / 2) + 'V38' : X(pas[1])) }));
    pas.forEach(function (m) { pg.appendChild(s('path', { class: 'st-pass', d: 'M' + X(m) + ',62V' + pasBottom })); });
    note(pg, two ? 'Passage linking the two halls' : 'Passage from the hall above the platforms', '<b>Passage above the platforms</b><br>' + (two ? 'Links the two halls. ' : 'Leads from the hall. ') + 'Escalators and lifts lead down from it to each platform at two points.<br><small>Assumption of this sketch</small>');
    svg.appendChild(pg);
    if (two) {
      svg.appendChild(hall(pad, cfg.halls[0], '<b>Gare du Nord hall</b><br>Kept as an entrance to the station below.'));
      svg.appendChild(hall(W - pad - bw, cfg.halls[1], '<b>Gare de l’Est hall</b><br>Kept as an entrance, ' + S.halls_apart + ' m from Gare du Nord.'));
    } else svg.appendChild(hall(pad, cfg.halls[0], '<b>The hall of ' + name + '</b><br>Kept as the entrance to the station below.'));
    svg.appendChild(s('text', { class: 'lbl-muted st-halo', x: X(250), y: 80, 'text-anchor': 'middle', text: !two ? 'Passage above the platforms' : narrow ? 'Passage linking the halls' : 'Passage above the platforms, linking the two halls' }));
    // platforms, group by group
    rowsY.forEach(function (g) {
      const a = X(250 - g.len / 2), b = X(250 + g.len / 2), grp = s('g');
      grp.appendChild(s('text', { class: 'st-lbl st-halo', x: g.sub ? a : x0, y: g.y - 6, text: g.label + ': ' + g.tracks + ' tracks, ' + g.len + ' m' + (g.note && !narrow ? ', ' + g.note : '') }));
      for (let i = 0; i < g.n; i++) {
        const yy = g.y + i * pitch;
        grp.appendChild(s('rect', { class: 'st-plat', x: a, y: yy + pitch * 0.3, width: b - a, height: pitch * 0.4 }));
        grp.appendChild(s('line', { x1: a, x2: b, y1: yy + pitch * 0.14, y2: yy + pitch * 0.14, stroke: g.color, 'stroke-width': narrow ? 1.8 : 2.2 }));
        grp.appendChild(s('line', { x1: a, x2: b, y1: yy + pitch * 0.86, y2: yy + pitch * 0.86, stroke: g.color, 'stroke-width': narrow ? 1.8 : 2.2 }));
        pas.forEach(function (m) { grp.appendChild(s('circle', { class: 'st-way', cx: X(m), cy: yy + pitch * 0.5, r: narrow ? 2.2 : 3 })); });
      }
      grp.appendChild(s('rect', { class: 'st-hit', x: pad, y: g.y - 18, width: W - 2 * pad, height: g.n * pitch + 20 }));
      const tip = '<b>' + g.label + '</b><br>' + g.tracks + ' tracks on ' + g.n + ' island platforms, ' + g.len + ' m long<br>' + F.n(g.tracks * g.len, 0) + ' m of platform track' + (g.k === 'hs' ? '<br>Dedicated by direction: ' + g.note + ', ' + cfg.from[1] + ' on one side, ' + cfg.to[1] + ' on the other' + (cfg.shared ? '<br>' + cfg.shared : '') : '');
      svg.appendChild(note(grp, g.label + ', ' + g.tracks + ' tracks of ' + g.len + ' m', tip));
    });
    if (cfg.london) {                                          // one TGV track can be closed off for each London departure; its control hall is on the Gare du Nord side
      const g0 = rowsY[0], a = X(250 - g0.len / 2), b = X(250 + g0.len / 2), yy = g0.y, lg = s('g');
      lg.appendChild(s('rect', { class: 'st-seal', x: a - 4, y: yy + pitch * 0.04, width: b - a + 8, height: pitch * 0.42, rx: 3 }));
      lg.appendChild(s('rect', { class: 'struct', x: pad + 5, y: yy + pitch * 0.06, width: x0 - pad - 12, height: pitch * 0.38, rx: 2 }));
      lg.appendChild(s('path', { class: 'st-pass thin', d: 'M' + (pad + 14) + ',38V' + (yy + pitch * 0.06) }));
      lg.appendChild(s('text', { class: 'lbl-muted st-halo', x: b + 4, y: yy - 6, 'text-anchor': 'end', text: narrow ? 'London: 1 track' : 'London: 1 track at a time' }));
      svg.appendChild(note(lg, 'One TGV track that can be closed off for London departures, with its control hall on the Gare du Nord side', '<b>London departures</b><br>Any one of the TGV tracks can be closed off for the time of a departure: passengers pass the border checks in a control hall on the Gare du Nord side and board in 10 to 15 minutes.<br><small>Assumption; Amsterdam already works this way</small>'));
    }
    svg.appendChild(s('text', { class: 'lbl-muted', x: x0, y: fieldBottom + 14, text: '← ' + cfg.from[narrow ? 1 : 0] }));
    svg.appendChild(s('text', { class: 'lbl-muted', x: x1, y: fieldBottom + 14, 'text-anchor': 'end', text: (cfg.arrow || cfg.to)[narrow ? 1 : 0] + ' →' }));
    if (cfg.link) {                                            // the junction towards the direct link to the other southern station, at the city end: not designed
      const g0 = rowsY[0], a = X(250 - g0.len / 2), ym = g0.y + g0.n * pitch / 2, jg = s('g');
      jg.appendChild(s('path', { class: 'st-link', d: 'M' + a + ',' + ym + 'C' + X(20) + ',' + ym + ' ' + X(20) + ',' + (fieldBottom + 22) + ' ' + X(0) + ',' + (fieldBottom + 44) }));
      jg.appendChild(s('ellipse', { class: 'st-unk', cx: a - 2, cy: ym, rx: narrow ? 8 : 11, ry: narrow ? 6 : 8 }));
      jg.appendChild(s('text', { class: 'lbl-muted st-halo', x: x0, y: fieldBottom + 36, text: narrow ? 'Junction to the link to ' + cfg.link : 'Junction towards the direct link to ' + cfg.link + ': not designed' }));
      svg.appendChild(note(jg, 'Junction at the city end towards the direct link to ' + cfg.link + ', not designed', '<b>Junction towards ' + cfg.link + '</b><br>At the city end, the TGV tracks fork: towards Paris Nord-Est, and towards the direct link to ' + cfg.link + ' (' + F.n(D.link_km, 0) + ' km). Its geometry has not been designed and is a study point.'));
    }
    if (MG) {                                                 // Magenta (or Haussmann-Saint-Lazare, the same size), to the same scale
      const mg = s('g', null, s('rect', { class: 'struct', x: x0, y: magY, width: M.length * sc, height: magH, rx: 3 }));
      for (let i = 0; i < M.tracks; i++) mg.appendChild(s('line', { class: 'st-oldtrack', x1: x0 + 4, x2: x0 + M.length * sc - 4, y1: magY + magH * (i + 0.5) / M.tracks, y2: magY + magH * (i + 0.5) / M.tracks }));
      const tx = x0 + M.length * sc + 10;
      [narrow ? MG.name + ', RER E' : MG.name + ', RER E, for scale', M.tracks + ' tracks, ' + M.length + ' m long,', M.width + ' m wide, ' + M.depth + ' m down'].forEach(function (t, i) { mg.appendChild(s('text', { class: i ? 'lbl-muted' : 'st-b', x: tx, y: magY + 12 + i * 15, text: t })); });
      svg.appendChild(note(mg, MG.name + ' station of RER line E, for scale', '<b>' + MG.name + ', RER line E, opened in 1999</b><br>' + M.tracks + ' tracks in a cavern ' + M.length + ' m long and about ' + M.width + ' m wide, about ' + M.depth + ' m down. ' + MG.where));
    }
    svg.appendChild(s('path', { class: 'st-dim', d: 'M' + X(350) + ',' + (H - 12) + 'H' + X(450) + 'M' + X(350) + ',' + (H - 16) + 'v8M' + X(450) + ',' + (H - 16) + 'v8' }));
    svg.appendChild(s('text', { class: 'lbl-muted', x: X(400), y: H - 18, 'text-anchor': 'middle', text: '100 m' }));
    return svg;
  }
  function planRead(name, sel) {
    const dl = PTS.clear($(sel)), c = C, M = S.magenta;
    const add = function (k, v, cls) { dl.appendChild(h('dt', { class: cls || null, text: k })); dl.appendChild(h('dd', { class: cls || null, text: v })); };
    dl.appendChild(h('dt', { class: 'grp', text: name }));
    groups(name).forEach(function (g) { add(g.label + ', ' + g.len + ' m' + (g.note ? ' (' + g.note + ')' : ''), g.tracks); });
    add('Platform tracks', c.tracks[name], 'sum');
    add('Platform track', F.n(c.platform_m[name], 0) + ' m');
    if (PLAN[name].magenta) add(PLAN[name].magenta.name + ', for comparison', F.n(M.tracks * M.length, 0) + ' m');
    else add('Share of the platform track of Paris Nord-Est', F.pct(c.platform_m[name] / c.platform_m['Paris Nord-Est']));
    add('Width at Magenta’s width per track', 'about ' + F.n(Math.round(c.tracks[name] * M.width / M.tracks / 10) * 10, 0) + ' m');
    add('Cost with design, land and 15% risk', F.bn(D.station_total[name]));
  }
  const PLANS = [['Paris Nord-Est', '#stations-plan', '#stations-plan-read'], ['Gare de Lyon', '#stations-plan-lyon', '#stations-plan-read-lyon'], ['Montparnasse', '#stations-plan-montparnasse', '#stations-plan-read-montparnasse'], ['Saint-Lazare', '#stations-plan-saintlazare', '#stations-plan-read-saintlazare']];
  const planReads = function () { PLANS.forEach(function (p) { planRead(p[0], p[2]); }); };

  // ================================================================ cross-sections
  function frame(W, label) {
    const narrow = W < 430, gut = 48, top = 86, mpx = narrow ? 4.6 : 5.2, maxD = 45, H = Math.round(top + maxD * mpx);
    const fr = { W: W, H: H, narrow: narrow, x: function (f) { return gut + f * (W - gut - 4); }, y: function (d) { return top + d * mpx; } };
    const svg = fr.svg = s('svg', { class: 'draw', viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img', 'aria-label': label });
    svg.appendChild(s('rect', { class: 'ground', x: gut, y: fr.y(0), width: W - gut - 4, height: H - fr.y(0), stroke: 'none' }));
    [10, 20, 30, 40].forEach(function (d) {
      svg.appendChild(s('line', { class: 'st-grid', x1: gut, x2: W - 4, y1: fr.y(d), y2: fr.y(d) }));
      svg.appendChild(s('text', { class: 'lbl-muted', x: gut - 6, y: fr.y(d) + 4, 'text-anchor': 'end', text: d + ' m' }));
    });
    svg.appendChild(s('line', { class: 'st-street', x1: gut, x2: W - 4, y1: fr.y(0), y2: fr.y(0) }));
    svg.appendChild(s('text', { class: 'lbl-muted', x: gut - 6, y: fr.y(0) + 4, 'text-anchor': 'end', text: 'Street' }));
    return fr;
  }
  function keyed(fr, key) {                                   // links the marks of a drawing to the numbered list beside it
    const items = PTS.$$('li', key), idx = {};
    items.forEach(function (li, i) { idx[li.dataset.k] = { n: i + 1, li: li, marks: [] }; });
    const tipOf = function (k) { const c = idx[k].li.cloneNode(true); PTS.$$('sup, .tag', c).forEach(function (e) { e.remove(); }); return '<b>' + idx[k].n + '.</b> ' + c.innerHTML.replace(/<(\/?)strong>/g, '<$1b>'); };
    const api = {
      add: function (k, shapes, at) {                         // shapes: SVG elements; at: [x, y, x, y...] where the number goes
        const g = s('g', { class: 'st-item' }, shapes);
        for (let i = 0; i < at.length; i += 2) {
          g.appendChild(s('circle', { class: 'st-badge', cx: at[i], cy: at[i + 1], r: 8.5 }));
          g.appendChild(s('text', { class: 'st-badge-n', x: at[i], y: at[i + 1] + 4, 'text-anchor': 'middle', text: idx[k].n }));
        }
        note(g, idx[k].li.textContent.replace(/\s+/g, ' ').trim(), function () { return tipOf(k); });
        const on = function () { idx[k].li.classList.add('on'); }, off = function () { idx[k].li.classList.remove('on'); };
        g.addEventListener('pointerenter', on); g.addEventListener('pointerleave', off); g.addEventListener('focus', on); g.addEventListener('blur', off);
        idx[k].marks.push(g); fr.svg.appendChild(g);
        return g;
      }
    };
    items.forEach(function (li) {
      li.onpointerenter = function () { idx[li.dataset.k].marks.forEach(function (m) { m.classList.add('sel'); }); };
      li.onpointerleave = function () { idx[li.dataset.k].marks.forEach(function (m) { m.classList.remove('sel'); }); };
    });
    return api;
  }
  // shapes shared by the four cross-sections
  const P = {
    hall: function (fr, f0, f1, top, arch) {
      const a = fr.x(f0), b = fr.x(f1), y0 = fr.y(0), ye = fr.y(-top);
      return s('path', { class: 'struct', d: arch ? 'M' + a + ',' + y0 + 'V' + ye + 'Q' + (a + b) / 2 + ',' + fr.y(-top - 9) + ' ' + b + ',' + ye + 'V' + y0 + 'Z' : 'M' + a + ',' + y0 + 'V' + ye + 'H' + b + 'V' + y0 + 'Z' });
    },
    surface: function (fr, f0, f1, base) {                    // surface platforms: a low canopy with a few trains under it
      const a = fr.x(f0), b = fr.x(f1), y0 = fr.y(-(base || 0)), g = s('g', null, s('path', { class: 'st-old', d: 'M' + a + ',' + y0 + 'V' + (y0 - 22) + 'H' + b + 'V' + y0 }));
      const n = Math.max(3, Math.round((b - a) / 22));
      for (let i = 0; i < n; i++) g.appendChild(s('rect', { class: 'st-oldtrain', x: a + (b - a) * (i + 0.5) / n - 4, y: y0 - 13, width: 8, height: 11, rx: 1.5 }));
      return g;
    },
    box: function (fr, f0, f1, d0, d1, cls) { return s('rect', { class: cls, x: fr.x(f0), y: fr.y(d0), width: fr.x(f1) - fr.x(f0), height: fr.y(d1) - fr.y(d0), rx: 3 }); },
    depth: function (fr, f, d, text, anchor) { return s('text', { class: 'st-b', x: fr.x(f), y: fr.y(d) + 4, 'text-anchor': anchor || 'start', text: text }); },
    neu: function (fr, name, f0, f1) {                        // the new platforms: one mark for each track
      const d = S.walk.depth, a = fr.x(f0), b = fr.x(f1), g = s('g', null, P.box(fr, f0, f1, d - 9, d + 1, 'new')), list = [];
      groups(name).forEach(function (gr) { for (let i = 0; i < gr.tracks; i++) list.push(gr); });
      const step = Math.min(9, (b - a - 12) / list.length), w = Math.max(2.5, step * 0.62), start = (a + b) / 2 - step * list.length / 2;
      list.forEach(function (gr, i) { g.appendChild(s('rect', { x: start + i * step + (step - w) / 2, y: fr.y(d - 3.4), width: w, height: fr.y(d) - fr.y(d - 3.4), rx: 1, fill: gr.color })); });
      g.appendChild(s('text', { class: 'st-b', x: (a + b) / 2, y: fr.y(d + 1) + 15, 'text-anchor': 'middle', text: 'about ' + d + ' m: ' + C.tracks[name] + ' tracks' }));
      return g;
    },
    way: function (fr, fa, fb) {                              // two flights of escalators from the street to the new platforms
      const d = S.walk.depth - 9, xa = fr.x(fa), xb = fr.x(fb), xm = (xa + xb) / 2, y0 = fr.y(0), ym = fr.y(d / 2), y1 = fr.y(d), dir = xb > xa ? 1 : -1;
      return s('g', null, s('path', { class: 'st-wayline', d: 'M' + xa + ',' + y0 + 'L' + (xm - 5 * dir) + ',' + ym + 'H' + (xm + 5 * dir) + 'L' + xb + ',' + y1 }),
        s('path', { class: 'st-wayhead', d: 'M' + xb + ',' + (y1 + 1) + 'l' + (-9 * dir) + ',-5l' + (4.5 * dir) + ',-6z' }));
    }
  };
  const XS = {
    nordest: function (W) {
      const fr = frame(W, 'Cross-section under Gare du Nord and Gare de l’Est: metro, RER lines B and D, the Magenta station 30 m down and the new platforms about ' + S.walk.depth + ' m down'), K = keyed(fr, $('#stations-key-nordest')), M = S.magenta;
      K.add('surface', [P.surface(fr, 0.25, 0.42), P.surface(fr, 0.58, 0.75)], [fr.x(0.335), fr.y(0) - 34, fr.x(0.665), fr.y(0) - 34]);
      K.add('hall1', [P.hall(fr, 0.02, 0.24, 10, true)], [fr.x(0.13), fr.y(-8)]);
      K.add('hall2', [P.hall(fr, 0.76, 0.98, 10, true)], [fr.x(0.87), fr.y(-8)]);
      K.add('metro', [P.box(fr, 0.03, 0.14, 3, 8, 'st-unk'), P.box(fr, 0.88, 0.98, 3, 8, 'st-unk')], [fr.x(0.085), fr.y(5.5), fr.x(0.93), fr.y(5.5)]);
      K.add('rer', [P.box(fr, 0.03, 0.21, 11, 19, 'st-unk')], [fr.x(0.12), fr.y(15)]);
      K.add('magenta', [P.box(fr, 0.75, 0.87, M.depth - M.height + 1, M.depth + 1, 'struct'), s('line', { class: 'st-rail', x1: fr.x(0.76), x2: fr.x(0.86), y1: fr.y(M.depth), y2: fr.y(M.depth) }), P.depth(fr, 0.81, M.depth + 4.2, M.depth + ' m', 'middle')], [fr.x(0.81), fr.y(M.depth - 6)]);
      K.add('new', [P.neu(fr, 'Paris Nord-Est', 0.05, 0.68)], [fr.x(0.09), fr.y(S.walk.depth - 6.5)]);
      K.add('ways', [P.way(fr, 0.245, 0.34), P.way(fr, 0.755, 0.64)], [fr.x(0.31), fr.y(9), fr.x(0.69), fr.y(9)]);
      return fr.svg;
    },
    lyon: function (W) {
      const fr = frame(W, 'Cross-section under Gare de Lyon: metro line 1, RER line D 20 m down, RER line A below it, metro line 14 and the new platforms about ' + S.walk.depth + ' m down'), K = keyed(fr, $('#stations-key-lyon'));
      K.add('surface', [P.surface(fr, 0.23, 0.57)], [fr.x(0.4), fr.y(0) - 34]);
      K.add('hall1', [P.hall(fr, 0.02, 0.22, 10, true)], [fr.x(0.12), fr.y(-8)]);
      K.add('metro', [P.box(fr, 0.03, 0.15, 2.5, 7.5, 'st-unk')], [fr.x(0.09), fr.y(5)]);
      fr.svg.appendChild(P.box(fr, 0.62, 0.87, 5, 28, 'st-env'));
      K.add('rerd', [P.box(fr, 0.635, 0.855, 14, S.rerd_depth + 1, 'struct'), s('line', { class: 'st-rail', x1: fr.x(0.72), x2: fr.x(0.845), y1: fr.y(S.rerd_depth), y2: fr.y(S.rerd_depth) }), P.depth(fr, 0.845, S.rerd_depth - 2.6, S.rerd_depth + ' m', 'end')], [fr.x(0.675), fr.y(S.rerd_depth - 3)]);
      K.add('rera', [P.box(fr, 0.635, 0.855, 21.5, S.rera_depth + 1.2, 'struct'), s('line', { class: 'st-rail', x1: fr.x(0.72), x2: fr.x(0.845), y1: fr.y(S.rera_depth), y2: fr.y(S.rera_depth) }), P.depth(fr, 0.845, S.rera_depth - 2, '≈ ' + S.rera_depth + ' m', 'end')], [fr.x(0.675), fr.y(S.rera_depth - 1.75)]);
      K.add('m14', [P.box(fr, 0.9, 0.99, 10, 17, 'st-unk')], [fr.x(0.945), fr.y(13.5)]);
      K.add('new', [P.neu(fr, 'Gare de Lyon', 0.12, 0.57)], [fr.x(0.16), fr.y(S.walk.depth - 6.5)]);
      K.add('ways', [P.way(fr, 0.215, 0.3)], [fr.x(0.29), fr.y(9)]);
      return fr.svg;
    },
    montparnasse: function (W) {
      const fr = frame(W, 'Cross-section under Montparnasse: platforms one level above the street under a slab with a garden, metro lines, old quarries and the new platforms about ' + S.walk.depth + ' m down'), K = keyed(fr, $('#stations-key-montparnasse'));
      fr.svg.appendChild(P.box(fr, 0.24, 0.66, -6, 0, 'struct'));
      K.add('surface', [P.surface(fr, 0.26, 0.64, 6)], [fr.x(0.45), fr.y(-3)]);
      const trees = s('g', null, s('path', { class: 'st-slab', d: 'M' + fr.x(0.25) + ',' + fr.y(-11.4) + 'H' + fr.x(0.65) }));
      [0.3, 0.37, 0.52, 0.6].forEach(function (f) { trees.appendChild(s('circle', { class: 'st-tree', cx: fr.x(f), cy: fr.y(-13.6), r: 5 })); });
      K.add('slab', [trees], [fr.x(0.445), fr.y(-13.6)]);
      K.add('hall1', [P.hall(fr, 0.03, 0.24, 13, false)], [fr.x(0.135), fr.y(-8)]);
      K.add('metro', [P.box(fr, 0.7, 0.82, 3, 8, 'st-unk'), P.box(fr, 0.86, 0.98, 3, 8, 'st-unk')], [fr.x(0.76), fr.y(5.5), fr.x(0.92), fr.y(5.5)]);
      const q = s('g'); [[0.69, 15, 0.1], [0.82, 18, 0.08], [0.92, 14.5, 0.06]].forEach(function (e) { q.appendChild(s('ellipse', { class: 'st-unk', cx: fr.x(e[0]), cy: fr.y(e[1]), rx: e[2] * (fr.x(1) - fr.x(0)) / 2, ry: 9 })); });
      K.add('quarry', [q], [fr.x(0.82), fr.y(18)]);
      K.add('new', [P.neu(fr, 'Montparnasse', 0.12, 0.6)], [fr.x(0.16), fr.y(S.walk.depth - 6.5)]);
      K.add('ways', [P.way(fr, 0.14, 0.24)], [fr.x(0.235), fr.y(11)]);
      return fr.svg;
    },
    saintlazare: function (W) {
      const fr = frame(W, 'Cross-section under Saint-Lazare: the surface station, which stays, metro lines, line 14, the Haussmann-Saint-Lazare station of RER line E about 30 m down and the new platforms about ' + S.walk.depth + ' m down'), K = keyed(fr, $('#stations-key-saintlazare')), M = S.magenta;
      K.add('surface', [P.surface(fr, 0.25, 0.7)], [fr.x(0.475), fr.y(0) - 34]);
      K.add('hall1', [P.hall(fr, 0.02, 0.24, 10, false)], [fr.x(0.13), fr.y(-8)]);
      K.add('metro', [P.box(fr, 0.03, 0.15, 3, 8, 'st-unk'), P.box(fr, 0.74, 0.86, 3, 8, 'st-unk')], [fr.x(0.09), fr.y(5.5), fr.x(0.8), fr.y(5.5)]);
      K.add('m14', [P.box(fr, 0.89, 0.99, 12, 19, 'st-unk')], [fr.x(0.94), fr.y(15.5)]);
      K.add('rere', [P.box(fr, 0.74, 0.86, M.depth - M.height + 1, M.depth + 1, 'struct'), s('line', { class: 'st-rail', x1: fr.x(0.75), x2: fr.x(0.85), y1: fr.y(M.depth), y2: fr.y(M.depth) }), P.depth(fr, 0.8, M.depth + 4.2, M.depth + ' m', 'middle')], [fr.x(0.8), fr.y(M.depth - 6)]);
      K.add('new', [P.neu(fr, 'Saint-Lazare', 0.18, 0.62)], [fr.x(0.22), fr.y(S.walk.depth - 6.5)]);
      K.add('ways', [P.way(fr, 0.215, 0.3)], [fr.x(0.29), fr.y(9)]);
      return fr.svg;
    }
  };

  // ================================================================ depth of comparable stations
  PTS.chart.bars($('#stations-depth-chart'), { max: 45, fmt: function (v) { return F.n(v, 0) + ' m'; }, rows: S.depths.map(function (r) {
    return { label: r.name, value: r.depth, hl: r.kind === 'here', color: r.kind === 'here' ? 'var(--s2)' : r.kind === 'built' ? 'var(--s1)' : 'var(--neutral-mark)', tip: '<b>' + r.name + '</b><br>' + r.depth + ' m<br><small>' + r.what + '</small>' };
  }) });

  // ================================================================ follow a passenger
  const WK = S.walk;
  function times() {
    const down = state.depth * WK.esc_per_m / WK.esc_speed / 60;
    return { today: [0, WK.gates, 0, WK.today_m / WK.walk_speed / 60], deep: [0, WK.gates, down + WK.landings, WK.deep_m / WK.walk_speed / 60], down: down };
  }
  function walk(W) {
    const narrow = W < 430, padL = 6, hallW = narrow ? 44 : 64, px0 = padL + hallW + 8, sc = (W - 8 - px0) / WK.platform, T = times(), st = state.step;
    const k = narrow ? 1.9 : 2.1, yT = 74, yS = 176, yP = yS + 26 + state.depth * k, H = Math.round(yS + 26 + 55 * k + 40);
    const svg = s('svg', { class: 'draw', viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'img',
      'aria-label': 'Two side views: a terminal today, where the passenger walks ' + WK.today_m + ' m along the platform, and a deep through station, where the passenger goes down ' + state.depth + ' m and walks ' + WK.deep_m + ' m' });
    const train = function (y) { const g = s('g'), n = 16, w = WK.platform * sc / n; for (let i = 0; i < n; i++) g.appendChild(s('rect', { class: 'st-coach', x: px0 + i * w + 1, y: y - 15, width: w - 2, height: 12, rx: 2 })); return g; };
    const trail = function (pts, upto) { return s('path', { class: 'st-trail', d: 'M' + pts.slice(0, upto + 1).map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join('L') }); };
    const chip = function (x, y, t, anchor) { return s('text', { class: 'st-chip st-halo', x: x, y: y, 'text-anchor': anchor || 'middle', text: t }); };
    const who = function (p) { return s('circle', { class: 'st-who', cx: p[0], cy: p[1], r: 6 }); };

    // ---- terminal today
    svg.appendChild(s('text', { class: 'st-b', x: padL, y: 14, text: 'Terminal today' }));
    svg.appendChild(s('rect', { class: 'struct', x: padL, y: yT - 38, width: hallW, height: 38, rx: 3 }));
    svg.appendChild(s('text', { class: 'lbl-muted', x: padL + hallW / 2, y: yT - 44, 'text-anchor': 'middle', text: 'Hall' }));
    svg.appendChild(train(yT));
    svg.appendChild(s('rect', { class: 'st-plat', x: px0, y: yT, width: WK.platform * sc, height: 6 }));
    svg.appendChild(s('rect', { class: 'st-gate', x: px0 - 5, y: yT - 16, width: 3, height: 22 }));
    const xa = px0 + WK.today_m * sc, pt = [[padL + hallW / 2, yT - 9], [px0 - 3.5, yT + 3], [px0 - 3.5, yT + 3], [xa, yT + 3]];
    svg.appendChild(s('path', { class: 'st-dim', d: 'M' + xa + ',' + (yT + 10) + 'v8' }));
    svg.appendChild(s('text', { class: 'lbl-muted', x: xa, y: yT + 31, 'text-anchor': 'middle', text: 'Average coach: ' + WK.today_m + ' m from the gates' }));
    if (st >= 1) svg.appendChild(trail(pt, st));
    if (st >= 3) svg.appendChild(chip((px0 + xa) / 2, yT - 22, '+' + F.n(T.today[3], 1) + ' min'));
    svg.appendChild(who(pt[st]));

    // ---- deep through station
    const w1 = px0 + WK.platform * 0.25 * sc, w2 = px0 + WK.platform * 0.75 * sc, run = Math.min(30, WK.platform * 0.1 * sc), x1 = px0 + WK.platform * sc;
    svg.appendChild(s('text', { class: 'st-b', x: padL, y: yS - 46, text: 'Deep through station' }));
    svg.appendChild(s('rect', { class: 'ground', x: 0, y: yS, width: W, height: H - yS, stroke: 'none' }));
    svg.appendChild(s('line', { class: 'st-street', x1: 0, x2: W, y1: yS, y2: yS }));
    svg.appendChild(s('rect', { class: 'struct', x: w1 - hallW / 2, y: yS - 30, width: hallW, height: 30, rx: 3 }));
    svg.appendChild(s('text', { class: 'lbl-muted', x: w1 + hallW / 2 + 6, y: yS - 10, text: 'Hall' }));
    svg.appendChild(s('text', { class: 'lbl-muted', x: x1, y: yS - 8, 'text-anchor': 'end', text: narrow ? 'Passage: not counted' : 'Passage to the other way down: not counted' }));
    svg.appendChild(s('rect', { class: 'new', x: px0 - 5, y: yP - 22, width: WK.platform * sc + 10, height: 34, rx: 3 }));
    svg.appendChild(train(yP));
    svg.appendChild(s('rect', { class: 'st-plat', x: px0, y: yP, width: WK.platform * sc, height: 6 }));
    svg.appendChild(s('path', { class: 'st-old', d: 'M' + w1 + ',' + (yS + 8) + 'H' + w2 }));
    [w1, w2].forEach(function (x) { svg.appendChild(s('path', { class: 'st-wayline', d: 'M' + x + ',' + (yS + 8) + 'L' + (x + run) + ',' + (yS + yP) / 2 + 'L' + x + ',' + (yP + 3) })); });
    svg.appendChild(s('rect', { class: 'st-gate', x: w1 - 9, y: yS - 14, width: 3, height: 20 }));
    const xb = w1 + WK.deep_m * sc, pd = [[w1, yS - 14], [w1, yS + 8], [w1, yP + 3], [xb, yP + 3]];
    const full = [pd[0], pd[1], [w1 + run, (yS + yP) / 2], pd[2], pd[3]];
    if (st >= 1) svg.appendChild(trail(full, st === 1 ? 1 : st === 2 ? 3 : 4));
    const xd = padL + 10;
    svg.appendChild(s('path', { class: 'st-dim', d: 'M' + xd + ',' + yS + 'V' + (yP + 6) + 'M' + (xd - 4) + ',' + (yP + 6) + 'h8' }));
    svg.appendChild(s('text', { class: 'st-b', x: xd + 7, y: (yS + yP) / 2 + 8, text: state.depth + ' m' }));
    svg.appendChild(s('text', { class: 'lbl-muted', x: x1, y: yP + 28, 'text-anchor': 'end', text: 'Average coach: ' + WK.deep_m + (narrow ? ' m away' : ' m from a way down') }));
    if (st >= 2) svg.appendChild(s('text', { class: 'st-chip', x: w1 + run + 10, y: (yS + yP) / 2 + 4, text: '+' + F.n(T.deep[2], 1) + ' min' }));
    if (st >= 3) svg.appendChild(s('text', { class: 'st-chip', x: w1 - 4, y: yP + 28, text: '+' + F.n(T.deep[3], 1) + (narrow ? '' : ' min') }));
    svg.appendChild(who(st === 0 ? pd[0] : st === 1 ? pd[1] : st === 2 ? pd[2] : pd[3]));
    return svg;
  }
  function ledger() {
    const T = times(), st = state.step, t = PTS.clear($('#stations-walk-ledger'));
    const f1 = function (v) { return F.n(v, 1); }, sum = function (a) { return a.slice(0, st + 1).reduce(function (x, y) { return x + y; }, 0); };
    const rows = [['Ticket gates', f1(T.today[1]), f1(T.deep[1])],
      ['Getting down', 'none', f1(T.deep[2]) + ' (' + state.depth + ' m)'],
      ['Along the platform', f1(T.today[3]) + ' (' + WK.today_m + ' m)', f1(T.deep[3]) + ' (' + WK.deep_m + ' m)']];
    t.appendChild(h('thead', null, h('tr', null, h('th', { text: 'Minutes' }), h('th', { class: 'num', text: 'Terminal today' }), h('th', { class: 'num', text: 'Deep station' }))));
    const body = h('tbody');
    rows.forEach(function (r, i) { body.appendChild(h('tr', { class: i + 1 > st ? 'pending' : null }, h('th', { text: r[0] }), h('td', { class: 'num', text: r[1] }), h('td', { class: 'num', text: r[2] }))); });
    body.appendChild(h('tr', { class: 'total' }, h('th', { text: st < 3 ? 'So far' : 'From hall to coach' }), h('td', { class: 'num', text: f1(sum(T.today)) }), h('td', { class: 'num', text: f1(sum(T.deep)) })));
    t.appendChild(body);
    const diff = T.deep.reduce(function (x, y) { return x + y; }, 0) - T.today.reduce(function (x, y) { return x + y; }, 0), per10 = 10 * WK.esc_per_m / WK.esc_speed;
    $('#stations-walk-title').textContent = Math.abs(diff) < 0.45 ? 'Reaching a deep platform takes about as long as walking down a terminal platform'
      : 'With platforms ' + state.depth + ' m down, reaching the coach takes ' + F.n(Math.abs(diff), 1) + ' minutes ' + (diff > 0 ? 'longer' : 'less') + ' than in a terminal today';
    $('#stations-walk-note').textContent = 'With platforms ' + state.depth + ' m down, the deep station takes ' + (Math.abs(diff) < 0.05 ? 'the same time as' : F.n(Math.abs(diff), 1) + ' minutes ' + (diff > 0 ? 'more than' : 'less than')) + ' the terminal. Each 10 m of depth adds about ' + F.n(per10, 0) + ' seconds of escalator.'
      + (state.depth === WK.depth ? '' : ' The model uses ' + WK.depth + ' m.');
  }
  const check = times();                                      // the illustration must match the totals of the model
  if (Math.abs(check.today.reduce(function (a, b) { return a + b; }, 0) - D.extras.hall_today) > 0.01 || Math.abs(check.deep.reduce(function (a, b) { return a + b; }, 0) - D.extras.hall_deep) > 0.01) console.warn('stations: walking assumptions differ from the model');

  // ================================================================ controls and first drawing
  PTS.steps($('#stations-walk-steps'), [[0, '1. In the hall'], [1, '2. Through the gates'], [2, '3. Down'], [3, '4. Along the platform']], state.step, function (v) { state.step = +v; ledger(); redrawAll(); });
  PTS.slider($('#stations-walk-depth'), { label: 'Depth of the platforms', min: 15, max: 55, step: 5, value: state.depth, format: function (v) { return v + ' m'; }, note: 'The model’s illustration uses ' + WK.depth + ' m' }, function (v) { state.depth = v; ledger(); redrawAll(); });
  planReads(); ledger();
  PLANS.forEach(function (p) { mount(p[1], function (w) { return plan(w, p[0]); }, 600); });
  mount('#stations-xs-nordest', XS.nordest, 620);
  mount('#stations-xs-lyon', XS.lyon, 620);
  mount('#stations-xs-montparnasse', XS.montparnasse, 620);
  mount('#stations-xs-saintlazare', XS.saintlazare, 620);
  mount('#stations-walk', walk, 640);
  PTS.st3view(root.querySelector('#stations-3d'));
});
