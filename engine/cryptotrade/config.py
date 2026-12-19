"""The crypto day-trading pot's limits (spec 37, chunk 37.2, A2).

load(path, limits_path, costs_path) reads config/crypto_daytrade.yaml, refuses anything off (missing key, unknown key,
a wrong type or value, a risk above the charter's, a prefix, broker or ledger branch equal to the stock pot's) with
CryptoTradeConfigError, and returns a frozen CryptoTradeConfig. The drawdown numbers are read from config/limits.yaml
through engine.governor, and the fees from config/costs.yaml's crypto section; neither is retyped here.

Times are UTC. The crypto day is the UTC day: daily limits reset at 00:00 UTC (ADR-0054 item 2).
"""
import math
import re
from dataclasses import dataclass
from datetime import time
from pathlib import Path

import yaml

from engine import governor

ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG_PATH = ROOT / "config" / "crypto_daytrade.yaml"
LIMITS_PATH = ROOT / "config" / "limits.yaml"
COSTS_PATH = ROOT / "config" / "costs.yaml"

_HHMM = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_COIN = re.compile(r"^[A-Z0-9]{1,10}$")

KEYS = ("pot_usd", "risk_per_trade_pct", "max_position_pct", "max_trades_per_day", "long_only",
        "session_start", "session_end", "last_entry", "flat_from",
        "stop_limit_band_pct", "min_order_notional_usd", "quantity_decimals",
        "broker", "client_order_id_prefix", "ledger_branch", "scan_top", "stablecoins",
        "hold_gap_minutes", "hold_notes_per_session")
FIXED = {"broker": "alpaca_paper_cdt", "client_order_id_prefix": "cdt-", "ledger_branch": "crypto-ledger"}
STOCK_POT = {"broker": "alpaca_paper_dt", "client_order_id_prefix": "dt-", "ledger_branch": "daytrade-ledger"}


class CryptoTradeConfigError(ValueError):
    """The crypto day-trading config (or the limits or costs it reads) is refused."""


@dataclass(frozen=True)
class CryptoTradeConfig:
    pot_usd: float
    risk_per_trade_pct: float
    max_position_pct: float
    max_trades_per_day: int | None   # None = no daily cap
    long_only: bool
    session_start: time              # UTC
    session_end: time                # UTC
    last_entry: time                 # UTC
    flat_from: time                  # UTC
    stop_limit_band_pct: float
    min_order_notional_usd: float
    quantity_decimals: int
    broker: str
    client_order_id_prefix: str
    ledger_branch: str
    scan_top: int                    # how many coins the scan lists: a width, not a limit
    stablecoins: tuple
    hold_gap_minutes: int            # spec 42, A9: least minutes between two hold notes for one coin (limits a log, not money)
    hold_notes_per_session: int      # spec 42, A9: most hold notes in one UTC day
    fee_taker_bps: float             # from costs.yaml's crypto section, never retyped
    fee_maker_bps: float
    daily_loss_stop_pct: float       # from limits.yaml (ADR-0038), never retyped
    derisk_drawdown_pct: float
    derisk_resume_pct: float
    halt_drawdown_pct: float
    derisk_exposure_factor: float

    def risk_usd(self, equity):
        """Dollars at risk a trade: risk_per_trade_pct of the pot's equity (the caps follow equity, ADR-0051)."""
        return equity * self.risk_per_trade_pct / 100

    def max_position_usd(self, equity):
        """The most one coin may take: max_position_pct of the pot's equity."""
        return equity * self.max_position_pct / 100

    @property
    def drawdown(self):
        return {k: getattr(self, k) for k in governor.DRAWDOWN_KEYS}

    def in_session(self, t):
        """Whether UTC time `t` is inside the session window [session_start, session_end)."""
        return self.session_start <= t < self.session_end

    def entry_allowed(self, t):
        """Whether a new entry may be sent at UTC time `t`: [session_start, last_entry)."""
        return self.session_start <= t < self.last_entry

    def stop_limit_price(self, stop):
        """The resting stop-limit's limit price: the stop less stop_limit_band_pct."""
        return stop * (1 - self.stop_limit_band_pct / 100)


def _num(x):
    return not isinstance(x, bool) and isinstance(x, (int, float)) and math.isfinite(x) and x > 0


def _int(x):
    return not isinstance(x, bool) and isinstance(x, int) and x > 0


def _hhmm(d, k):
    v = d[k]
    m = _HHMM.match(v) if isinstance(v, str) else None
    if not m:
        raise CryptoTradeConfigError(f"{k} must be a quoted HH:MM time, got {v!r}")
    return time(int(m.group(1)), int(m.group(2)))


def _read(path, what):
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except Exception as e:   # missing file, bad syntax
        raise CryptoTradeConfigError(f"cannot read {what}: {e}")
    if not isinstance(data, dict):
        raise CryptoTradeConfigError(f"{what} must be a mapping")
    return data


def _fees(costs_path):
    c = _read(costs_path, "costs config").get("crypto")
    if not isinstance(c, dict):
        raise CryptoTradeConfigError("costs config has no crypto section")
    for k in ("fee_taker_bps", "fee_maker_bps"):
        v = c.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
            raise CryptoTradeConfigError(f"costs crypto.{k} must be a number >= 0")
    return float(c["fee_taker_bps"]), float(c["fee_maker_bps"])


def load(path=CONFIG_PATH, limits_path=LIMITS_PATH, costs_path=COSTS_PATH):
    """The validated CryptoTradeConfig, with the drawdown numbers and fees read from their own files."""
    d = _read(path, "crypto daytrade config")
    unknown = sorted(set(d) - set(KEYS), key=str)
    if unknown:
        raise CryptoTradeConfigError(f"unknown keys: {unknown}")
    missing = [k for k in KEYS if k not in d]
    if missing:
        raise CryptoTradeConfigError(f"missing keys: {missing}")
    try:
        lim = governor.load_limits(limits_path)
    except governor.LimitsError as e:
        raise CryptoTradeConfigError(str(e))
    for k in ("pot_usd", "risk_per_trade_pct", "max_position_pct", "stop_limit_band_pct", "min_order_notional_usd"):
        if not _num(d[k]):
            raise CryptoTradeConfigError(f"{k} must be a positive number")
    if d["max_position_pct"] > 100:
        raise CryptoTradeConfigError("max_position_pct must be at most 100")
    if d["stop_limit_band_pct"] >= 50:
        raise CryptoTradeConfigError("stop_limit_band_pct must be under 50")
    if d["max_trades_per_day"] is not None and not _int(d["max_trades_per_day"]):
        raise CryptoTradeConfigError("max_trades_per_day must be a positive integer, or null for no cap")
    if not _int(d["quantity_decimals"]) or d["quantity_decimals"] > 18:
        raise CryptoTradeConfigError("quantity_decimals must be an integer from 1 to 18")
    for k in ("hold_gap_minutes", "hold_notes_per_session"):
        if not _int(d[k]):
            raise CryptoTradeConfigError(f"{k} must be a positive whole number")
    if not _int(d["scan_top"]):
        raise CryptoTradeConfigError("scan_top must be a whole number of coins, 1 or more")
    if d["long_only"] is not True:
        raise CryptoTradeConfigError("long_only must be true")
    for k, v in FIXED.items():
        if d[k] != v:
            raise CryptoTradeConfigError(f"{k} must be {v!r} (the stock pot's is {STOCK_POT[k]!r})")
    s = d["stablecoins"]
    if not isinstance(s, list) or not s or not all(isinstance(x, str) and _COIN.match(x) for x in s):
        raise CryptoTradeConfigError("stablecoins must be a non-empty list of coin codes")
    charter = lim.get("risk_per_trade_pct")
    if charter is not None and d["risk_per_trade_pct"] > charter:
        raise CryptoTradeConfigError(
            f"risk_per_trade_pct {d['risk_per_trade_pct']} is above the charter's {charter} (limits.yaml)")
    start, end, last, flat = (_hhmm(d, k) for k in ("session_start", "session_end", "last_entry", "flat_from"))
    if not start < last <= end <= flat:
        raise CryptoTradeConfigError("need session_start < last_entry <= session_end <= flat_from (UTC)")
    taker, maker = _fees(costs_path)
    return CryptoTradeConfig(
        pot_usd=float(d["pot_usd"]), risk_per_trade_pct=float(d["risk_per_trade_pct"]),
        max_position_pct=float(d["max_position_pct"]), max_trades_per_day=d["max_trades_per_day"], long_only=True,
        session_start=start, session_end=end, last_entry=last, flat_from=flat,
        stop_limit_band_pct=float(d["stop_limit_band_pct"]), min_order_notional_usd=float(d["min_order_notional_usd"]),
        quantity_decimals=d["quantity_decimals"], broker=d["broker"],
        client_order_id_prefix=d["client_order_id_prefix"], ledger_branch=d["ledger_branch"],
        scan_top=d["scan_top"], stablecoins=tuple(s),
        hold_gap_minutes=d["hold_gap_minutes"], hold_notes_per_session=d["hold_notes_per_session"], fee_taker_bps=taker, fee_maker_bps=maker,
        daily_loss_stop_pct=lim.get("daily_loss_stop_pct"), **governor.drawdown_limits(lim))
