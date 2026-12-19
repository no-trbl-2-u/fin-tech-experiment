"""The weekly review's analytics blocks, worked from already-read records (plan 40, chunk 40.9, A13 to A15).

Pure code: it is handed parsed records (call lines, session traces, candidate and helper lines, a day's trade
analytics, stamps) and returns the blocks the weekly file holds under each track's `analytics` key. It reads no file,
writes no file, names no track's folder or pot and uses no network. Each track's own reader (scripts/weekly/
stock_track.py for the stock day trader) reads its folders and calls `build`; the shapes are engine.analytics_shapes.

The four blocks (each is an object, or null with a reason in `why`; a track with no such records yet gets all four null):

  agent         calls (count, failed, time by command, outcome words) from the call log, and the session trace's totals
                (tool calls and times, the model's waits, tokens by model, helpers, failed calls, compactions, time).
  decisions     candidates by outcome and by reason code, helper answers by verdict and whether the trader's own
                re-read agreed, and the passed-over candidates' what-if results, kept apart under `passed_over` and
                marked hypothetical.
  trades        the per-trade analytics: exits by kind, and for each of the excursions, delays, quote age and spread the
                mean, the largest and the count it rests on; the day's benchmark beside the pot's.
  what_changed  what differs between two stamped days: the skill's text, the config, the model; commits counted.

Hypothetical results (passed-over candidates) are never an input of any other figure here: `trades`, `agent` and the
pot's figures take nothing from them (tests/test_weekly_review.py pins it).

A figure with no source is null with a reason. Every average carries the count it rests on and `too_few`: true below
MIN_TRADES (30, the count ADR-0037 uses for paper fills; plan 40 open question 5).
"""
import statistics

from engine import analytics_shapes as shapes

MIN_TRADES = 30
TOO_FEW_LINE = "too few trades to say"
BLOCKS = ("agent", "decisions", "trades", "what_changed")
HYPOTHETICAL_LABEL = ("hypothetical: what the same entry, stop and target rule would have made; it is in no pot, "
                      "profit, trade count or average")


def small_sample():
    return {"min_trades": MIN_TRADES, "line": TOO_FEW_LINE,
            "rule": "An average resting on fewer than min_trades figures is marked too_few; ADR-0037's count for paper "
                    "fills (plan 40 open question 5)."}


def _r(x, n=6):
    return None if x is None else round(x, n)


def not_recorded(why):
    """The analytics of a track that writes no such records yet: all four blocks null, each with the reason."""
    return {"min_trades": MIN_TRADES, **{b: None for b in BLOCKS}, "why": {b: why for b in BLOCKS}, "sources": {}}


def _mean(vals, why):
    """{mean, max, count, too_few, why} of the numbers in vals."""
    vals = [v for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
    if not vals:
        return {"mean": None, "max": None, "count": 0, "too_few": True, "why": why}
    return {"mean": _r(sum(vals) / len(vals)), "max": _r(max(vals)), "count": len(vals),
            "too_few": len(vals) < MIN_TRADES, "why": None}


# ---- agent -------------------------------------------------------------------------------------------------------

def _calls(calls):
    rows = [c for day in calls.values() for c in day]
    if not rows:
        return None
    by = {}
    for c in rows:
        b = by.setdefault(c["command"], {"count": 0, "failed": 0, "total_ms": 0, "longest_ms": 0})
        b["count"] += 1
        b["failed"] += 1 if c["exit"] != 0 else 0
        b["total_ms"] += c["ms"]
        b["longest_ms"] = max(b["longest_ms"], c["ms"])
    outcomes = {}
    for c in rows:
        k = c["outcome"] or "none"
        outcomes[k] = outcomes.get(k, 0) + 1
    return {"count": len(rows), "failed": sum(v["failed"] for v in by.values()),
            "total_ms": sum(v["total_ms"] for v in by.values()), "days": len([d for d, v in calls.items() if v]),
            "by_command": dict(sorted(by.items())), "outcomes": dict(sorted(outcomes.items()))}


def _trace(traces):
    if not traces:
        return None
    ok = [t for t in traces.values() if t["status"] == "ok"]
    out = {"sessions": len(traces), "traced": len(ok), "no_record": len(traces) - len(ok),
           "no_record_reasons": sorted({t["reason"] for t in traces.values() if t["status"] != "ok"})}
    if not ok:
        return {**out, "tool_calls": None, "why": "every trace of the week is no_record"}
    calls, times, tokens, helpers = {}, {}, {}, {}
    for t in ok:
        for k, n in t["tool_calls"].items():
            calls[k] = calls.get(k, 0) + n
        for k, v in t["tool_times"].items():
            b = times.setdefault(k, {"count": 0, "total_seconds": 0.0, "longest_seconds": 0.0})
            b["count"] += v["count"]
            b["total_seconds"] += v["total_seconds"]
            b["longest_seconds"] = max(b["longest_seconds"], v["longest_seconds"])
        for m, v in t["tokens"].items():
            b = tokens.setdefault(m, {"in": 0, "out": 0, "cache_read": 0, "cache_written": 0})
            for f in b:
                b[f] += v[f]
        for h in t["helpers"]:
            b = helpers.setdefault(h["model"], {"count": 0, "in": 0, "out": 0})
            b["count"] += 1
            b["in"] += h["in"]
            b["out"] += h["out"]
    waits = [t["model_wait"] for t in ok if t["model_wait"]]
    idle = [t["longest_idle_seconds"] for t in ok if t["longest_idle_seconds"] is not None]
    wall = [t["wall_seconds"] for t in ok if t["wall_seconds"] is not None]
    tot = {f: sum(v[f] for v in tokens.values()) for f in ("in", "out", "cache_read", "cache_written")}
    return {**out,
            "tool_calls": dict(sorted(calls.items())), "tool_calls_total": sum(calls.values()),
            "tool_times": {k: {f: (_r(x, 3) if isinstance(x, float) else x) for f, x in v.items()}
                           for k, v in sorted(times.items())},
            "model_wait": ({"count": sum(w["count"] for w in waits),
                            "longest_seconds": _r(max(w["longest_seconds"] for w in waits), 3),
                            "median_of_day_medians_seconds": _r(statistics.median(w["median_seconds"] for w in waits), 3)}
                           if waits else None),
            "longest_idle_seconds": _r(max(idle), 3) if idle else None,
            "wall_seconds": _r(sum(wall), 3) if wall else None,
            "tokens": {m: v for m, v in sorted(tokens.items())}, "tokens_total": tot,
            "helpers": {"count": sum(v["count"] for v in helpers.values()), "by_model": dict(sorted(helpers.items()))},
            "failed_calls": sum(t["failed_calls"] for t in ok), "compactions": sum(t["compactions"] for t in ok),
            "note": "Tokens by model, not dollars (plan 40 open question 4). The median is the median of the days' medians."}


def agent_block(calls, traces, why_calls, why_trace):
    c, t = _calls(calls), _trace(traces)
    why = {k: w for k, w, v in (("calls", why_calls, c), ("trace", why_trace, t)) if v is None}
    if c is None and t is None:
        return None, "; ".join(f"{k}: {w}" for k, w in why.items())
    return {"calls": c, "trace": t, "why": why}, None


# ---- decisions ---------------------------------------------------------------------------------------------------

def _passed_over(po, why):
    if not po:
        return None, why
    rows = [p for p in po if isinstance(p, dict) and p.get("hypothetical") is True and isinstance(p.get("symbol"), str)]
    kinds = {}
    for p in rows:
        k = p.get("exit_kind") if isinstance(p.get("exit_kind"), str) else "unknown"
        kinds[k] = kinds.get(k, 0) + 1
    rs = [p["result_r"] for p in rows if isinstance(p.get("result_r"), (int, float))
          and not isinstance(p.get("result_r"), bool)]
    return {"hypothetical": True, "label": HYPOTHETICAL_LABEL, "count": len(rows), "unreadable": len(po) - len(rows),
            "by_exit_kind": dict(sorted(kinds.items())),
            "mean_result_r": _mean(rs, "no passed-over candidate with a result in R"),
            "symbols": sorted({p["symbol"] for p in rows})}, None


def decisions_block(candidates, helpers, passed_over, why_cand, why_po):
    rows = [c for day in candidates.values() for c in day]
    hrows = [h for day in helpers.values() for h in day]
    po, po_why = _passed_over(passed_over, why_po)
    if not rows and not hrows and po is None:
        return None, f"candidates: {why_cand}; passed_over: {po_why}"
    skipped, refused = {}, {}
    for c in rows:
        if c["outcome"] == "skipped":
            skipped[c["reason"]] = skipped.get(c["reason"], 0) + 1
        elif c["outcome"] == "refused":
            refused[c["refusal_code"]] = refused.get(c["refusal_code"], 0) + 1
    out = {"candidates": ({"seen": len(rows), "symbols": len({c["symbol"] for c in rows}),
                           "taken": sum(1 for c in rows if c["outcome"] == "taken"),
                           "skipped": sum(skipped.values()), "refused": sum(refused.values()),
                           "skipped_by_reason": dict(sorted(skipped.items())),
                           "refused_by_code": dict(sorted(refused.items())),
                           "days": len([d for d, v in candidates.items() if v])} if rows else None),
           "candidates_why": None if rows else why_cand}
    verdicts = {}
    for h in hrows:
        verdicts[h["verdict"]] = verdicts.get(h["verdict"], 0) + 1
    out["helpers"] = ({"answers": len(hrows), "by_verdict": dict(sorted(verdicts.items())),
                       "reread_agreed": sum(1 for h in hrows if h["reread_agreed"] is True),
                       "reread_disagreed": sum(1 for h in hrows if h["reread_agreed"] is False),
                       "reread_unknown": sum(1 for h in hrows if h["reread_agreed"] is None),
                       "seconds_total": _r(sum(h["seconds"] for h in hrows), 3),
                       "seconds_longest": _r(max(h["seconds"] for h in hrows), 3)} if hrows else None)
    out["passed_over"] = po
    out["passed_over_why"] = po_why
    return out, None


# ---- trades ------------------------------------------------------------------------------------------------------

FIGURES = (("mfe_r", "Furthest for, in R"), ("mae_r", "Furthest against, in R"), ("seconds_in_trade", "Seconds in trade"),
           ("quote_age_seconds", "Quote age, seconds"), ("decision_to_order_seconds", "Decision to order, seconds"),
           ("order_to_fill_seconds", "Order to fill, seconds"), ("spread_at_entry", "Spread at entry"))


def trades_block(trades, days, why):
    if not trades and not days:
        return None, why
    kinds = {k: 0 for k in shapes.EXIT_KINDS + ("open",)}
    for t in trades:
        kinds[t["exit_kind"]] += 1
    closed = len(trades) - kinds["open"]
    figs = {k: {"label": lab, **_mean([t[k] for t in trades], f"no trade with {k} on record")} for k, lab in FIGURES}
    return {"count": len(trades), "closed": closed, "too_few": closed < MIN_TRADES, "exit_kinds": kinds,
            "figures": figs,
            "days": [{k: d[k] for k in ("date", "benchmark_symbol", "benchmark_return_pct", "pot_return_pct", "trades")}
                     for d in sorted(days, key=lambda d: d["date"])],
            "note": "Each figure is the mean over the trades that have it; max is the largest; count is what the "
                    "mean rests on. The day's benchmark and the pot's own figure sit side by side, not like for like."}, None


# ---- what changed ------------------------------------------------------------------------------------------------

UNKNOWN_MODEL = "unknown"
FROM_TRACE = "model from the trace"


def model_from_trace(trace):
    """The model with the most output tokens in a day's session trace, or None when the trace has none to count (not
    recorded, no tokens, or none above zero). A tie goes to the name that sorts first, so a week reads the same twice."""
    if not isinstance(trace, dict) or trace.get("status") != "ok" or not isinstance(trace.get("tokens"), dict):
        return None
    best = [(-v["out"], k) for k, v in trace["tokens"].items() if isinstance(v, dict) and v.get("out", 0) > 0]
    return min(best)[1] if best else None


def what_changed_block(stamps, why, traces=None):
    """What differs between stamped days. A stamp whose model is "unknown" or missing takes, for the comparison and the
    list of models, the model with the most output tokens in the same day's trace (`traces` is {date: trace}); those days
    are listed under `model_from_trace` and the note says so. A day with no usable trace keeps "unknown"."""
    if not stamps:
        return None, why
    dates = sorted(stamps)
    model, inferred = {}, []
    for d in dates:
        m = stamps[d].get("model")
        if m in (None, "", UNKNOWN_MODEL):
            t = model_from_trace((traces or {}).get(d))
            if t is not None:
                m = t
                inferred += [d]
        model[d] = m or UNKNOWN_MODEL
    changes = []
    for a, b in zip(dates, dates[1:]):
        x, y = stamps[a], stamps[b]
        for field, label in (("skill_sha256", "skill"), ("config_sha256", "config"), ("model", "model"),
                             ("task", "task")):
            before, after = (model[a], model[b]) if field == "model" else (x[field], y[field])
            if before != after:
                ch = {"from_date": a, "to_date": b, "what": label}
                if label in ("model", "task"):
                    ch["before"], ch["after"] = before, after
                if label == "model" and (a in inferred or b in inferred):
                    ch["model_from_trace"] = [d for d in (a, b) if d in inferred]
                changes += [ch]
        if x["commit"] != y["commit"]:
            changes += [{"from_date": a, "to_date": b, "what": "commit"}]
    note = ("Compares each stamped day with the stamped day before it inside the week. A hash is not copied "
            "here: the line says that the skill's text or the config differs, not what it was."
            if len(dates) > 1 else "Only one stamped day in the week, so nothing to compare.")
    if inferred:
        note += (f" {FROM_TRACE.capitalize()}: the stamp of {', '.join(inferred)} names no model, so the one with the most "
                 "output tokens in that day's trace is used.")
    return {"days_stamped": len(dates), "dates": dates, "changes": changes,
            "skill_changes": sum(1 for c in changes if c["what"] == "skill"),
            "config_changes": sum(1 for c in changes if c["what"] == "config"),
            "model_changes": sum(1 for c in changes if c["what"] == "model"),
            "commit_changes": sum(1 for c in changes if c["what"] == "commit"),
            "models": sorted(set(model.values())),
            "model_from_trace": inferred,
            "compared": len(dates) - 1, "note": note}, None


# ---- departures from the skill (plan 35, chunk 35.22; ADR-0062 item 6) -------------------------------------------------------

def departures_block(by_day, unreadable, why):
    """The week's departures: their count and their text, in day order. `by_day` is {date: [records]} from the day
    analytics files' `departures` key, each record already checked; None when no day file carried the key. It feeds no
    other block and no figure."""
    if by_day is None:
        return {"count": None, "days": 0, "unreadable": unreadable, "items": [], "why": why}
    items = [{"date": d, **rec} for d in sorted(by_day) for rec in by_day[d]]
    return {"count": len(items), "days": len([d for d in by_day if by_day[d]]), "unreadable": unreadable,
            "items": items, "why": None}


# ---- positions the session sold (plan 35, chunk 35.25; ADR-0062 item 3) -------------------------------------------------------

_SOLD_NUMS = ("realized_usd", "realized_r", "hypothetical_usd", "hypothetical_r")
_SOLD_FIELDS = ("symbol", "client_order_id", "quantity", "sell_time_utc", "sell_price", "stop", "target", "avg_entry",
                "hypothetical_exit_kind", "hypothetical_exit_price") + _SOLD_NUMS


def sold_row_ok(row):
    """True when a day file's `sold_early` row has the fields this block reads (numbers or null, hypothetical true)."""
    if not isinstance(row, dict) or row.get("hypothetical") is not True or not isinstance(row.get("symbol"), str):
        return False
    rep = row.get("replacement")
    if not isinstance(rep, dict):
        return False
    return all(row.get(k) is None or (isinstance(row[k], (int, float)) and not isinstance(row[k], bool))
               for k in _SOLD_NUMS) and all(rep.get(k) is None or (isinstance(rep[k], (int, float))
                                                                    and not isinstance(rep[k], bool))
                                            for k in ("result_usd", "result_r"))


def sold_early_block(by_day, unreadable, why):
    """The week's sells: their count, and the sum of the realized column, the sum of the hypothetical column (what
    holding to the flat-by time would have given; marked as such) and the sum of the replacement trades' results, in
    dollars and in R. A null figure is left out of its sum and counted. `by_day` is {date: [rows]} from the day files'
    `sold_early` key, rows already checked; None when no day file carried the key. It feeds no other block and no rule."""
    note = "The hypothetical column is what holding each sold position would have given; it is not a result, in no pot or R average."
    if by_day is None:
        return {"count": None, "days": 0, "unreadable": unreadable, "hypothetical": True, "items": [], "why": why,
                "note": note, **{k: None for k in ("realized_usd", "realized_r", "hypothetical_usd", "hypothetical_r",
                                                   "replacement_usd", "replacement_r")}}
    items = [{"date": d, **{k: row.get(k) for k in _SOLD_FIELDS}, "hypothetical": True,
              "replacement": {k: row["replacement"].get(k) for k in ("symbol", "result_usd", "result_r", "why")}}
             for d in sorted(by_day) for row in by_day[d]]

    def total(get, nd):
        v = [get(i) for i in items if get(i) is not None]
        return (round(sum(v), nd) if v else None), len(v)
    ru, n_real = total(lambda i: i["realized_usd"], 2)
    rr, _ = total(lambda i: i["realized_r"], 4)
    hu, n_hyp = total(lambda i: i["hypothetical_usd"], 2)
    hr, _ = total(lambda i: i["hypothetical_r"], 4)
    pu, n_rep = total(lambda i: i["replacement"]["result_usd"], 2)
    pr, _ = total(lambda i: i["replacement"]["result_r"], 4)
    return {"count": len(items), "days": len([d for d in by_day if by_day[d]]), "unreadable": unreadable,
            "hypothetical": True, "realized_usd": ru, "realized_r": rr, "hypothetical_usd": hu, "hypothetical_r": hr,
            "replacement_usd": pu, "replacement_r": pr, "n_realized": n_real, "n_hypothetical": n_hyp,
            "n_replacement": n_rep, "items": items, "why": None, "note": note}


# ---- the crypto estimates (37.15) ---------------------------------------------------------------------------------

def _num_or_none(x):
    return x is None or (isinstance(x, (int, float)) and not isinstance(x, bool))


def _count(x):
    return isinstance(x, int) and not isinstance(x, bool) and x >= 0


def estimates_ok(blk):
    """True when a day file's `estimates` block has the fields this block reads."""
    if not isinstance(blk, dict) or not isinstance(blk.get("recorded"), bool) or not isinstance(blk.get("held"), list):
        return False
    if not all(_count(blk.get(k)) for k in ("checks", "coins", "best_named")):
        return False
    return all(isinstance(h, dict) and isinstance(h.get("symbol"), str) and _num_or_none(h.get("result_usd"))
               and _num_or_none(h.get("result_r")) for h in blk["held"])


def estimates_block(by_day, unreadable, why):
    """The week's estimates, worked from the day files' `estimates` blocks alone (the raw lines are never read): the
    count of checks, the count of coins estimated (a coin counts once for each day), the count of checks that named a
    best other candidate, and the sums of each coin's last result in dollars and in R, each with the count it rests on.
    A null result is left out of its sum and counted. `by_day` is {date: block} of the blocks already checked; None when
    no day file carried the key. A week with no estimates file is null with a reason ("not recorded"), never zero.
    Record-only: it feeds no other block and no rule."""
    note = ("A record only: the session's own estimate on the latest trade price, after the sell fee. It feeds no rule "
            "and no limit, and the session acts on none of it.")
    nulls = {k: None for k in ("checks", "coins", "best_named", "sum_usd", "sum_r", "n_usd", "n_r")}
    if by_day is None:
        return {**nulls, "days": 0, "unreadable": unreadable, "record_only": True, "items": [], "why": why, "note": note}
    rec = {d: b for d, b in by_day.items() if b["recorded"]}
    if not rec:
        return {**nulls, "days": 0, "unreadable": unreadable, "record_only": True, "items": [], "note": note,
                "why": "not recorded: no day of the week has an estimates file"}
    items = [{"date": d, **{k: h.get(k) for k in ("symbol", "at_utc", "result_usd", "result_r", "unavailable")}}
             for d in sorted(rec) for h in rec[d]["held"]]

    def total(key, nd):
        v = [i[key] for i in items if i[key] is not None]
        return (round(sum(v), nd) if v else None), len(v)
    su, n_usd = total("result_usd", 2)
    sr, n_r = total("result_r", 4)
    return {"checks": sum(b["checks"] for b in rec.values()), "coins": sum(b["coins"] for b in rec.values()),
            "best_named": sum(b["best_named"] for b in rec.values()), "days": len(rec), "sum_usd": su, "n_usd": n_usd,
            "sum_r": sr, "n_r": n_r, "unreadable": unreadable, "record_only": True, "items": items, "why": None,
            "note": note}


# ---- the crypto shadow book (37.17) -------------------------------------------------------------------------------

SHADOW_NOTE = ("paper-on-paper: shadow fills at the last price with the taker fee, no spread or slippage; one day shows "
               "nothing about skill")


def shadow_ok(blk):
    """True when a day file's `shadow` block (not null) has the fields this block reads."""
    return (isinstance(blk, dict) and blk.get("recorded") is True and blk.get("hypothetical") is True
            and all(_num_or_none(blk.get(k)) for k in ("shadow_result_usd", "actual_result_usd", "difference_usd")))


def shadow_block(by_day, unreadable, why):
    """The week's shadow book, worked from the day files' `shadow` blocks alone: for each day with a shadow file the
    shadow result, the actual result and the difference (shadow less actual) in dollars, and the sums with the count each
    rests on. `by_day` is {date: block or None} of the blocks already checked (None for a day whose block is null); None
    when no day file carried the key. A week with no shadow file is null with a reason ("not recorded"), never zero.
    Hypothetical and record-only: it feeds no other block and no rule."""
    nulls = {k: None for k in ("sum_shadow_usd", "sum_actual_usd", "sum_difference_usd", "n_shadow", "n_actual", "n_difference")}
    base = {"hypothetical": True, "record_only": True, "unreadable": unreadable, "note": SHADOW_NOTE}
    if by_day is None:
        return {**nulls, **base, "days": 0, "items": [], "why": why}
    rec = {d: b for d, b in by_day.items() if b is not None}
    if not rec:
        return {**nulls, **base, "days": 0, "items": [], "why": "not recorded: no day of the week has a shadow file"}
    items = [{"date": d, **{k: rec[d].get(k) for k in ("shadow_result_usd", "actual_result_usd", "difference_usd")}}
             for d in sorted(rec)]

    def total(key):
        v = [i[key] for i in items if i[key] is not None]
        return (round(sum(v), 2) if v else None), len(v)
    ss, n_s = total("shadow_result_usd")
    sa, n_a = total("actual_result_usd")
    sd, n_d = total("difference_usd")
    return {"days": len(rec), "sum_shadow_usd": ss, "n_shadow": n_s, "sum_actual_usd": sa, "n_actual": n_a,
            "sum_difference_usd": sd, "n_difference": n_d, "items": items, "why": None, **base}


# ---- the whole ---------------------------------------------------------------------------------------------------

def build(read):
    """`read` is what a track's reader found: {calls, traces, candidates, helpers, trades, days, passed_over, stamps}
    (dicts by date, or lists, already checked against the shapes), `why` (the reason each kind has none) and `sources`
    (what was read: dates, unreadable counts, a digest). Returns the track's `analytics` object."""
    w = read["why"]
    blocks, whys = {}, {}
    for name, (blk, why) in (
            ("agent", agent_block(read["calls"], read["traces"], w["calls"], w["trace"])),
            ("decisions", decisions_block(read["candidates"], read["helpers"], read["passed_over"], w["candidates"],
                                          w["passed_over"])),
            ("trades", trades_block(read["trades"], read["days"], w["trades"])),
            ("what_changed", what_changed_block(read["stamps"], w["stamps"], read.get("traces")))):
        blocks[name] = blk
        if blk is None:
            whys[name] = why
    return {"min_trades": MIN_TRADES, **blocks, "why": whys, "sources": read["sources"]}
