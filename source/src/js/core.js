/* Core of the site: section registry, router, formatting, small DOM helpers, controls, tooltip.
   Everything hangs off one global, PTS. Sections register with PTS.section(id, init); init(root) runs once, the first time the section is shown. */
(function () {
  'use strict';
  const PTS = window.PTS = window.PTS || {};
  PTS.data = window.PTS_DATA || {};
  PTS.lang = window.PTS_LANG || 'en';                                   // the French page is the same page with its own text and window.PTS_I18N
  const FR = PTS.lang === 'fr';
  const inits = {}, started = {};
  PTS.section = function (id, fn) { inits[id] = fn; };

  // ---------------------------------------------------------------- formatting (English, comma thousands)
  const nf = {};
  function n(x, d) { d = d || 0; if (!isFinite(x)) return FR ? 'n.d.' : 'n/a'; const k = d; nf[k] = nf[k] || new Intl.NumberFormat(FR ? 'fr-FR' : 'en-GB', { minimumFractionDigits: d, maximumFractionDigits: d }); const s = nf[k].format(x); return /^[-−]0([.,]0+)?$/.test(s) ? s.slice(1) : s; }
  PTS.fmt = {
    n: n,
    bn: function (x, d) { return FR ? n(x, d == null ? 1 : d) + '\u00a0Md€' : '€' + n(x, d == null ? 1 : d) + 'bn'; },            // input in bn euros
    m: function (x) { return FR ? n(x * 1000, 0) + '\u00a0M€' : (x < 0 ? '-' : '') + '€' + n(Math.abs(x) * 1000, 0) + 'm'; },   // input in bn euros, shown in millions
    money: function (x) { return Math.abs(x) >= 1 ? PTS.fmt.bn(x, 2) : PTS.fmt.m(x); },
    pct: function (x, d) { return n(x * 100, d || 0) + (FR ? '\u00a0%' : '%'); },
    eur: function (x, d) { return FR ? n(x, d == null ? 2 : d) + '\u00a0€' : '€' + n(x, d == null ? 2 : d); },
    M: function (x, d) { return n(x, d == null ? 1 : d) + (FR ? (Math.abs(x) >= 2 ? '\u00a0millions' : '\u00a0million') : ' million'); },
    min: function (x, d) { return n(x, d == null ? 1 : d) + ' min'; },
    signed: function (x, d) { return (x > 0 ? '+' : '') + n(x, d == null ? 1 : d); }
  };

  // ---------------------------------------------------------------- DOM helpers
  function build(el, attrs, kids) {
    if (attrs) for (const k in attrs) {
      const v = attrs[k]; if (v == null || v === false) continue;
      if (k === 'class') el.setAttribute('class', v);
      else if (k === 'style' && typeof v === 'object') for (const p in v) el.style.setProperty(p, v[p]);
      else if (k === 'text') el.textContent = v;
      else if (k === 'html') el.innerHTML = v;
      else if (k.slice(0, 2) === 'on' && typeof v === 'function') el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? '' : v);
    }
    (kids || []).forEach(function add(c) { if (c == null || c === false) return; if (Array.isArray(c)) return c.forEach(add); el.appendChild(typeof c === 'object' ? c : document.createTextNode(String(c))); });
    return el;
  }
  PTS.h = function (tag, attrs) { return build(document.createElement(tag), attrs, Array.prototype.slice.call(arguments, 2)); };
  PTS.s = function (tag, attrs) { return build(document.createElementNS('http://www.w3.org/2000/svg', tag), attrs, Array.prototype.slice.call(arguments, 2)); };
  PTS.clear = function (el) { while (el.firstChild) el.removeChild(el.firstChild); return el; };
  PTS.$ = function (sel, root) { return (root || document).querySelector(sel); };
  PTS.$$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };
  PTS.store = { get: function (k, d) { try { const v = localStorage.getItem('pts.' + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } }, set: function (k, v) { try { localStorage.setItem('pts.' + k, JSON.stringify(v)); } catch (e) { /* storage is optional */ } } };
  PTS.onResize = function (el, fn) {
    let t = null, w = -1;
    const run = function () { const nw = el.clientWidth; if (nw && nw !== w) { w = nw; fn(nw); } };
    if (window.ResizeObserver) new ResizeObserver(function () { clearTimeout(t); t = setTimeout(run, 60); }).observe(el);
    else window.addEventListener('resize', function () { clearTimeout(t); t = setTimeout(run, 120); });
    run();
  };

  // ---------------------------------------------------------------- tooltip
  let tipEl = null;
  PTS.tip = {
    show: function (html, evt) {
      if (!tipEl) { tipEl = PTS.h('div', { class: 'tip', role: 'tooltip' }); document.body.appendChild(tipEl); }
      tipEl.innerHTML = html; tipEl.hidden = false;
      const r = tipEl.getBoundingClientRect(), vw = window.innerWidth, vh = window.innerHeight;
      let x = (evt.clientX || 0) + 14, y = (evt.clientY || 0) + 14;
      if (x + r.width > vw - 8) x = Math.max(8, (evt.clientX || 0) - r.width - 14);
      if (y + r.height > vh - 8) y = Math.max(8, (evt.clientY || 0) - r.height - 14);
      tipEl.style.left = x + 'px'; tipEl.style.top = y + 'px';
    },
    hide: function () { if (tipEl) tipEl.hidden = true; },
    bind: function (el, html) {
      const get = function () { return typeof html === 'function' ? html() : html; };
      el.addEventListener('pointerenter', function (e) { PTS.tip.show(get(), e); });
      el.addEventListener('pointermove', function (e) { PTS.tip.show(get(), e); });
      el.addEventListener('pointerleave', PTS.tip.hide);
      el.addEventListener('focus', function () { const r = el.getBoundingClientRect(); PTS.tip.show(get(), { clientX: r.left + r.width / 2, clientY: r.bottom }); });
      el.addEventListener('blur', PTS.tip.hide);
      return el;
    }
  };

  // glossary terms (build.py turns ((key: words)) into span.gl): the definition on hover, focus or tap, anywhere in the page
  const glOf = function (e) { return e.target && e.target.closest ? e.target.closest('.gl') : null; };
  const glShow = function (e) { const el = glOf(e); if (!el) return; const r = el.getBoundingClientRect(); PTS.tip.show(el.getAttribute('data-gl'), e.type === 'focusin' ? { clientX: r.left, clientY: r.bottom } : e); };
  document.addEventListener('pointerover', glShow); document.addEventListener('focusin', glShow);
  document.addEventListener('pointerout', function (e) { if (glOf(e)) PTS.tip.hide(); });
  document.addEventListener('focusout', function (e) { if (glOf(e)) PTS.tip.hide(); });

  // ---------------------------------------------------------------- controls
  /* Segmented switch. options: [[value, label], ...]. Returns {get, set}. */
  PTS.seg = function (host, options, value, onChange, label) {
    const box = PTS.h('div', { class: 'seg', role: 'group', 'aria-label': label || '' });
    const set = function (v, silent) { value = v; PTS.$$('button', box).forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.v === String(v))); }); if (!silent && onChange) onChange(v); };
    options.forEach(function (o) { box.appendChild(PTS.h('button', { type: 'button', 'data-v': o[0], text: o[1], onclick: function () { set(o[0]); } })); });
    host.appendChild(label ? PTS.h('div', { class: 'field' }, PTS.h('span', { text: label }), box) : box);
    set(value, true);
    return { get: function () { return value; }, set: set };
  };
  /* Range slider with a live read-out. cfg: {label, min, max, step, value, format(v), note}. Returns {get, set}. */
  let uid = 0;
  PTS.slider = function (host, cfg, onChange) {
    const id = 'pts-sl-' + (++uid), fmt = cfg.format || function (v) { return String(v); };
    const out = PTS.h('output', { for: id, text: fmt(cfg.value) });
    const input = PTS.h('input', { type: 'range', id: id, min: cfg.min, max: cfg.max, step: cfg.step || 1, value: cfg.value });
    input.addEventListener('input', function () { const v = parseFloat(input.value); out.textContent = fmt(v); if (onChange) onChange(v); });
    host.appendChild(PTS.h('div', { class: 'slider' }, PTS.h('label', { for: id, text: cfg.label }), out, input, cfg.note ? PTS.h('small', { text: cfg.note }) : null));
    return { get: function () { return parseFloat(input.value); }, set: function (v, silent) { input.value = v; out.textContent = fmt(v); if (!silent && onChange) onChange(v); } };
  };
  /* Pill steps (for staged walkthroughs). options: [[value, label], ...]. */
  PTS.steps = function (host, options, value, onChange) {
    const box = PTS.h('div', { class: 'steps', role: 'group' });
    const set = function (v, silent) { value = v; PTS.$$('button', box).forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.v === String(v))); }); if (!silent && onChange) onChange(v); };
    options.forEach(function (o) { box.appendChild(PTS.h('button', { type: 'button', 'data-v': o[0], text: o[1], onclick: function () { set(o[0]); } })); });
    host.appendChild(box); set(value, true);
    return { get: function () { return value; }, set: set };
  };
  /* Table from data. cols: [{key, label, num, fmt}], rows: objects. opts: {totalKey} */
  PTS.table = function (host, cols, rows) {
    const t = PTS.h('table', { class: 'tbl' },
      PTS.h('thead', null, PTS.h('tr', null, cols.map(function (c) { return PTS.h('th', { class: c.num ? 'num' : null, text: c.label }); }))),
      PTS.h('tbody', null, rows.map(function (r) {
        return PTS.h('tr', { class: r._class || null }, cols.map(function (c, i) {
          const v = r[c.key], txt = v == null ? '' : (c.fmt ? c.fmt(v, r) : v);
          return PTS.h(i === 0 ? 'th' : 'td', { class: c.num ? 'num' : null, html: c.html ? txt : null, text: c.html ? null : txt });
        }));
      })));
    host.appendChild(PTS.h('div', { class: 'tbl-wrap' }, t));
    if (PTS.stackTables) PTS.stackTables(host);
    return t;
  };

  /* Tables of four or more columns turn into one card per row on a phone: copy the column headings into data-l. */
  PTS.stackTables = function (root) {
    PTS.$$('table.tbl', root).forEach(function (t) {
      if (t.classList.contains('stack-sm') || t.classList.contains('no-stack') || t.querySelector('[data-l]')) return;
      const heads = PTS.$$('thead th', t).map(function (th) { const c = th.cloneNode(true); PTS.$$('sup', c).forEach(function (x) { x.remove(); }); return PTS.tr ? PTS.tr(c.textContent.trim()) : c.textContent.trim(); });
      if (heads.length < 4) return;
      PTS.$$('tbody tr', t).forEach(function (tr) {
        let col = 0;
        Array.prototype.forEach.call(tr.children, function (c) { if (c.tagName === 'TD' && heads[col]) c.setAttribute('data-l', heads[col]); col += c.colSpan || 1; });
      });
      t.classList.add('stack-sm');
    });
  };

  // ---------------------------------------------------------------- French: the words the scripts write
  /* Each section writes its labels, tooltips and read-outs in English. On the French page window.PTS_I18N holds, for those strings,
     exact translations ({"exact": {"English": "Français"}}) and patterns with blanks ({"patterns": [["From {0} to {1}", "De {0} à {1}"]]}),
     the blanks being translated again in turn. Every text and label the scripts add is translated as it appears. */
  const I18N = window.PTS_I18N || { exact: {}, patterns: [] }, seen = new Map(), made = new Set();     // made: texts this translator wrote, never translated again
  const PATS = (I18N.patterns || []).map(function (p) {
    const lit = p[0].split(/\{\d\}/)[0];
    const order = []; const re = new RegExp('^' + p[0].replace(/[.*+?^$()|[\]\\]/g, '\\$&').replace(/\\?\{(\d)\\?\}/g, function (m, d) { order.push(+d); return '(.+?)'; }) + '$');
    return { lit: lit, re: re, order: order, to: p[1], size: p[0].replace(/\{\d\}/g, '').length };
  }).sort(function (a, b) { return b.size - a.size; });              // the most specific pattern first, so that a short one never takes another's text
  const tr = PTS.tr = function (txt) {
    if (!FR || !txt) return txt;
    if (seen.has(txt)) return seen.get(txt);
    if (made.has(txt)) return txt;
    const lead = txt.match(/^\s*/)[0], tail = txt.match(/\s*$/)[0], core = txt.trim();
    let out = null;
    if (core === ':' || core === ';') out = '\u00a0' + core + (tail ? ' ' : '');            // French puts a space before a colon
    else if (!core || /^[\d\s.,:%€+−\-–×/()]*$/.test(core)) out = txt;                    // numbers and signs only
    else if (Object.prototype.hasOwnProperty.call(I18N.exact, core)) out = lead + I18N.exact[core] + tail;
    else {
      for (let i = 0; i < PATS.length && out == null; i++) {
        const p = PATS[i]; if (p.lit && core.indexOf(p.lit) !== 0) continue;
        const mo = core.match(p.re); if (!mo) continue;
        const vals = {}; p.order.forEach(function (d, j) { vals[d] = mo[j + 1]; });
        out = lead + p.to.replace(/\{(\d)\}/g, function (m, d) { const v = vals[d] == null ? '' : vals[d]; const t = tr(v); return t; }) + tail;
      }
    }
    if (out == null) out = txt;
    else out = out.replace(/(^|[^\d\u202f,])([+\-−]?[01](?:,\d+)?)([\s\u00a0]+)(million|milliard)s\b/g, '$1$2$3$4');   // un million, 1,5 million: singular below two
    if (seen.size < 20000) seen.set(txt, out);
    if (out !== txt && made.size < 20000) made.add(out);
    return out;
  };
  const ATTRS = ['title', 'aria-label', 'placeholder'];
  const trNode = function (node) {
    if (node.nodeType === 3) { const t = tr(node.data); if (t !== node.data) node.data = t; return; }
    if (node.nodeType !== 1 || node.tagName === 'SCRIPT' || node.tagName === 'STYLE') return;
    ATTRS.forEach(function (a) { const v = node.getAttribute(a); if (v) { const t = tr(v); if (t !== v) node.setAttribute(a, t); } });
    const w = document.createTreeWalker(node, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    let x; while ((x = w.nextNode())) {
      if (x.nodeType === 3) { const t = tr(x.data); if (t !== x.data) x.data = t; }
      else ATTRS.forEach(function (a) { const v = x.getAttribute(a); if (v) { const t = tr(v); if (t !== v) x.setAttribute(a, t); } });
    }
  };
  function watchLanguage() {
    if (!FR || !window.MutationObserver) return;
    new MutationObserver(function (list) {
      list.forEach(function (m) {
        if (m.type === 'characterData') trNode(m.target);
        else if (m.type === 'attributes') { const v = m.target.getAttribute(m.attributeName); if (v) { const t = tr(v); if (t !== v) m.target.setAttribute(m.attributeName, t); } }
        else m.addedNodes.forEach(trNode);
      });
    }).observe(document.body, { childList: true, characterData: true, subtree: true, attributes: true, attributeFilter: ATTRS });
  }

  // ---------------------------------------------------------------- borrowing: one section shows a figure of another
  /* The presentation shows some figures of the report as they are, with no copy: the nodes move into the presentation
     while it is shown and go back to their section when that section is shown. The lender's own lookups by id still
     find them, because its root falls back to the whole document for what it no longer holds. */
  const borrowed = [];
  PTS.ensure = function (id) {
    const page = document.getElementById(id);
    if (!page || started[id] || !inits[id]) return page;
    started[id] = true;
    const q1 = page.querySelector;
    page.querySelector = function (sel) { return q1.call(this, sel) || (/^#[\w-]+$/.test(sel) ? document.querySelector(sel) : null); };
    try { inits[id](page); } catch (e) { console.error('Section ' + id + ' failed to start', e); }
    return page;
  };
  PTS.borrow = function (hostPage, host, nodes) {
    nodes.forEach(function (el) { if (el) borrowed.push({ el: el, page: hostPage, host: host, home: el.parentNode, next: el.nextSibling }); });
    place();
  };
  function place() {
    const id = current && current.id;
    borrowed.forEach(function (b) { if (id === b.page) { if (b.el.parentNode !== b.host) b.host.appendChild(b.el); } });
    borrowed.slice().reverse().forEach(function (b) { if (id !== b.page && b.el.parentNode !== b.home) b.home.insertBefore(b.el, b.next && b.next.parentNode === b.home ? b.next : null); });
  }

  // ---------------------------------------------------------------- router: #section or #section.anchor
  let pages = [], current = null;
  function parse(hash) { const h = (hash || '').replace(/^#/, ''); const i = h.indexOf('.'); return { id: i < 0 ? h : h.slice(0, i), anchor: i < 0 ? null : h }; }
  function closeMenu() { document.body.classList.remove('menu-open'); const b = PTS.$('.menu-btn'); if (b) b.setAttribute('aria-expanded', 'false'); }
  PTS.go = function (hash, opts) {
    if (!(opts && opts.silent)) { try { history.replaceState({ y: window.scrollY }, ''); } catch (e) { /* optional */ } }     // so that Back returns to this place
    const t = parse(hash); let page = document.getElementById(t.id);
    if (!page || !page.classList.contains('page')) { page = pages[0]; t.anchor = null; }
    if (!page) return;
    if (page !== current) {
      pages.forEach(function (p) { p.hidden = p !== page; });
      current = page;
      document.body.setAttribute('data-page', page.id);
      place();
      PTS.$$('.contents a').forEach(function (a) { if (a.getAttribute('href') === '#' + page.id) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
      const here = PTS.$('.topbar .here'); if (here) here.textContent = page.dataset.title || '';
      PTS.ensure(page.id);
      PTS.stackTables(page);
    }
    closeMenu();
    if (opts && opts.restore != null) { window.scrollTo(0, opts.restore); return; }
    const target = t.anchor && document.getElementById(t.anchor);
    if (target) { if (target.tagName === 'DETAILS') target.open = true; target.scrollIntoView({ block: 'start' }); if (target.classList.contains('src-row')) { target.classList.add('flash'); setTimeout(function () { target.classList.remove('flash'); }, 2500); } }
    else if (!(opts && opts.keepScroll)) window.scrollTo(0, 0);
    if (!(opts && opts.silent)) { try { if (location.hash !== '#' + (t.anchor || page.id)) history.pushState({ y: 0 }, '', '#' + (t.anchor || page.id)); } catch (e) { /* history may be unavailable in a sandbox */ } }
  };
  PTS.current = function () { return current && current.id; };

  function start() {
    watchLanguage();
    pages = PTS.$$('main > .page');
    const lang = PTS.$('.topbar .lang');                                // the other language opens at the same place
    if (lang) { const base = lang.getAttribute('href').split('#')[0]; lang.addEventListener('click', function () { lang.setAttribute('href', base + location.hash); }); }
    const links = PTS.$$('.contents a');
    pages.forEach(function (p, i) {                                   // previous / next at the foot of each section
      const prev = pages[i - 1], next = pages[i + 1];
      p.appendChild(PTS.h('nav', { class: 'pager', 'aria-label': 'Previous and next section' },
        prev ? PTS.h('a', { href: '#' + prev.id, class: 'prev' }, PTS.h('span', { text: FR ? 'Précédent' : 'Previous' }), PTS.h('b', { text: prev.dataset.title })) : null,
        next ? PTS.h('a', { href: '#' + next.id, class: 'next' }, PTS.h('span', { text: FR ? 'Suivant' : 'Next' }), PTS.h('b', { text: next.dataset.title })) : null));
    });
    PTS.stackTables(document);
    document.addEventListener('click', function (e) {
      const a = e.target.closest && e.target.closest('a[href^="#"]'); if (!a) return;
      const href = a.getAttribute('href'); if (href.length < 2) return;
      e.preventDefault(); PTS.go(href);
    });
    let popped = 0;
    window.addEventListener('popstate', function (e) { popped = Date.now(); PTS.go(location.hash, { silent: true, restore: e.state && typeof e.state.y === 'number' ? e.state.y : null }); });
    window.addEventListener('hashchange', function () { if (Date.now() - popped > 200) PTS.go(location.hash, { silent: true }); });
    const btn = PTS.$('.menu-btn');
    if (btn) { btn.setAttribute('aria-expanded', 'false'); btn.addEventListener('click', function () { const open = document.body.classList.toggle('menu-open'); btn.setAttribute('aria-expanded', String(open)); }); }
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeMenu(); });
    let spyWait = false;                                              // the part being read is marked in the contents
    function spy() {
      spyWait = false;
      const page = pages.filter(function (p) { return !p.hidden; })[0]; if (!page) return;
      const subs = PTS.$$('.contents .subs a'); if (!subs.length) return;
      const bar = PTS.$('.topbar'); const line = (bar ? bar.offsetHeight : 0) + 90; let here = null;
      subs.forEach(function (a) {
        const id = a.getAttribute('href').slice(1); if (id.split('.')[0] !== page.id) return;
        const el = document.getElementById(id); if (el && el.getBoundingClientRect().top <= line) here = a;
      });
      if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4) { const mine = subs.filter(function (a) { return a.getAttribute('href').slice(1).split('.')[0] === page.id && a.offsetParent; }); if (mine.length) here = mine[mine.length - 1]; }
      subs.forEach(function (a) { a.classList.toggle('here', a === here); });
      const box = PTS.$('.contents');
      if (here && box && box.scrollHeight > box.clientHeight) {
        const r = here.getBoundingClientRect(), b = box.getBoundingClientRect();
        if (r.top < b.top + 8) box.scrollTop -= b.top + 8 - r.top; else if (r.bottom > b.bottom - 8) box.scrollTop += r.bottom - b.bottom + 8;
      }
    }
    window.addEventListener('scroll', function () { if (!spyWait) { spyWait = true; requestAnimationFrame(spy); } }, { passive: true });
    PTS.spy = spy;
    PTS.go(location.hash || (links[0] && links[0].getAttribute('href')) || '', { silent: true });
    spy();
  }
  PTS.start = start;      // called once by the last script of the page, after every section has registered
})();
