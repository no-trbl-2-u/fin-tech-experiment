"""Chunk 37.20 (A37.20 refusal-detail): a send that raised records what the broker answered.
Fake clients only; the real alpaca-py APIError class is used where it is importable."""
import json
from types import SimpleNamespace as NS

import pytest

import test_alpaca_adapter as ta
import test_alpaca_adapter_crypto as tc
from engine.alpaca_adapter import UNKNOWN, _send_error_detail
from engine.broker import Pending

KEY = "PKTESTKEYID1234567890"
SECRET = "sEcReTsEcReT0123456789abcdefABCDEF012345"
TOKEN = "tok" + "x9" * 20
BODY = '{"symbol":"BTC/USD","client_order_id":"cdt-2026-12-14-secretcoid","qty":"0.01","token":"%s"}' % TOKEN
RID = "0123456789abcdef0123456789abcdef"
FIELDS = ("http_status", "broker_code", "request_id", "broker_message")


class Fake403(Exception):
    """An APIError look-alike: status, numeric code, message, a response with headers."""

    def __init__(self, status=403, code=40310000, message="request is forbidden", rid=RID, leak=True):
        super().__init__(f"{KEY} {SECRET} {BODY}" if leak else "x")
        self.status_code, self.code, self.message = status, code, message
        self.response = NS(status_code=status, headers={"X-Request-Id": rid} if rid else {},
                           text=BODY if leak else "", request=NS(body=BODY))


def note(led):
    (n,) = [r["payload"] for r in led if r["kind"] == "note" and r["payload"].get("msg") == UNKNOWN]
    return n


def ledger_text(led):
    return json.dumps(list(led))


def sends(tmp_path, exc):
    """Run each of the three send sites with a client that raises exc; yield (site, result, ledger)."""
    c = ta.FakeClient(boom=exc)
    br, led = ta.build(tmp_path, client=c)
    yield "stock", br.submit(ta.order()), led
    sub = tmp_path / "b"
    sub.mkdir()
    c = ta.BracketClient(boom=exc)
    br, led = ta.bbuild(sub, client=c)
    yield "bracket", br.submit_bracket(ta.bracket(), ta.DT), led
    sub = tmp_path / "c"
    sub.mkdir()
    br, led, cl = tc.build(sub)
    cl.boom = exc
    yield "crypto", br.submit_crypto_buy("BTC/USD", "0.01", "cdt-1", est_price="50000", gov_state=tc.GOV), led


def test_all_three_send_sites_record_the_broker_answer(tmp_path):
    seen = []
    for site, r, led in sends(tmp_path, Fake403()):
        seen.append(site)
        assert isinstance(r, Pending) and r.order_id is None and r.status == UNKNOWN
        n = note(led)
        assert n["msg"] == UNKNOWN and n["error"] == "Fake403"
        assert n["http_status"] == 403 and n["broker_code"] == 40310000 and n["request_id"] == RID
        assert n["broker_message"] == "request is forbidden"
    assert seen == ["stock", "bracket", "crypto"]


def test_no_http_answer_gives_null_fields(tmp_path):
    for site, r, led in sends(tmp_path, TimeoutError("read timed out")):
        assert isinstance(r, Pending) and r.status == UNKNOWN
        n = note(led)
        assert n["error"] == "TimeoutError" and n["msg"] == UNKNOWN
        for f in FIELDS:
            assert n[f] is None, (site, f)


def test_malformed_answers_never_raise():
    class NoJson(Exception):
        status_code = 502

        @property
        def code(self):
            raise ValueError("not json")

        @property
        def message(self):
            raise KeyError("message")
        response = NS(status_code=502, headers=None)

    d = _send_error_detail(NoJson())
    assert d == {"http_status": 502, "broker_code": None, "request_id": None, "broker_message": None}
    assert _send_error_detail(Fake403(code="abc"))["broker_code"] is None
    assert _send_error_detail(Fake403(code=True))["broker_code"] is None
    assert _send_error_detail(Fake403(code=40310000.5))["broker_code"] is None
    assert _send_error_detail(Fake403(rid=None))["request_id"] is None
    assert _send_error_detail(Fake403(rid="a b;c"))["request_id"] is None
    assert _send_error_detail(Fake403(rid="a" * 65))["request_id"] is None
    assert _send_error_detail(Fake403(message=123))["broker_message"] is None
    assert _send_error_detail(Fake403(status="403"))["http_status"] == 403
    assert _send_error_detail(object()) == dict.fromkeys(FIELDS)


def test_message_is_scrubbed():
    assert _send_error_detail(Fake403(message="x " + BODY))["broker_message"] is None
    d = _send_error_detail(Fake403(message="bad key " + KEY + " and\x00 " + SECRET + " ok\n" + "y" * 300))
    m = d["broker_message"]
    assert len(m) <= 200 and "[cut]" in m and "\x00" not in m and "\n" not in m
    assert KEY not in m and SECRET not in m
    assert _send_error_detail(Fake403(message="a" * 15))["broker_message"] == "a" * 15
    assert _send_error_detail(Fake403(message="a" * 16))["broker_message"] == "[cut]"


def test_key_secret_and_request_body_never_reach_the_ledger(tmp_path):
    exc = Fake403(message=f"forbidden {KEY} {SECRET} {BODY}")
    for site, r, led in sends(tmp_path, exc):
        text = ledger_text(led)
        for bad in (KEY, SECRET, TOKEN, "secretcoid", '"qty":"0.01"', BODY):
            assert bad not in text, (site, bad)
        assert note(led)["http_status"] == 403


@pytest.fixture
def real_alpaca():
    """Import alpaca-py for one test, then forget it (another test pins that it is not imported by default)."""
    import sys
    before = set(sys.modules)
    pytest.importorskip("alpaca")
    yield
    for m in set(sys.modules) - before:
        if m == "alpaca" or m.startswith("alpaca."):
            del sys.modules[m]


def test_the_real_apierror_is_read(tmp_path, real_alpaca):
    from alpaca.common.exceptions import APIError
    http = NS(response=NS(status_code=403, headers={"X-Request-Id": RID}, text=BODY), request=NS(body=BODY))
    body = json.dumps({"code": 40310000, "message": "request is forbidden"})
    e = APIError(body, http)
    assert _send_error_detail(e) == {"http_status": 403, "broker_code": 40310000, "request_id": RID,
                                     "broker_message": "request is forbidden"}
    for site, r, led in sends(tmp_path, e):
        n = note(led)
        assert (n["http_status"], n["broker_code"], n["request_id"]) == (403, 40310000, RID), site
        assert n["error"] == "APIError"
    bad = _send_error_detail(APIError("<html>gateway</html>", http))     # body not JSON
    assert bad["http_status"] == 403 and bad["broker_code"] is None and bad["broker_message"] is None
    assert bad["request_id"] == RID
    assert _send_error_detail(APIError("{}", None))["http_status"] is None


def test_adapter_remembers_the_detail_by_client_order_id(tmp_path):
    br, led, cl = tc.build(tmp_path)
    cl.boom = Fake403()
    br.submit_crypto_buy("BTC/USD", "0.01", "cdt-1", est_price="50000", gov_state=tc.GOV)
    assert br.send_detail("cdt-1")["http_status"] == 403
    assert br.send_detail("nope") is None


# -- the scripts and the alert ----------------------------------------------------------------------------------
import test_crypto_flatten as tf          # noqa: E402
import test_crypto_order as to            # noqa: E402
import alerts                             # noqa: E402

world = to.world                          # the order-script world and clock fixtures
clock = to.clock
flatten_world = tf.world

ANSWER = {"http_status": 403, "broker_code": 40310000, "request_id": RID, "broker_message": "request is forbidden"}


def _raise_on(world, pred, exc):
    real = world.client.submit_order

    def send(order_data):
        if pred(order_data):
            raise exc
        return real(order_data)
    world.client.submit_order = send


def _clean(*texts):
    for t in texts:
        for bad in (KEY, SECRET, TOKEN, "secretcoid", BODY):
            assert bad not in t


def test_buy_that_raised_reports_the_broker_answer(world):
    _raise_on(world, lambda f: f["type"] == "market", Fake403())
    code, out = world.buy()
    assert code == 1 and out["outcome"] == "pending" and out["outcome_unknown"] is True
    assert out["broker_answer"] == ANSWER
    _clean(json.dumps(out), json.dumps(world.records()))


def test_buy_that_raised_with_no_http_answer_has_null_fields(world):
    _raise_on(world, lambda f: f["type"] == "market", TimeoutError("read timed out"))
    code, out = world.buy()
    assert out["broker_answer"] == dict.fromkeys(FIELDS)


def test_stop_send_that_raised_reports_the_broker_answer(world):
    _raise_on(world, lambda f: f["type"] == "stop_limit", Fake403())
    code, out = world.buy()
    assert code == 1 and out["stop"]["unknown"] is True and out["stop"]["broker_answer"] == ANSWER
    _clean(json.dumps(out), json.dumps(world.records()))


def test_refresh_stop_placement_that_raised_reports_the_broker_answer(world):
    _raise_on(world, lambda f: f["type"] == "stop_limit", Fake403())
    assert world.buy()[0] == 1
    code, out, text = world.run("refresh")
    placed = [s for s in out["stops"] if s.get("unknown")]
    assert placed and placed[0]["broker_answer"] == ANSWER
    _clean(text)


def test_sell_target_that_raised_reports_the_broker_answer(world):
    assert world.buy()[0] == 0
    world.trade_price = to.Decimal("52000")
    _raise_on(world, lambda f: f["type"] == "market" and f["side"] == "sell", Fake403())
    code, out, text = world.run("sell-target", "--symbol", "BTC/USD")
    assert code == 1 and out["outcome"] == "unknown" and out["broker_answer"] == ANSWER
    _clean(text, json.dumps(world.records()))


def test_flatten_sell_that_raised_reports_the_broker_answer(flatten_world):
    w = flatten_world
    w.acct.buy("BTC/USD", "0.01")
    real = w.acct.submit_order

    def send(order_data):
        if order_data["type"] == "market" and order_data["side"] == "sell":
            raise Fake403()
        return real(order_data)
    w.acct.submit_order = send
    code, out = w.run()
    row = out["sold"][0]
    assert code == 1 and row["status"] == UNKNOWN and row["broker_answer"] == ANSWER
    _clean(json.dumps(out), json.dumps(w.records()))


def test_alert_shows_status_and_code_beside_each_unknown_send():
    recs = [{"seq": 1, "kind": "note", "payload": {"msg": UNKNOWN, "error": "APIError", "client_order_id": "c-1",
                                                  "http_status": 403, "broker_code": 40310000}},
            {"seq": 2, "kind": "note", "payload": {"msg": UNKNOWN, "error": "TimeoutError",
                                                  "client_order_id": "c-2"}}]
    s = alerts.summarize_ledger(recs)
    assert s["unknown_sends"][0]["http_status"] == 403 and s["unknown_sends"][0]["broker_code"] == 40310000
    body = alerts.build(s)[1]
    assert "HTTP 403, code 40310000" in body and "HTTP none, code none" in body
