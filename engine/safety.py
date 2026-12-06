"""Latches that keep the governor's stops tripped across runs (ADR-0038, plan/13-safety-rails.md).

The governor (engine.governor.check) is pure: no file, no memory. This module is the memory. A broker
asks Safety.observe(equity, cumulative_loss_usd) for the extra account_state fields before each check.

A latch is a small JSON file beside the ledger, at "<ledger path>.latch-<kind>" (kinds: permanent_stop).
Writing it is whole-or-nothing (temporary file, then os.replace). A trip is also written to the ledger as
a note, so the hash-chained ledger shows when and why. Clearing is the owner's act: delete the file on the
PC, the way config/STOP is cleared. Nothing in this repo deletes one, and any entry at that path
(a file, a folder, anything) counts as latched.

observe() raises when it cannot read or write what it needs; the brokers turn that into a refusal.
"""
import json
import os
from datetime import datetime, timezone

PERMANENT_STOP = "permanent_stop"


class SafetyError(Exception):
    pass


def latch_path(ledger_path, kind):
    return f"{ledger_path}.latch-{kind}"


class Safety:
    def __init__(self, ledger, limits):
        path = getattr(ledger, "path", None)
        if not isinstance(path, str) or not path:
            raise SafetyError("safety needs a ledger with a path")
        self._ledger, self._limits, self._path = ledger, limits, path

    def is_latched(self, kind):
        return os.path.lexists(latch_path(self._path, kind))

    def _trip(self, kind, why, **detail):
        """Write the latch (once) and note it in the ledger."""
        if self.is_latched(kind):
            return
        target = latch_path(self._path, kind)
        rec = {"kind": kind, "why": why, "ts_utc": datetime.now(timezone.utc).isoformat(), **detail}
        tmp = target + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(rec, sort_keys=True) + "\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, target)
        except BaseException:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise
        self._ledger.append("note", {"msg": "safety_latch_set", "latch": kind, "why": why, **detail})

    def observe(self, equity, cumulative_loss_usd):
        """Trip what the numbers call for, and return the extra account_state fields for the governor."""
        if cumulative_loss_usd >= self._limits["permanent_stop_usd"]:
            self._trip(PERMANENT_STOP, "cumulative loss at or above permanent_stop_usd",
                       cumulative_loss_usd=cumulative_loss_usd, permanent_stop_usd=self._limits["permanent_stop_usd"])
        return {"permanent_stop_latched": self.is_latched(PERMANENT_STOP)}
