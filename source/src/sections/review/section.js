PTS.section('review', function (root) {
  'use strict';
  // each line of the summary table explains itself on hover, focus or tap
  PTS.$$('[data-tip]', root).forEach(function (el) { PTS.tip.bind(el, el.getAttribute('data-tip')); el.tabIndex = 0; });
});
