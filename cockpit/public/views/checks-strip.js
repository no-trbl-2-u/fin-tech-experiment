/* The checks strip, drawn above every view: Positions, Money, Ledgers, always in this order. For now each says
 * "No record yet". Chunk 41.8 fills this file (A17): it calls CockpitCore.reconcile (which it adds to core.js) on
 * state.tracks, state.raw.live and state.raw.ledgers, and shows each difference, red when it is not zero.
 * Pure: render(state, ctx) -> html string. Loads as a classic script (adds itself to CockpitViews) or a Node module.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("../ui.js"));
  else { var v = factory(root.CockpitUI); (root.CockpitViews = root.CockpitViews || {})[v.name] = v; }
})(typeof self !== "undefined" ? self : this, function (ui) {
  "use strict";
  var CHECKS = ["Positions", "Money", "Ledgers"];
  function render() {
    return CHECKS.map(function (c) {
      return '<span class="chk none" data-check="' + c.toLowerCase() + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + ui.ICON.skip + '"/></svg>' +
        c + ' <span class="sub">' + ui.esc(ui.NONE) + "</span></span>";
    }).join("");
  }
  return { name: "checks-strip", render: render };
});
