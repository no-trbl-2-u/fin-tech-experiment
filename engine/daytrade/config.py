"""The day-trading pot's limits (spec 35, chunk 35.1, A1).

load(path, limits_path) reads config/daytrade.yaml, refuses anything off (missing key, unknown key, a wrong
type or value, a risk above the charter's risk_per_trade_pct) with DayTradeConfigError, and returns a frozen
DayTradeConfig. The drawdown numbers are never retyped here: they are read from config/limits.yaml through
engine.governor.load_limits and engine.governor.drawdown_limits.
"""
import math
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

import yaml

from engine import governor

ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG_PATH = ROOT / "config" / "daytrade.yaml"
LIMITS_PATH = ROOT / "config" / "limits.yaml"

REGULAR_CLOSE = time(16, 0)
EARLY_CLOSE = time(13, 0)
OPEN = time(9, 30)
_HHMM = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")

KEYS = ("pot_usd", "risk_per_trade_pct", "max_trades_per_day", "max_position_usd", "long_only", "whole_shares",
        "entry_open", "entry_stops_minutes_before_flat", "flat_by", "flat_by_early_close_minutes_before_close",
        "broker", "client_order_id_prefix", "ledger_branch", "feed", "hold_gap_minutes", "hold_notes_per_session")
FIXED = {"broker": "alpaca_paper_dt", "client_order_id_prefix": "dt-", "ledger_branch": "daytrade-ledger",
         "feed": "iex"}


class DayTradeConfigError(ValueError):
    """The day-trading config (or the limits it reads) is refused."""


@dataclass(frozen=True)
class DayTradeConfig:
    pot_usd: float
    risk_per_trade_pct: float
    max_trades_per_day: int | None  # None = no daily cap (ADR-0052)
    max_position_usd: float
    long_only: bool
    whole_shares: bool
    entry_open: time
    entry_stops_minutes_before_flat: int
    flat_by: time
    flat_by_early_close_minutes_before_close: int
    broker: str
    client_order_id_prefix: str
    ledger_branch: str
    feed: str
    hold_gap_minutes: int             # spec 42, A9: least minutes between two hold notes for one symbol (limits a log, not money)
    hold_notes_per_session: int       # spec 42, A9: most hold notes in one session day
    daily_loss_stop_pct: float        # from limits.yaml (ADR-0038), never retyped
    derisk_drawdown_pct: float
    derisk_resume_pct: float
    halt_drawdown_pct: float
    derisk_exposure_factor: float

    @property
    def risk_usd(self):
        """Dollars at risk a trade: risk_per_trade_pct of the pot."""
        return self.pot_usd * self.risk_per_trade_pct / 100

    @property
    def drawdown(self):
        return {k: getattr(self, k) for k in governor.DRAWDOWN_KEYS}

    def flat_by_for(self, close=REGULAR_CLOSE):
        """The flat-by time on a day that closes at `close` (16:00 normal, 13:00 early)."""
        if close == REGULAR_CLOSE:
            return self.flat_by
        if close == EARLY_CLOSE:
            return _shift(close, -self.flat_by_early_close_minutes_before_close)
        raise DayTradeConfigError(f"close must be 16:00 or 13:00, not {close}")

    def entry_window(self, close=REGULAR_CLOSE):
        """(first, last) entry time on that day: from entry_open until the stop gap before the flat-by time."""
        return self.entry_open, _shift(self.flat_by_for(close), -self.entry_stops_minutes_before_flat)


def _shift(t, minutes):
    return (datetime.combine(date(2000, 1, 1), t) + timedelta(minutes=minutes)).time()


def _num(x):
    return not isinstance(x, bool) and isinstance(x, (int, float)) and math.isfinite(x) and x > 0


def _int(x):
    return not isinstance(x, bool) and isinstance(x, int) and x > 0


def _hhmm(d, k):
    v = d[k]
    m = _HHMM.match(v) if isinstance(v, str) else None
    if not m:
        raise DayTradeConfigError(f"{k} must be a quoted HH:MM time, got {v!r}")
    return time(int(m.group(1)), int(m.group(2)))


def _read(path, what):
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except Exception as e:   # missing file, bad syntax
        raise DayTradeConfigError(f"cannot read {what}: {e}")
    if not isinstance(data, dict):
        raise DayTradeConfigError(f"{what} must be a mapping")
    return data


def load(path=CONFIG_PATH, limits_path=LIMITS_PATH):
    """The validated DayTradeConfig, with the drawdown numbers read from `limits_path`."""
    d = _read(path, "daytrade config")
    unknown = sorted(set(d) - set(KEYS), key=str)
    if unknown:
        raise DayTradeConfigError(f"unknown keys: {unknown}")
    missing = [k for k in KEYS if k not in d]
    if missing:
        raise DayTradeConfigError(f"missing keys: {missing}")
    try:
        lim = governor.load_limits(limits_path)
    except governor.LimitsError as e:
        raise DayTradeConfigError(str(e))
    for k in ("pot_usd", "risk_per_trade_pct", "max_position_usd"):
        if not _num(d[k]):
            raise DayTradeConfigError(f"{k} must be a positive number")
    if d["max_trades_per_day"] is not None and not _int(d["max_trades_per_day"]):
        raise DayTradeConfigError("max_trades_per_day must be a positive integer, or null for no cap")
    for k in ("long_only", "whole_shares"):
        if d[k] is not True:
            raise DayTradeConfigError(f"{k} must be true (long only, whole shares)")
    for k, v in FIXED.items():
        if d[k] != v:
            raise DayTradeConfigError(f"{k} must be {v!r}")
    charter = lim.get("risk_per_trade_pct")
    if charter is not None and d["risk_per_trade_pct"] > charter:
        raise DayTradeConfigError(
            f"risk_per_trade_pct {d['risk_per_trade_pct']} is above the charter's {charter} (limits.yaml)")
    if d["max_position_usd"] > d["pot_usd"]:
        raise DayTradeConfigError("max_position_usd must not exceed pot_usd")
    for k in ("entry_stops_minutes_before_flat", "flat_by_early_close_minutes_before_close", "hold_gap_minutes",
              "hold_notes_per_session"):
        if not _int(d[k]):
            raise DayTradeConfigError(f"{k} must be a positive integer")
    entry_open, flat_by = _hhmm(d, "entry_open"), _hhmm(d, "flat_by")
    if not OPEN <= entry_open < REGULAR_CLOSE or not entry_open < flat_by < REGULAR_CLOSE:
        raise DayTradeConfigError("need 09:30 <= entry_open < flat_by < 16:00")
    c = DayTradeConfig(
        pot_usd=d["pot_usd"], risk_per_trade_pct=d["risk_per_trade_pct"],
        max_trades_per_day=d["max_trades_per_day"], max_position_usd=d["max_position_usd"],
        long_only=True, whole_shares=True, entry_open=entry_open,
        entry_stops_minutes_before_flat=d["entry_stops_minutes_before_flat"], flat_by=flat_by,
        flat_by_early_close_minutes_before_close=d["flat_by_early_close_minutes_before_close"],
        broker=d["broker"], client_order_id_prefix=d["client_order_id_prefix"],
        ledger_branch=d["ledger_branch"], feed=d["feed"],
        hold_gap_minutes=d["hold_gap_minutes"], hold_notes_per_session=d["hold_notes_per_session"],
        daily_loss_stop_pct=lim.get("daily_loss_stop_pct"), **governor.drawdown_limits(lim))
    for close in (REGULAR_CLOSE, EARLY_CLOSE):   # the window must hold on both kinds of day
        first, last = c.entry_window(close)
        if not first < last:
            raise DayTradeConfigError(f"the entry window is empty on a {close:%H:%M} close ({first} to {last})")
    return c
