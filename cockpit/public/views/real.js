/* View #real: the design's empty state for now. Chunk 41.9 fills this file (A18: each Robinhood account's last copy
 * with its time, stale after 36 hours, and the three empty real-money track slots). It reads state.raw.real (the
 * /api/real answer) and state.panels.real (its freshness and error). It may set `badge` on the object it returns.
 * Pure: render(state, ctx) -> html string. Loads as a classic script (adds itself to CockpitViews) or a Node module.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("../ui.js"), require("../chart.js"));
  else { var v = factory(root.CockpitUI, root.CockpitChart); (root.CockpitViews = root.CockpitViews || {})[v.name] = v; }
})(typeof self !== "undefined" ? self : this, function (ui) {
  "use strict";
  function render(state) {
    return '<section class="hero"><h2 class="vt">' + ui.icon("real") + "Real money</h2></section>" +
      ui.card(state, { names: ["real"], title: "Robinhood accounts", body: "<p>" + ui.none() + "</p>" });
  }
  return { name: "real", hashes: ["real"], tab: "real", title: "Real money", render: render };
});
