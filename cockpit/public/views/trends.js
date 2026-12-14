/* View #trends: the design's empty state for now. Chunk 41.6 fills this file (A15: one day-by-day curve for each
 * track and one for all three, the drawdown under each, daily P&L bars and SPY); it reads state.tracks[t].days,
 * state.combined and state.raw (see page.js `assemble`) and needs no other file changed.
 * Pure: render(state, ctx) -> html string. Loads as a classic script (adds itself to CockpitViews) or a Node module.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("../ui.js"), require("../chart.js"));
  else { var v = factory(root.CockpitUI, root.CockpitChart); (root.CockpitViews = root.CockpitViews || {})[v.name] = v; }
})(typeof self !== "undefined" ? self : this, function (ui) {
  "use strict";
  function render() {
    return '<section class="hero"><div><h2 class="vt">' + ui.icon("trends") + "Return, all three</h2>" + ui.none() + "</div></section>" +
      '<section class="card"><h2 class="eyebrow">Day by day</h2><p>' + ui.none() + "</p></section>";
  }
  return { name: "trends", hashes: ["trends"], tab: "trends", title: "Trends", render: render };
});
