"""Trial registry (plan/18, chunk 18.1; ADR-0036): every evaluation of a rule, one JSON line each.

The registry is an append-only file, `log/trials.jsonl` beside the loop's `log/decisions.jsonl` on the
`paper-config` branch. This module is the only writer. It is given a file path; it never touches git.
Spec: docs/specs/loop-log.md, "Trial registry".

    {"recorded": "2026-12-07", "source": "grid", "run": "0014",
     "rule": {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15, "cost_multiplier": 1},
     "key": "QQQ hold + vol target 0.15", "window": {"start": "2016-01-04", "end": "2024-12-02"},
     "returns_sha256": "...", "returns": [["2016-01-08", -0.012], ...], "costs": {...},
     "gate": {"total_return": 2.2, ...}}

Contract:
- `append(path, lines)` checks each line, skips one whose `identity` is already in the file, and
  writes the rest, one UTF-8 line each. Nothing is ever deleted or rewritten.
- `identity(line)` is the evaluation: source, run, the full rule (cost dial included) and the window
  start. A forward test that grows a day is the same evaluation, so it is counted once.
- `counts(lines)` gives `n` (every line), `distinct` (by symbol, strategy and parameters, the cost
  dial left out: `key`) and `effective` (distinct rules clustered by the correlation of their return
  series, average linkage, cut at EFFECTIVE_CUT). A rule with no series is a cluster of its own.
- Fields are added, never renamed. A pruned candidate stays counted: lines are never removed.
"""
import hashlib
import json
import math
import os
import secrets
from datetime import date, datetime, timezone

from engine import holdout, loop_log, paper_rules

FIELDS = ("recorded", "source", "run", "rule", "key", "window", "returns_sha256", "returns", "costs", "gate")
SOURCES = ("grid", "backtest", "forward", "loop")
TUNING_SOURCES = ("grid", "backtest", "loop")     # lines that tune on history: never past the holdout edge
EFFECTIVE_CUT = 0.7          # two rules are one cluster when their average return correlation is at least this
MIN_OVERLAP = 20             # fewer common dates than this: the correlation is not known, read as unrelated
PLACES = 10
AI_KEY = "AI trader"         # the AI trader's entry of a forward file: one rule tried (ADR-0034)
DROP_FROM_KEY = ("cost_multiplier",)
# the defaults of paper_rules.TABLE, in data form (a test holds the two together)
DEFAULTS = {"trend": {"months": 10}, "trend_weekly": {"weeks": 40}, "tsmom": {"months": 12}}


class TrialsError(ValueError):
    """A bad registry line or file. The message starts with the field, or with `line N`."""


def _iso(v):
    try:
        return isinstance(v, str) and date.fromisoformat(v).isoformat() == v
    except ValueError:
        return False


def _canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _number(v):
    """Numbers as numbers: a float that is a whole number is the int (1.0 is 1); lists and objects inside out."""
    if isinstance(v, bool):
        return v
    if isinstance(v, float) and math.isfinite(v) and v == int(v):
        return int(v)
    if isinstance(v, list):
        return [_number(x) for x in v]
    if isinstance(v, dict):
        return {k: _number(x) for k, x in v.items()}
    return v


def canonical_rule(rule):
    """The rule in one form (24.22, D33): notes (`reason`, `set_on`, `set_by`) left out, numbers as numbers,
    a default spelled out (trend 10 months, momentum 12, weekly 40) and, for a strategy of the paper table,
    a paper key it does not read left out. Other keys (`out`, a limit dial, the cost dial) stay. `None` stays."""
    if not isinstance(rule, dict):
        return rule
    r = {k: _number(v) for k, v in rule.items() if k not in loop_log.RULE_META}
    strat = r.get("strategy")
    if isinstance(strat, str) and strat in paper_rules.TABLE:
        unread = set(loop_log.RULE_KEYS) - {"symbol", "strategy", "vol_target"} - set(paper_rules.TABLE[strat].keys)
        r = {k: v for k, v in r.items() if k not in unread}
        for k, v in DEFAULTS.get(strat, {}).items():
            r.setdefault(k, v)
    if isinstance(r.get("regimes"), list):           # paper_rules treats the order of regimes as free
        try:
            r["regimes"] = sorted(r["regimes"])
        except TypeError:
            pass
    return r


def _legacy_key(rule):
    """`distinct_key` as written before 24.22. `check` still accepts a stored key in this spelling."""
    if rule is None:
        return AI_KEY
    if not isinstance(rule, dict):
        raise TrialsError("rule: must be an object or null")
    rule = {k: v for k, v in rule.items() if k not in DROP_FROM_KEY}
    paper = {k: v for k, v in rule.items() if k in loop_log.RULE_KEYS}
    extra = {k: v for k, v in rule.items() if k not in loop_log.RULE_KEYS}
    try:
        base = loop_log.rule_key(paper)
    except loop_log.LoopLogError:
        base = _canon(paper)
    return base + "".join(f"; {k}={_canon(extra[k])}" for k in sorted(extra))


def _key_2422(rule):
    """`distinct_key` as chunk 24.22 wrote it for a crypto symbol: `loop_log.rule_key` refused the symbol then,
    so the key was the canonical JSON of the paper keys (20.9 made `rule_key` take it). Lines stored in this
    spelling stay in the append-only file; `check` accepts it and `counts` reads it as `distinct_key`."""
    if not isinstance(rule, dict):
        return None
    rule = {k: v for k, v in canonical_rule(rule).items() if k not in DROP_FROM_KEY}
    paper = {k: v for k, v in rule.items() if k in loop_log.RULE_KEYS}
    extra = {k: v for k, v in rule.items() if k not in loop_log.RULE_KEYS}
    return _canon(paper) + "".join(f"; {k}={_canon(extra[k])}" for k in sorted(extra))


def distinct_key(rule):
    """One string per rule as it trades: symbol, strategy and parameters; the cost dial left out.

    Paper-rule keys go through `engine.loop_log.rule_key`; a rule outside the paper table (a crypto
    symbol, `rotate`) is written from its canonical form, so a `reason`, key order, a default spelled
    out and number spelling make no difference. Any other key a grid combination holds (`out`, a limit
    dial) is added as `k=v`. `None` is the AI trader.
    """
    if rule is None:
        return AI_KEY
    if not isinstance(rule, dict):
        raise TrialsError("rule: must be an object or null")
    rule = {k: v for k, v in canonical_rule(rule).items() if k not in DROP_FROM_KEY}
    paper = {k: v for k, v in rule.items() if k in loop_log.RULE_KEYS}
    extra = {k: v for k, v in rule.items() if k not in loop_log.RULE_KEYS}
    try:
        base = loop_log.rule_key(paper)
    except loop_log.LoopLogError:
        base = _canon(paper)
    return base + "".join(f"; {k}={_canon(extra[k])}" for k in sorted(extra))


def series_hash(returns):
    """sha256 of a return series ([[date, return], ...]) as stored, or None for no series."""
    if returns is None:
        return None
    return hashlib.sha256(_canon(returns).encode("utf-8")).hexdigest()


def returns_from_curve(curve):
    """[[date, return], ...] from a curve of [date, equity] pairs: one return a point after the first."""
    out = []
    for (_, a), (d, b) in zip(curve, curve[1:]):
        out.append([str(d), round(b / a - 1, PLACES)])
    return out


def line(source, rule, window, run=None, returns=None, costs=None, gate=None, recorded=None):
    """A registry line, checked. `window` is (start, end) or {"start", "end"}; dates as ISO strings."""
    if isinstance(window, (tuple, list)):
        window = {"start": window[0], "end": window[1]}
    rec = {"recorded": recorded or date.today().isoformat(), "source": source, "run": run, "rule": rule,
           "key": distinct_key(rule), "window": window, "returns_sha256": series_hash(returns),
           "returns": returns, "costs": costs, "gate": gate}
    return check(rec)


def check(d):
    """Return `d` if it is a valid registry line; else raise TrialsError naming the field."""
    if not isinstance(d, dict):
        raise TrialsError("a registry line must be a JSON object")
    extra = sorted(set(d) - set(FIELDS), key=str)
    if extra:
        raise TrialsError(f"{extra[0]}: unknown field")
    for f in FIELDS:
        if f not in d:
            raise TrialsError(f"{f}: missing")
    if not _iso(d["recorded"]):
        raise TrialsError("recorded: must be a date as a string, YYYY-MM-DD")
    if d["source"] not in SOURCES:
        raise TrialsError(f"source: must be one of {list(SOURCES)}")
    if d["run"] is not None and (not isinstance(d["run"], str) or not d["run"]):
        raise TrialsError("run: must be a word or null")
    if d["key"] not in (distinct_key(d["rule"]), _legacy_key(d["rule"]), _key_2422(d["rule"])):  # an older line keeps its key
        raise TrialsError("key: is not the rule's key")
    w = d["window"]
    if not isinstance(w, dict) or set(w) != {"start", "end"} or not _iso(w["start"]) or not _iso(w["end"]) \
            or w["end"] < w["start"]:
        raise TrialsError("window: must be {start, end}, two dates, start first")
    r = d["returns"]
    if r is not None:
        if not isinstance(r, list):
            raise TrialsError("returns: must be a list of [date, return] pairs or null")
        prev = None
        for p in r:
            if not isinstance(p, list) or len(p) != 2 or not _iso(p[0]) or isinstance(p[1], bool) \
                    or not isinstance(p[1], (int, float)) or not math.isfinite(p[1]):
                raise TrialsError("returns: must be a list of [date, return] pairs or null")
            if prev is not None and p[0] <= prev:
                raise TrialsError("returns: dates must go forward")
            prev = p[0]
    if d["returns_sha256"] != series_hash(r):
        raise TrialsError("returns_sha256: is not the hash of returns")
    for f in ("costs", "gate"):
        if d[f] is not None and not isinstance(d[f], dict):
            raise TrialsError(f"{f}: must be an object or null")
    return d


def identity(d):
    """What makes two lines the same evaluation: source, run, the full rule (its canonical form: 1 and 1.0,
    a default spelled out and a `reason` make no difference) and the window start."""
    return _canon([d["source"], d["run"], canonical_rule(d["rule"]), d["window"]["start"]])


def read(path):
    """Every line, checked, oldest first. No file: []. A bad line raises TrialsError with its number."""
    if not os.path.exists(path):
        return []
    with open(path, "rb") as f:
        raw = f.read()
    parts = raw.split(b"\n")
    if parts[-1] == b"":
        parts.pop()
    elif parts != [b""]:
        raise TrialsError("the file's last line does not end in a newline; fix the file first")
    out = []
    for n, part in enumerate(parts, 1):
        try:
            out.append(check(json.loads(part.decode("utf-8"))))
        except (ValueError, UnicodeDecodeError) as e:
            raise TrialsError(f"line {n}: {e}") from None
    return out


def new_lines(existing, lines):
    """The lines of `lines` whose identity is in neither `existing` nor earlier in `lines`, checked."""
    seen = {identity(d) for d in existing}
    out = []
    for d in lines:
        check(d)
        k = identity(d)
        if k not in seen:
            seen.add(k)
            out.append(d)
    return out


def check_tuning_window(d):
    """Refuse a grid, backtest or loop line whose window ends after the last tuning day (2024-12-02, ADR-0019).
    A forward line is not tuning and may end any day. Applied on append only, never on read (D19)."""
    if d["source"] in TUNING_SOURCES and d["window"]["end"] > holdout.TUNING_END.isoformat():
        raise TrialsError(f"window: a {d['source']} line ends {d['window']['end']}, after the last tuning day "
                          f"{holdout.TUNING_END.isoformat()}; nothing written")


def lock_path(path):
    return os.fspath(path) + ".lock"


def _take_lock(path):
    """Make the registry's lock file by exclusive create. A lock already there is never waited on, never
    taken over and never removed: the error names it, says when it was made and that the owner may delete it
    if no writer is running."""
    lock = lock_path(path)
    try:
        fd = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    except FileExistsError:
        try:
            with open(lock, encoding="utf-8", errors="replace") as f:
                note = f.read().strip()[:200] or "empty"
        except OSError:
            note = "unreadable"
        raise TrialsError(f"lock: {lock} exists ({note}); another writer is running, or the lock is stale. "
                          f"Nothing written. If no writer is running, delete the lock file yourself") from None
    token = secrets.token_hex(8)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(f"pid {os.getpid()} at {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')} "
                    f"token {token}\n")
    except BaseException:
        try:
            os.unlink(lock)                          # no empty lock left to refuse every later append
        except FileNotFoundError:
            pass
        raise
    return lock, token


def _release_lock(lock, token):
    """Remove the lock only if it still holds this writer's token; a lock already gone is not an error."""
    try:
        with open(lock, encoding="utf-8", errors="replace") as f:
            mine = f.read().strip().endswith(f"token {token}")
        if mine:
            os.unlink(lock)
    except FileNotFoundError:
        pass


def append(path, lines):
    """Add each line not already in the file. Returns the lines written (possibly none).

    One writer at a time: the registry is read and appended while holding `<path>.lock` (24.24, D33)."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    lock, token = _take_lock(path)
    try:
        existing = read(path)
        fresh = new_lines(existing, lines)
        for d in fresh:                              # only a line that would be written: one already stored stays
            check_tuning_window(d)
        if not fresh:
            return []
        text = "".join(json.dumps(d, ensure_ascii=False, allow_nan=False) + "\n" for d in fresh)
        with open(path, "ab") as f:
            f.write(text.encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        return fresh
    finally:
        _release_lock(lock, token)


# ---------- counting ----------
def correlation(a, b):
    """Pearson correlation of two return series on their common dates; None under MIN_OVERLAP or no spread."""
    da = {d: v for d, v in a}
    pairs = [(da[d], v) for d, v in b if d in da]
    if len(pairs) < MIN_OVERLAP:
        return None
    xs, ys = [p[0] for p in pairs], [p[1] for p in pairs]
    mx, my = math.fsum(xs) / len(xs), math.fsum(ys) / len(ys)
    sxx = math.fsum((x - mx) ** 2 for x in xs)
    syy = math.fsum((y - my) ** 2 for y in ys)
    if sxx <= 0 or syy <= 0:
        return None
    return math.fsum((x - mx) * (y - my) for x, y in pairs) / math.sqrt(sxx * syy)


def clusters(series, cut=EFFECTIVE_CUT):
    """Average-linkage clusters of `series` (a list of return series or None), merged while the average
    correlation between two clusters is at least `cut`. An unknown correlation counts as 0. Returns a
    list of lists of indices."""
    n = len(series)
    corr = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            c = None if series[i] is None or series[j] is None else correlation(series[i], series[j])
            corr[i][j] = corr[j][i] = 0.0 if c is None else c
    groups = [[i] for i in range(n)]
    while len(groups) > 1:
        best, pair = None, None
        for x in range(len(groups)):
            for y in range(x + 1, len(groups)):
                avg = math.fsum(corr[i][j] for i in groups[x] for j in groups[y]) / (len(groups[x]) * len(groups[y]))
                if best is None or avg > best:
                    best, pair = avg, (x, y)
        if best < cut:
            break
        x, y = pair
        groups[x] = groups[x] + groups[y]
        del groups[y]
    return groups


def counts(lines, cut=EFFECTIVE_CUT):
    """{"n", "distinct", "effective", "cut"} of the registry's lines."""
    rep = {}                                     # key -> the longest return series any of its lines has
    for d in lines:
        r = d["returns"]
        k = d["key"]
        if k == _key_2422(d["rule"]):            # the 24.22 spelling of a crypto rule is today's key for it
            k = distinct_key(d["rule"])
        if k not in rep or (r is not None and (rep[k] is None or len(r) > len(rep[k]))):
            rep[k] = r
    keys = sorted(rep)
    eff = len(clusters([rep[k] for k in keys], cut)) if keys else 0
    return {"n": len(lines), "distinct": len(keys), "effective": eff, "cut": cut}


# ---------- feeds ----------
def _gate(m, fields):
    return {k: m[k] for k in fields if k in m}


GRID_GATE = ("total_return", "benchmark_total_return", "max_drawdown", "benchmark_max_drawdown", "dd_ratio",
             "gate_pass", "return_ok", "drawdown_ok")


def from_grid(doc, returns=None, recorded=None):
    """One line per result of a scripts/run_grid.py output. `returns[i]` is result i's return series, when
    the caller has it (the run's own curves); a stored file has none."""
    run = (doc.get("meta") or {}).get("experiment")
    out = []
    for i, r in enumerate(doc["results"]):
        m = r["metrics"]
        g = _gate(m, GRID_GATE)
        if "fragile" in r:
            g["fragile"] = r["fragile"]
        out.append(line("grid", dict(r["combo"]), (m["start"], m["end"]), run=run,
                        returns=None if returns is None else returns[i], costs=r.get("costs_used"), gate=g,
                        recorded=recorded))
    return out


def from_backtest(doc, recorded=None):
    """One line for a scripts/run_backtest.py output (results/NNNN-*.json)."""
    rule = {"symbol": doc["symbol"], "strategy": doc["strategy"]}
    for k in ("months", "weeks", "vol_target"):
        if doc.get(k) is not None:
            rule[k] = doc[k]
    m = doc.get("metrics") or {}
    strat = m.get("strategy", m) if isinstance(m, dict) else {}
    g = {k: v for k, v in strat.items() if isinstance(v, (int, float, bool))} if isinstance(strat, dict) else None
    return [line("backtest", rule, (doc["start"], doc["end"]), run=doc.get("experiment"), gate=g or None,
                 recorded=recorded)]


FORWARD_GATE = ("total_return", "max_drawdown", "benchmark_return", "benchmark_max_drawdown", "beats_return",
                "drawdown_ok", "fragile", "costs_assumed")      # costs_assumed: 20.9, a crypto entry only


def from_forward(doc, recorded=None):
    """One line per entry of a forward file's `results` (scripts/forward_sim.py), the AI trader's included.

    The window starts on the file's `forward_start`, so the same rule on a later day is the same evaluation
    and is not counted again; the series and gate numbers are those of the day it was first seen."""
    out = []
    for r in doc.get("results") or []:
        curve = r.get("curve") or []
        if not curve:
            continue
        rule = None if r.get("kind") == "ai_trader" else dict(r["rule"])
        rets = returns_from_curve(curve)
        out.append(line("forward", rule, (doc["forward_start"], curve[-1][0]), returns=rets or None,
                        costs=doc.get("costs_used"), gate=_gate(r, FORWARD_GATE), recorded=recorded))
    return out


def from_results_dir(folder, recorded=None):
    """Lines for every stored result file in `folder`: grid-NNNN.json and NNNN-*.json (not ledgers,
    not analyses). Stored files keep no curves, so these lines have no series."""
    out = []
    if not os.path.isdir(folder):
        return out
    for name in sorted(os.listdir(folder)):
        p = os.path.join(folder, name)
        if not name.endswith(".json") or not os.path.isfile(p):
            continue
        if name.startswith("grid-"):
            with open(p, encoding="utf-8") as f:
                out += from_grid(json.load(f), recorded=recorded)
        elif name[:4].isdigit() and name[4:5] == "-":
            with open(p, encoding="utf-8") as f:
                out += from_backtest(json.load(f), recorded=recorded)
    return out
