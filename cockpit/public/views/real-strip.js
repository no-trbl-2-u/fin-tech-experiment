/* The real-money strip on #overview (chunk 41.9, A18): each Robinhood account's last copied total with the copy's age,
 * the stale mark from 36 hours, or the honest empty or failed state. From state.real (CockpitCore.realView).
 * An account shows only "····" and the last four digits it is given. A failed read greys the strip and names /api/real.
 * Pure: render(state, ctx) -> html string. Loads as a classic script (adds itself to CockpitViews) or a Node module.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("../ui.js"), function () { return require("./real.js"); });
  else { var v = factory(root.CockpitUI, function () { return root.CockpitViews.real; }); (root.CockpitViews = root.CockpitViews || {})[v.name] = v; }
})(typeof self !== "undefined" ? self : this, function (ui, realOf) {
  "use strict";
  var esc = ui.esc;

  function render(state) {
    var R = state.real, H = realOf().helpers, hours = R ? R.staleAfterHours : 36;
    var rows = R && !R.empty ? R.accounts.map(function (a) {
      return '<div class="row" data-account="' + esc(String(a.last4).replace(/\D/g, "").slice(-4)) + '" data-stale="' + (a.stale ? "1" : "0") + '"><a class="sub" href="#real">' + ui.icon("real") + esc(H.name(a)) + "</a>" +
        '<span class="num">' + esc(ui.money(a.total_value) === null ? ui.NONE : ui.money(a.total_value)) + '</span><span class="sub">copied ' + esc(H.ageText(a.ageHours)) + " ago</span>" + H.staleMark(a, hours) + "</div>";
    }).join("") : '<div class="row"><a class="sub" href="#real">' + ui.icon("real") + "Robinhood</a>" + ui.none() + "</div>";
    return ui.card(state, { names: ["real"], title: "Real money", label: "Real-money copy", cls: "realstrip", body: rows });
  }
  return { name: "real-strip", render: render };
});
