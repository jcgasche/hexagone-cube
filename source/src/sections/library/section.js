PTS.section('library', function (root) {          // find a variable by its name, a word of its text or its source
  const q = root.querySelector('.lib-q');
  if (!q) return;
  const rows = Array.prototype.slice.call(root.querySelectorAll('tr.lib-row'));
  q.addEventListener('input', function () {
    const words = q.value.toLowerCase().split(/\s+/).filter(Boolean);
    rows.forEach(function (r) {
      const t = r.textContent.toLowerCase();
      r.hidden = !words.every(function (w) { return t.indexOf(w) >= 0; });
    });
    root.querySelectorAll('.lib-tbl').forEach(function (tb) {
      const any = tb.querySelector('tr.lib-row:not([hidden])');
      const wrap = tb.closest('.tbl-wrap'); wrap.hidden = !any;
      const h = wrap.previousElementSibling; if (h && h.tagName === 'H3') h.hidden = !any;
    });
  });
});
