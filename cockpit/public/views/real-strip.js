/* The real-money strip on #overview: for now the honest state of /api/real (no record; the route's own answer as a
 * failed read). Chunk 41.9 fills this file: the two Robinhood accounts' last copied value with the copy's time.
 * Pure: render(state, ctx) -> html string. Loads as a classic script (adds itself to CockpitViews) or a Node module.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("../ui.js"));
  else { var v = factory(root.CockpitUI); (root.CockpitViews = root.CockpitViews || {})[v.name] = v; }
})(typeof self !== "undefined" ? self : this, function (ui) {
  "use strict";
  function render(state) {
    return ui.card(state, { names: ["real"], title: "Real money", label: "Real-money copy", cls: "realstrip",
      body: '<div class="row"><a class="sub" href="#real">' + ui.icon("real") + "Robinhood</a>" + ui.none() + "</div>" });
  }
  return { name: "real-strip", render: render };
});
