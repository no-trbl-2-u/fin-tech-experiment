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


# --- The head record beside the ledger (spec 03, complete; plan/bearings.md, chunk 03.1) ---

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


# --- verify() reads the head record (spec 03, complete; plan/bearings.md, chunk 03.2) ---

import shutil

REFUSAL = "existing ledger fails verification; refusing to append"


def _make(p, n):
    lg = Ledger(p)
    return [lg.append("note", {"i": i}) for i in range(n)]


def _keep_lines(p, n):
    """Cut the ledger file down to its first n lines. The head record is left alone."""
    lines = p.read_bytes().splitlines(keepends=True)
    p.write_bytes(b"".join(lines[:n]))


def _write_head(p, seq, hash_, end=b"\n"):
    with open(_head_path(p), "wb") as f:
        f.write(('{"hash":"%s","seq":%d}' % (hash_, seq)).encode("ascii") + end)


def _state(p):
    """What a fresh Ledger on p reports: (verify(), tail_state())."""
    lg = Ledger(p)
    got = lg.verify()
    assert isinstance(got, tuple) and len(got) == 2  # the two-value return is a contract
    return got, lg.tail_state()


def _assert_append_refused(p):
    """A failed ledger refuses append exactly as a broken chain does, and writes nothing."""
    ledger_before = p.read_bytes() if os.path.isfile(p) else None
    head = _head_path(p)
    head_before = open(head, "rb").read() if os.path.isfile(head) else None
    names_before = sorted(os.listdir(os.path.dirname(str(p))))
    lg = Ledger(p)
    with pytest.raises(LedgerError) as e:
        lg.append("note", {"more": 1})
    assert str(e.value) == REFUSAL
    assert sorted(os.listdir(os.path.dirname(str(p)))) == names_before
    assert (p.read_bytes() if os.path.isfile(p) else None) == ledger_before
    assert (open(head, "rb").read() if os.path.isfile(head) else None) == head_before


def _assert_reopen_and_append_ok(p, want_seq):
    rec = Ledger(p).append("fill", {"after": "reopen"})
    assert rec["seq"] == want_seq
    with open(_head_path(p), "rb") as f:
        assert f.read() == _head_bytes(rec)
    assert _state(p) == ((True, None), "checked")
    assert [r["seq"] for r in Ledger(p)] == list(range(1, want_seq + 1))


def test_refusal_message_is_the_one_a_broken_chain_gives(tmp_path):
    p = tmp_path / "l.jsonl"
    _make(p, 2)
    os.remove(_head_path(p))
    with open(p, "a") as f:
        f.write("not json\n")
    with pytest.raises(LedgerError) as e:
        Ledger(p).append("note", {})
    assert str(e.value) == REFUSAL


# A2: the cases of the Design, one test each.

def test_tail_removed_fails_verify_at_first_missing_record(tmp_path):
    p = tmp_path / "l.jsonl"
    _make(p, 5)
    _keep_lines(p, 3)
    assert _state(p) == ((False, 4), "failed")
    _assert_append_refused(p)


def test_tail_removed_by_one_record_fails_verify(tmp_path):
    p = tmp_path / "l.jsonl"
    _make(p, 5)
    _keep_lines(p, 4)
    assert _state(p) == ((False, 5), "failed")
    _assert_append_refused(p)


def test_tail_cut_and_written_again_fails_verify_at_the_head_seq(tmp_path):
    p, q = tmp_path / "l.jsonl", tmp_path / "other.jsonl"
    _make(p, 5)
    # Keep records 1 and 2, then write three other records after them.
    q.write_bytes(b"".join(p.read_bytes().splitlines(keepends=True)[:2]))
    other = Ledger(q)
    for i in range(3):
        other.append("note", {"rewritten": i})
    p.write_bytes(q.read_bytes())
    assert Ledger(q).verify() == (True, None)  # the chain itself is whole
    assert _state(p) == ((False, 5), "failed")
    _assert_append_refused(p)


def test_tail_cut_and_written_again_longer_than_before_fails_at_the_head_seq(tmp_path):
    p, q = tmp_path / "l.jsonl", tmp_path / "other.jsonl"
    _make(p, 3)
    q.write_bytes(b"".join(p.read_bytes().splitlines(keepends=True)[:1]))
    other = Ledger(q)
    for i in range(6):
        other.append("note", {"rewritten": i})
    p.write_bytes(q.read_bytes())
    assert _state(p) == ((False, 3), "failed")
    _assert_append_refused(p)


def test_same_seq_other_hash_fails_verify_at_that_seq(tmp_path):
    p = tmp_path / "l.jsonl"
    _make(p, 3)
    _write_head(p, 3, "ab" * 32)
    assert _state(p) == ((False, 3), "failed")
    _assert_append_refused(p)


def test_file_ahead_of_head_by_one_is_ok(tmp_path):
    p = tmp_path / "l.jsonl"
    recs = _make(p, 4)
    _write_head(p, 3, recs[2]["hash"])  # as after a stop between the two writes
    assert _state(p) == ((True, None), "checked")
    _assert_reopen_and_append_ok(p, 5)


def test_file_ahead_of_head_by_many_is_ok(tmp_path):
    p = tmp_path / "l.jsonl"
    recs = _make(p, 9)
    _write_head(p, 2, recs[1]["hash"])
    assert _state(p) == ((True, None), "checked")
    _assert_reopen_and_append_ok(p, 10)


def test_file_ahead_of_head_with_other_hash_at_head_seq_fails(tmp_path):
    p = tmp_path / "l.jsonl"
    recs = _make(p, 4)
    _write_head(p, 2, recs[2]["hash"])  # a real hash, of the wrong record
    assert _state(p) == ((False, 2), "failed")
    _assert_append_refused(p)


def test_head_equal_to_last_record_is_checked(tmp_path):
    p = tmp_path / "l.jsonl"
    _make(p, 3)
    assert _state(p) == ((True, None), "checked")
    _assert_reopen_and_append_ok(p, 4)


def test_head_ahead_of_file_fails_at_first_missing_record(tmp_path):
    p = tmp_path / "l.jsonl"
    _make(p, 2)
    _write_head(p, 7, "cd" * 32)
    assert _state(p) == ((False, 3), "failed")
    _assert_append_refused(p)


def test_unreadable_head_fails_verify(tmp_path):
    p = tmp_path / "l.jsonl"
    _make(p, 3)
    with open(_head_path(p), "wb") as f:
        f.write(b"half a he")
    assert _state(p) == ((False, 4), "failed")
    _assert_append_refused(p)


def test_ledger_file_missing_beside_a_head_fails_verify_at_1(tmp_path):
    p = tmp_path / "l.jsonl"
    _make(p, 3)
    os.remove(p)
    assert _state(p) == ((False, 1), "failed")
    _assert_append_refused(p)
    assert not os.path.exists(p)  # it does not start again at seq 1
    assert list(Ledger(p)) == []


def test_empty_ledger_file_beside_a_head_fails_verify_at_1(tmp_path):
    p = tmp_path / "l.jsonl"
    _make(p, 3)
    p.write_bytes(b"")
    assert _state(p) == ((False, 1), "failed")
    _assert_append_refused(p)
    assert p.read_bytes() == b""


# A3: no head record, the result of verify() as it was.

def test_no_head_verifies_as_before_and_tail_is_unchecked(tmp_path):
    p = tmp_path / "old.jsonl"
    p.write_bytes("".join(line + "\n" for line in _GOLDEN_LINES).encode("ascii"))
    assert _state(p) == ((True, None), "unchecked")
    assert os.listdir(tmp_path) == ["old.jsonl"]  # looking writes nothing
    # Cut short with no head record: still passes, as it always did. Nothing can tell.
    _keep_lines(p, 2)
    assert _state(p) == ((True, None), "unchecked")
    _assert_reopen_and_append_ok(p, 3)


def test_no_files_at_all_is_ok_and_unchecked(tmp_path):
    p = tmp_path / "l.jsonl"
    assert _state(p) == ((True, None), "unchecked")
    assert os.listdir(tmp_path) == []
    _assert_reopen_and_append_ok(p, 1)


def test_empty_ledger_file_with_no_head_is_ok_and_unchecked(tmp_path):
    p = tmp_path / "l.jsonl"
    p.write_bytes(b"")
    assert _state(p) == ((True, None), "unchecked")
    _assert_reopen_and_append_ok(p, 1)


@pytest.mark.parametrize("with_head", [False, True])
def test_broken_chain_is_reported_as_before_with_or_without_a_head(tmp_path, with_head):
    p = tmp_path / "l.jsonl"
    _make(p, 4)
    if not with_head:
        os.remove(_head_path(p))
    lines = p.read_text().splitlines()
    rec = json.loads(lines[1])
    rec["payload"]["i"] = 999
    lines[1] = json.dumps(rec)
    p.write_text("\n".join(lines) + "\n")
    assert _state(p) == ((False, 2), "failed")
    _assert_append_refused(p)


def test_chain_failure_is_returned_before_any_head_failure(tmp_path):
    p = tmp_path / "l.jsonl"
    _make(p, 5)
    lines = p.read_text().splitlines()[:4]      # tail removed: head says 5
    rec = json.loads(lines[1])
    rec["payload"]["i"] = 999                    # and record 2 changed
    lines[1] = json.dumps(rec)
    p.write_text("\n".join(lines) + "\n")
    assert _state(p) == ((False, 2), "failed")
    with open(_head_path(p), "wb") as f:
        f.write(b"garbage")
    assert _state(p) == ((False, 2), "failed")


# The head record is parsed, not compared as bytes.

def test_head_with_crlf_line_end_is_read(tmp_path):
    p = tmp_path / "l.jsonl"
    recs = _make(p, 3)
    _write_head(p, 3, recs[2]["hash"], end=b"\r\n")
    assert _state(p) == ((True, None), "checked")
    _assert_reopen_and_append_ok(p, 4)


def test_head_with_crlf_still_catches_a_cut_tail(tmp_path):
    p = tmp_path / "l.jsonl"
    recs = _make(p, 3)
    _write_head(p, 3, recs[2]["hash"], end=b"\r\n")
    _keep_lines(p, 1)
    assert _state(p) == ((False, 2), "failed")


@pytest.mark.parametrize("text", [
    '{"hash":"%s","seq":3}',             # no line end
    '{"seq": 3, "hash": "%s"}\n',        # other key order and spacing
    '\n  {"hash":"%s","seq":3}\n\n',     # blank space around the object
])
def test_head_is_parsed_not_compared_as_bytes(tmp_path, text):
    p = tmp_path / "l.jsonl"
    recs = _make(p, 3)
    with open(_head_path(p), "wb") as f:
        f.write((text % recs[2]["hash"]).encode("ascii"))
    assert _state(p) == ((True, None), "checked")


_H = "ab" * 32

_BAD_HEADS = {
    "empty file": b"",
    "only a line end": b"\n",
    "not json": b"not json\n",
    "half a line": b'{"hash":"' + _H.encode() + b'","se',
    "extra key": ('{"hash":"%s","more":1,"seq":3}\n' % _H).encode(),
    "missing seq": ('{"hash":"%s"}\n' % _H).encode(),
    "missing hash": b'{"seq":3}\n',
    "empty object": b"{}\n",
    "a list": ('["%s",3]\n' % _H).encode(),
    "null": b"null\n",
    "a number": b"3\n",
    "seq as text": ('{"hash":"%s","seq":"3"}\n' % _H).encode(),
    "seq as float": ('{"hash":"%s","seq":3.0}\n' % _H).encode(),
    "seq as true": ('{"hash":"%s","seq":true}\n' % _H).encode(),
    "seq null": ('{"hash":"%s","seq":null}\n' % _H).encode(),
    "negative seq": ('{"hash":"%s","seq":-1}\n' % _H).encode(),
    "seq zero": ('{"hash":"%s","seq":0}\n' % _H).encode(),
    "hash not hex": ('{"hash":"%s","seq":3}\n' % ("zz" * 32)).encode(),
    "hash upper case": ('{"hash":"%s","seq":3}\n' % _H.upper()).encode(),
    "hash too short": ('{"hash":"%s","seq":3}\n' % _H[:-1]).encode(),
    "hash too long": ('{"hash":"%s","seq":3}\n' % (_H + "a")).encode(),
    "hash as number": b'{"hash":12,"seq":3}\n',
    "hash null": b'{"hash":null,"seq":3}\n',
    "two lines": ('{"hash":"%s","seq":3}\n{"hash":"%s","seq":3}\n' % (_H, _H)).encode(),
    "not utf-8": b"\xff\xfe\x00{",
    "NaN seq": ('{"hash":"%s","seq":NaN}\n' % _H).encode(),
    "very long": b" " * 100000 + ('{"hash":"%s","seq":3}\n' % _H).encode(),
}


@pytest.mark.parametrize("name", sorted(_BAD_HEADS))
def test_malformed_head_fails_verify_and_is_not_taken_for_no_head(tmp_path, name):
    p = tmp_path / "l.jsonl"
    recs = _make(p, 3)
    raw = _BAD_HEADS[name].replace(_H.encode(), recs[2]["hash"].encode())
    raw = raw.replace(_H.upper().encode(), recs[2]["hash"].upper().encode())
    with open(_head_path(p), "wb") as f:
        f.write(raw)
    assert _state(p) == ((False, 4), "failed")
    _assert_append_refused(p)


def test_a_directory_at_the_head_path_fails_verify(tmp_path):
    p = tmp_path / "l.jsonl"
    _make(p, 2)
    os.remove(_head_path(p))
    os.mkdir(_head_path(p))
    assert _state(p) == ((False, 3), "failed")
    lg = Ledger(p)
    with pytest.raises(LedgerError) as e:
        lg.append("note", {})
    assert str(e.value) == REFUSAL
    assert len(p.read_bytes().splitlines()) == 2 and os.path.isdir(_head_path(p))


def test_malformed_head_beside_a_missing_ledger_fails_at_1(tmp_path):
    p = tmp_path / "l.jsonl"
    with open(_head_path(p), "wb") as f:
        f.write(b"")
    assert _state(p) == ((False, 1), "failed")
    _assert_append_refused(p)
    assert not os.path.exists(p)


# A leftover temporary file is not a head record.

@pytest.mark.parametrize("leftover", [b"half a he", b"", ('{"hash":"%s","seq":99}\n' % _H).encode()])
def test_leftover_temporary_file_is_ignored_by_verify(tmp_path, leftover):
    p = tmp_path / "l.jsonl"
    _make(p, 3)
    with open(_head_path(p) + ".tmp", "wb") as f:
        f.write(leftover)
    assert _state(p) == ((True, None), "checked")
    os.remove(_head_path(p))                      # the leftover alone: no head record
    assert _state(p) == ((True, None), "unchecked")
    _assert_reopen_and_append_ok(p, 4)
    assert sorted(os.listdir(tmp_path)) == ["l.jsonl", "l.jsonl.head"]


def test_leftover_temporary_file_alone_does_not_stop_a_new_ledger(tmp_path):
    p = tmp_path / "l.jsonl"
    with open(_head_path(p) + ".tmp", "wb") as f:
        f.write(('{"hash":"%s","seq":4}\n' % _H).encode())
    assert _state(p) == ((True, None), "unchecked")
    _assert_reopen_and_append_ok(p, 1)


# tail_state() and verify() look at the files as they are now; append keeps to what
# the object saw when it was made (as it always has for a broken chain).

def test_tail_state_follows_the_files(tmp_path):
    p = tmp_path / "l.jsonl"
    lg = Ledger(p)
    assert lg.tail_state() == "unchecked"
    lg.append("note", {"a": 1})
    lg.append("note", {"a": 2})
    assert lg.tail_state() == "checked" and lg.verify() == (True, None)
    saved = tmp_path / "saved.head"
    shutil.copy(_head_path(p), saved)
    os.remove(_head_path(p))
    assert lg.tail_state() == "unchecked" and lg.verify() == (True, None)
    shutil.copy(saved, _head_path(p))
    _keep_lines(p, 1)
    assert lg.tail_state() == "failed" and lg.verify() == (False, 2)


def test_verify_and_tail_state_write_nothing(tmp_path):
    p = tmp_path / "l.jsonl"
    _make(p, 3)
    _keep_lines(p, 1)
    before = (p.read_bytes(), open(_head_path(p), "rb").read())
    lg = Ledger(p)
    lg.verify(), lg.tail_state(), list(lg)
    assert (p.read_bytes(), open(_head_path(p), "rb").read()) == before
    assert sorted(os.listdir(tmp_path)) == ["l.jsonl", "l.jsonl.head"]


def test_copy_of_ledger_and_head_together_is_checked_and_half_copy_fails(tmp_path):
    p = tmp_path / "l.jsonl"
    _make(p, 4)
    whole, half = tmp_path / "whole.jsonl", tmp_path / "half.jsonl"
    shutil.copy(p, whole)
    shutil.copy(_head_path(p), _head_path(whole))
    assert _state(whole) == ((True, None), "checked")
    half.write_bytes(b"".join(p.read_bytes().splitlines(keepends=True)[:2]))
    shutil.copy(_head_path(p), _head_path(half))
    assert _state(half) == ((False, 3), "failed")
    alone = tmp_path / "alone.jsonl"          # the ledger file alone, as paper-ledger holds it
    shutil.copy(p, alone)
    assert _state(alone) == ((True, None), "unchecked")
    _assert_reopen_and_append_ok(alone, 5)


# --- 25.26 (P4-K, A43): a ledger copied to a fresh runner without its .head file ---

def test_a43_a_ledger_copied_without_its_head_verifies_as_documented_and_grows_a_head(tmp_path):
    # Port of p4-opus t4_latch_ci.py, as a test of the head file: the CI runner gets ledger.jsonl alone.
    src, dst = tmp_path / "a" / "ledger.jsonl", tmp_path / "b" / "ledger.jsonl"
    src.parent.mkdir(), dst.parent.mkdir()
    _make(src, 4)
    shutil.copy(src, dst)
    assert os.listdir(dst.parent) == ["ledger.jsonl"]
    led = Ledger(dst)
    assert led.verify() == (True, None) and led.tail_state() == "unchecked"
    r5 = led.append("note", {"i": 4})
    assert Ledger(dst).tail_state() == "checked" and r5["seq"] == 5
    with open(_head_path(dst), "rb") as f:
        assert f.read() == _head_bytes(r5)


def test_a43_without_a_head_the_chain_is_checked_and_the_tail_is_not(tmp_path):
    src, dst = tmp_path / "a" / "ledger.jsonl", tmp_path / "b" / "ledger.jsonl"
    src.parent.mkdir(), dst.parent.mkdir()
    _make(src, 4)
    shutil.copy(src, dst)
    lines = dst.read_bytes().splitlines(keepends=True)
    dst.write_bytes(b"".join(lines[:3]))                                # the tail cut: not seen, as documented
    assert Ledger(dst).verify() == (True, None) and Ledger(dst).tail_state() == "unchecked"
    shutil.copy(src, dst)
    edited = lines[0].replace(b'"i":0', b'"i":9')
    assert edited != lines[0]
    dst.write_bytes(edited + b"".join(lines[1:]))                       # an edit in the chain: seen
    ok, bad = Ledger(dst).verify()
    assert ok is False and bad == 1 and Ledger(dst).tail_state() == "failed"
    shutil.copy(src, dst)
    assert Ledger(src).tail_state() == "checked"
    dst.write_bytes(b"".join(lines[:3]))
    shutil.copy(_head_path(src), _head_path(dst))                       # with its head the same cut is seen
    assert Ledger(dst).verify()[0] is False
