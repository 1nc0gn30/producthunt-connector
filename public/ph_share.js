/**
 * Product Hunt Connector audit-view share links (pure, no DOM).
 *
 * Encodes which cockpit view a link opens (?view=live|simulated) and parses
 * it back with a strict allowlist. Prefill only — never submits tokens,
 * never POSTs, never auto-fetches beyond the page's normal load.
 *
 * UMD: works as window.PhShare in the browser and as a CommonJS module
 * under node for unit tests.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.PhShare = factory();
  }
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var VIEWS = ['live', 'simulated'];

  function parseAuditView(search) {
    var p;
    try {
      p = new URLSearchParams(search || '');
    } catch (e) {
      return null;
    }
    if (!p.has('view')) return null;
    var v = p.get('view');
    return VIEWS.indexOf(v) >= 0 ? v : null;
  }

  function buildAuditLink(view) {
    if (VIEWS.indexOf(view) === 0) return '';
    if (VIEWS.indexOf(view) < 0) return '';
    return '?view=' + view;
  }

  return {
    VIEWS: VIEWS,
    parseAuditView: parseAuditView,
    buildAuditLink: buildAuditLink
  };
}));
