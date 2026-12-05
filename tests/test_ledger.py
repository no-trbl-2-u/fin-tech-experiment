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


# --- The head record beside the ledger (plan/03-ledger-tail.md, chunk 03.1) ---

import hashlib
import os
from datetime import datetime, timezone

import engine.ledger as ledger_mod
from engine.ledger import _canonical, _hash


def _head_path(p):
    return str(p) + ".head"


def _head_bytes(rec):
    return ('{"hash":"%s","seq":%d}\n' % (rec["hash"], rec["seq"])).encode("ascii")


def test_head_after_one_append(tmp_path):
    p = tmp_path / "l.jsonl"
    rec = Ledger(p).append("note", {"a": 1})
    with open(_head_path(p), "rb") as f:
        raw = f.read()
    assert raw == _head_bytes(rec)
    assert raw == (_canonical({"seq": 1, "hash": rec["hash"]}) + "\n").encode("utf-8")
    assert json.loads(raw) == {"hash": rec["hash"], "seq": 1}


def test_head_follows_every_append(tmp_path):
    p = tmp_path / "l.jsonl"
    lg = Ledger(p)
    for i in range(6):
        rec = lg.append("note", {"i": i})
        with open(_head_path(p), "rb") as f:
            assert f.read() == _head_bytes(rec)
    last = list(lg)[-1]
    with open(_head_path(p), "rb") as f:
        assert f.read() == _head_bytes(last)
    assert last["seq"] == 6


def test_head_follows_across_reopen(tmp_path):
    p = tmp_path / "l.jsonl"
    first = Ledger(p)
    first.append("note", {"a": 1})
    r2 = first.append("note", {"a": 2})
    again = Ledger(p)
    with open(_head_path(p), "rb") as f:
        assert f.read() == _head_bytes(r2)  # opening writes nothing
    r3 = again.append("fill", {"a": 3})
    with open(_head_path(p), "rb") as f:
        assert f.read() == _head_bytes(r3)
    assert r3["seq"] == 3


def test_ledger_with_no_head_gains_one_on_next_append(tmp_path):
    p = tmp_path / "l.jsonl"
    lg = Ledger(p)
    lg.append("note", {"a": 1})
    lg.append("note", {"a": 2})
    os.remove(_head_path(p))  # a ledger as written before this chunk
    before = p.read_bytes()
    old = Ledger(p)
    assert old.verify() == (True, None)
    assert [r["seq"] for r in old] == [1, 2]
    assert not os.path.exists(_head_path(p))  # loading and verifying write nothing
    assert p.read_bytes() == before
    r3 = old.append("note", {"a": 3})
    with open(_head_path(p), "rb") as f:
        assert f.read() == _head_bytes(r3)
    after = p.read_bytes()
    assert after.startswith(before)
    assert after[len(before):].decode("utf-8") == _canonical(r3) + os.linesep
    assert Ledger(p).verify() == (True, None)


def test_refused_append_writes_no_head(tmp_path):
    p = tmp_path / "l.jsonl"
    lg = Ledger(p)
    with pytest.raises(LedgerError):
        lg.append("bogus", {})
    with pytest.raises(LedgerError):
        lg.append("note", {"bad": float("nan")})
    assert not os.path.exists(_head_path(p))
    assert not os.path.exists(p)


def test_head_is_written_to_a_temporary_file_then_replaced(tmp_path, monkeypatch):
    p = tmp_path / "l.jsonl"
    lg = Ledger(p)
    r1 = lg.append("note", {"a": 1})
    seen = []
    real_replace = os.replace

    def spy(src, dst):
        with open(src, "rb") as f:
            src_bytes = f.read()
        with open(dst, "rb") as f:
            dst_bytes = f.read()
        ledger_lines = len(p.read_bytes().splitlines())
        seen.append((str(src), str(dst), src_bytes, dst_bytes, ledger_lines))
        return real_replace(src, dst)

    monkeypatch.setattr(ledger_mod.os, "replace", spy)
    r2 = lg.append("note", {"a": 2})
    assert len(seen) == 1
    src, dst, src_bytes, dst_bytes, ledger_lines = seen[0]
    assert dst == _head_path(p)
    assert src != dst and os.path.dirname(src) == os.path.dirname(dst)
    assert src_bytes == _head_bytes(r2)  # complete before it takes the name
    assert dst_bytes == _head_bytes(r1)  # the old head stays whole until then
    assert ledger_lines == 2             # the record is in the ledger first
    assert sorted(os.listdir(tmp_path)) == ["l.jsonl", "l.jsonl.head"]


def test_crash_between_ledger_and_head_leaves_head_one_behind(tmp_path, monkeypatch):
    p = tmp_path / "l.jsonl"
    lg = Ledger(p)
    r1 = lg.append("note", {"a": 1})

    def boom(src, dst):
        raise OSError("made-up crash before the head is replaced")

    with monkeypatch.context() as m:
        m.setattr(ledger_mod.os, "replace", boom)
        with pytest.raises(OSError):
            lg.append("note", {"a": 2})
    # The record is in the ledger; the head is whole and one record behind.
    recs = list(Ledger(p))
    assert [r["seq"] for r in recs] == [1, 2]
    with open(_head_path(p), "rb") as f:
        assert f.read() == _head_bytes(r1)
    assert sorted(os.listdir(tmp_path)) == ["l.jsonl", "l.jsonl.head"]
    assert Ledger(p).verify() == (True, None)
    # The same object and a fresh one both carry on from the record on disk.
    r3 = lg.append("note", {"a": 3})
    assert r3["seq"] == 3 and r3["prev_hash"] == recs[1]["hash"]
    with open(_head_path(p), "rb") as f:
        assert f.read() == _head_bytes(r3)
    r4 = Ledger(p).append("note", {"a": 4})
    assert r4["seq"] == 4
    assert Ledger(p).verify() == (True, None)


def test_leftover_temporary_file_does_not_block_append(tmp_path):
    p = tmp_path / "l.jsonl"
    lg = Ledger(p)
    lg.append("note", {"a": 1})
    with open(_head_path(p) + ".tmp", "wb") as f:
        f.write(b"half a he")  # as a killed process would leave it
    r2 = lg.append("note", {"a": 2})
    with open(_head_path(p), "rb") as f:
        assert f.read() == _head_bytes(r2)
    assert sorted(os.listdir(tmp_path)) == ["l.jsonl", "l.jsonl.head"]


def test_record_keys_and_hash_are_unchanged(tmp_path):
    p = tmp_path / "l.jsonl"
    lg = Ledger(p)
    lg.append("decision", {"x": 1})
    lg.append("order", {"y": [1, 2], "z": {"k": None}})
    prev = "0" * 64
    for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
        rec = json.loads(line)
        assert set(rec) == {"seq", "ts_utc", "kind", "payload", "prev_hash", "hash"}
        body = {k: v for k, v in rec.items() if k != "hash"}
        canon = json.dumps(body, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=True, allow_nan=False)
        assert rec["hash"] == hashlib.sha256(canon.encode("utf-8")).hexdigest()
        assert rec["hash"] == _hash(rec)
        assert line == _canonical(rec)
        assert rec["seq"] == n and rec["prev_hash"] == prev
        prev = rec["hash"]


# The three lines below were written by engine/ledger.py as it was before the head
# record existed (commit bf07602), with the clock pinned as in the test.
_GOLDEN_LINES = (
    '{"hash":"4b0a9947ac06f6e59650e6db7caf6731e108584d52a0dabb1732d0548335aa1c",'
    '"kind":"decision","payload":{"sym":"ZZZ","w":0.25},'
    '"prev_hash":"0000000000000000000000000000000000000000000000000000000000000000",'
    '"seq":1,"ts_utc":"2020-01-02T03:04:05.678901+00:00"}',
    '{"hash":"7f66165df1406ebf6ac23546ed2d843e1f52555d680cacedd525d0fdba094c92",'
    '"kind":"order","payload":{"id":"made-up-1","note":"caf\\u00e9","qty":3},'
    '"prev_hash":"4b0a9947ac06f6e59650e6db7caf6731e108584d52a0dabb1732d0548335aa1c",'
    '"seq":2,"ts_utc":"2020-01-02T03:04:05.678901+00:00"}',
    '{"hash":"220b4a79a38d3a67d4ce16ca25035cf6091a87016f8b3c66ce56c88612540b21",'
    '"kind":"note","payload":{},'
    '"prev_hash":"7f66165df1406ebf6ac23546ed2d843e1f52555d680cacedd525d0fdba094c92",'
    '"seq":3,"ts_utc":"2020-01-02T03:04:05.678901+00:00"}',
)


class _FixedClock:
    @staticmethod
    def now(tz=None):
        return datetime(2020, 1, 2, 3, 4, 5, 678901, tzinfo=timezone.utc)


def test_ledger_file_is_byte_for_byte_what_the_old_code_wrote(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger_mod, "datetime", _FixedClock)
    p = tmp_path / "l.jsonl"
    lg = Ledger(p)
    lg.append("decision", {"sym": "ZZZ", "w": 0.25})
    lg.append("order", {"id": "made-up-1", "qty": 3, "note": "café"})
    Ledger(p).append("note", {})
    # The ledger file is opened in text mode, so the line end is the platform's.
    want = "".join(line + os.linesep for line in _GOLDEN_LINES).encode("ascii")
    assert p.read_bytes() == want
    assert hashlib.sha256(want.replace(b"\r\n", b"\n")).hexdigest() == (
        "6e02c7c2648300e7c7c80df43a67bfdcac7b2d52169035544437a720a97b44ea")
    with open(_head_path(p), "rb") as f:
        assert f.read() == (
            b'{"hash":"220b4a79a38d3a67d4ce16ca25035cf6091a87016f8b3c66ce56c88612540b21",'
            b'"seq":3}\n')


def test_file_written_before_the_head_existed_loads_and_verifies(tmp_path):
    p = tmp_path / "old.jsonl"
    p.write_bytes("".join(line + "\n" for line in _GOLDEN_LINES).encode("ascii"))
    before = p.read_bytes()
    lg = Ledger(p)
    assert lg.verify() == (True, None)
    assert [r["seq"] for r in lg] == [1, 2, 3]
    assert p.read_bytes() == before and os.listdir(tmp_path) == ["old.jsonl"]
    r4 = lg.append("note", {"more": 1})
    assert r4["seq"] == 4 and r4["prev_hash"] == json.loads(_GOLDEN_LINES[2])["hash"]
    assert p.read_bytes().startswith(before)
    with open(_head_path(p), "rb") as f:
        assert f.read() == _head_bytes(r4)
    assert Ledger(p).verify() == (True, None)
