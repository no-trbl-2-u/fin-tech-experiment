"""Shared fakes for the paper-run probes. Synthetic bars only; no network."""
import os
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace as NS

import yaml

ROOT = "."
sys.path.insert(0, ROOT)
sys.path.insert(0, ROOT + "/scripts")
import daily_paper_run as cli  # noqa: E402
import engine.ledger as ledger_mod  # noqa: E402
from engine.governor import load_limits  # noqa: E402

UTC = timezone.utc
ENV = {"APCA_API_KEY_ID": "dummy-id", "APCA_API_SECRET_KEY": "dummy-secret"}

CLOCK = {"now": None}


class FrozenDT(datetime):
    @classmethod
    def now(cls, tz=None):
        return CLOCK["now"]


ledger_mod.datetime = FrozenDT   # ledger stamps follow the injected run time


def weekdays_until(last, n=320):
    out, d = [], last
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return sorted(out)


class FakeData:
    def __init__(self, last, price=100.0, symbols=None):
        self.last, self.price = last, price

    def get_stock_bars(self, req):
        ds = weekdays_until(self.last)
        bars = [NS(timestamp=datetime(d.year, d.month, d.day, 5, tzinfo=UTC), open=self.price,
                   high=self.price + 1, low=self.price - 1, close=self.price, volume=1000) for d in ds]

        class D(dict):
            def get(self, k, default=None):
                return bars
        return NS(data=D())


class FakeTrading:
    """Paper account. Orders stay 'accepted' (after hours) until fill_all() is called."""

    def __init__(self, equity=100_000.0, last_equity=None, positions=None):
        self.equity, self.last_equity = equity, last_equity if last_equity is not None else equity
        self.pos = dict(positions or {})
        self.submitted, self.orders = [], {}

    def get_account(self):
        return NS(equity=str(self.equity), cash=str(self.equity), last_equity=str(self.last_equity))

    def get_all_positions(self):
        return [NS(symbol=s, qty=str(q), asset_class="us_equity") for s, q in self.pos.items()]

    def submit_order(self, order_data):
        self.submitted.append(order_data)
        coid = order_data[1]
        self.orders[coid] = NS(id=f"id-{len(self.submitted)}", status=NS(value="accepted"), filled_qty="0",
                               filled_avg_price=None)
        return self.orders[coid]

    def get_order_by_client_id(self, coid):
        return self.orders[coid]


def make_env(rules):
    d = tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p4-opus")
    lim = load_limits(ROOT + "/config/limits.yaml")
    with open(f"{d}/limits.yaml", "w") as f:
        yaml.safe_dump(lim, f)
    os.mkdir(f"{d}/exp")
    with open(f"{d}/exp/0001-x.md", "w") as f:
        f.write("- status: shakedown\n")
    with open(f"{d}/rules.yaml", "w") as f:
        f.write(rules)
    return d


def run(d, now, data, trading, *extra, submit=True):
    CLOCK["now"] = now
    argv = ["--experiment", "0001", "--limits", f"{d}/limits.yaml", "--experiments-dir", f"{d}/exp",
            "--ledger", f"{d}/ledger.jsonl", "--stop-path", f"{d}/STOP", "--rules", f"{d}/rules.yaml",
            *(["--submit"] if submit else []), *extra]
    return cli.main(argv, data_client=data, trading_client=trading, request_builder=lambda *a: a,
                    order_builder=lambda o, coid: (o.side, coid, o.symbol, o.qty), env=ENV, now=now)


RULES = "symbol: SPY\nstrategy: buyhold\nset_on: 2026-12-01\nreason: x\n"
