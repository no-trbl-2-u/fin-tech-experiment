"""Append-only, hash-chained JSON Lines ledger (ADR-0008, build order step 1).

Each line is one record: seq, ts_utc, kind, payload, prev_hash, hash.
hash = sha256 of the canonical JSON of the record without the hash field.
The file is only ever opened for append. Limit: deleting trailing records
cannot be detected from the file alone (keep the last hash elsewhere).
"""
import hashlib
import json
import os
from datetime import datetime, timezone

KINDS = ("decision", "order", "fill", "refusal", "note", "reconcile")
GENESIS = "0" * 64


class LedgerError(Exception):
    pass


def _canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


def _hash(record):
    body = {k: v for k, v in record.items() if k != "hash"}
    return hashlib.sha256(_canonical(body).encode("utf-8")).hexdigest()


class Ledger:
    def __init__(self, path):
        self.path = str(path)
        self._seq = 0
        self._last = GENESIS
        self._ok = True
        if os.path.exists(self.path):
            ok, bad = self.verify()
            if ok:
                for rec in self:
                    self._seq, self._last = rec["seq"], rec["hash"]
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
        return rec

    def __iter__(self):
        if not os.path.exists(self.path):
            return
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                yield json.loads(line)

    def verify(self):
        """Return (ok, first_bad_seq). first_bad_seq is None when ok."""
        if not os.path.exists(self.path):
            return True, None
        prev, expected = GENESIS, 1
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
                    return False, expected
                prev, expected = rec["hash"], expected + 1
        return True, None
