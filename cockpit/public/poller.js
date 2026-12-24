/* Cockpit poller (spec 41, chunk 41.3, A8): how the page keeps each panel's data fresh. Logic only.
 *
 * No network, no clock, no timer of its own: fetch, now, setTimeout and clearTimeout are handed in (the page passes the
 * browser's; the tests pass fakes). No DOM, no dependency, no build step. One file that loads two ways, as core.js does:
 *   - in a browser as a classic script AFTER core.js (<script src="core.js"></script><script src="poller.js"></script>):
 *     one global, `CockpitPoller`, which reads `CockpitCore` for freshness();
 *   - in Node as a CommonJS module: module.exports is the same object (it requires ./core.js).
 *
 * WHAT IT DOES. One panel for each route of cockpit/src/routes.js. Each panel is read at its own interval (`pollSec`
 * of the route; the routes marked `live` use the live interval the page sets: 15, 30 or 60 s, default 30; a route with
 * pollSec 0 is read once on load, and again only when the page asks). Each panel keeps its LAST GOOD data, the time it
 * was fetched and its freshness. A failed read (network, HTTP error, unreadable body) or a read that never answers (a
 * timeout, default 20 s) leaves the old data in place, records the error and greys that panel only; the others go on.
 *
 * STALE WITHIN 60 SECONDS. A panel's freshness is worked out from the clock whenever it is read (`get`) and each panel
 * also holds two timers, one for the moment its data turns 60 s old and one for 5 min, which tell the page (onChange).
 * So a fetch that stops answering cannot keep a panel `live` past 60 s after its last good read, even though no read ever
 * finishes. A panel that was never read counts its age from `start()`.
 *
 * PAGING. /api/orders returns 500 orders and /api/fees 100 rows a page, oldest first (the Worker passes one page).
 * The poller walks forward with `after` (encodeURIComponent, Z time form) until a page is short, and keeps every row by
 * id. A round is all-or-nothing: if a page fails, the rows of that round are dropped and the old rows stay.
 *   orders: the next round starts just before the oldest order that is not yet final (an open order can still fill),
 *           else at the newest order's submitted_at; rows are replaced by id, so a fill or a cancel shows.
 *   fees:   the next round starts one day before the newest row's date (a day's fees can post late); rows are kept by id.
 *   A full page that does not move the cursor (a page of rows all at one time) ends the round with meta.truncated true.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("./core.js"));
  else root.CockpitPoller = factory(root.CockpitCore);
})(typeof self !== "undefined" ? self : this, function (core) {
  "use strict";

  // One entry for each route of cockpit/src/routes.js (a test checks names, paths and pollSec against it).
  // kind: json | jsonl (ledger lines) | orders | fees (paged). live: follows the page's live interval.
  var PANELS = [
    { name: "live", path: "/api/live", pollSec: 30, kind: "json", live: true },
    { name: "orders", path: "/api/orders", pollSec: 30, kind: "orders", live: true },
    { name: "fees", path: "/api/fees", pollSec: 300, kind: "fees" },
    { name: "account-history", path: "/api/account-history", pollSec: 300, kind: "json" },
    { name: "bars", path: "/api/bars", pollSec: 300, kind: "json", needsParams: true },
    { name: "bars-intraday", path: "/api/bars-intraday", pollSec: 300, kind: "json", needsParams: true },   // 5-minute bars of the symbols traded or held on a track's chart day (marks chunk)
    { name: "ledger-etf", path: "/api/ledger/etf", pollSec: 60, kind: "jsonl" },
    { name: "ledger-stock", path: "/api/ledger/stock", pollSec: 60, kind: "jsonl" },
    { name: "ledger-crypto", path: "/api/ledger/crypto", pollSec: 60, kind: "jsonl" },
    { name: "ledger-options", path: "/api/ledger/options", pollSec: 60, kind: "jsonl" },
    { name: "loop-decisions", path: "/api/loop-decisions", pollSec: 300, kind: "jsonl" },
    { name: "analytics-stock", path: "/api/analytics/stock", pollSec: 300, kind: "json" },     // the last ten day files of the stock session ("Passed over")
    { name: "analytics-crypto", path: "/api/analytics/crypto", pollSec: 300, kind: "json" },
    { name: "analytics-options", path: "/api/analytics/options", pollSec: 300, kind: "json" },   // the day files of the options pot (results/spreadtrade/analytics/)
    { name: "stop-flag", path: "/api/stop-flag", pollSec: 60, kind: "json" },
    { name: "real", path: "/api/real", pollSec: 0, kind: "json" },
    { name: "health", path: "/api/health", pollSec: 0, kind: "json" }
  ];
  var LIVE_CHOICES = [15, 30, 60];
  var PAGE = { orders: 500, fees: 100 };
  var FINAL = { filled: 1, canceled: 1, expired: 1, rejected: 1, replaced: 1 };   // an order in one of these states cannot change
  var DAY = 86400000;

  function iso(ms) { return new Date(ms).toISOString(); }
  function fail(kind, message, status) { return { kind: kind, message: String(message || kind), status: status === undefined ? null : status }; }

  /** deps: {fetch(url, {signal}?) -> Promise<{ok, status, text() | json()}>, now() -> epoch ms, setTimeout(fn, ms) -> handle,
   *  clearTimeout(handle), AbortController? (used to cancel a timed-out read), panels? (default PANELS), liveSec (15|30|60,
   *  default 30), timeoutMs (default 20000), pageSize? ({orders, fees}), onChange?(name, view)}. */
  function createPoller(deps) {
    deps = deps || {};
    ["fetch", "now", "setTimeout", "clearTimeout"].forEach(function (k) { if (typeof deps[k] !== "function") throw new Error("createPoller: deps." + k + " is required"); });
    var liveSec = deps.liveSec === undefined ? 30 : deps.liveSec;
    if (LIVE_CHOICES.indexOf(liveSec) < 0) throw new Error("createPoller: liveSec must be one of " + LIVE_CHOICES.join(", "));
    var timeoutMs = deps.timeoutMs === undefined ? 20000 : deps.timeoutMs;
    var pageSize = { orders: (deps.pageSize && deps.pageSize.orders) || PAGE.orders, fees: (deps.pageSize && deps.pageSize.fees) || PAGE.fees };
    var defs = deps.panels || PANELS;
    var listeners = deps.onChange ? [deps.onChange] : [];
    var startedAt = null, running = false, panels = {}, order = [];

    defs.forEach(function (d) {
      panels[d.name] = { def: d, data: null, meta: {}, fetchedAt: null, error: null, attemptAt: null, finishedAt: null, inFlight: false,
                         runToken: 0, timer: null, ageTimers: [], params: null, again: false, cursor: null, store: null };
      order.push(d.name);
    });

    function intervalSec(p) { return p.def.live ? liveSec : p.def.pollSec; }
    function ref(p) { return p.fetchedAt !== null ? p.fetchedAt : startedAt; }
    // While the 30-second reads (live, orders) answer, a panel read every 5 minutes is not old between its reads. Once one
    // of them fails, the Worker or the broker may be down for all: every panel is aged by the spec's 60 s and 5 min (A8).
    // One other route failing greys only its own panel.
    function failing() { return order.some(function (n) { return panels[n].def.live && panels[n].error !== null; }); }
    function ageEvery(p) { return p.fetchedAt !== null && !failing() ? intervalSec(p) : 0; }

    function view(p) {
      var fr = startedAt === null && p.fetchedAt === null ? "dead" : core.freshness(deps.now(), ref(p), ageEvery(p));
      return { name: p.def.name, path: p.def.path, kind: p.def.kind, data: p.data, hasData: p.fetchedAt !== null, meta: p.meta, fetchedAt: p.fetchedAt,
               fetchedAtIso: p.fetchedAt === null ? null : iso(p.fetchedAt), freshness: fr, grey: fr !== "live" || p.error !== null, error: p.error,
               attemptAt: p.attemptAt, inFlight: p.inFlight, intervalSec: intervalSec(p), waiting: !!p.def.needsParams && p.params === null };
    }
    function emit(p) {
      var v = view(p);
      listeners.slice().forEach(function (fn) { try { fn(p.def.name, v); } catch (e) { /* a listener's failure must not stop the poller */ } });
    }
    function clearAge(p) { p.ageTimers.forEach(function (h) { deps.clearTimeout(h); }); p.ageTimers = []; }
    // Tell the page when this panel's data turns stale and dead (core.freshLimits), whether or not any read finishes.
    function armAge(p) {
      clearAge(p);
      var base = ref(p), L = core.freshLimits(ageEvery(p));
      [L.liveUnder, L.deadFrom].forEach(function (sec) {
        var wait = Math.max(0, base + sec * 1000 - deps.now());
        p.ageTimers.push(deps.setTimeout(function () { if (running) emit(p); }, wait));
      });
    }

    // ---- one read, with a deadline over the whole of it (answer and body) ----
    function request(url) {
      return new Promise(function (resolve) {
        var done = false, ctl = null, timer;
        function finish(r) { if (done) return; done = true; deps.clearTimeout(timer); resolve(r); }
        if (typeof deps.AbortController === "function") { try { ctl = new deps.AbortController(); } catch (e) { ctl = null; } }
        timer = deps.setTimeout(function () {
          if (done) return;
          if (ctl) { try { ctl.abort(); } catch (e) { /* ignore */ } }
          finish({ err: fail("timeout", "no answer in " + Math.round(timeoutMs / 1000) + " s") });
        }, timeoutMs);
        var pr;
        try { pr = Promise.resolve(deps.fetch(url, ctl ? { signal: ctl.signal } : {})); } catch (e) { finish({ err: fail("network", e && e.message) }); return; }
        pr.then(function (res) {
          if (!res) return finish({ err: fail("network", "no response") });
          var body = typeof res.text === "function" ? res.text() : typeof res.json === "function" ? res.json().then(function (j) { return JSON.stringify(j); }) : "";
          return Promise.resolve(body).then(function (text) {
            if (!res.ok) {
              var msg = "HTTP " + res.status;
              try { var j = JSON.parse(text); if (j && j.error) msg += ": " + j.error + (j.upstream ? " (" + j.upstream + ")" : ""); } catch (e) { /* not JSON */ }
              return finish({ err: fail("http", msg, res.status) });
            }
            finish({ text: String(text) });
          });
        }).then(null, function (e) { finish({ err: fail("network", e && e.message) }); });
      });
    }
    function getJson(url) {
      return request(url).then(function (r) {
        if (r.err) return r;
        try { return { value: JSON.parse(r.text) }; } catch (e) { return { err: fail("parse", "the answer is not JSON") }; }
      });
    }
    function urlFor(p, query) {
      var q = query || (p.def.needsParams && p.params ? Object.keys(p.params).map(function (k) { return k + "=" + encodeURIComponent(p.params[k]); }).join("&") : "");
      return p.def.path + (q ? "?" + q : "");
    }

    // ---- the three ways to read ----
    function readJson(p) { return getJson(urlFor(p)).then(function (r) { return r.err ? r : { data: r.value, meta: {} }; }); }

    function readLines(p) {
      return request(urlFor(p)).then(function (r) {
        if (r.err) return r;
        var recs = [], lines = r.text.split("\n");
        for (var i = 0; i < lines.length; i++) {
          if (!lines[i].trim()) continue;
          try { recs.push(JSON.parse(lines[i])); } catch (e) { return { err: fail("parse", "line " + (i + 1) + " is not JSON") }; }
        }
        var last = recs.length ? recs[recs.length - 1] : null;
        return { data: recs, meta: { lines: recs.length, lastRecordAt: last && last.ts_utc ? last.ts_utc : null } };
      });
    }

    function stampOf(kind, row) {
      if (kind === "orders") return row.submitted_at || row.created_at || null;
      return row.created_at || row.transaction_time || (row.date ? row.date + "T00:00:00Z" : null);
    }
    function orderOpen(o) {
      if (!o.status || !FINAL[o.status]) return true;
      return (o.legs || []).some(function (l) { return !l.status || !FINAL[l.status]; });
    }
    // Where the next round starts, from the rows kept (see PAGING in the header).
    function nextCursor(kind, rows) {
      if (!rows.length) return null;
      if (kind === "orders") {
        for (var i = 0; i < rows.length; i++) {
          if (orderOpen(rows[i])) { var t = Date.parse(stampOf(kind, rows[i])); if (t === t) return iso(t - 1); }
        }
        return stampOf(kind, rows[rows.length - 1]);
      }
      var t2 = Date.parse(stampOf(kind, rows[rows.length - 1]));
      return t2 === t2 ? iso(Math.floor(t2 / DAY) * DAY - DAY).replace(/\.000Z$/, "Z") : null;
    }
    function readPaged(p) {
      var kind = p.def.kind, size = pageSize[kind], store = new Map(p.store || []), cursor = p.cursor, truncated = false, rounds = 0;
      function step() {
        var url = p.def.path + (cursor ? "?after=" + encodeURIComponent(cursor) : "");
        return getJson(url).then(function (r) {
          if (r.err) return r;
          if (!Array.isArray(r.value)) return { err: fail("parse", "the answer is not a list") };
          rounds++;
          r.value.forEach(function (row) { if (row && row.id !== undefined) store.set(row.id, row); });
          if (r.value.length < size) return null;
          var next = kind === "orders" ? stampOf(kind, r.value[r.value.length - 1]) : nextCursor(kind, r.value);
          if (!next || next === cursor || rounds > 1000) { truncated = true; return null; }
          cursor = next;
          return step();
        });
      }
      return step().then(function (err) {
        if (err) return err;
        var rows = Array.from(store.values());
        return { data: rows, meta: { rows: rows.length, pages: rounds, truncated: truncated }, store: store, cursor: nextCursor(kind, rows) };
      });
    }

    // ---- scheduling ----
    function arm(p, ms) {
      if (p.timer !== null) deps.clearTimeout(p.timer);
      p.timer = null;
      if (!running || ms === null) return;
      p.timer = deps.setTimeout(function () { p.timer = null; run(p); }, ms);
    }
    function scheduleNext(p) {
      var sec = intervalSec(p);
      if (!sec || p.again) return arm(p, p.again ? 0 : null);
      arm(p, sec * 1000);
    }
    function run(p) {
      if (!running || p.inFlight) return;
      if (p.def.needsParams && p.params === null) { emit(p); return; }
      p.inFlight = true; p.again = false; p.attemptAt = deps.now();
      var token = ++p.runToken;
      emit(p);
      var job = p.def.kind === "orders" || p.def.kind === "fees" ? readPaged(p) : p.def.kind === "jsonl" ? readLines(p) : readJson(p);
      job.then(null, function (e) { return { err: fail("network", e && e.message) }; }).then(function (r) {
        if (!running || token !== p.runToken) return;
        p.inFlight = false; p.finishedAt = deps.now();
        var wasFailing = failing();
        if (r.err) { p.error = { kind: r.err.kind, message: r.err.message, status: r.err.status, at: p.finishedAt }; }
        else {
          p.data = r.data; p.meta = r.meta; p.error = null; p.fetchedAt = p.finishedAt;
          if (r.store) { p.store = r.store; p.cursor = r.cursor; }
          armAge(p);
        }
        if (failing() !== wasFailing) order.forEach(function (n) { if (n !== p.def.name) { armAge(panels[n]); emit(panels[n]); } });
        if (r.err) armAge(p);
        emit(p);
        scheduleNext(p);
      });
    }

    return {
      /** Start reading every panel now, then each at its own interval. */
      start: function () {
        if (running) return;
        running = true; startedAt = deps.now();
        order.forEach(function (n) { armAge(panels[n]); run(panels[n]); });
      },
      /** Stop: no timer is left and a read still out is ignored when it ends. */
      stop: function () {
        running = false;
        order.forEach(function (n) { var p = panels[n]; if (p.timer !== null) deps.clearTimeout(p.timer); p.timer = null; clearAge(p); p.runToken++; p.inFlight = false; });
      },
      /** The page's live interval: 15, 30 or 60 s. Moves the next read of each live panel to the new interval. */
      setLiveSec: function (sec) {
        if (LIVE_CHOICES.indexOf(sec) < 0) throw new Error("liveSec must be one of " + LIVE_CHOICES.join(", "));
        liveSec = sec;
        order.forEach(function (n) {
          var p = panels[n];
          if (p.def.live && running && !p.inFlight && p.finishedAt !== null) arm(p, Math.max(0, p.finishedAt + sec * 1000 - deps.now()));
        });
      },
      getLiveSec: function () { return liveSec; },
      /** Query for a panel that needs one: setParams('bars', {symbols: 'SPY,QQQ,BTC/USD', from: '2026-12-10'}). Read now when it changed. */
      setParams: function (name, params) {
        var p = panels[name];
        if (!p) throw new Error("no panel " + name);
        var same = p.params !== null && JSON.stringify(p.params) === JSON.stringify(params);
        p.params = Object.assign({}, params);
        if (same || !running) return;
        if (p.inFlight) p.again = true; else run(p);
      },
      /** Read one panel again now (ignored while it is being read). */
      refresh: function (name) { var p = panels[name]; if (!p) throw new Error("no panel " + name); if (p.timer !== null) { deps.clearTimeout(p.timer); p.timer = null; } run(p); },
      /** The panel's state now (see `view` above). */
      get: function (name) { var p = panels[name]; if (!p) throw new Error("no panel " + name); return view(p); },
      all: function () { var o = {}; order.forEach(function (n) { o[n] = view(panels[n]); }); return o; },
      names: function () { return order.slice(); },
      subscribe: function (fn) { listeners.push(fn); return function () { listeners = listeners.filter(function (x) { return x !== fn; }); }; }
    };
  }

  return { createPoller: createPoller, PANELS: PANELS, LIVE_CHOICES: LIVE_CHOICES, PAGE: PAGE };
});
