import json
import pytest
from engine.ledger import Ledger, LedgerError, KINDS


def test_append_and_chain(tmp_path):
    lg = Ledger(tmp_path / "l.jsonl")
    a = lg.append("decision", {"x": 1})
    b = lg.append("order", {"y": 2})
    assert a["seq"] == 1 and b["seq"] == 2 and b["prev_hash"] == a["hash"]
    assert [r["seq"] for r in lg] == [1, 2]
    assert lg.verify() == (True, None)
    assert set(a) == {"seq", "ts_utc", "kind", "payload", "prev_hash", "hash"}


def test_all_kinds_ok_unknown_refused(tmp_path):
    lg = Ledger(tmp_path / "l.jsonl")
    for k in KINDS:
        lg.append(k, {})
    with pytest.raises(LedgerError):
        lg.append("bogus", {})
    with pytest.raises(LedgerError):
        lg.append("note", "not a dict")
    with pytest.raises(LedgerError):
        lg.append("note", {"bad": float("nan")})
    assert len(list(lg)) == len(KINDS)


def test_reopen_continues_chain(tmp_path):
    p = tmp_path / "l.jsonl"
    last = Ledger(p)
    last.append("note", {"a": 1})
    r1 = last.append("note", {"a": 2})
    lg2 = Ledger(p)
    r3 = lg2.append("fill", {"a": 3})
    assert r3["seq"] == 3 and r3["prev_hash"] == r1["hash"]
    assert Ledger(p).verify() == (True, None)


@pytest.mark.parametrize("target", [1, 2, 3])
def test_tamper_detected_at_seq(tmp_path, target):
    p = tmp_path / "l.jsonl"
    lg = Ledger(p)
    for i in range(4):
        lg.append("note", {"i": i})
    lines = p.read_text().splitlines()
    rec = json.loads(lines[target - 1])
    rec["payload"]["i"] = 999
    lines[target - 1] = json.dumps(rec)
    p.write_text("\n".join(lines) + "\n")
    assert Ledger(p).verify() == (False, target)


def test_deleted_middle_line_detected(tmp_path):
    p = tmp_path / "l.jsonl"
    lg = Ledger(p)
    for i in range(3):
        lg.append("note", {"i": i})
    lines = p.read_text().splitlines()
    del lines[1]
    p.write_text("\n".join(lines) + "\n")
    assert Ledger(p).verify() == (False, 2)


def test_garbage_line_and_no_append_to_corrupt(tmp_path):
    p = tmp_path / "l.jsonl"
    Ledger(p).append("note", {})
    with open(p, "a") as f:
        f.write("not json\n")
    lg = Ledger(p)
    assert lg.verify() == (False, 2)
    with pytest.raises(LedgerError):
        lg.append("note", {})


def test_append_only_file_growth(tmp_path):
    p = tmp_path / "l.jsonl"
    lg = Ledger(p)
    lg.append("note", {"a": 1})
    before = p.read_bytes()
    lg.append("note", {"a": 2})
    assert p.read_bytes().startswith(before)
