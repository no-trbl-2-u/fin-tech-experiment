import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import pr_hold  # noqa: E402

SPEC = """# 10 — A spec

## Why

Because.

## Design

- The design.

## Chunks
Measure: 2 open · 0 closed · next A3

- [ ] **10.1** First · S · closes A1 · needs —
- [ ] **10.2** Second · M · closes A2 · needs 10.1
"""
CHUNKS_EDIT = SPEC.replace("- [ ] **10.1**", "- [x] **10.1**").replace("2 open · 0 closed", "1 open · 1 closed")
DESIGN_EDIT = SPEC.replace("- The design.", "- Another design.")


def item(path, status="modified", **extra):
    return {"path": path, "status": status, **extra}


def run_cli(stdin_bytes):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "pr_hold.py")],
                          input=stdin_bytes, capture_output=True, timeout=60)


# --- A1: hold for each kind of plot change ---

def test_hold_when_a_spec_is_added():
    assert pr_hold.decide([item("plan/11-new-thing.md", "added")]) == "hold"


@pytest.mark.parametrize("status", ["added", "modified"])
def test_hold_when_a_plot_pending_file_is_added_or_changed(status):
    assert pr_hold.decide([item("plan/pending/plot-build-loop-gaps.md", status)]) == "hold"


def test_hold_when_a_spec_changes_outside_its_chunks_section():
    assert pr_hold.decide([item("plan/10-a-spec.md", old=SPEC, new=DESIGN_EDIT)]) == "hold"


def test_hold_when_both_the_design_and_the_chunks_change():
    new = DESIGN_EDIT.replace("- [ ] **10.1**", "- [x] **10.1**")
    assert pr_hold.decide([item("plan/10-a-spec.md", old=SPEC, new=new)]) == "hold"


def test_one_plot_file_holds_a_pull_request_that_is_otherwise_code():
    items = [item("src/governor.py"), item("tests/test_governor.py"),
             item("plan/11-new-thing.md", "added")]
    assert pr_hold.decide(items) == "hold"


# --- A1: auto for code, tests, docs/ and a pending close ---

@pytest.mark.parametrize("path,status", [
    ("scripts/pr_hold.py", "added"),
    ("src/governor.py", "modified"),
    ("tests/test_pr_hold.py", "added"),
    ("tests/test_governor.py", "modified"),
    ("docs/specs/pr-hold.md", "added"),
    ("docs/adr/0034-something.md", "added"),
    ("docs/experiments/0009.md", "modified"),
    ("src/old_module.py", "removed"),
])
def test_auto_for_code_tests_and_docs(path, status):
    assert pr_hold.decide([item(path, status)]) == "auto"


@pytest.mark.parametrize("path", ["plan/pending/10.1.md", "plan/pending/09.3.md"])
def test_auto_for_a_pending_close(path):
    assert pr_hold.decide([item(path, "added")]) == "auto"


def test_auto_for_a_whole_chunk_pull_request():
    items = [item("scripts/pr_hold.py", "added"), item("tests/test_pr_hold.py", "added"),
             item("docs/specs/pr-hold.md", "added"), item("plan/pending/10.1.md", "added")]
    assert pr_hold.decide(items) == "auto"


def test_auto_when_a_spec_changes_only_inside_its_chunks_section():
    assert pr_hold.decide([item("plan/10-a-spec.md", old=SPEC, new=CHUNKS_EDIT)]) == "auto"


def test_auto_for_an_empty_list():
    assert pr_hold.decide([]) == "auto"


@pytest.mark.parametrize("path", [
    "plan/README.md", "plan/bearings.md", "plan/AUDIT.md", "plan/ARCHIVE.md",
    "plan/CURRENT-STATE.md", "plan/CANDIDATES.md", "plan/pending/README.md",
    "plan/pending/note-something.md",
])
def test_plan_files_that_are_not_specs_are_auto(path):
    assert pr_hold.decide([item(path, "modified")]) == "auto"
    assert pr_hold.decide([item(path, "added")]) == "auto"


# --- fail toward hold ---

@pytest.mark.parametrize("extra", [
    {},                                   # no text at all
    {"old": SPEC},                        # only one side
    {"new": CHUNKS_EDIT},
    {"patch": "@@ -14,3 +14,3 @@ ## Chunks\n-- [ ] **10.1**\n+- [x] **10.1**"},  # a patch proves nothing
    {"only_chunks": True},                # a caller's word is not proof
])
def test_hold_when_a_modified_spec_cannot_be_proved_chunks_only(extra):
    assert pr_hold.decide([item("plan/10-a-spec.md", **extra)]) == "hold"


@pytest.mark.parametrize("status", ["removed", "renamed", "copied", "changed", "unchanged"])
def test_hold_for_any_other_status_on_a_spec_even_with_matching_text(status):
    assert pr_hold.decide([item("plan/10-a-spec.md", status, old=SPEC, new=CHUNKS_EDIT)]) == "hold"


def test_hold_when_a_spec_is_renamed_away():
    it = item("docs/old-spec.md", "renamed", previous_filename="plan/10-a-spec.md")
    assert pr_hold.decide([it]) == "hold"


def test_hold_when_a_file_is_renamed_into_a_spec_or_a_plot():
    assert pr_hold.decide([item("plan/12-x.md", "renamed", previous_filename="notes/x.md")]) == "hold"
    assert pr_hold.decide([item("plan/pending/plot-x.md", "renamed",
                                previous_filename="plan/pending/x.md")]) == "hold"


def test_hold_when_a_rename_does_not_say_where_it_came_from():
    assert pr_hold.decide([item("src/b.py", "renamed")]) == "hold"
    assert pr_hold.decide([item("src/b.py", "copied")]) == "hold"
    assert pr_hold.decide([item("src/b.py", "renamed", previous_filename="src/a.py")]) == "auto"


def test_hold_when_a_plot_pending_file_is_removed():
    assert pr_hold.decide([item("plan/pending/plot-x.md", "removed")]) == "hold"


# --- paths: separators normalised, patterns strict ---

@pytest.mark.parametrize("path", [
    "plan\\pending\\plot-x.md", "plan\\11-new.md", "./plan/11-new.md",
    "PLAN/Pending/Plot-X.MD", "Plan/11-New.md",
])
def test_backslashes_and_case_do_not_dodge_the_rule(path):
    assert pr_hold.decide([item(path, "added")]) == "hold"


@pytest.mark.parametrize("path", [
    "plan/1-short-number.md", "plan/100-long-number.md", "plan/10.md", "plan/10-.md",
    "plan/10-spec.txt", "plan/10-spec.md.bak", "plan/sub/10-spec.md", "docs/plan/10-spec.md",
    "xplan/10-spec.md", "plan/pending/plot.md", "plan/pending/plot-.md", "plan/pending/plotter.md",
    "plan/pending/sub/plot-x.md", "plan/plot-x.md", "plan/pending/plot-x.md.orig",
    "plan/pending/replot-x.md",
])
def test_near_misses_are_not_plots(path):
    assert pr_hold.decide([item(path, "added")]) == "auto"


def test_filename_key_is_accepted_as_github_names_it():
    assert pr_hold.decide([{"filename": "plan/11-new.md", "status": "added", "sha": "abc",
                            "additions": 3}]) == "hold"
    assert pr_hold.decide([{"filename": "src/a.py", "status": "modified", "patch": "@@"}]) == "auto"


# --- spec_changed_outside_chunks ---

def test_outside_chunks_false_for_identical_and_chunks_only_edits():
    assert pr_hold.spec_changed_outside_chunks(SPEC, SPEC) is False
    assert pr_hold.spec_changed_outside_chunks(SPEC, CHUNKS_EDIT) is False
    assert pr_hold.spec_changed_outside_chunks(SPEC, SPEC + "- [ ] **10.3** Third · S\n") is False


def test_outside_chunks_ignores_line_endings_only():
    assert pr_hold.spec_changed_outside_chunks(SPEC, CHUNKS_EDIT.replace("\n", "\r\n")) is False


def test_outside_chunks_true_for_each_part_outside():
    assert pr_hold.spec_changed_outside_chunks(SPEC, DESIGN_EDIT) is True
    assert pr_hold.spec_changed_outside_chunks(SPEC, SPEC.replace("# 10 — A spec", "# 10 — B")) is True
    assert pr_hold.spec_changed_outside_chunks(SPEC, SPEC.replace("Because.", "Because. ")) is True


def test_outside_chunks_true_when_the_heading_itself_changes_or_is_missing():
    assert pr_hold.spec_changed_outside_chunks(SPEC, SPEC.replace("## Chunks", "## Chunks ")) is True
    assert pr_hold.spec_changed_outside_chunks(SPEC, SPEC.replace("## Chunks", "## chunks")) is True
    assert pr_hold.spec_changed_outside_chunks(SPEC, SPEC.replace("## Chunks", "### Chunks")) is True
    no_chunks = SPEC.split("## Chunks")[0]
    assert pr_hold.spec_changed_outside_chunks(SPEC, no_chunks) is True
    assert pr_hold.spec_changed_outside_chunks(no_chunks, no_chunks) is True


def test_outside_chunks_true_when_a_new_section_is_added_after_the_chunks():
    # A heading of level 1 or 2 ends the Chunks section, so this text is outside it.
    assert pr_hold.spec_changed_outside_chunks(SPEC, SPEC + "\n## Design, again\n\n- New design.\n") is True
    assert pr_hold.spec_changed_outside_chunks(SPEC, SPEC + "\n# Title\n") is True


def test_outside_chunks_true_when_there_are_two_chunks_headings():
    twice = SPEC + "\n## Chunks\n- [ ] more\n"
    assert pr_hold.spec_changed_outside_chunks(twice, twice.replace("more", "less")) is True


def test_a_section_after_the_chunks_is_compared():
    old = SPEC + "\n## Notes\n\nA note.\n"
    assert pr_hold.spec_changed_outside_chunks(old, old.replace("A note.", "Another.")) is True
    assert pr_hold.spec_changed_outside_chunks(old, old.replace("- [ ] **10.2**", "- [x] **10.2**")) is False
    # Moving text across the section's end is a change outside it.
    assert pr_hold.spec_changed_outside_chunks(old, old.replace("\n## Notes\n", "\n")) is True


def test_a_subheading_ends_the_chunks_section():
    # D99 (27.4): a `###` line ends the section, so what follows it is outside and compared.
    assert pr_hold.spec_changed_outside_chunks(SPEC, SPEC + "\n### Later\n\n- [ ] **10.3** Third\n") is True
    old = SPEC + "\n### Later\n\n- [ ] **10.3** Third\n"
    assert pr_hold.spec_changed_outside_chunks(old, old.replace("Third", "Fourth")) is True
    assert pr_hold.spec_changed_outside_chunks(old, old.replace("- [ ] **10.2**", "- [x] **10.2**")) is False


# --- 27.4 (A9, A10, D99): what follows the chunk list is outside it, whatever starts it ---

AFTER_CHUNKS = [
    pytest.param(" ## Design\nD\n", id="indented-atx-one-space"),
    pytest.param("  ## Design\nD\n", id="indented-atx-two-spaces"),
    pytest.param("   ## Design\nD\n", id="indented-atx-three-spaces"),
    pytest.param("Design\n------\nD\n", id="setext-h2"),
    pytest.param("Design\n======\nD\n", id="setext-h1"),
    pytest.param("##\nD\n", id="bare-atx"),
    pytest.param("###### Design\nD\n", id="atx-level-six"),
    pytest.param("## Design ##\nD\n", id="closing-hashes"),
    pytest.param("<h2>Design</h2>\nD\n", id="html-h2"),
    pytest.param("  <h2>Design</h2>\nD\n", id="indented-html-h2"),
    pytest.param("<H3 id=x>Design</H3>\nD\n", id="html-h3-upper-case"),
    pytest.param("A line of prose.\n", id="prose"),
    pytest.param("---\nD\n", id="rule"),
    pytest.param("> a quote\n", id="quote"),
    pytest.param("- a plain bullet\n", id="plain-bullet"),
]


@pytest.mark.parametrize("tail", AFTER_CHUNKS)
def test_a9_an_edit_after_the_chunks_is_outside_whatever_starts_it(tail):
    old = SPEC + "\n" + tail
    assert pr_hold.spec_changed_outside_chunks(old, old.replace("D\n", "D changed\n") if "D\n" in tail
                                               else old + "More.\n") is True
    assert pr_hold.spec_changed_outside_chunks(SPEC, old) is True
    assert pr_hold.decide([item("plan/10-a-spec.md", old=old, new=old + "More.\n")]) == "hold"


@pytest.mark.parametrize("tail", AFTER_CHUNKS)
def test_a9_a_chunk_edit_before_the_tail_is_still_chunks_only(tail):
    old = SPEC + "\n" + tail
    assert pr_hold.spec_changed_outside_chunks(old, old.replace("- [ ] **10.2**", "- [x] **10.2**")) is False


def test_a10_sub_bullets_the_measure_line_and_blanks_stay_inside():
    old = SPEC.replace("needs —\n- [ ] **10.2**", "needs —\n  - a sub-bullet\n\n    deeper text\n- [ ] **10.2**")
    new = old.replace("  - a sub-bullet", "  - a sub-bullet, edited").replace("2 open", "3 open")
    assert pr_hold.spec_changed_outside_chunks(old, new) is False
    new = old + "\n\n  - a late sub-bullet\n    - nested\n"
    assert pr_hold.spec_changed_outside_chunks(old, new) is False


def test_a10_a_preamble_line_before_the_first_chunk_is_inside():
    old = SPEC.replace("Measure:", "Some lines the spec keeps before its chunks.\nMeasure:")
    assert pr_hold.spec_changed_outside_chunks(old, old.replace("keeps", "kept")) is False
    assert pr_hold.spec_changed_outside_chunks(old, old.replace("- [ ] **10.1**", "- [x] **10.1**")) is False


def test_a10_a_setext_heading_before_the_first_chunk_is_not_a_preamble():
    old = SPEC.replace("Measure:", "Design\n------\nMeasure:")
    assert pr_hold.spec_changed_outside_chunks(old, old.replace("Design", "Design2")) is True


def test_a10_a_four_space_indented_heading_is_code_inside_a_sub_bullet():
    old = SPEC + "    ## code in a sub-bullet\n"
    assert pr_hold.spec_changed_outside_chunks(old, old + "    more\n") is False


def _chunk_specs():
    for path in sorted((ROOT / "plan").glob("[0-9][0-9]-*.md")):
        text = path.read_bytes().decode("utf-8")
        lines = text.split("\n")
        for i, line in enumerate(lines):
            if line.startswith(("- [ ] **", "- [x] **")):
                yield pytest.param(path.name, i, id=f"{path.name}:{i + 1}")


def _real_specs():
    return {p.name: p.read_bytes().decode("utf-8") for p in sorted((ROOT / "plan").glob("[0-9][0-9]-*.md"))}


REAL = _real_specs()


@pytest.mark.parametrize("name,i", list(_chunk_specs()))
def test_a10_every_real_chunk_line_can_be_deleted_or_ticked_with_auto(name, i):
    old = REAL[name]
    lines = old.split("\n")
    deleted = "\n".join(lines[:i] + lines[i + 1:])
    ticked = "\n".join(lines[:i] + [lines[i].replace("- [ ] **", "- [x] **", 1)] + lines[i + 1:])
    assert pr_hold.decide([item(f"plan/{name}", old=old, new=deleted)]) == "auto"
    assert pr_hold.decide([item(f"plan/{name}", old=old, new=ticked)]) == "auto"


# --- bad input raises in decide, exits 2 in the CLI ---

@pytest.mark.parametrize("bad", [
    {"path": "a.py", "status": "added"},              # an object, not a list
    "plan/11-x.md",
    None,
    ["plan/11-x.md"],                                  # items must be objects
    [{"status": "added"}],                             # no path
    [{"path": "a.py"}],                                # no status
    [{"path": "", "status": "added"}],
    [{"path": 3, "status": "added"}],
    [{"path": "a.py", "status": "tweaked"}],           # unknown status
    [{"path": "a.py", "status": "Added"}],
    [{"path": "a.py", "filename": "b.py", "status": "added"}],
    [{"path": "a.py", "status": "renamed", "previous_filename": 7}],
    [{"path": "plan/10-a.md", "status": "modified", "old": 1, "new": "x"}],
    [{"path": "plan/../plan/11-x.md", "status": "added"}],
    [{"path": "/plan/11-x.md", "status": "added"}],
])
def test_decide_raises_on_bad_input(bad):
    with pytest.raises(ValueError):
        pr_hold.decide(bad)


def test_a_bad_item_after_a_hold_is_still_bad_input():
    with pytest.raises(ValueError):
        pr_hold.decide([item("plan/11-new.md", "added"), {"path": "a.py"}])


# --- CLI contract: JSON list on stdin, one word on stdout, exit 0; bad input exit 2 ---

def test_cli_prints_hold_and_exits_0():
    r = run_cli(json.dumps([item("plan/11-new.md", "added")]).encode())
    assert (r.returncode, r.stdout.decode().strip(), r.stderr) == (0, "hold", b"")
    assert r.stdout in (b"hold\n", b"hold\r\n")


def test_cli_prints_auto_and_exits_0():
    r = run_cli(json.dumps([item("src/a.py"), item("plan/pending/10.1.md", "added")]).encode())
    assert (r.returncode, r.stdout.decode().strip(), r.stderr) == (0, "auto", b"")


def test_cli_empty_list_is_auto():
    r = run_cli(b"[]")
    assert (r.returncode, r.stdout.decode().strip()) == (0, "auto")


def test_cli_reads_utf8_spec_text_with_or_without_a_bom():
    payload = json.dumps([item("plan/10-a-spec.md", old=SPEC, new=CHUNKS_EDIT)],
                         ensure_ascii=False).encode("utf-8")
    for data in (payload, b"\xef\xbb\xbf" + payload):
        r = run_cli(data)
        assert (r.returncode, r.stdout.decode().strip()) == (0, "auto")
    held = json.dumps([item("plan/10-a-spec.md", old=SPEC, new=DESIGN_EDIT)],
                      ensure_ascii=False).encode("utf-8")
    assert run_cli(held).stdout.decode().strip() == "hold"


@pytest.mark.parametrize("data", [
    b"",                                        # nothing piped in
    b"   \n",
    b"not json",
    b"[{\"path\": \"a.py\", \"status\": \"added\"}",   # cut short
    b"{\"path\": \"a.py\", \"status\": \"added\"}",
    b"[{\"path\": \"a.py\"}]",
    b"[][]",                                    # two lists, as an unmerged paged reply
    b"\xff\xfe\x00[",                           # not UTF-8
])
def test_cli_bad_input_exits_2_with_stderr_and_empty_stdout(data):
    r = run_cli(data)
    assert r.returncode == 2
    assert r.stdout == b""
    assert r.stderr.decode().startswith("pr_hold: bad input")


def test_cli_rejects_arguments_without_printing_an_answer():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "pr_hold.py"), "--files", "x.json"],
                       input=b"[]", capture_output=True, timeout=60)
    assert r.returncode == 2 and r.stdout == b""


def test_main_in_process(monkeypatch, capsys):
    import io

    class Stdin:
        buffer = io.BytesIO(json.dumps([item("plan/pending/plot-x.md", "added")]).encode())

    monkeypatch.setattr(sys, "stdin", Stdin())
    assert pr_hold.main([]) == 0
    assert capsys.readouterr().out == "hold\n"


# --- 25.21 (P4-D, D54): pins. Today these files are `auto`; 25.22 (held on question 7) may flip them. ---

@pytest.mark.parametrize("path", ["config/limits.yaml", "CHARTER.md", "docs/adr/0033-review-on-pc-and-auto-merge.md",
                                  "docs/adr/0099-new.md", ".github/workflows/paper-run.yml",
                                  "config/paper_rules.yaml", ".claude/settings.json", "engine/governor.py"])
@pytest.mark.parametrize("status", ["modified", "added"])
def test_a35_pin_a_change_to_a_rule_or_limit_file_is_auto_today(path, status):
    assert pr_hold.decide([item(path, status)]) == "auto"


def test_a35_pin_removing_the_stop_flag_is_auto_today():
    assert pr_hold.decide([item("config/STOP", "removed")]) == "auto"
    assert pr_hold.decide([item("config/STOP", "modified")]) == "auto"
