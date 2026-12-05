"""Append-only, hash-chained JSON Lines ledger (ADR-0008, build order step 1).

Each line is one record: seq, ts_utc, kind, payload, prev_hash, hash.
hash = sha256 of the canonical JSON of the record without the hash field.
The file is only ever opened for append.

After each append the last record's seq and hash are also written to a head
record beside the ledger, at the ledger's path plus ".head" (HEAD_SUFFIX). It
is one line of canonical JSON and a newline: {"hash":"<64 hex>","seq":<n>}.

verify() checks the chain first, then the head record: a ledger whose last
records were removed, or cut and written again, fails when its head record is
there. With no head record the tail is not checked and verify() answers as it
always did; tail_state() says which ("checked", "unchecked" or "failed").
Limit: a ledger with no head record, or one whose ledger file and head record
were both removed or both rewritten, cannot be told from a whole one by these
two files. Spec: docs/specs/ledger.md.
"""
import hashlib
import json
import os
from datetime import datetime, timezone

KINDS = ("decision", "order", "fill", "refusal", "note", "reconcile")
GENESIS = "0" * 64
HEAD_SUFFIX = ".head"
_BAD_HEAD = "bad"       # a head record that is there but cannot be used
_HEAD_MAX_BYTES = 1024  # a real head record is under 100 bytes
_HEX = frozenset("0123456789abcdef")


class LedgerError(Exception):
    pass


def _canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


def _hash(record):
    body = {k: v for k, v in record.items() if k != "hash"}
    return hashlib.sha256(_canonical(body).encode("utf-8")).hexdigest()


def _write_head(ledger_path, seq, last_hash):
    """Write the head record beside the ledger, whole or not at all.

    The line goes to a temporary file in the same folder, is synced, and then
    takes the head's name with os.replace, so a reader sees the old head or the
    new one and never half of either. Bytes, not text: the line ends in one
    line feed on every OS.
    """
    head = ledger_path + HEAD_SUFFIX
    tmp = head + ".tmp"
    data = (_canonical({"hash": last_hash, "seq": seq}) + "\n").encode("utf-8")
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, head)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _read_head(ledger_path):
    """Return None (no head record), (seq, hash), or _BAD_HEAD.

    Fails closed: anything at the head's path that is not one JSON object with
    exactly a whole-number "seq" of 1 or more and a "hash" of 64 lower-case hex
    characters is _BAD_HEAD, never "no head record". The text is parsed, not
    compared as bytes, so a line end turned into CRLF by a checkout still reads.
    The temporary file (<head>.tmp) is never looked at.
    """
    head = ledger_path + HEAD_SUFFIX
    if not os.path.lexists(head):
        return None
    try:
        with open(head, "rb") as f:
            raw = f.read(_HEAD_MAX_BYTES + 1)
        if len(raw) > _HEAD_MAX_BYTES:
            return _BAD_HEAD
        obj = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError, RecursionError):
        return _BAD_HEAD
    if type(obj) is not dict or set(obj) != {"hash", "seq"}:
        return _BAD_HEAD
    seq, last_hash = obj["seq"], obj["hash"]
    if type(seq) is not int or seq < 1:
        return _BAD_HEAD
    if type(last_hash) is not str or len(last_hash) != 64 or not set(last_hash) <= _HEX:
        return _BAD_HEAD
    return seq, last_hash


class Ledger:
    def __init__(self, path):
        self.path = str(path)
        self._seq = 0
        self._last = GENESIS
        self._ok = True
        # A head record with no ledger file is a ledger cut to nothing, so the
        # check runs when either file is there.
        if os.path.exists(self.path) or os.path.lexists(self.path + HEAD_SUFFIX):
            ok, _bad, _tail, seq, last = self._check()
            if ok:
                self._seq, self._last = seq, last
            else:
                self._ok = False

    def append(self, kind, payload):
        if kind not in KINDS:
            raise LedgerError(f"unknown kind: {kind!r}")
        if not isinstance(payload, dict):
            raise LedgerError("payload must be a dict")
        if not self._ok:
            raise LedgerError("existing ledger fails verification; refusing to append")
        rec = {
            "seq": self._seq + 1,
            "ts_utc": datetime.now(timezone.utc).isoformat(),
            "kind": kind,
            "payload": payload,
            "prev_hash": self._last,
        }
        try:
            rec["hash"] = _hash(rec)
            line = _canonical(rec)
        except (TypeError, ValueError) as e:
            raise LedgerError(f"payload not JSON-serialisable: {e}")
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
            f.flush()
            os.fsync(f.fileno())
        self._seq, self._last = rec["seq"], rec["hash"]
        # The record is on disk first, the head second: a crash between the two
        # leaves the head one record behind, never ahead of the file.
        _write_head(self.path, rec["seq"], rec["hash"])
        return rec

    def __iter__(self):
        if not os.path.exists(self.path):
            return
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                yield json.loads(line)

    def verify(self):
        """Return (ok, first_bad_seq). first_bad_seq is None when ok.

        The chain is checked first and a chain failure is returned as it always
        was. Then the head record, if there is one (last = the file's last seq,
        0 for an empty or missing file; s, h = the head record's seq and hash):
          last < s                      -> (False, last + 1), the first missing record
          the record at s has another hash -> (False, s), cut and written again
          the record at s has hash h    -> ok (the file may be ahead of the head)
          head unreadable or malformed  -> (False, last + 1)
        No head record: the tail is not checked, and the answer is the chain's.
        """
        return self._check()[:2]

    def tail_state(self):
        """Say whether the ledger's tail was checked against its head record.

        "checked": there is a head record and verify() passes.
        "unchecked": there is no head record and verify() passes; records
          removed from the end of the file would not have been seen.
        "failed": verify() fails, for the chain or for the head record.
        Reads the files as they are now, like verify(); writes nothing.
        """
        return self._check()[2]

    def _check(self):
        """Return (ok, first_bad_seq, tail_state, last_seq, last_hash)."""
        head = _read_head(self.path)
        head_seq = head[0] if isinstance(head, tuple) else None
        prev, expected, hash_at_head = GENESIS, 1, None
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                for line in f:
                    try:
                        rec = json.loads(line)
                        good = (
                            isinstance(rec, dict)
                            and rec.get("seq") == expected
                            and rec.get("kind") in KINDS
                            and rec.get("prev_hash") == prev
                            and rec.get("hash") == _hash(rec)
                        )
                    except (ValueError, TypeError):
                        good = False
                    if not good:
                        return False, expected, "failed", None, None
                    if expected == head_seq:
                        hash_at_head = rec["hash"]
                    prev, expected = rec["hash"], expected + 1
        last = expected - 1
        if head is None:
            return True, None, "unchecked", last, prev
        if head == _BAD_HEAD or last < head_seq:
            return False, last + 1, "failed", None, None
        if hash_at_head != head[1]:
            return False, head_seq, "failed", None, None
        return True, None, "checked", last, prev
