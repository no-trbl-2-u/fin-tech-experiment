/* The reason sheet: not drawn yet. The "why" chunk (plan/pending/plot-reason-sheet.md) fills this file: render(state,
 * {eventId, kind, track}) -> the html of the dialog #why. page.js calls it when a [data-event-id] element (a tape row,
 * a decision or refusal card, later a chart mark) is clicked or pressed, and opens the dialog; while render is null a
 * click does nothing. Event ids: a tape row is the broker order id; a decision or refusal is '<track>-seq-<ledger seq>';
 * the daily loop's line is 'loop-<date>-<attempt_count>'.
 * Loads as a classic script (adds itself to CockpitViews) or a Node module.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else { var v = factory(); (root.CockpitViews = root.CockpitViews || {})[v.name] = v; }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";
  return { name: "why", render: null };
});
