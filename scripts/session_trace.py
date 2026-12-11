"""The session trace, built from a session's own transcript file (plan spec 40, chunk 40.3, A4 to A6).

  python3 scripts/session_trace.py                       # trace of the running session, printed as JSON
  python3 scripts/session_trace.py --out trace/2026-12-11.json
  python3 scripts/session_trace.py --transcript FILE     # a named transcript
  python3 scripts/session_trace.py --probe               # can this session find and read its own transcript?

A Claude Code session writes a JSONL transcript under <projects dir>/<project folder>/<session id>.jsonl. This script
reads it and keeps COUNTS AND TIMES ONLY, in the shape `engine.analytics_shapes` calls "trace": tool calls by tool name,
for each tool the count, total and longest seconds from call to result, the model's wait between a result and its next
message, the longest idle gap, tokens by model, helpers (the session's sub-agent files: model and tokens), failed tool
calls, context compactions, wall time. It never copies a message, a tool input, a tool output, a file's content or a
path into the record or onto the screen: the only strings that reach the output are tool names, model ids and fixed
reason words.

How each figure is read (the transcript's shape is not a promise from its maker; a line that does not fit is skipped):

  tool calls / failed   a `tool_use` block in an assistant line counts one call for its `name`; a `tool_result` block
                        with `is_error` true counts one failed call.
  tool_times            seconds from the line holding the call to the line holding its result (matched by id); a call
                        with no result adds to the count of calls but not to the times.
  model_wait            for each new assistant message that follows at least one result: seconds from the last result
                        line to that message's first line. Count, median and longest.
  longest_idle_seconds  the longest gap between two consecutive timestamped conversation lines (assistant, user, system
                        or attachment lines, not side-chain lines).
  wall_seconds          last such timestamp minus first.
  tokens                one assistant message can be written on several lines with the same message id and the same
                        usage; each id counts once (the largest value of each field). Summed by model: in is
                        `input_tokens` alone, cache_read and cache_written are the two cache fields.
  helpers               one entry for each `*.jsonl` file in <transcript name>/subagents/ beside the transcript: the
                        model of its first assistant message and its tokens (in, out; cache tokens are left out).
                        The main figures never include helper tokens.
  compactions           system lines whose subtype is `compact_boundary`.

A transcript it cannot find, read or parse gives status `no_record` with a reason and exit code 0: a missing record never
stops a session. `--out` writes the record (sorted keys, one line, newline); a write that fails is said on stderr and
still exits 0. Same transcript and same --now give the same bytes. No network, no git, nothing is read but the
transcript, its sub-agent files and the environment.

The probe (A6) reports, as JSON with no message text: how the transcript was found (`--transcript`, the session id from
--session-id or CLAUDE_CODE_SESSION_ID, or the newest file of this folder's project), whether it was found and could be
read, its size and counts of lines, assistant messages and timestamped lines, the age of its newest line against
--now (default: the clock), whether it looks live (newest line under 600 seconds old), how many other transcripts in
that project folder are that fresh (more than none means the newest-file method could pick the wrong one), the number
of sub-agent files, and whether a trace of it would be status ok.
"""
import argparse
import glob
import json
import os
import re
import statistics
import sys
from datetime import datetime, timezone

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from engine.analytics_shapes import validate  # noqa: E402

LIVE_SECONDS = 600
CONVERSATION_TYPES = ("assistant", "user", "system", "attachment")
ENV_SESSION_ID = "CLAUDE_CODE_SESSION_ID"


def _parse_time(s):
    if not isinstance(s, str):
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc).timestamp()
    except ValueError:
        return None


def _utc_text(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _r(x):
    return round(float(x), 3)


def _int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else 0


def _read_lines(path):
    """The transcript's lines that are JSON objects, in file order; (lines, number of lines read). Raises OSError."""
    out, n = [], 0
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            raw = raw.strip()
            if not raw:
                continue
            n += 1
            try:
                obj = json.loads(raw)
            except ValueError:
                continue
            if isinstance(obj, dict):
                out.append(obj)
    return out, n


def _blocks(line):
    msg = line.get("message")
    content = msg.get("content") if isinstance(msg, dict) else None
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def _usage_by_message(lines, sidechain=False):
    """{message id: (model, in, out, cache_read, cache_written)} with each field the largest seen for that id."""
    seen = {}
    for ln in lines:
        if ln.get("type") != "assistant" or (ln.get("isSidechain") is True and not sidechain):
            continue
        msg = ln.get("message")
        if not isinstance(msg, dict):
            continue
        usage = msg.get("usage") if isinstance(msg.get("usage"), dict) else {}
        model = msg.get("model") if isinstance(msg.get("model"), str) else ""
        key = msg.get("id") if isinstance(msg.get("id"), str) else None
        if key is None:
            key = "line-%d" % id(ln)
        vals = [_int(usage.get("input_tokens")), _int(usage.get("output_tokens")),
                _int(usage.get("cache_read_input_tokens")), _int(usage.get("cache_creation_input_tokens"))]
        old = seen.get(key)
        if old:
            vals = [max(a, b) for a, b in zip(old[1:], vals)]
            model = old[0] or model
        seen[key] = (model, *vals)
    return seen


def _helpers(transcript_path):
    folder = os.path.join(os.path.splitext(transcript_path)[0], "subagents")
    found = []
    for f in sorted(glob.glob(os.path.join(glob.escape(folder), "*.jsonl"))):
        try:
            lines, _ = _read_lines(f)
        except OSError:
            continue
        per = _usage_by_message(lines, sidechain=True)
        models = [v[0] for v in per.values() if v[0] and not v[0].startswith("<")]
        model = models[0] if models else "unknown"
        found.append({"model": model, "in": sum(v[1] for v in per.values()), "out": sum(v[2] for v in per.values())})
    found.sort(key=lambda h: (h["model"], h["in"], h["out"]))
    return found


def no_record(reason):
    return validate("trace", {"status": "no_record", "reason": reason, "wall_seconds": None, "tool_calls": {},
                              "tool_times": {}, "model_wait": None, "longest_idle_seconds": None, "tokens": {},
                              "helpers": [], "failed_calls": 0, "compactions": 0})


def trace_from_lines(lines, helpers=()):
    """The trace record from parsed transcript lines (a list of dicts). Pure: reads nothing."""
    main = [ln for ln in lines if ln.get("isSidechain") is not True]
    stamped = []  # (epoch, line) for conversation lines with a good time
    for ln in main:
        if ln.get("type") in CONVERSATION_TYPES:
            t = _parse_time(ln.get("timestamp"))
            if t is not None:
                stamped.append((t, ln))
    if not stamped:
        return no_record("transcript has no timestamped conversation lines")
    if not any(ln.get("type") == "assistant" for _, ln in stamped):
        return no_record("transcript has no assistant messages")

    calls, failed, compactions = {}, 0, 0
    open_calls = {}                       # tool_use id -> (name, time)
    times = {}                            # name -> [seconds]
    waits, last_result, seen_msgs = [], None, set()
    for t, ln in stamped:                 # file order
        kind = ln.get("type")
        if kind == "system" and ln.get("subtype") == "compact_boundary":
            compactions += 1
        elif kind == "assistant":
            msg = ln.get("message") if isinstance(ln.get("message"), dict) else {}
            mid = msg.get("id") if isinstance(msg.get("id"), str) else None
            if (mid is None or mid not in seen_msgs) and last_result is not None:
                waits.append(max(0.0, t - last_result))
                last_result = None
            if mid is not None:
                seen_msgs.add(mid)
            for b in _blocks(ln):
                if b.get("type") == "tool_use" and isinstance(b.get("name"), str) and b["name"]:
                    calls[b["name"]] = calls.get(b["name"], 0) + 1
                    if isinstance(b.get("id"), str):
                        open_calls[b["id"]] = (b["name"], t)
        elif kind == "user":
            for b in _blocks(ln):
                if b.get("type") != "tool_result":
                    continue
                last_result = t
                if b.get("is_error") is True:
                    failed += 1
                started = open_calls.pop(b.get("tool_use_id"), None) if isinstance(b.get("tool_use_id"), str) else None
                if started:
                    times.setdefault(started[0], []).append(max(0.0, t - started[1]))

    epochs = sorted(t for t, _ in stamped)
    tokens = {}
    for model, tin, tout, cread, cwrite in _usage_by_message(main).values():
        if not model or model.startswith("<"):
            continue
        row = tokens.setdefault(model, {"in": 0, "out": 0, "cache_read": 0, "cache_written": 0})
        row["in"] += tin
        row["out"] += tout
        row["cache_read"] += cread
        row["cache_written"] += cwrite

    record = {
        "status": "ok", "reason": None,
        "wall_seconds": _r(epochs[-1] - epochs[0]),
        "tool_calls": dict(sorted(calls.items())),
        "tool_times": {n: {"count": len(v), "total_seconds": _r(sum(v)), "longest_seconds": _r(max(v))}
                       for n, v in sorted(times.items())},
        "model_wait": ({"count": len(waits), "median_seconds": _r(statistics.median(waits)),
                        "longest_seconds": _r(max(waits))} if waits else None),
        "longest_idle_seconds": _r(max((b - a for a, b in zip(epochs, epochs[1:])), default=0.0)),
        "tokens": dict(sorted(tokens.items())),
        "helpers": list(helpers), "failed_calls": failed, "compactions": compactions,
    }
    return validate("trace", record)


def trace_from_file(path):
    """The trace of one transcript file; a file that cannot be read or parsed gives a no_record trace."""
    try:
        lines, n = _read_lines(path)
    except OSError:
        return no_record("transcript could not be read")
    if not lines:
        return no_record("transcript has no parseable lines" if n else "transcript is empty")
    try:
        return trace_from_lines(lines, _helpers(path))
    except Exception as e:  # a shape we did not foresee: say its class, never its content
        return no_record("transcript could not be parsed (%s)" % type(e).__name__)


# --- finding the running session's own transcript -------------------------------------------------------------------

def projects_dir():
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    return os.path.join(base, "projects")


def project_folder(cwd):
    """The folder name Claude Code gives a working directory: every character outside letters and digits becomes '-'."""
    return re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(cwd))


def locate(transcript=None, session_id=None, projects=None, cwd=None):
    """(path or None, method, other_fresh_candidates_source_dir). Methods: arg, session_id, newest, none."""
    if transcript:
        return (transcript if os.path.isfile(transcript) else None), "transcript_arg", None
    projects = projects or projects_dir()
    folder = os.path.join(projects, project_folder(cwd or os.getcwd()))
    sid = session_id or os.environ.get(ENV_SESSION_ID)
    if sid and re.fullmatch(r"[A-Za-z0-9._-]+", sid):
        direct = os.path.join(folder, sid + ".jsonl")
        if os.path.isfile(direct):
            return direct, "session_id", folder
        hits = sorted(glob.glob(os.path.join(glob.escape(projects), "*", sid + ".jsonl")))
        if hits:
            return hits[0], "session_id", folder
    files = sorted(glob.glob(os.path.join(glob.escape(folder), "*.jsonl")), key=lambda p: (os.path.getmtime(p), p))
    if files:
        return files[-1], "newest_in_project", folder
    return None, "none", folder


def probe(path, method, folder, now):
    """What a trace of this transcript would rest on. No text, no path: names and counts only."""
    rep = {"found": path is not None, "method": method, "session_id_in_env": bool(os.environ.get(ENV_SESSION_ID)),
           "readable": False, "bytes": None, "lines": None, "assistant_messages": None, "timestamped_lines": None,
           "newest_line_age_seconds": None, "looks_live": None, "other_fresh_transcripts": None,
           "subagent_files": None, "trace_status": "no_record", "reason": None}
    if path is None:
        rep["reason"] = "no transcript found"
        return rep
    try:
        lines, n = _read_lines(path)
        rep["bytes"] = os.path.getsize(path)
    except OSError:
        rep["reason"] = "transcript could not be read"
        return rep
    rep["readable"] = True
    rep["lines"] = n
    ids = {(ln.get("message") or {}).get("id") for ln in lines
           if ln.get("type") == "assistant" and ln.get("isSidechain") is not True and isinstance(ln.get("message"), dict)}
    rep["assistant_messages"] = len(ids)
    times = [t for t in (_parse_time(ln.get("timestamp")) for ln in lines
                         if ln.get("type") in CONVERSATION_TYPES and ln.get("isSidechain") is not True) if t is not None]
    rep["timestamped_lines"] = len(times)
    if times:
        age = max(0.0, now - max(times))
        rep["newest_line_age_seconds"] = _r(age)
        rep["looks_live"] = age <= LIVE_SECONDS
    if folder and os.path.isdir(folder):
        mine = os.path.realpath(path)
        rep["other_fresh_transcripts"] = sum(
            1 for p in glob.glob(os.path.join(glob.escape(folder), "*.jsonl"))
            if os.path.realpath(p) != mine and now - os.path.getmtime(p) <= LIVE_SECONDS)
    rep["subagent_files"] = len(glob.glob(os.path.join(glob.escape(os.path.splitext(path)[0]), "subagents", "*.jsonl")))
    tr = trace_from_file(path)
    rep["trace_status"] = tr["status"]
    rep["reason"] = tr["reason"]
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description="Write the session trace from a transcript (counts and times only).")
    ap.add_argument("--transcript", help="the transcript file; default: find the running session's own")
    ap.add_argument("--session-id", help="the session id; default: $%s" % ENV_SESSION_ID)
    ap.add_argument("--projects-dir", help="default: ~/.claude/projects")
    ap.add_argument("--cwd", help="the working directory whose project folder to search; default: the current one")
    ap.add_argument("--out", help="write the record here instead of printing it")
    ap.add_argument("--probe", action="store_true", help="report whether the session can find and read its own transcript")
    ap.add_argument("--now", help="a UTC time like 2026-12-11T20:00:00Z to age the probe against; default: the clock")
    args = ap.parse_args(argv)
    try:
        path, method, folder = locate(args.transcript, args.session_id, args.projects_dir, args.cwd)
        if args.probe:
            now = _parse_time(args.now) if args.now else datetime.now(timezone.utc).timestamp()
            record = probe(path, method, folder, now if now is not None else datetime.now(timezone.utc).timestamp())
        else:
            record = trace_from_file(path) if path else no_record("no transcript found")
    except Exception as e:  # never stop a session
        record = no_record("trace could not be built (%s)" % type(e).__name__)
    text = json.dumps(record, sort_keys=True, separators=(",", ":"))
    if args.out and not args.probe:
        try:
            os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(text + "\n")
            print("session_trace: %s written" % record["status"])
        except OSError:
            print("session_trace: record not written (could not write the file)", file=sys.stderr)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
