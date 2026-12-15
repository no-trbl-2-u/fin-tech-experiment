/* View #architecture (spec 41, chunk 41.7, A16, and the step card, A?step): the three lanes from trigger to report, and
 * under them the card of the step that was picked. Everything on it comes from cockpit/public/architecture.json, which
 * page.js reads once as a static file into state.architecture (its own panel, state.panels.architecture). Nothing the
 * file holds is typed here: lane labels, the eight steps in order, which step is shared, each cell's title, text, facts,
 * picture and the files it names are all read from it. What is typed here is the page's own chrome (the legend, the
 * "n of 8" words, the axis of the 24-hour bar).
 *
 * THE PICK. state.archPick = {track, step} (keys) or null; page.js takes it from the hash `#architecture/<track>/<step>`
 * (the view's hash name stays `architecture`) and keeps it across polls. An unknown or missing pick falls back to the
 * first shared step on the first track. A cell and the earlier/later buttons are buttons with data-arch-pick="<track>/<step>"
 * (page.js sets the pick on click) and data-focus-key (page.js puts the focus back on it after a re-render).
 *
 * THE DOTS. One decorative dot per lane (aria-hidden, off under reduced motion). Their CSS animation would start over
 * on every poll re-render, so each carries a negative animation-delay worked out from state.now: a re-render lands on
 * the same phase and the dot does not jump.
 *
 * Pure: render(state, ctx) -> html string. Loads as a classic script (adds itself to CockpitViews) or a Node module.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("../ui.js"), require("../chart.js"));
  else { var v = factory(root.CockpitUI, root.CockpitChart); (root.CockpitViews = root.CockpitViews || {})[v.name] = v; }
})(typeof self !== "undefined" ? self : this, function (ui) {
  "use strict";
  var esc = ui.esc;
  var DOT_PERIOD_MS = 9000;
  var ARR = '<svg class="arr" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h15M13 6l6 6-6 6"/></svg>';
  var TICK = '<svg class="tkc" viewBox="0 0 24 24" aria-hidden="true"><path d="' + ui.ICON.ok + '"/></svg>';
  var PREV = "M15 6l-6 6 6 6";

  function arr(x) { return Array.isArray(x) ? x : []; }
  function str(x) { return x === null || x === undefined ? "" : String(x); }
  function isObj(x) { return x && typeof x === "object" && !Array.isArray(x); }

  /** Is the file in the shape the view draws? (tracks, then steps; a shared step has one cell, another one per track.) */
  function valid(d) {
    if (!isObj(d) || !arr(d.tracks).length || !arr(d.steps).length) return false;
    var keys = d.tracks.map(function (t) { return isObj(t) ? t.key : undefined; });
    if (keys.some(function (k) { return typeof k !== "string" || !k; })) return false;
    return d.steps.every(function (s) {
      if (!isObj(s) || typeof s.key !== "string" || !s.key) return false;
      if (s.shared) return isObj(s.cell);
      return isObj(s.cells) && keys.every(function (k) { return isObj(s.cells[k]); });
    });
  }

  /** The picked cell: {track (the lane the earlier/later buttons walk), si (step index)}. */
  function resolve(d, pick) {
    var tracks = d.tracks.map(function (t) { return t.key; });
    var si = -1, track = tracks[0];
    if (pick && tracks.indexOf(pick.track) >= 0) track = pick.track;
    if (pick) d.steps.forEach(function (s, i) { if (s.key === pick.step) si = i; });
    if (si < 0) { d.steps.some(function (s, i) { if (s.shared) { si = i; return true; } return false; }); if (si < 0) si = 0; }
    return { track: track, si: si };
  }
  function cellOf(d, p) { var s = d.steps[p.si]; return s.shared ? s.cell : s.cells[p.track]; }
  function trackLabel(d, key) { var r = key; d.tracks.forEach(function (t) { if (t.key === key) r = t.label || key; }); return r; }

  // ---------- the lanes ----------

  function lanes(state, d, p) {
    var h = '<div class="lanes" id="lanes">';
    d.steps.forEach(function (s, i) { h += '<div class="shead" style="--s:' + (i + 1) + '">' + esc(s.label) + "</div>"; });
    d.tracks.forEach(function (t, ti) {
      h += '<div class="lhead" style="--t:' + (ti + 1) + '">' + ui.icon(t.key, esc(t.key)) + esc(t.label) + "</div>";
      d.steps.forEach(function (s, si) {
        if (s.shared && ti > 0) return;   // a shared step is one cell, placed in the first lane's order and spanning all three
        var c = s.shared ? s.cell : s.cells[t.key], pressed = p.si === si && (s.shared || p.track === t.key);
        var pickTrack = s.shared ? p.track : t.key;
        h += '<button type="button" class="cell' + (s.shared ? " sh" : "") + '" data-arch-pick="' + esc(pickTrack + "/" + s.key) + '" data-focus-key="' + esc("arch-" + (s.shared ? "all" : t.key) + "-" + s.key) +
          '" data-step="' + esc(s.label) + '" aria-pressed="' + (pressed ? "true" : "false") + '" aria-label="' + esc((s.shared ? "All three" : t.label) + ", " + s.label + ": " + str(c.title)) + '" style="--t:' + (s.shared ? 1 : ti + 1) + ";--s:" + (si + 1) +
          ";--kc:" + (s.shared ? "var(--ink)" : "var(--" + esc(t.key) + ")") + '"><b>' + esc(c.title) + "</b></button>";
      });
    });
    // the dots: decoration only, one per lane
    d.tracks.forEach(function (t, ti) {
      var delay = -((Math.round(state.now) + ti * Math.round(DOT_PERIOD_MS / d.tracks.length)) % DOT_PERIOD_MS);
      h += '<div class="adots" aria-hidden="true" style="--t:' + (ti + 1) + ";--kc:var(--" + esc(t.key) + ");--ad:" + delay + 'ms"><i></i></div>';
    });
    return h + "</div>";
  }

  // ---------- the pictures ----------

  function hm(t) { var m = /^(\d{1,2}):(\d{2})$/.exec(str(t)); return m ? Number(m[1]) + Number(m[2]) / 60 : null; }
  function pct(h) { return Math.max(0, Math.min(24, h)) / 24 * 100; }

  function vClock(pd, track) {
    var wins = "", caps = "", marks = "", prev = null, raised = false;
    arr(pd.bands).forEach(function (b) {
      var a = hm(b.from), z = hm(b.to);
      if (a === null || z === null) return;
      var segs = z >= a ? [[a, z]] : [[a, 24], [0, z]];   // a band past midnight is drawn in two pieces
      segs.forEach(function (g) { wins += '<i class="win" style="left:' + pct(g[0]).toFixed(3) + "%;width:" + (pct(g[1]) - pct(g[0])).toFixed(3) + "%;background:var(--" + esc(track) + ')"></i>'; });
      caps += '<li><span class="num">' + esc(b.from) + " to " + esc(b.to) + " UTC</span> " + esc(b.label) + "</li>";
    });
    arr(pd.marks).forEach(function (m) {
      var at = hm(m.at);
      if (at === null) return;
      raised = prev !== null && at - prev < 4 && !raised;   // two labels close together: the second stands higher
      prev = at;
      marks += '<i class="tk' + (at < 6 ? " l" : at > 18 ? " r" : "") + (raised ? " hi" : "") + '" style="left:' + pct(at).toFixed(3) + '%"><span>' + esc(m.label) + " " + esc(m.at) + "</span></i>";
    });
    return '<div class="vclock"><div class="vb">' + wins + marks + '</div><div class="vax"><span>00</span><span>06</span><span>12</span><span>18</span><span>24 UTC</span></div>' +
      (caps ? '<ul class="vcap">' + caps + "</ul>" : "") + (pd.note ? '<p class="sub vnote">' + esc(pd.note) + "</p>" : "") + "</div>";
  }
  function vFlow(pd, track) {
    var ins = arr(pd.inputs).map(function (i) { return '<span class="chip">' + esc(i) + "</span>"; }).join("");
    var outs = arr(pd.outputs).map(function (o) { return '<b class="vbox" style="border-color:var(--' + esc(track) + ')">' + esc(o.title) + (o.sub ? "<small>" + esc(o.sub) + "</small>" : "") + "</b>"; }).join(ARR);
    return '<div class="vflow"><div class="vcol">' + ins + "</div>" + ARR + outs + "</div>";
  }
  function vFile(pd) {
    return '<div class="vfile"><span class="sub">' + esc(pd.name) + "</span>" + arr(pd.keys).map(function (k) { return "<code>" + esc(k) + "</code>"; }).join("") + "</div>";
  }
  function vGate(pd) {
    return '<div class="vflow"><span class="chip">order</span>' + ARR + '<div class="vchk">' + arr(pd.checks).map(function (c) { return "<span>" + TICK + esc(c) + "</span>"; }).join("") + "</div>" + ARR +
      '<div class="vcol">' + arr(pd.verdicts).map(function (x, i) { return '<span class="kd ' + (i === 0 ? "up" : "REFUSED") + '">' + esc(x) + "</span>"; }).join("") + "</div></div>";
  }
  function vLegs(pd) {
    var cls = { target: "tgt", entry: "entry", stop: "stop" };
    return '<div class="vlegs">' + arr(pd.legs).map(function (l) {
      var c = l.order === false ? "ghost" : cls[l.kind] || "entry";
      return '<div class="lg ' + c + '" data-order="' + (l.order === false ? "false" : "true") + '"><b>' + esc(l.label) + "</b><i></i><span></span>" + '<span class="sub">' + esc(l.note) + "</span></div>";
    }).join("") + "</div>";
  }
  function vPots(pd) {
    return '<div class="vpots">' + arr(pd.pots).map(function (p) {
      return '<div><i style="background:var(--' + esc(p.track) + ')"></i><b>' + esc(p.label) + "</b><code>" + esc(p.id_prefix) + "</code></div>";
    }).join("") + "</div>";
  }
  function vChain(pd, track) {
    return '<div class="vflow">' + arr(pd.blocks).map(function (b) {
      return '<div class="blk" style="border-color:var(--' + esc(track) + ')"><b>' + esc(b) + "</b>" + arr(pd.fields).map(function (f) { return "<code>" + esc(f) + "</code>"; }).join("") + "</div>";
    }).join(ARR) + "</div>";
  }
  var PICTURES = { clock: vClock, flow: vFlow, file: vFile, gate: vGate, legs: vLegs, pots: vPots, chain: vChain };
  function picture(c, track) {
    var f = PICTURES[c.picture];
    return f && isObj(c.picture_data) ? f(c.picture_data, track) : ui.none();
  }

  // ---------- the card of the picked step ----------

  function card(d, p) {
    var s = d.steps[p.si], c = cellOf(d, p), n = d.steps.length;
    var mark = s.shared ? ui.icon("tracks") : ui.icon(p.track, esc(p.track));
    var who = s.shared ? "All three" : trackLabel(d, p.track);
    var btn = function (i, label, key, path, ok) {
      return '<button type="button" class="wb tap" data-focus-key="arch-' + key + '" ' + (ok ? 'data-arch-pick="' + esc(p.track + "/" + d.steps[i].key) + '"' : "disabled") + ' aria-label="' + label +
        '"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="' + path + '"/></svg></button>';
    };
    var facts = arr(c.facts).map(function (f) { return '<div><span class="sub">' + esc(f.label) + "</span><b>" + esc(f.value) + "</b></div>"; }).join("");
    var files = arr(c.files).map(function (f) { return "<li><code>" + esc(f) + "</code></li>"; }).join("");
    return '<section class="card adet" id="adet" aria-live="polite" data-step="' + esc(s.key) + '" data-track="' + esc(s.shared ? "all" : p.track) + '">' +
      '<div class="ah"><span class="tname">' + mark + esc(who) + " · " + esc(s.label) + '</span><span class="sub astep">' + (p.si + 1) + " of " + n + "</span>" +
      btn(p.si - 1, "Earlier step", "earlier", PREV, p.si > 0) + btn(p.si + 1, "Later step", "later", ui.ICON.next, p.si < n - 1) + "</div>" +
      '<div class="ab"><div class="at"><b class="wt">' + esc(c.title) + "</b><p>" + esc(c.text) + '</p><div class="facts">' + facts + "</div>" +
      (files ? '<h3 class="eyebrow afh">Files</h3><ul class="afiles">' + files + "</ul>" : "") + '</div><div class="av" data-picture="' + esc(c.picture) + '">' + picture(c, s.shared ? "ink" : p.track) + "</div></div></section>";
  }

  function render(state) {
    var head = '<section class="hero"><h2 class="vt">' + ui.icon("architecture") + "How each track works</h2>" +
      '<div class="legend"><span><i class="sw"></i>same for all</span><span><i class="sw df"></i>different</span></div></section>';
    var d = state.architecture;
    if (!d || !valid(d)) {
      var why = d && !valid(d) ? '<p class="fail" role="status">The file <code>architecture.json</code> is not in the shape this page draws.</p>' : "";
      return head + ui.card(state, { names: ["architecture"], title: "Lanes", label: "architecture.json", cls: "archempty" + (d ? " is-grey" : ""), body: why + "<p>" + ui.none() + "</p>" });
    }
    var p = resolve(d, state.archPick);
    return head + ui.card(state, { names: ["architecture"], title: "Trigger to report", label: "architecture.json", cls: "archlanes",
      body: lanes(state, d, p) + '<p class="sub ahint">Tap any step.</p>' }) + card(d, p);
  }

  return { name: "architecture", hashes: ["architecture"], tab: "architecture", title: "Architecture", render: render, valid: valid, resolve: resolve };
});
