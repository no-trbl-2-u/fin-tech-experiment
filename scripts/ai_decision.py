"""Write the AI paper trader's decision for one session (plan/12, chunk 12.1): one file.

  python3 scripts/ai_decision.py --dir ai_trader --session 2026-12-07 \
      --targets '{"QQQ": 0.6, "SPY": 0.3}' --reason "one line" \
      --rules config/paper_rules.yaml --candidates config/candidates.yaml [--now 2026-12-07T14:29:00Z]

Exit 0: <dir>/<session>.json written; one line on stdout.
Exit 10: that session's file already exists; it is never overwritten; nothing written.
Exit 2: refused; one line on stderr naming the field; nothing written. The session's XNYS open is
        at or before now, the session is not the first session to open after now, the session is
        not a session, or a field is bad.

The script stamps `written_at` itself (now, or --now) and there is no flag to set it apart from
now, to overwrite, or to skip a check. A symbol must be SPY, the symbol of the rule in use
(--rules) or a candidate's (--candidates); ANT is always refused. The decision file is never
written by hand.

Paper only: the file is the only output. No market data, no outside call, no order.
Spec: docs/specs/ai-trader.md, "Writing".
"""
import argparse
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import yaml  # noqa: E402

from engine import ai_trader, paper_rules  # noqa: E402
from engine.ai_trader import AITraderError  # noqa: E402

ALREADY_WRITTEN = 10


def _utcnow():
    return datetime.now(timezone.utc)


def _yaml(flag, path):
    try:
        return paper_rules.read(path)
    except (OSError, ValueError, yaml.YAMLError, paper_rules.RulesError) as e:
        raise AITraderError(flag, f"cannot read {path} ({e})") from None


def load_symbols(rules_path, candidates_path):
    """The allowed symbols from the two files, each entry checked by `paper_rules.check`."""
    rule = _yaml("rules", rules_path)
    try:
        paper_rules.check(rule)
        paper_rules.refuse_crypto(rule["symbol"])     # the rules file is the paper bot's: crypto is simulate only
    except paper_rules.RulesError as e:
        raise AITraderError("rules", f"{rules_path}: {e}") from None
    cands = _yaml("candidates", candidates_path)
    cands = [] if cands is None else cands
    if not isinstance(cands, list):
        raise AITraderError("candidates", f"{candidates_path} must hold a list of rules, as config/candidates.yaml")
    for i, c in enumerate(cands):
        try:
            if not isinstance(c, dict):
                raise paper_rules.RulesError("rules must be a mapping")
            paper_rules.check({**c, "set_on": date.min, "reason": "-"})
        except paper_rules.RulesError as e:
            raise AITraderError("candidates", f"{candidates_path}: entry {i + 1}: {e}") from None
    return ai_trader.allowed_symbols(rule, cands)


def next_session(now):
    """The first XNYS session whose open is after `now`, as (date, open)."""
    start = now.astimezone(timezone.utc).date() - timedelta(days=1)
    for i in range(15):                                    # the longest closure is a long weekend
        day = start + timedelta(days=i)
        try:
            opened = ai_trader.session_open(day)
        except AITraderError:                              # not a session
            continue
        if opened > now:
            return day, opened
    raise AITraderError("session", f"no XNYS session opens in the 14 days after {ai_trader.format_instant(now)}")


def write(folder, session, targets_text, reason, rules_path, candidates_path, now):
    """Write the file and return (path, decision), or return (path, None) when it already exists.

    The file is written whole or not at all: its text goes to a temporary file in the folder's parent
    and is linked to its final name, which fails if the name exists. A crash leaves nothing in `folder`.
    Raises AITraderError, with nothing written, on anything refused.
    """
    ai_trader.parse_session(session)                       # before the string is used in a path
    path = Path(folder) / f"{session}.json"
    if path.exists():
        return path, None
    opened = ai_trader.session_open(date.fromisoformat(session))
    if opened <= now:
        raise AITraderError("session", f"{session} opened at {ai_trader.format_instant(opened)}, at or before now "
                                       f"({ai_trader.format_instant(now)}); a decision is written before the open")
    following, _ = next_session(now)
    if following.isoformat() != session:
        raise AITraderError("session", f"{session} is not the next session: the first session to open after now "
                                       f"({ai_trader.format_instant(now)}) is {following.isoformat()}, and a decision "
                                       f"is written for that session only")
    symbols = load_symbols(rules_path, candidates_path)
    try:
        targets = ai_trader.loads(targets_text)
    except AITraderError as e:
        raise AITraderError("targets", e.what) from None
    except ValueError as e:
        raise AITraderError("targets", f"must be a JSON object ({e})") from None
    d = ai_trader.check({"session": session, "written_at": ai_trader.format_instant(now), "targets": targets,
                         "reason": reason}, symbols, path.name)
    text = json.dumps(d, indent=2, ensure_ascii=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent.parent / f".{session}.json.{os.getpid()}.tmp"      # outside the folder: load_dir never sees it
    try:
        with open(tmp, "x", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.link(tmp, path)                                           # fails if the name exists: never over a file
        except FileExistsError:
            return path, None
    finally:
        try:
            tmp.unlink()
        except FileNotFoundError:
            pass
    return path, d


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", required=True, help="the ai_trader folder; made if it does not exist")
    ap.add_argument("--session", required=True, help="the XNYS session the decision is for, YYYY-MM-DD")
    ap.add_argument("--targets", required=True, help='JSON object, symbol to share of the account; {} is all cash')
    ap.add_argument("--reason", required=True, help="one line")
    ap.add_argument("--rules", required=True, help="the rules file in use (config/paper_rules.yaml)")
    ap.add_argument("--candidates", required=True, help="the candidates file (config/candidates.yaml)")
    ap.add_argument("--now", help="the instant to treat as now, YYYY-MM-DDTHH:MM:SSZ; default the clock")
    a = ap.parse_args(argv)
    try:
        now = _utcnow() if a.now is None else ai_trader.parse_instant(a.now, "now")
        path, d = write(a.dir, a.session, a.targets, a.reason, a.rules, a.candidates, now)
    except (OSError, ValueError) as e:
        print(f"ai_decision: refused: {' '.join(str(e).split())}", file=sys.stderr)
        return 2
    if d is None:
        print(f"ai_decision: already written: {path} exists and is never overwritten; nothing written")
        return ALREADY_WRITTEN
    held = ", ".join(f"{s} {v:.1%}" for s, v in d["targets"].items()) or "all cash"
    print(f"ai_decision: wrote {path}: session {d['session']}, {held}; written at {d['written_at']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
