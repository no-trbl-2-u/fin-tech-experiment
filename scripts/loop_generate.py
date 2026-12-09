"""Propose parameter neighbours of the rule in force and regime-tag signals as new paper rules (plan/19, 19.1-19.2).

  python3 scripts/loop_generate.py --rules paper_rules.yaml --candidates config/candidates.yaml \
      --generated generated.yaml --archive generated-archive.yaml --log log/generated.jsonl \
      --trials log/trials.jsonl --date 2026-12-07

The leader is the rule in force (`--rules`). Its neighbours (engine/generator.py: one dial stepped) and
the regime-tag signals on its symbol (`strategy: regime`, 19.2) that are in none of the candidates,
generated and archive files are scored on the tuning window as one pool, ranked by Sharpe (net of the
repo's cost model) and the top ones under the day's cap are kept: the cap counts both kinds together.

Exit 0: at least one rule kept: one entry appended to the generated file and one line to the log
        for each; one line on stdout for each.
Exit 10: nothing kept and nothing written: the day's cap is reached (DAILY_CAP lines of the log
        carry `--date`), or every proposal is already in one of the three files.
Exit 2: bad input or a failed run, nothing written; a message on stderr naming the flag or file. Bad input
        includes no `--trials`, an output file (`--generated`, `--log`, `--trials`) that is the same file as
        `--rules`, `--candidates` or `--archive`, and a common window under 252 sessions (27.3).

Writing order: the trial registry first (`--trials`, `engine.trials.append`, the only writer): one
line for every rule scored, kept or not, so N grows with every try (ADR-0036); a rule scored again
on the same window is the same evaluation and is not counted twice. Then the generated file and the
log: both or neither. If either of those fails the run exits 2, and the registry keeps its lines
(those rules were evaluated).

Bars (ADR-0039): each symbol's CSV (`--csv SYMBOL=PATH`; defaults SPY = data/long/sp500_price_daily.csv,
QQQ = data/long/nasdaq100_daily.csv, both price only) is read through `engine.data.load_tuning_bars`,
which returns no bar after 2024-12-02 and refuses the sealed file and data/forward/. The generator
refuses any later bar again before it scores. One window serves the whole run (27.2): from the later of
`--start` (default 1990-01-02) and the latest first bar of the proposals' symbols, to the earliest last bar
(all on or before 2024-12-02); it is printed as `common window`. Cash earns the
1-month T-bill rate of `--cash-rate` (default data/long/rf_daily.csv; `none` for no interest).

This script reads no git and no network, writes only the files it is given (never one under
`config/`), and never edits the candidates file or the rules file. Spec: docs/specs/loop-log.md,
"Generated rules".
"""
import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import archive as arc  # noqa: E402
from engine import generator as gen  # noqa: E402
from engine import holdout, paper_rules, trials  # noqa: E402
from engine.broker import BrokerError, load_costs  # noqa: E402
from engine.data import DataError, SessionClock, load_rate_csv, load_tuning_bars  # noqa: E402
from engine.governor import load_limits  # noqa: E402

NOTHING = 10
LOG_FIELDS = ("date", "rule", "key", "leader", "window", "sharpe", "total_return", "max_drawdown")
DEFAULT_CSV = {"SPY": "data/long/sp500_price_daily.csv", "QQQ": "data/long/nasdaq100_daily.csv"}
DEFAULT_START = "1990-01-02"
HEADER = ("# Paper rules proposed by scripts/loop_generate.py (plan/19): parameter neighbours of the rule in force\n"
          "# and regime-tag signals on its symbol.\n"
          "# Same keys as config/candidates.yaml. Appended, never rewritten; an entry leaves only for the archive.\n")


class GenError(ValueError):
    """Bad input. The message starts with the flag or the file at fault."""


def _iso(s):
    try:
        return date.fromisoformat(s) if isinstance(s, str) and date.fromisoformat(s).isoformat() == s else None
    except ValueError:
        return None


# ---- reading ------------------------------------------------------------------------------------

def read_log(path):
    """Every line of the generator's log, oldest first. No file: []. Anything amiss: GenError."""
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except FileNotFoundError:
        return []
    except OSError as e:
        raise GenError(f"log: cannot read {path} ({type(e).__name__})") from None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise GenError("log: not UTF-8 text") from None
    if not text:
        raise GenError("log: the file is empty; a log with no line yet is a file that does not exist")
    if not text.endswith("\n"):
        raise GenError("log: the last line does not end in a newline; fix the file first")
    out = []
    for n, line in enumerate(text[:-1].split("\n"), 1):
        try:
            d = json.loads(line)
        except ValueError:
            raise GenError(f"log: line {n}: not JSON") from None
        if not isinstance(d, dict) or set(d) != set(LOG_FIELDS):
            raise GenError(f"log: line {n}: must be one object with the fields {', '.join(LOG_FIELDS)}")
        if _iso(d["date"]) is None:
            raise GenError(f"log: line {n}: date: must be a date as a string, YYYY-MM-DD")
        if out and d["date"] < out[-1]["date"]:
            raise GenError(f"log: line {n}: date: is before the line above; the log is in date order")
        out.append(d)
    return out


def _yaml_list(flag, path, missing_ok):
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except FileNotFoundError:
        if missing_ok:
            return b"", []
        raise GenError(f"{flag}: {path} does not exist") from None
    except OSError as e:
        raise GenError(f"{flag}: cannot read {path} ({type(e).__name__})") from None
    try:
        doc = paper_rules.parse(raw.decode("utf-8"), path)
    except (UnicodeDecodeError, yaml.YAMLError):
        raise GenError(f"{flag}: not a YAML file") from None
    except paper_rules.RulesError as e:
        raise GenError(f"{flag}: {e}") from None
    if doc is None:
        return raw, []
    if not isinstance(doc, list) or not all(isinstance(e, dict) for e in doc):
        raise GenError(f"{flag}: must be a YAML list of rules")
    return raw, doc


def read_rules(flag, path, missing_ok=False, archive=False, strict=True):
    """(raw bytes, [trading rules]) of a candidates-shaped file. An archive entry (19.4, engine/archive.py) is the
    rule's keys and archived_on, reason, sessions, return, rule_in_force_return: its trading keys are taken.
    `strict=False` for stored history (the generated and archive files, A7): an unread key still reads."""
    raw, doc = _yaml_list(flag, path, missing_ok)
    out = []
    for i, e in enumerate(doc, 1):
        try:
            if archive:
                e = arc.rule_of(e)
            out.append(gen.checked(e, strict=strict))
        except (gen.GeneratorError, arc.ArchiveError) as err:
            raise GenError(f"{flag}: entry {i}: {err}") from None
    return raw, out


def entry(rule):
    """One line of the generated file: a flow mapping in the candidates file's style."""
    parts = []
    for k, v in gen.trading(rule).items():
        if isinstance(v, (list, tuple)):
            parts.append(f"{k}: [{', '.join(map(str, v))}]")
        else:
            parts.append(f"{k}: {v!r}" if isinstance(v, float) else f"{k}: {v}")
    text = "- {" + ", ".join(parts) + "}\n"
    if yaml.safe_load(text) != [gen.trading(rule)]:          # never write a line that reads back differently
        raise GenError(f"generated: {rule} cannot be written as one line")
    return text


# ---- writing ------------------------------------------------------------------------------------

def _append(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "ab") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def _restore(path, raw, existed):
    """Put the file back as it was: its old bytes, or no file."""
    if not existed:
        if os.path.exists(path):
            os.remove(path)
        return
    tmp = f"{path}.loop-generate.tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _not_config(flag, path):
    p = Path(path).resolve()
    if p == ROOT / "config" or (ROOT / "config") in p.parents:
        raise GenError(f"{flag}: is under config/; this script never writes there")
    return p


def _same_file(a, b):
    """True if the two paths are one file: the same resolved path, or one inode (a link, a different spelling)."""
    if Path(a).resolve() == Path(b).resolve():
        return True
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def _csv_map(pairs):
    out = dict(DEFAULT_CSV)
    for p in pairs or []:
        sym, sep, path = p.partition("=")
        if not sep or not sym or not path:
            raise GenError(f"csv: {p!r} must be SYMBOL=PATH")
        out[sym] = path
    return {s: (p if Path(p).is_absolute() else str(ROOT / p)) for s, p in out.items()}


def common_window(feeds, start):
    """(first day, last day) every rule of the run is scored on (27.2, D96): the later of `start` and the latest
    first bar among the feeds, to the earliest last bar. With one feed that is `start` (or its first bar) to its last."""
    first = max(min(b.date for b in bars) for bars in feeds.values())
    last = min(max(b.date for b in bars) for bars in feeds.values())
    return max(start, first), last


def parser():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rules", required=True, help="the rules in force (paper_rules.yaml): the leader")
    ap.add_argument("--candidates", required=True, help="the candidates file (config/candidates.yaml), read only")
    ap.add_argument("--generated", required=True, help="generated.yaml; made if it does not exist, appended to")
    ap.add_argument("--archive", required=True, help="generated-archive.yaml, read only; a missing file is empty")
    ap.add_argument("--log", required=True, help="log/generated.jsonl; made if it does not exist")
    ap.add_argument("--trials", required=True, help="the trial registry (log/trials.jsonl): one line per rule scored")
    ap.add_argument("--date", required=True, help="the loop day, YYYY-MM-DD; the cap counts the log's lines of it")
    ap.add_argument("--start", default=DEFAULT_START, help=f"first day scored (default {DEFAULT_START})")
    ap.add_argument("--csv", action="append", metavar="SYMBOL=PATH", help="a symbol's daily bars (repeatable)")
    ap.add_argument("--cash-rate", default="data/long/rf_daily.csv", help="date,rf file for cash interest, or none")
    ap.add_argument("--limits", default=str(ROOT / "config" / "limits.yaml"))
    ap.add_argument("--costs", default=str(ROOT / "config" / "costs.yaml"))
    return ap


def main(argv=None):
    a = parser().parse_args(argv)
    try:
        if _iso(a.date) is None:
            raise GenError("date: must be a date, YYYY-MM-DD")
        start = _iso(a.start)
        if start is None:
            raise GenError("start: must be a date, YYYY-MM-DD")
        if start > holdout.TUNING_END:
            raise GenError(f"start: is after {holdout.TUNING_END}; the generator scores the tuning window only")
        outs = [_not_config("generated", a.generated), _not_config("log", a.log)]
        outs.append(_not_config("trials", a.trials))
        if len(set(outs)) != len(outs):
            raise GenError("generated: the generated file, the log and the registry must be different files")
        for flag, path in (("generated", a.generated), ("log", a.log), ("trials", a.trials)):
            for name, other in (("rules", a.rules), ("candidates", a.candidates), ("archive", a.archive)):
                if _same_file(path, other):
                    raise GenError(f"{flag}: --{flag} names the same file as --{name}; give an output file of its own")
        log = read_log(a.log)
        if log and log[-1]["date"] > a.date:
            raise GenError(f"log: line {len(log)}: date: is after --date {a.date}")
        try:
            leader = gen.checked(paper_rules.load(a.rules))
        except (OSError, paper_rules.RulesError, gen.GeneratorError, yaml.YAMLError) as e:
            raise GenError(f"rules: {e}") from None
        _, cands = read_rules("candidates", a.candidates)
        graw, generated = read_rules("generated", a.generated, missing_ok=True, strict=False)
        _, archived = read_rules("archive", a.archive, missing_ok=True, archive=True, strict=False)
        try:
            trials.read(a.trials)
        except trials.TrialsError as e:
            raise GenError(f"trials: {e}") from None
        csvs = _csv_map(a.csv)
    except GenError as e:
        print(f"loop_generate: bad input: {' '.join(str(e).split())}", file=sys.stderr)
        return 2

    room = gen.remaining(log, a.date)
    if room == 0:
        print(f"loop_generate: nothing generated: the cap is reached ({gen.DAILY_CAP} rules on {a.date}); "
              "nothing written")
        return NOTHING
    todo = gen.fresh(gen.proposals(leader), [leader], cands, generated, archived)
    if not todo:
        print(f"loop_generate: nothing generated: every proposal from {gen.key(leader)} is already a candidate, "
              "generated or archived; nothing written")
        return NOTHING

    try:
        limits, costs = load_limits(a.limits), load_costs(a.costs)
        rates = None if a.cash_rate.lower() == "none" else load_rate_csv(
            a.cash_rate if Path(a.cash_rate).is_absolute() else str(ROOT / a.cash_rate))
        feeds = {}
        for sym in sorted({r["symbol"] for r in todo}):
            if sym not in csvs:
                raise GenError(f"csv: no bars for {sym}; give --csv {sym}=PATH")
            feeds[sym] = load_tuning_bars(csvs[sym], symbol=sym, clock=SessionClock(use_calendar=False))
        wstart, wend = common_window(feeds, start)
        sessions = min(sum(1 for b in bars if wstart <= b.date <= wend) for bars in feeds.values())
        if sessions < gen.PERIODS:
            raise GenError(f"start: the common window {wstart}..{wend} holds {sessions} sessions; "
                           f"at least {gen.PERIODS} (one year) are needed")
        scores = [gen.score(r, feeds[r["symbol"]], limits, costs, wstart, cash_rate=rates, end=wend) for r in todo]
    except (GenError, gen.GeneratorError, holdout.HoldoutError, DataError, BrokerError, OSError, ValueError) as e:
        print(f"loop_generate: bad input: {' '.join(str(e).split())}; nothing written", file=sys.stderr)
        return 2

    print(f"loop_generate: common window {wstart.isoformat()}..{wend.isoformat()} for {', '.join(sorted(feeds))}")
    kept = gen.pick(scores, room)
    try:
        lines = [gen.log_line(s, a.date, leader) for s in kept]
        text = "".join(entry(s["rule"]) for s in kept)
        logtext = "".join(json.dumps(d, ensure_ascii=False, allow_nan=False) + "\n" for d in lines)
    except (GenError, ValueError) as e:
        print(f"loop_generate: bad input: {e}; nothing written", file=sys.stderr)
        return 2

    try:
        added = trials.append(a.trials, [gen.trial_line(s, a.date, costs) for s in scores])
    except (OSError, trials.TrialsError) as e:
        print(f"loop_generate: cannot write the registry ({e}); nothing written", file=sys.stderr)
        return 2
    existed = os.path.exists(a.generated)
    data = text if graw else HEADER + text
    if graw and not graw.endswith(b"\n"):
        data = "\n" + data
    try:
        _append(a.generated, data.encode("utf-8"))
        try:
            _append(a.log, logtext.encode("utf-8"))
        except OSError:
            _restore(a.generated, graw, existed)          # both files or neither
            raise
    except OSError as e:
        print(f"loop_generate: cannot write ({type(e).__name__}); generated file and log unchanged"
              + f"; {len(added)} registry lines kept", file=sys.stderr)
        return 2
    for s in kept:
        sh = s["metrics"]["sharpe"]
        print(f"loop_generate: {a.date} proposed {s['key']} (Sharpe {'n/a' if sh is None else f'{sh:.2f}'}, "
              f"{s['window']['start']}..{s['window']['end']}) -> {a.generated}")
    print(f"loop_generate: scored {len(scores)}, kept {len(kept)} of {room} allowed today; "
          + f"registry: {len(added)} line{'' if len(added) == 1 else 's'} added -> {a.trials}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
