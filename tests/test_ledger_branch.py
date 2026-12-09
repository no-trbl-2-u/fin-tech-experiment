import shutil

from engine.ledger import Ledger
from engine.ledger_branch import NO_NEW, main, prepare_update


def make(path, n):
    led = Ledger(path)
    for i in range(n):
        led.append("note", {"i": i})
    return path


def test_first_run_with_no_remote_ok(tmp_path):
    new = make(tmp_path / "new.jsonl", 2)
    assert prepare_update(None, new)[0]
    assert prepare_update(tmp_path / "absent.jsonl", new)[0]


def test_strict_extension_ok(tmp_path):
    old = make(tmp_path / "old.jsonl", 2)
    new = tmp_path / "new.jsonl"
    shutil.copy(old, new)
    Ledger(new).append("note", {"more": 1})
    ok, why = prepare_update(old, new)
    assert ok and "1 record" in why


def test_equal_file_refused_as_no_new(tmp_path):
    old = make(tmp_path / "old.jsonl", 2)
    new = tmp_path / "new.jsonl"
    shutil.copy(old, new)
    assert prepare_update(old, new) == (False, NO_NEW)
    assert main([str(old), str(new)]) == 3


def test_shorter_new_refused(tmp_path):
    new = make(tmp_path / "new.jsonl", 2)
    old = tmp_path / "old.jsonl"
    shutil.copy(new, old)
    Ledger(old).append("note", {"x": 1})
    ok, why = prepare_update(old, new)
    assert not ok and "extension" in why


def test_divergent_history_refused(tmp_path):
    old = make(tmp_path / "old.jsonl", 2)
    new = tmp_path / "new.jsonl"
    Ledger(new).append("note", {"i": "different"})
    Ledger(new).append("note", {"i": 1})
    Ledger(new).append("note", {"i": 2})
    ok, why = prepare_update(old, new)
    assert not ok and "extension" in why
    assert main([str(old), str(new)]) == 1


def test_broken_remote_chain_refused(tmp_path):
    old = make(tmp_path / "old.jsonl", 3)
    new = tmp_path / "new.jsonl"
    shutil.copy(old, new)
    Ledger(new).append("note", {"more": 1})
    old.write_text(old.read_text().replace('"i":1', '"i":9'))
    ok, why = prepare_update(old, new)
    assert not ok and "remote" in why and "hash chain" in why


def test_broken_new_chain_refused(tmp_path):
    old = make(tmp_path / "old.jsonl", 1)
    new = tmp_path / "new.jsonl"
    shutil.copy(old, new)
    Ledger(new).append("note", {"more": 1})
    new.write_text(new.read_text().replace('"more":1', '"more":2'))
    ok, why = prepare_update(old, new)
    assert not ok and "new" in why


def test_missing_or_empty_new_refused(tmp_path):
    assert not prepare_update(None, tmp_path / "nope.jsonl")[0]
    (tmp_path / "e.jsonl").write_text("")
    assert prepare_update(None, tmp_path / "e.jsonl") == (False, NO_NEW)


def test_27_8_a16_empty_incoming_with_a_stored_ledger_is_refused_exit_1(tmp_path, capsys):
    old = make(tmp_path / "old.jsonl", 3)
    new = tmp_path / "new.jsonl"
    new.write_bytes(b"")
    ok, why = prepare_update(old, new)
    assert not ok and why != NO_NEW and "empty" in why
    assert main([str(old), str(new)]) == 1


def test_27_8_a16_empty_incoming_with_no_stored_ledger_is_still_no_new_exit_3(tmp_path):
    new = tmp_path / "new.jsonl"
    new.write_bytes(b"")
    assert prepare_update(tmp_path / "absent.jsonl", new) == (False, NO_NEW)
    assert main([str(tmp_path / "absent.jsonl"), str(new)]) == 3
    empty_old = tmp_path / "old.jsonl"
    empty_old.write_bytes(b"")
    assert prepare_update(empty_old, new) == (False, NO_NEW)             # an empty stored ledger is no ledger


def test_garbage_remote_refused(tmp_path):
    old = tmp_path / "old.jsonl"
    old.write_text("not json\n")
    new = make(tmp_path / "new.jsonl", 1)
    assert not prepare_update(old, new)[0]


# --- The head record beside a ledger (spec 03, complete; plan/bearings.md, chunk 03.2) ---

def test_old_with_no_head_and_new_with_one_ok(tmp_path):
    # The workflow's shape: the stored ledger is the file alone; the run's copy
    # gains a head record when the run appends.
    src = make(tmp_path / "src.jsonl", 2)
    old, new = tmp_path / "old.jsonl", tmp_path / "new.jsonl"
    shutil.copy(src, old)
    shutil.copy(src, new)
    Ledger(new).append("note", {"more": 1})
    assert not (tmp_path / "old.jsonl.head").exists()
    assert (tmp_path / "new.jsonl.head").exists()
    assert Ledger(old).tail_state() == "unchecked"
    assert Ledger(new).tail_state() == "checked"
    ok, why = prepare_update(old, new)
    assert ok and "1 record" in why
    assert main([str(old), str(new)]) == 0


def test_new_cut_short_beside_its_head_refused(tmp_path):
    src = make(tmp_path / "src.jsonl", 2)
    old, new = tmp_path / "old.jsonl", tmp_path / "new.jsonl"
    shutil.copy(src, old)
    shutil.copy(src, new)
    Ledger(new).append("note", {"more": 1})
    Ledger(new).append("note", {"more": 2})
    lines = new.read_bytes().splitlines(keepends=True)
    new.write_bytes(b"".join(lines[:3]))  # still a strict extension of old, one record lost
    ok, why = prepare_update(old, new)
    assert not ok and why == "new ledger hash chain fails at seq 4"
    assert main([str(old), str(new)]) == 1
    # Without the head record the same file would pass: the head is what catches it.
    (tmp_path / "new.jsonl.head").unlink()
    assert prepare_update(old, new)[0]


def test_new_ledger_missing_beside_its_head_still_reported_as_missing(tmp_path):
    new = make(tmp_path / "new.jsonl", 2)
    new.unlink()
    assert prepare_update(None, new) == (False, "new ledger file is missing")


def test_a43_the_check_is_the_same_with_or_without_head_files(tmp_path):
    # The runner holds ledger.jsonl alone (no .head beside either file); the step still demands a strict extension.
    old = make(tmp_path / "old.jsonl", 3)
    new = tmp_path / "new.jsonl"
    shutil.copy(old, new)
    Ledger(new).append("note", {"more": 1})
    for p in (old, new):
        (tmp_path / (p.name + ".head")).unlink()
    assert prepare_update(old, new)[0]
    assert prepare_update(old, old) == (False, NO_NEW)
    cut = tmp_path / "cut.jsonl"                           # a new ledger shorter than the branch's: refused
    cut.write_bytes(b"".join(new.read_bytes().splitlines(keepends=True)[:2]))
    ok, why = prepare_update(old, cut)
    assert not ok and "extension" in why
    other = tmp_path / "other.jsonl"                       # another history: refused
    Ledger(other).append("note", {"i": "x"})
    for i in range(4):
        Ledger(other).append("note", {"i": i})
    ok, why = prepare_update(old, other)
    assert not ok and "extension" in why
