"""Latches that keep the governor's stops tripped across runs (ADR-0038, spec 13, plan/ARCHIVE.md).

The governor (engine.governor.check) is pure: no file, no memory. This module is the memory. A broker
asks Safety.observe(equity, cumulative_loss_usd) for the extra account_state fields before each check.

A latch is set when its file is there OR the ledger holds a "safety_latch_set" note for it with no later
"safety_latch_cleared" note (24.7, D26). The file is a small JSON file beside the ledger, at
"<ledger path>.latch-<kind>" (kinds: permanent_stop, halt); writing it is whole-or-nothing (temporary file,
then os.replace). The note is what a fresh runner with only the pushed ledger still sees. Clearing is the
owner's act and needs the clear note: scripts/clear_latch.py (owner only) calls Safety.clear, which appends the
note and removes the file. Deleting the file alone does not clear a latch whose set note is in the ledger.
Nothing the loop runs clears one. Any entry at the file's path (a file, a folder, anything) counts as latched,
and so does any state that cannot be read (a ledger that fails to read or verify, a path that cannot be
looked at): fail closed.

observe() raises when it cannot read or write what it needs; the brokers turn that into a refusal.
"""
import json
import os
from datetime import datetime, timezone

from engine.governor import drawdown_limits, drawdown_pct

PERMANENT_STOP = "permanent_stop"
HALT = "halt"                        # 22% below the equity peak (ADR-0038)
PEAK_NOTE = "safety_peak"            # ledger note: a new equity peak
DERISK_NOTES = ("safety_derisk_on", "safety_derisk_off")
LATCH_SET_NOTE = "safety_latch_set"
LATCH_CLEARED_NOTE = "safety_latch_cleared"
LATCH_KINDS = (PERMANENT_STOP, HALT)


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

    def _file_there(self, kind):
        try:
            os.lstat(latch_path(self._path, kind))
            return True
        except FileNotFoundError:
            return False
        except OSError:
            return True                      # cannot be looked at: fail closed

    def _ledger_latched(self, kind):
        """True when the ledger's last note about this latch is a set (or the ledger cannot be read or verified)."""
        try:
            verify = getattr(self._ledger, "verify", None)
            if verify is not None and verify()[0] is not True:
                return True
            latched = False
            for r in self._ledger:
                if r["kind"] != "note":
                    continue
                p = r["payload"]
                if p.get("latch") != kind:
                    continue
                if p.get("msg") == LATCH_SET_NOTE:
                    latched = True
                elif p.get("msg") == LATCH_CLEARED_NOTE:
                    latched = False
            return latched
        except Exception:
            return True                      # unreadable state: fail closed

    def is_latched(self, kind):
        return self._file_there(kind) or self._ledger_latched(kind)

    def clear(self, kind, reason):
        """The owner's clear: append the clear note, then remove the file. Returns False when nothing was latched.
        Only scripts/clear_latch.py calls this; no run does."""
        if kind not in LATCH_KINDS:
            raise SafetyError(f"unknown latch: {kind!r}")
        if not isinstance(reason, str) or not reason.strip():
            raise SafetyError("a clear needs a reason")
        if not self.is_latched(kind):
            return False
        self._ledger.append("note", {"msg": LATCH_CLEARED_NOTE, "latch": kind, "reason": reason.strip(),
                                     "cleared_at_utc": datetime.now(timezone.utc).isoformat()})
        target = latch_path(self._path, kind)
        if os.path.lexists(target):
            if os.path.isdir(target) and not os.path.islink(target):
                os.rmdir(target)
            else:
                os.remove(target)
        return True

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
        self._ledger.append("note", {"msg": LATCH_SET_NOTE, "latch": kind, "why": why, **detail})

    def _scan(self):
        """(peak equity or None, de-risk on?) as the ledger's notes say. The peak is only ever read from the
        ledger, whose hash chain makes an edit visible; it is never taken from the model."""
        peak, derisk = None, False
        for r in self._ledger:
            if r["kind"] != "note":
                continue
            msg = r["payload"].get("msg")
            if msg == PEAK_NOTE:
                v = r["payload"].get("peak_equity")
                if isinstance(v, (int, float)) and not isinstance(v, bool) and (peak is None or v > peak):
                    peak = float(v)
            elif msg in DERISK_NOTES:
                derisk = msg == "safety_derisk_on"
        return peak, derisk

    def peek_derisk(self, equity):
        """The de-risk answer observe() would give for this equity, read from the ledger's notes and written
        nowhere: no peak or de-risk note, no latch, no file (25.24, D62). A dry run asks this."""
        peak, derisk = self._scan()
        if peak is None or equity > peak:
            peak = float(equity)
        dd, lim = drawdown_pct(equity, peak), drawdown_limits(self._limits)
        if not derisk and dd >= lim["derisk_drawdown_pct"]:
            derisk = True
        elif derisk and dd <= lim["derisk_resume_pct"]:
            derisk = False
        return derisk

    def observe(self, equity, cumulative_loss_usd):
        """Trip what the numbers call for, and return the extra account_state fields for the governor."""
        if cumulative_loss_usd >= self._limits["permanent_stop_usd"]:
            self._trip(PERMANENT_STOP, "cumulative loss at or above permanent_stop_usd",
                       cumulative_loss_usd=cumulative_loss_usd, permanent_stop_usd=self._limits["permanent_stop_usd"])
        peak, derisk = self._scan()
        if peak is None or equity > peak:
            peak = float(equity)
            if peak > 0:
                self._ledger.append("note", {"msg": PEAK_NOTE, "peak_equity": peak})
        dd, lim = drawdown_pct(equity, peak), drawdown_limits(self._limits)
        if not derisk and dd >= lim["derisk_drawdown_pct"]:
            derisk = True
            self._ledger.append("note", {"msg": DERISK_NOTES[0], "equity": equity, "peak_equity": peak,
                                         "drawdown_pct": dd})
        elif derisk and dd <= lim["derisk_resume_pct"]:
            derisk = False
            self._ledger.append("note", {"msg": DERISK_NOTES[1], "equity": equity, "peak_equity": peak,
                                         "drawdown_pct": dd})
        if dd >= lim["halt_drawdown_pct"]:
            self._trip(HALT, "equity at or below the drawdown halt", equity=equity, peak_equity=peak, drawdown_pct=dd,
                       halt_drawdown_pct=lim["halt_drawdown_pct"])
        out = {"permanent_stop_latched": self.is_latched(PERMANENT_STOP), "derisk": derisk,
               "halt_latched": self.is_latched(HALT)}
        if peak > 0:
            out["peak_equity"] = peak
        return out

    def scale_targets(self, targets, derisk):
        """The rule's target weights, cut to derisk_exposure_factor (50%) of themselves while de-risking."""
        if not derisk:
            return dict(targets)
        f = drawdown_limits(self._limits)["derisk_exposure_factor"]
        return {k: w * f for k, w in targets.items()}
