"""The options spread paper pot's limits (spec 43, chunk 43.2, A2).

load(path) reads config/options_spread.yaml, refuses anything off (missing key, unknown key, a wrong type or value,
a time out of order, a percentage out of range, a prefix, broker or ledger branch equal to either other pot's) with
SpreadConfigError, and returns a frozen SpreadConfig. Times are New York wall-clock. Every number lives in the yaml.
"""
import math
import re
from dataclasses import dataclass
from datetime import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG_PATH = ROOT / "config" / "options_spread.yaml"

_HHMM = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_TICKER = re.compile(r"^[A-Z]{1,5}$")

KEYS = ("pot_usd", "spread_max_loss_pct", "spread_open_risk_pct", "daily_loss_stop_pct",
        "session_open", "session_close", "guard_from", "expiry_min_days", "expiry_max_days", "etfs",
        "min_stock_dollar_volume", "min_stock_price", "min_open_interest", "max_leg_width_frac",
        "max_leg_width_usd", "max_quote_age_s", "max_price_move_frac", "prefix", "broker", "ledger_branch",
        "hold_gap_minutes", "hold_notes_per_session")
# The two other pots' names, held only to check that this pot's three differ from them.
OTHER_POTS = (("dt-", "alpaca_paper_dt", "daytrade-ledger"), ("cdt-", "alpaca_paper_cdt", "crypto-ledger"))


class SpreadConfigError(ValueError):
    """The options spread config is refused."""


@dataclass(frozen=True)
class SpreadConfig:
    pot_usd: float
    spread_max_loss_pct: float
    spread_open_risk_pct: float
    daily_loss_stop_pct: float
    session_open: time               # New York
    session_close: time
    guard_from: time
    expiry_min_days: int
    expiry_max_days: int
    etfs: tuple
    min_stock_dollar_volume: float
    min_stock_price: float
    min_open_interest: int
    max_leg_width_frac: float
    max_leg_width_usd: float
    max_quote_age_s: float
    max_price_move_frac: float
    prefix: str
    broker: str
    ledger_branch: str
    hold_gap_minutes: int            # spec 42: least minutes between two hold notes for one unit (limits a log, not money)
    hold_notes_per_session: int      # spec 42: most hold notes in one New York day

    def max_loss_usd(self, equity):
        """The most one spread may lose: spread_max_loss_pct of the pot's equity."""
        return equity * self.spread_max_loss_pct / 100

    def open_risk_usd(self, equity):
        """The most all open spreads may lose together: spread_open_risk_pct of the pot's equity."""
        return equity * self.spread_open_risk_pct / 100

    def in_session(self, t):
        """Whether New York time `t` is inside [session_open, session_close)."""
        return self.session_open <= t < self.session_close


def _num(x):
    return not isinstance(x, bool) and isinstance(x, (int, float)) and math.isfinite(x) and x > 0


def _int(x):
    return not isinstance(x, bool) and isinstance(x, int) and x > 0


def _pct(x):
    return _num(x) and x <= 100


def _hhmm(d, k):
    v = d[k]
    m = _HHMM.match(v) if isinstance(v, str) else None
    if not m:
        raise SpreadConfigError(f"{k} must be a quoted HH:MM time, got {v!r}")
    return time(int(m.group(1)), int(m.group(2)))


def load(path=CONFIG_PATH):
    """The validated SpreadConfig."""
    try:
        d = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except Exception as e:   # missing file, bad syntax
        raise SpreadConfigError(f"cannot read options spread config: {e}")
    if not isinstance(d, dict):
        raise SpreadConfigError("options spread config must be a mapping")
    unknown = sorted(set(d) - set(KEYS), key=str)
    if unknown:
        raise SpreadConfigError(f"unknown keys: {unknown}")
    missing = [k for k in KEYS if k not in d]
    if missing:
        raise SpreadConfigError(f"missing keys: {missing}")
    for k in ("pot_usd", "min_stock_dollar_volume", "min_stock_price", "max_leg_width_usd", "max_quote_age_s"):
        if not _num(d[k]):
            raise SpreadConfigError(f"{k} must be a positive number")
    for k in ("spread_max_loss_pct", "spread_open_risk_pct", "daily_loss_stop_pct"):
        if not _pct(d[k]):
            raise SpreadConfigError(f"{k} must be a number above 0 and at most 100")
    for k in ("max_leg_width_frac", "max_price_move_frac"):
        if not _num(d[k]) or d[k] > 1:
            raise SpreadConfigError(f"{k} must be a fraction above 0 and at most 1")
    for k in ("expiry_min_days", "expiry_max_days", "min_open_interest", "hold_gap_minutes", "hold_notes_per_session"):
        if not _int(d[k]):
            raise SpreadConfigError(f"{k} must be a positive whole number")
    if d["spread_max_loss_pct"] > d["spread_open_risk_pct"]:
        raise SpreadConfigError("spread_max_loss_pct must be at most spread_open_risk_pct")
    if not d["expiry_min_days"] < d["expiry_max_days"]:
        raise SpreadConfigError("need expiry_min_days < expiry_max_days")
    e = d["etfs"]
    if not isinstance(e, list) or not e or not all(isinstance(x, str) and _TICKER.match(x) for x in e):
        raise SpreadConfigError("etfs must be a non-empty list of upper-case tickers")
    for k in ("prefix", "broker", "ledger_branch"):
        if not isinstance(d[k], str) or not d[k].strip():
            raise SpreadConfigError(f"{k} must be a non-empty string")
    if not d["prefix"].endswith("-"):
        raise SpreadConfigError("prefix must end with '-'")
    for i, k in enumerate(("prefix", "broker", "ledger_branch")):
        if any(d[k] == pot[i] for pot in OTHER_POTS):
            raise SpreadConfigError(f"{k} {d[k]!r} equals another pot's")
    opn, guard, close = (_hhmm(d, k) for k in ("session_open", "guard_from", "session_close"))
    if not opn < guard < close:
        raise SpreadConfigError("need session_open < guard_from < session_close (New York)")
    return SpreadConfig(
        pot_usd=float(d["pot_usd"]), spread_max_loss_pct=float(d["spread_max_loss_pct"]),
        spread_open_risk_pct=float(d["spread_open_risk_pct"]), daily_loss_stop_pct=float(d["daily_loss_stop_pct"]),
        session_open=opn, session_close=close, guard_from=guard,
        expiry_min_days=d["expiry_min_days"], expiry_max_days=d["expiry_max_days"], etfs=tuple(e),
        min_stock_dollar_volume=float(d["min_stock_dollar_volume"]), min_stock_price=float(d["min_stock_price"]),
        min_open_interest=d["min_open_interest"], max_leg_width_frac=float(d["max_leg_width_frac"]),
        max_leg_width_usd=float(d["max_leg_width_usd"]), max_quote_age_s=float(d["max_quote_age_s"]),
        max_price_move_frac=float(d["max_price_move_frac"]), prefix=d["prefix"], broker=d["broker"],
        ledger_branch=d["ledger_branch"], hold_gap_minutes=d["hold_gap_minutes"],
        hold_notes_per_session=d["hold_notes_per_session"])
