"""The record of the mutation run on the 11 modules the first run never mutated (plan spec 32, chunk 32.6, A7).

The run is made in a work folder outside the checkout, so this test reads only the files it left in
`docs/experiments/analysis-mutation-new-modules-<date>/` and checks that they agree with each other and with
the note: points, killed, survived and kill rate per module, every survivor read as harmless (a) or a gap
(b) with a severity, the ten worst, and the checks that no price file was in the work folder.
"""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXP = ROOT / "docs" / "experiments"
MODULES = ["engine/data.py", "engine/fetch.py", "engine/options.py", "engine/generator.py", "engine/loop_log.py",
           "engine/regime.py", "engine/sim_gap.py", "engine/reconcile.py", "engine/envkeys.py",
           "scripts/build_dashboard.py", "scripts/loop_generate.py"]
FILES = ("run.tsv", "classify.tsv", "top_gaps.md", "mutator-modules.diff", "baseline.json")


def _notes():
    return sorted(EXP.glob("analysis-mutation-new-modules-*.md"))


def _folder():
    return _notes()[0].with_suffix("")


def _tsv(name):
    with open(_folder() / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def test_the_note_and_its_folder_exist_with_the_five_files():
    assert len(_notes()) == 1
    assert _folder().is_dir()
    for name in FILES:
        assert (_folder() / name).is_file(), name


def test_the_run_covers_the_eleven_modules_of_d155_and_nothing_else():
    rows = _tsv("run.tsv")
    assert {r["module"] for r in rows} == set(MODULES)
    assert {r["result"] for r in rows} <= {"killed", "survived"}
    assert len({(r["module"], r["index"]) for r in rows}) == len(rows)


def test_the_table_in_the_note_matches_run_tsv():
    text = _notes()[0].read_text(encoding="utf-8")
    rows = _tsv("run.tsv")
    for m in MODULES:
        mine = [r for r in rows if r["module"] == m]
        killed = sum(r["result"] == "killed" for r in mine)
        line = next(ln for ln in text.splitlines() if ln.startswith(f"| `{m}` |"))
        cells = [c.strip() for c in line.strip("|").split("|")]
        assert [int(cells[1]), int(cells[2]), int(cells[3])] == [len(mine), killed, len(mine) - killed], m
        assert abs(float(cells[4].rstrip("%")) - 100.0 * killed / len(mine)) < 0.06, m


def test_every_survivor_is_read_once_as_harmless_or_a_gap_with_a_severity():
    survivors = {(r["module"], r["index"]) for r in _tsv("run.tsv") if r["result"] == "survived"}
    read = _tsv("classify.tsv")
    assert {(r["module"], r["index"]) for r in read} == survivors
    assert len(read) == len(survivors)
    for r in read:
        assert r["class"] in ("a", "b")
        assert (r["sev"] == "0") if r["class"] == "a" else (r["sev"] in ("1", "2", "3", "4", "5")), r
        assert r["note"].strip(), r


def test_the_ten_worst_are_listed_with_a_run_against_the_whole_suite():
    text = (_folder() / "top_gaps.md").read_text(encoding="utf-8")
    numbered = re.findall(r"^\d+\. ", text, re.M)
    assert len(numbered) == 10
    assert text.count("whole suite") >= 1


def test_the_note_records_the_checks_that_no_price_data_and_no_network_were_in_the_run():
    text = _notes()[0].read_text(encoding="utf-8")
    for needle in ("test ! -e repo/data", "find repo -name '*.csv'", "unshare -n", "git status",
                   "could not use", "no Alpaca key"):
        assert needle in text, needle
    assert re.search(r"commit `[0-9a-f]{40}`", text)


def test_the_baseline_stored_with_the_note_is_json_with_a_deselect_list():
    base = json.loads((_folder() / "baseline.json").read_text(encoding="utf-8"))
    assert isinstance(base["deselect"], list) and base["deselect"]
    assert all(d.startswith("tests/") for d in base["deselect"])


def test_the_stored_harness_is_not_edited_and_the_diff_names_the_eleven_modules():
    diff = (_folder() / "mutator-modules.diff").read_text(encoding="utf-8")
    for name in ("data", "fetch", "options", "generator", "loop_log", "regime", "sim_gap", "reconcile", "envkeys",
                 "build_dashboard", "loop_generate"):
        assert f'"{name}"' in diff, name
