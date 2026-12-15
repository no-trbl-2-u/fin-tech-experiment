"""Chunk 37.21: the pure rule that says the broker keeps refusing (engine/cryptotrade/refusing.py)."""
from datetime import datetime, timedelta, timezone

from engine.cryptotrade import refusing as rf

B = "alpaca_paper_cdt"
T0 = datetime(2026, 12, 14, 13, 0, tzinfo=timezone.utc)


class Log:
    def __init__(self):
        self.recs, self.t, self.n = [], T0, 0

    def _add(self, kind, payload, broker=B):
        self.recs.append({"seq": len(self.recs) + 1, "ts_utc": self.t.isoformat(), "kind": kind,
                          "payload": {**payload, "broker": broker}})

    def send(self, sym="BTC/USD", status=403, code=40310000, mins=15, broker=B, drop_keys=False, kind="market"):
        self.t += timedelta(minutes=mins)
        self.n += 1
        coid = f"cdt-{self.n}"
        order = {"symbol": sym, "side": "sell", "order_type": kind}
        if kind is None:
            order = {"symbol": sym}
        self._add("order", {"order": order, "client_order_id": coid}, broker)
        note = {"msg": rf.UNKNOWN_MSG, "error": "APIError", "client_order_id": coid}
        if not drop_keys:
            note.update(http_status=status, broker_code=code)
        self._add("note", note, broker)
        return self

    def probe(self, sym="BTC/USD", status=403, code=40310000, mins=30):
        """A probe send that raised: its order record carries probe true (chunk 37.23)."""
        self.t += timedelta(minutes=mins)
        self.n += 1
        coid = f"cdt-probe-{self.n}"
        self._add("order", {"order": {"symbol": sym, "side": "buy", "order_type": "limit"}, "client_order_id": coid,
                            "probe": True})
        self._add("note", {"msg": rf.UNKNOWN_MSG, "error": "APIError", "client_order_id": coid,
                           "http_status": status, "broker_code": code})
        return self

    def note(self, msg, mins=1, **kw):
        self.t += timedelta(minutes=mins)
        self._add("note", {"msg": msg, **kw})
        return self

    def fill(self, mins=1):
        self.t += timedelta(minutes=mins)
        self._add("fill", {"symbol": "BTC/USD", "side": "buy", "qty": 1, "price": 1})
        return self

    def st(self):
        return rf.state(self.recs, B, self.t)


def three(sym="BTC/USD"):
    return Log().send(sym).send(sym).send(sym)


def test_three_identical_403_start_the_state_two_do_not():
    assert Log().send().send().st() is None
    s = three().st()
    assert s["http_status"] == 403 and s["broker_code"] == 40310000 and s["count"] == 3
    assert s["since"] == (T0 + timedelta(minutes=15)).isoformat()
    assert s["last"] == (T0 + timedelta(minutes=45)).isoformat()
    assert s["next_try"]["BTC/USD"]["sell"] == (T0 + timedelta(minutes=75)).isoformat()
    assert s["probes"]["BTC/USD"]["sell"] == s["last"]


def test_run_counts_past_three():
    assert Log().send().send().send().send().st()["count"] == 4


def test_a_different_code_a_different_4xx_a_5xx_and_no_answer_break_the_run():
    assert Log().send().send().send(code=40110000).st() is None
    assert Log().send().send().send(status=401).st() is None
    assert Log().send().send().send(status=500, code=None).st() is None
    assert Log().send().send().send(status=None, code=None).st() is None
    assert Log().send().send().send(status=429, code=None).send(status=429, code=None).st() is None


def test_a_new_run_after_a_break_needs_three_again():
    assert Log().send().send().send(status=500).send().send().st() is None
    assert Log().send().send().send(status=500).send().send().send().st()["count"] == 3


def test_a_pre_37_20_note_with_no_http_status_key_never_starts_it_and_breaks_a_run():
    assert Log().send(drop_keys=True).send(drop_keys=True).send(drop_keys=True).st() is None
    assert Log().send().send().send(drop_keys=True).st() is None


def test_each_accepted_record_ends_the_state():
    for end in (lambda g: g.fill(),
                lambda g: g.note("order submitted, not yet filled", order_id="o-1"),
                lambda g: g.note("stop_placed", order_id="o-2"),
                lambda g: g.note("order_final", status="filled", order_id="o-3", client_order_id="cdt-3")):
        g = three()
        assert g.st() is not None
        end(g)
        assert g.st() is None
        assert g.send().st() is None            # and a new run starts from zero


def test_order_final_of_an_earlier_order_is_not_a_new_acceptance():
    g = three().note("order_final", status="canceled", order_id="o-9", client_order_id="cdt-stop-old")
    assert g.st()["count"] == 3


def test_order_final_not_received_with_no_order_id_is_not_an_acceptance():
    g = three().note("order_final", status="not_received", order_id=None)
    assert g.st()["count"] == 3


def test_other_brokers_records_never_count_or_end_it():
    g = Log().send().send().send(broker="alpaca_paper_other")
    assert g.st() is None
    g = three()
    g.note("stop_placed", order_id="x")
    g.recs[-1]["payload"]["broker"] = "alpaca_paper_other"
    assert g.st() is not None


def test_may_send_probe_every_30_minutes_per_coin():
    g = Log().send(mins=0).send(mins=1).send(mins=1)
    s = g.st()
    last = g.t
    assert rf.may_send(None, "BTC/USD", "sell", last)
    assert not rf.may_send(s, "BTC/USD", "sell", last + timedelta(minutes=29, seconds=59))
    assert rf.may_send(s, "BTC/USD", "sell", last + timedelta(minutes=30))
    assert rf.may_send(s, "BTC/USD", "sell", last + timedelta(hours=3))
    assert rf.may_send(s, "ETH/USD", "sell", last)          # no refused send of its own in the run: its probe
    assert not rf.last_probe_due(s, last + timedelta(minutes=29))
    assert rf.last_probe_due(s, last + timedelta(minutes=30))


def test_a_coins_probe_resets_its_own_clock_only():
    g = Log().send("BTC/USD", mins=0).send("BTC/USD", mins=1).send("BTC/USD", mins=1)
    g.send("ETH/USD", mins=20)
    s = g.st()
    assert s["count"] == 4
    later = g.t + timedelta(minutes=10)             # BTC's last refused send is 31 minutes back, ETH's 10
    assert rf.may_send(s, "BTC/USD", "sell", later)
    assert not rf.may_send(s, "ETH/USD", "sell", later)
    assert not rf.may_send(s, "BTC/USD", "sell", g.t)


def test_each_order_kind_has_its_own_clock():
    g = Log().send(kind="stop_limit", mins=0).send(kind="stop_limit", mins=1).send(kind="stop_limit", mins=1)
    s = g.st()
    assert s["next_try"]["BTC/USD"].keys() == {"stop"}
    assert not rf.may_send(s, "BTC/USD", "stop", g.t)
    assert rf.may_send(s, "BTC/USD", "sell", g.t)          # a market sell was never tried
    assert rf.may_send(s, "BTC/USD", "buy", g.t)
    g.send(kind="market", mins=5)                           # now the sell was tried too (the run is 4 long)
    s = g.st()
    assert s["count"] == 4 and not rf.may_send(s, "BTC/USD", "sell", g.t)
    assert not rf.may_send(s, "BTC/USD", "sell", g.t + timedelta(minutes=29))
    assert rf.may_send(s, "BTC/USD", "sell", g.t + timedelta(minutes=30))
    assert rf.may_send(s, "BTC/USD", "stop", T0 + timedelta(minutes=32))       # the stop's own clock (last send at 2)
    assert not rf.may_send(s, "BTC/USD", "stop", T0 + timedelta(minutes=31))


def test_stop_kind_is_read_from_type_or_order_type_and_an_unreadable_kind_never_blocks():
    g = Log().send(kind="stop").send(kind="stop").send(kind="stop")
    assert g.st()["next_try"]["BTC/USD"].keys() == {"stop"}
    g = Log().send(kind=None).send(kind=None).send(kind=None)
    s = g.st()
    assert s["count"] == 3 and s["next_try"] == {} and rf.may_send(s, "BTC/USD", "sell", g.t)
    assert rf.may_send(s, "BTC/USD", "stop", g.t) and rf.may_send(s, "BTC/USD", None, g.t)


# ---- chunk 37.23: the probe is a limit buy, labelled ---------------------------------------------------------------------

def test_a_raised_probe_counts_in_the_run_as_kind_probe_and_moves_last_and_the_next_try():
    g = three()
    last = g.st()["last"]
    g.probe()
    s = g.st()
    assert s["count"] == 4 and s["last"] != last and s["last"] == g.t.isoformat()
    assert s["probes"]["BTC/USD"]["probe"] == s["last"] and s["last_symbol"] == "BTC/USD"
    assert s["next_try"]["BTC/USD"]["probe"] == (g.t + timedelta(minutes=30)).isoformat()
    assert rf.last_probe_due(s, g.t + timedelta(minutes=29, seconds=59)) is False
    assert rf.last_probe_due(s, g.t + timedelta(minutes=30)) is True


def test_a_probe_does_not_block_the_clocks_of_the_other_kinds():
    g = Log().send(kind="stop_limit").send(kind="stop_limit").send(kind="stop_limit")
    g.probe(mins=1)
    s = g.st()
    assert rf.may_send(s, "BTC/USD", "buy", g.t) is True      # a buy kind has no clock of its own from a probe
    assert rf.may_send(s, "BTC/USD", "stop", g.t) is False


def test_last_symbol_is_the_coin_of_the_last_refused_send():
    assert Log().send("BTC/USD").send("BTC/USD").send("ETH/USD").st()["last_symbol"] == "ETH/USD"
    assert Log().send("BTC/USD").send("BTC/USD").send("BTC/USD").probe("SOL/USD").st()["last_symbol"] == "SOL/USD"


def test_probe_accepted_ends_the_state():
    g = three()
    g.note("probe_accepted", order_id="o-p", client_order_id="cdt-probe-9", symbol="BTC/USD")
    assert g.st() is None
    assert g.send().st() is None


def test_open_probes_lists_an_accepted_probe_until_it_is_cancelled_filled_or_final():
    g = Log()
    g.note("probe_accepted", order_id="o-1", client_order_id="cdt-probe-1", symbol="BTC/USD")
    g.note("probe_accepted", order_id="o-2", client_order_id="cdt-probe-2", symbol="ETH/USD")
    g.note("probe_accepted", order_id="o-3", client_order_id="cdt-probe-3", symbol="BTC/USD")
    assert [p["order_id"] for p in rf.open_probes(g.recs, B)] == ["o-1", "o-2", "o-3"]
    g.note("probe_cancelled", order_id="o-1")
    g.note("probe_filled", order_id="o-2")
    assert [p["order_id"] for p in rf.open_probes(g.recs, B)] == ["o-3"]
    g.note("order_final", order_id="o-3", status="canceled")
    assert rf.open_probes(g.recs, B) == []


def test_open_probes_keeps_a_failed_cancel_and_ignores_other_brokers_and_other_orders():
    g = Log()
    g.note("probe_accepted", order_id="o-1", client_order_id="cdt-probe-1", symbol="BTC/USD")
    g.note("probe_cancel_failed", order_id="o-1", reason="x")
    g.note("probe_cancelled", order_id="o-other")                       # another order id closes nothing
    assert [p["order_id"] for p in rf.open_probes(g.recs, B)] == ["o-1"]
    assert rf.open_probes(g.recs, "alpaca_paper_other") == []


def test_last_probe_attempt_is_the_newest_probe_order_or_refusal_of_the_broker():
    g = three()
    assert rf.last_probe_attempt(g.recs, B) is None
    g.probe()
    t1 = g.t
    g.t += timedelta(minutes=5)
    g._add("refusal", {"probe": True, "source": "governor", "reasons": ["x"]})
    t2 = g.t
    g.t += timedelta(minutes=5)
    g._add("refusal", {"source": "governor", "reasons": ["not a probe"]})
    g._add("refusal", {"probe": True, "source": "stop"}, broker="alpaca_paper_other")
    assert rf.last_probe_attempt(g.recs, B) == t2 and t2 > t1


def test_probe_due_at_is_30_minutes_after_the_later_of_last_send_and_last_attempt():
    g = three()
    s = g.st()
    assert rf.probe_due_at(s, g.recs, B) == (g.t + timedelta(minutes=30)).isoformat()
    g.t += timedelta(minutes=10)
    g._add("refusal", {"probe": True, "source": "stop"})
    assert rf.probe_due_at(s, g.recs, B) == (g.t + timedelta(minutes=30)).isoformat()


def test_unsettled_raised_probes_are_raised_probe_orders_with_no_order_final():
    g = three()
    assert rf.unsettled_raised_probes(g.recs, B) == []
    g.probe()
    g.probe()
    assert rf.unsettled_raised_probes(g.recs, B) == ["cdt-probe-4", "cdt-probe-5"]
    g.note("order_final", client_order_id="cdt-probe-4", status="not_received", order_id=None)
    assert rf.unsettled_raised_probes(g.recs, B) == ["cdt-probe-5"]
    g.recs.append({"seq": 99, "ts_utc": g.t.isoformat(), "kind": "order", "payload": {
        "broker": B, "client_order_id": "cdt-probe-7", "probe": True, "order": {}}})          # sent, did not raise
    assert rf.unsettled_raised_probes(g.recs, B) == ["cdt-probe-5"]
