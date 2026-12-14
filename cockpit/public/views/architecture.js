/* View #architecture: the design's empty state for now. Chunk 41.7 fills this file (A16: the three lanes from
 * cockpit/public/architecture.json), then the step card chunk adds the card under the lanes. The view may fetch
 * nothing itself: a static file it needs is read by page.js only if that chunk adds it there.
 * Pure: render(state, ctx) -> html string. Loads as a classic script (adds itself to CockpitViews) or a Node module.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("../ui.js"), require("../chart.js"));
  else { var v = factory(root.CockpitUI, root.CockpitChart); (root.CockpitViews = root.CockpitViews || {})[v.name] = v; }
})(typeof self !== "undefined" ? self : this, function (ui) {
  "use strict";
  function render() {
    return '<section class="hero"><h2 class="vt">' + ui.icon("architecture") + "How each track works</h2></section>" +
      '<section class="card"><p>' + ui.none() + "</p></section>";
  }
  return { name: "architecture", hashes: ["architecture"], tab: "architecture", title: "Architecture", render: render };
});
