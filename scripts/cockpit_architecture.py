#!/usr/bin/env python3
"""Write cockpit/public/architecture.json for the cockpit's #architecture view (spec 41, A16; plot-reason-sheet A?step).

    python3 scripts/cockpit_architecture.py            write the file
    python3 scripts/cockpit_architecture.py --check    exit 1 when the committed file differs from a fresh run

WHAT THIS HOLDS. The structure: the four tracks and their order, the eight steps from trigger to report and which of
them every track shares, the pictures a card may use and the limits on a cell. The words and facts of each cell live in
cockpit/architecture.src.json, written by hand from the code. This script copies them, and fails when:
  - a cell is missing, or one is there that the structure does not have;
  - a text is not one or two plain sentences, a cell has more than three facts, or a picture is not in PICTURES;
  - a file a cell names does not exist;
  - a check of the cell fails: each check is {"file", "contains"} or {"file", "absent"}, a string that must (or must
    not) be in that file today. That is how a time, a prefix or a branch name in a text stays tied to the file that
    holds it. Checks are not copied to the output.
It imports no track module and names no track script: the lane data is in the JSON source, so a change of a track's
files is a change of that file, and the track-isolation tests need no exception. Read only: nothing here edits a config,
a workflow or an engine file. No limit value is written anywhere: the limits are in cockpit/public/limits.json.

OUTPUT SHAPE (cockpit/public/architecture.json):
  {
    "tracks": [ {"key": "etf"|"stock"|"crypto"|"options", "label"} x4, in this order ],
    "steps":  [ eight, in this order: when, reads, decides, governor, order, broker, ledger, cockpit ],
    "schedules": {"etf_order_run": "minute hour * * days"}   a workflow's one cron line, as written (see SCHEDULES)
  }
  A step is {"key", "label", "shared": true, "cell": CELL}   when every track shares it (governor, broker, cockpit), or
            {"key", "label", "shared": false, "cells": {"etf": CELL, "stock": CELL, "crypto": CELL, "options": CELL}}.
  A CELL is {
    "title":        the card's headline,
    "text":         one or two plain sentences,
    "facts":        up to three {"label", "value"},
    "picture":      "clock" | "flow" | "file" | "gate" | "legs" | "pots" | "chain",
    "picture_data": what that picture draws, by kind (below),
    "files":        repo-relative paths that implement the cell (the test checks each exists)
  }
  picture_data by picture (no price, no limit value, no account figure is ever in it):
    clock  {"bands": [{"from": "HH:MM", "to": "HH:MM", "label"}], "marks": [{"at": "HH:MM", "label"}], "note"}  UTC
    flow   {"inputs": [text], "outputs": [{"title", "sub"}]}
    file   {"name", "keys": [text]}                   the keys of the file, not their values
    gate   {"checks": [text], "verdicts": ["allowed", "refused"]}
    legs   {"legs": [{"kind": "target"|"entry"|"stop", "label", "note", "order": true|false}]}   top to bottom
    pots   {"pots": [{"track", "label", "id_prefix"}]}
    chain  {"fields": [text], "blocks": [text]}       the fields of a line, the kinds of line to draw
SCHEDULES. The source's "schedules" names, for each key of SCHEDULES, {"file", "cron"}: a workflow file and its cron line.
The generator fails unless that file holds exactly one cron line and it is this one, and copies only the cron text. The
cockpit's ledgers check reads `etf_order_run` to know when the daily ETF run next writes its fills (a fill of that run is
written at its next run, not when the order fills), so the page types no time of its own.

A shared step has one cell and one file list. A step with a cell for each track must differ in files on at least one
track: tests/test_cockpit_architecture.py fails on a step whose per-track file lists are all the same.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "cockpit" / "architecture.src.json"
OUT = ROOT / "cockpit" / "public" / "architecture.json"

TRACKS = (("etf", "ETF"), ("stock", "Stock"), ("crypto", "Crypto"), ("options", "Options"))
STEPS = (("when", "When", False), ("reads", "Reads", False), ("decides", "Decides", False),
         ("governor", "Governor", True), ("order", "Order", False), ("broker", "Broker", True),
         ("ledger", "Ledger", False), ("cockpit", "Cockpit", True))
SCHEDULES = ("etf_order_run",)
CRON_LINE = re.compile(r'^\s*-\s*cron:\s*"([^"]+)"', re.M)
PICTURES = ("clock", "flow", "file", "gate", "legs", "pots", "chain")
MAX_FACTS = 3
MAX_SENTENCES = 2
CELL_KEYS = ("title", "text", "facts", "picture", "picture_data", "files")
PICTURE_DATA_KEYS = {"clock": {"bands", "marks", "note"}, "flow": {"inputs", "outputs"}, "file": {"name", "keys"},
                      "gate": {"checks", "verdicts"}, "legs": {"legs"}, "pots": {"pots"}, "chain": {"fields", "blocks"}}


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def _text_of(root, rel):
    p = root / rel
    return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else None


def problems_in_cell(where, cell, root):
    """What is wrong with one source cell (a list of sentences). `root` is the repo root the files are read from."""
    bad = []
    if not isinstance(cell, dict):
        return [f"{where}: not an object"]
    extra = set(cell) - set(CELL_KEYS) - {"checks"}
    missing = set(CELL_KEYS) - set(cell)
    if extra:
        bad.append(f"{where}: unknown key(s) {sorted(extra)}")
    if missing:
        bad.append(f"{where}: missing key(s) {sorted(missing)}")
        return bad
    if not isinstance(cell["title"], str) or not cell["title"].strip():
        bad.append(f"{where}: no title")
    text = cell["text"]
    if not isinstance(text, str) or not text.strip():
        bad.append(f"{where}: no text")
    elif not 1 <= len(sentences(text)) <= MAX_SENTENCES:
        bad.append(f"{where}: text is not one or two sentences")
    facts = cell["facts"]
    if not isinstance(facts, list) or len(facts) > MAX_FACTS:
        bad.append(f"{where}: more than {MAX_FACTS} facts")
    else:
        for f in facts:
            if not (isinstance(f, dict) and set(f) == {"label", "value"}
                    and all(isinstance(f[k], str) and f[k].strip() for k in f)):
                bad.append(f"{where}: a fact is not {{label, value}} text")
    if cell["picture"] not in PICTURES:
        bad.append(f"{where}: picture {cell['picture']!r} is not one of {PICTURES}")
    elif not (isinstance(cell["picture_data"], dict) and set(cell["picture_data"]) == PICTURE_DATA_KEYS[cell["picture"]]):
        bad.append(f"{where}: picture_data keys must be {sorted(PICTURE_DATA_KEYS[cell['picture']])}")
    files = cell["files"]
    if not isinstance(files, list) or not files or not all(isinstance(f, str) for f in files):
        bad.append(f"{where}: files must be a non-empty list of paths")
    else:
        for f in files:
            if not (root / f).is_file():
                bad.append(f"{where}: file {f} does not exist")
    for c in cell.get("checks", []):
        body = _text_of(root, c.get("file", ""))
        if body is None:
            bad.append(f"{where}: check names a missing file {c.get('file')}")
        elif "contains" in c and c["contains"] not in body:
            bad.append(f"{where}: {c['file']} does not contain {c['contains']!r}")
        elif "absent" in c and c["absent"] in body:
            bad.append(f"{where}: {c['file']} contains {c['absent']!r}")
        elif not ({"contains"} & set(c) or {"absent"} & set(c)):
            bad.append(f"{where}: a check needs contains or absent")
    return bad


def problems_in_schedules(schedules, root):
    """What is wrong with the source's schedules (a list of sentences)."""
    if not isinstance(schedules, dict) or set(schedules) != set(SCHEDULES):
        return [f"schedules: needs exactly {list(SCHEDULES)}"]
    bad = []
    for key in SCHEDULES:
        s = schedules[key]
        if not (isinstance(s, dict) and set(s) == {"file", "cron"} and all(isinstance(s[k], str) for k in s)):
            bad.append(f"schedules.{key}: not {{file, cron}} text")
            continue
        body = _text_of(root, s["file"])
        if body is None:
            bad.append(f"schedules.{key}: names a missing file {s['file']}")
            continue
        crons = CRON_LINE.findall(body)
        if crons != [s["cron"]]:
            bad.append(f"schedules.{key}: {s['file']} has the cron line(s) {crons}, not only {s['cron']!r}")
    return bad


def _clean(cell):
    return {k: cell[k] for k in CELL_KEYS}


def build(src=None, root=None):
    """The file's content as a dict. Raises ValueError listing every problem when the source is wrong."""
    root = Path(root or ROOT)
    if src is None:
        src = json.loads(Path(root / "cockpit" / "architecture.src.json").read_text(encoding="utf-8"))
    cells = src.get("cells", {})
    bad, steps = [], []
    for key, label, shared in STEPS:
        c = cells.get(key)
        if shared:
            bad += problems_in_cell(key, c, root)
            steps.append({"key": key, "label": label, "shared": True, "cell": _clean(c) if not bad else None})
            continue
        if not isinstance(c, dict) or set(c) != {t for t, _ in TRACKS}:
            bad.append(f"{key}: needs exactly one cell for each of {[t for t, _ in TRACKS]}")
            continue
        for t, _ in TRACKS:
            bad += problems_in_cell(f"{key}.{t}", c[t], root)
        steps.append({"key": key, "label": label, "shared": False,
                      "cells": {t: _clean(c[t]) for t, _ in TRACKS} if not bad else None})
    unknown = set(cells) - {k for k, _, _ in STEPS}
    if unknown:
        bad.append(f"unknown step(s) {sorted(unknown)}")
    bad += problems_in_schedules(src.get("schedules"), root)
    if bad:
        raise ValueError("\n".join(bad))
    return {"tracks": [{"key": k, "label": lab} for k, lab in TRACKS], "steps": steps,
            "schedules": {k: src["schedules"][k]["cron"] for k in SCHEDULES}}


def render(data):
    """The file's exact text: indented JSON, a final line feed."""
    return json.dumps(data, indent=2, ensure_ascii=True) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="exit 1 when the file differs from a fresh run")
    ap.add_argument("--out", default=str(OUT), help="the file to write or check")
    args = ap.parse_args(argv)
    try:
        text = render(build())
    except ValueError as e:
        print(f"architecture source is wrong:\n{e}")
        return 1
    out = Path(args.out)
    if args.check:
        have = out.read_text(encoding="utf-8") if out.exists() else None
        if have != text:
            print(f"{out} differs from a fresh run: python3 scripts/cockpit_architecture.py")
            return 1
        print(f"{out} matches the source")
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
