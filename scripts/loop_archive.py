"""Move generated rules that trail the rule in force into the archive, never deleting them (plan/19, chunk 19.4, A5).

  python3 scripts/loop_archive.py --forward forward.json --rules paper_rules.yaml --generated generated.yaml \
      --archive generated-archive.yaml --decisions log/decisions.jsonl --date 2026-12-07 [--min-sessions 40]
  python3 scripts/loop_archive.py --archive generated-archive.yaml --floor-only

A generated entry (of `--generated`) is archived when its result in the day's forward file (`--forward`, found by
`engine.loop_log.rule_key`) has at least `--min-sessions` forward sessions (the dates of its curve), on the same
dates as the rule in force's result, and its `total_return` over them is strictly below the rule in force's. Fewer
sessions, no result, other dates, or a null return: kept (not known is not underperforming). The rule in force
(`--rules`) and the old and new rule of every `changed` line of `--decisions` (missing file: none) are never
archived. Judging is `engine.archive.judge`.

Move, never delete: an archived entry leaves `--generated` (so the forward simulation stops scoring it) and is
appended to `--archive` as the rule's keys and `archived_on`, `reason` (one line with the numbers), `sessions`,
`return`, `rule_in_force_return`. The archive only grows; an entry is never rewritten, and the file is written whole through a temporary file and a rename (27.7), so a failed write leaves it as it was. The trial registry is
never read or written: the rule's registry lines stay counted. `scripts/loop_generate.py` reads the archive and
never proposes an archived rule again.

Exit 0: at least one rule archived: both files written; one stdout line each, then the floor line.
Exit 10: nothing to archive and nothing written; one stdout line for each generated entry with why it stays, then
        the floor line.
Exit 2: bad input or a failed write, nothing written; a message on stderr naming the flag or file.
With --floor-only only `--archive` is read and the floor line printed (exit 0; exit 2 on a bad archive).

The floor line: "floor: best archived rule <label> <return>" (`engine.archive.floor`, the archive's best `return`),
or "no archived rules yet": never a zero.

Both files or neither: the archive is replaced first (old text plus the new entries), then the generated file; if
that fails, the archive is put back as it was. A generated rule already in the archive (a run that failed between
the two) is taken out of the generated file with no second entry; a generated entry with a key that is not a
trading key is exit 2 naming it.

MIN_SESSIONS (engine/archive.py) = 40, confirmed by the owner on 2026-12-07 (plan/19 A5). This script reads no git and no network, writes only the two files it is given (never one under
`config/`), and never edits the rules file, the decisions log or the registry. Spec: docs/specs/loop-log.md,
"Archived generated rules".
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
from engine import loop_log, paper_rules  # noqa: E402

NOTHING = 10
MIN_SESSIONS = arc.MIN_SESSIONS     # 40, the owner's (2026-12-07)
HEADER = ("# Generated rules moved out of generated.yaml by scripts/loop_archive.py (plan/19, A5): each trailed the\n"
          "# rule in force over at least the minimum forward sessions. Appended, never rewritten or deleted.\n"
          "# The best `return` here is the floor shown on the dashboard.\n")


class ArchiveInputError(ValueError):
    """Bad input. The message starts with the flag or the file at fault."""


def _iso(s):
    try:
        return isinstance(s, str) and date.fromisoformat(s).isoformat() == s
    except ValueError:
        return False


def _read(flag, path, missing_ok):
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except FileNotFoundError:
        if missing_ok:
            return None
        raise ArchiveInputError(f"{flag}: {path} does not exist") from None
    except OSError as e:
        raise ArchiveInputError(f"{flag}: cannot read {path} ({type(e).__name__})") from None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ArchiveInputError(f"{flag}: not UTF-8 text") from None


def _yaml_list(flag, text):
    try:
        doc = paper_rules.parse(text, flag) if text else None
    except yaml.YAMLError:
        raise ArchiveInputError(f"{flag}: not a YAML file") from None
    except paper_rules.RulesError as e:
        raise ArchiveInputError(f"{flag}: {e}") from None
    if doc is None:
        return []
    if not isinstance(doc, list) or not all(isinstance(e, dict) for e in doc):
        raise ArchiveInputError(f"{flag}: must be a YAML list of mappings")
    return doc


def read_archive(path):
    """(text or None, [entries]): each entry's rule checked. A missing file: (None, [])."""
    text = _read("archive", path, missing_ok=True)
    doc = _yaml_list("archive", text)
    for i, e in enumerate(doc, 1):
        try:
            loop_log.rule_key(arc.rule_of(e))
        except (arc.ArchiveError, loop_log.LoopLogError) as err:
            raise ArchiveInputError(f"archive: entry {i}: {err}") from None
    return text, doc


def read_generated(path):
    """(text or None, [rules]): each entry checked as the forward simulation checks it. A missing file: (None, [])."""
    text = _read("generated", path, missing_ok=True)
    doc = _yaml_list("generated", text)
    for i, e in enumerate(doc, 1):
        extra = sorted(set(e) - set(arc.RULE_KEYS), key=str)
        if extra:
            raise ArchiveInputError(f"generated: entry {i}: key {', '.join(map(str, extra))} is not a trading key "
                                    f"({', '.join(arc.RULE_KEYS)})")
        try:
            loop_log.rule_key(e)
        except loop_log.LoopLogError as err:
            raise ArchiveInputError(f"generated: entry {i}: {err}") from None
    return text, doc


def read_forward(path):
    text = _read("forward", path, missing_ok=False)
    try:
        d = json.loads(text)
    except ValueError:
        raise ArchiveInputError("forward: not a JSON file") from None
    if not isinstance(d, dict) or not isinstance(d.get("results"), list):
        raise ArchiveInputError("forward: must be a forward file with a `results` list")
    out = {}
    for i, r in enumerate(d["results"], 1):
        if not isinstance(r, dict):
            raise ArchiveInputError(f"forward: results entry {i}: must be an object")
        if r.get("rule") is None:                  # the AI trader's entry: no rule
            continue
        try:
            out.setdefault(loop_log.rule_key(r["rule"]), r)
        except loop_log.LoopLogError as err:
            raise ArchiveInputError(f"forward: results entry {i}: {err}") from None
    return out


def without(text, gone):
    """`text` of the generated file without the one-line entries whose key is in `gone`, comments kept.
    ArchiveInputError if an entry to remove is not on one line of its own (the file is then left alone)."""
    keep = []
    for line in text.splitlines(keepends=True):
        if line.startswith("- "):
            try:
                doc = paper_rules.parse(line, "generated")
            except (yaml.YAMLError, paper_rules.RulesError):
                doc = None
            if isinstance(doc, list) and len(doc) == 1 and isinstance(doc[0], dict):
                try:
                    if loop_log.rule_key(doc[0]) in gone:
                        continue
                except loop_log.LoopLogError:
                    pass
        keep.append(line)
    return "".join(keep)


def dump(entries):
    """Archive entries as YAML text: a block mapping each (block style throughout)."""
    return yaml.safe_dump(entries, sort_keys=False, default_flow_style=False, allow_unicode=True, width=10_000)


# ---- writing ------------------------------------------------------------------------------------

def _write_new(path, data):
    """Replace `path` with `data` through a temp file in the same folder: whole or not at all."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = f"{path}.loop-archive.tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _restore(path, text):
    """Put the archive back as it was: its old text, or no file."""
    if text is None:
        if os.path.exists(path):
            os.remove(path)
        return
    _write_new(path, text.encode("utf-8"))


def _not_config(flag, path):
    p = Path(path).resolve()
    if p == ROOT / "config" or (ROOT / "config") in p.parents:
        raise ArchiveInputError(f"{flag}: is under config/; this script never writes there")
    return p


def parser():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--forward", help="the day's forward file (results/forward/YYYY-MM-DD.json)")
    ap.add_argument("--rules", help="the rules in force (paper_rules.yaml); never archived")
    ap.add_argument("--generated", help="generated.yaml: archived entries leave it")
    ap.add_argument("--archive", required=True, help="generated-archive.yaml: appended to; a missing file is empty")
    ap.add_argument("--decisions", help="log/decisions.jsonl: the rules of its changed lines are never archived; "
                                        "a missing file is empty")
    ap.add_argument("--date", help="the loop day, YYYY-MM-DD: each entry's archived_on")
    ap.add_argument("--min-sessions", type=int, default=MIN_SESSIONS,
                    help=f"forward sessions before a rule is judged (default {MIN_SESSIONS}, a builder default)")
    ap.add_argument("--floor-only", action="store_true", help="read --archive only and print the floor line")
    return ap


def _bad(msg):
    print(f"loop_archive: bad input: {' '.join(str(msg).split())}; nothing written", file=sys.stderr)
    return 2


def main(argv=None):
    a = parser().parse_args(argv)
    if a.floor_only:
        try:
            _, entries = read_archive(a.archive)
        except ArchiveInputError as e:
            return _bad(e)
        print(f"loop_archive: {arc.floor_line(entries)}")
        return 0
    try:
        for flag in ("forward", "rules", "generated", "date"):
            if getattr(a, flag) is None:
                raise ArchiveInputError(f"{flag}: --{flag} is required (or pass --floor-only)")
        if not _iso(a.date):
            raise ArchiveInputError("date: must be a date, YYYY-MM-DD")
        if a.min_sessions < 1:
            raise ArchiveInputError("min-sessions: must be 1 or more")
        g, z = _not_config("generated", a.generated), _not_config("archive", a.archive)
        if g == z:
            raise ArchiveInputError("archive: must be another file than --generated")
        try:
            in_force = loop_log.trading_rule(paper_rules.load(a.rules))
            rif_key = loop_log.rule_key(in_force)
        except (OSError, paper_rules.RulesError, loop_log.LoopLogError, yaml.YAMLError) as e:
            raise ArchiveInputError(f"rules: {e}") from None
        decisions = []
        if a.decisions:
            try:
                decisions = loop_log.read(a.decisions)
            except (OSError, loop_log.LoopLogError) as e:
                raise ArchiveInputError(f"decisions: {e}") from None
        results = read_forward(a.forward)
        gtext, generated = read_generated(a.generated)
        ztext, archived = read_archive(a.archive)
    except ArchiveInputError as e:
        return _bad(e)

    keep = arc.protected(in_force, decisions)
    in_archive = {loop_log.rule_key(arc.rule_of(e)) for e in archived}
    moving, staying, seen, dups = [], [], set(), []
    for rule in generated:
        k = loop_log.rule_key(rule)
        if k in seen:
            continue
        seen.add(k)
        if k in in_archive:                        # archived before, left behind by a failed run (27.7, D104)
            dups.append(rule)
            continue
        if k in keep:
            staying.append((rule, "the rule in force or a rule of a changed decision; never archived"))
            continue
        v = arc.judge(results.get(k), results.get(rif_key), a.min_sessions)
        (moving if v["archive"] else staying).append((rule, v) if v["archive"] else (rule, v["why"]))

    if not moving and not dups:
        for rule, why in staying:
            print(f"loop_archive: kept {arc.label(rule)}: {why}")
        print(f"loop_archive: nothing archived on {a.date}; nothing written")
        print(f"loop_archive: {arc.floor_line(archived)}")
        return NOTHING

    new = [arc.entry(rule, a.date, v) for rule, v in moving]
    gone = {loop_log.rule_key(r) for r, _ in moving} | {loop_log.rule_key(r) for r in dups}
    gnew = without(gtext, gone)
    expect = [r for r in generated if loop_log.rule_key(r) not in gone]
    head = "" if ztext else HEADER
    sep = "\n" if ztext and not ztext.endswith("\n") else ""
    added = head + sep + dump(new) if new else ""
    try:
        if (yaml.safe_load(gnew) or []) != expect:
            raise ArchiveInputError("generated: an entry to archive is not on one line of its own; "
                                    "the file must be as scripts/loop_generate.py writes it")
        if new and (yaml.safe_load((ztext or "") + added) or []) != archived + new:
            raise ArchiveInputError("archive: the new entries would not read back as written")
    except (ArchiveInputError, yaml.YAMLError) as e:
        return _bad(e)

    try:
        if new:
            _write_new(a.archive, ((ztext or "") + added).encode("utf-8"))      # whole file, never appended (D103)
        try:
            _write_new(a.generated, gnew.encode("utf-8"))
        except OSError:
            if new:
                _restore(a.archive, ztext)            # both files or neither
            raise
    except OSError as e:
        print(f"loop_archive: cannot write ({type(e).__name__}); generated file and archive unchanged", file=sys.stderr)
        return 2
    for rule in dups:
        print(f"loop_archive: {arc.label(rule)} is already archived; taken out of {a.generated}, no second entry")
    for e in new:
        print(f"loop_archive: {a.date} archived {arc.label(arc.rule_of(e))}: {e['reason']} -> {a.archive}")
    for rule, why in staying:
        print(f"loop_archive: kept {arc.label(rule)}: {why}")
    print(f"loop_archive: archived {len(new)}; its registry lines stay counted")
    print(f"loop_archive: {arc.floor_line(archived + new)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
