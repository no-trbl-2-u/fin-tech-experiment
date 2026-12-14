---
date: 2026-12-14
---

## Add plan/37-crypto-day-trading-paper-stage.md
~~~ acceptance
- **A?refusal-detail** A send that raised says what the broker answered. When `submit_order` raises an error that carries an HTTP answer (alpaca-py's `APIError`), the ledger note `submit outcome unknown` also holds `http_status` (integer), `broker_code` (Alpaca's numeric code, or null) and `request_id` (the `X-Request-Id` response header, or null), at all three send sites of `engine/alpaca_adapter.py` (stock submit, bracket submit, crypto submit). An error with no HTTP answer (a timeout, a dropped connection) writes the note as today, with the three fields null. The note's `msg`, the `Pending(None, UNKNOWN)` return and `refresh_pending` do not change (D27 stays). `scripts/crypto_order.py` (`buy`, `sell-target`, `refresh`, the stop placement) and `scripts/crypto_flatten.py` put the same three fields in their JSON output wherever they report a send that raised. The broker's message text is recorded as `broker_message` only after a scrub: at most 200 characters, and any run of 16 or more characters of letters and digits is replaced by `[cut]`; a test shows that the key, the secret and a request body planted in a fake error never reach the ledger or the output. `scripts/alerts.py` shows the status and code beside each unknown send. Evidence: `docs/experiments/crypto-broker-403-2026-12-14.md` (79 sends refused with HTTP 403 code 40310000 over two days; the ledger held only `APIError`).
- **A?refusal-backoff** The crypto scripts stop resending into a broker that keeps refusing. Read from the ledger: when the last 3 sends for the pot raised with the same `http_status` from 400 to 499 and the same `broker_code`, with no accepted order between them, the pot is `broker_refusing`. While it is: `status` and `refresh` report `broker_refusing` with the status, the code, the count, the first time and the next try time, and add `broker_refusing` to the entry block reasons; `buy` is refused (code `broker_refusing`, nothing sent); `refresh`'s stop placement and `sell-target` send at most one probe per coin every 30 minutes and otherwise report `broker_refusing` and exit 1 without sending; `scripts/crypto_flatten.py` always sends its one sell per coin (the flatten is the last line). The first accepted order ends the state. The crypto-trader skill says: on `broker_refusing`, enter nothing, tell the owner once with the status and code, keep the checks, and write it first in the session note. Tests: three identical 403 notes block the fourth send inside 30 minutes and allow it after; a different code, a 5xx and an error with no HTTP answer never start the state; an accepted order ends it; the flatten still sends.
- **A?sell-qty-account** A crypto sell never asks for more of a coin than the account holds. `_held_qty` in `scripts/crypto_order.py` and the flatten's quantity take the least of the pot's ledger figure, the prefix's own fills and Alpaca's position `qty_available` for the coin when the position list can be read; when the account figure is the least, the output says `qty_capped_by_account` with both figures. When the position list cannot be read the quantity is as today. Evidence: the ledger figure 0.020643662 BTC against Alpaca's 0.020643661 on 2026-12-13 (`docs/experiments/crypto-broker-403-2026-12-14.md`). Tests: the 1e-9 case sends 0.020643661; an unreadable position list changes nothing; the stock pot's quantities are untouched.
~~~
~~~ chunks
- [ ] **37.?refusal-detail** A send that raised records the broker's HTTP status, error code and request id · M · closes A?refusal-detail · needs —
  - `engine/alpaca_adapter.py` (one helper, three send sites), `scripts/crypto_order.py`, `scripts/crypto_flatten.py`, `scripts/alerts.py`, their tests. Contract first: the note's three new fields. No config, limit or strategy rule changes.
- [ ] **37.?refusal-backoff** The crypto scripts stop resending while the broker keeps refusing, and say so · M · closes A?refusal-backoff · needs 37.?refusal-detail
  - `engine/cryptotrade/` (the state, read from the ledger), `scripts/crypto_order.py`, `scripts/crypto_flatten.py`, `.claude/skills/crypto-trader/SKILL.md`, their tests.
- [ ] **37.?sell-qty-account** A crypto sell is capped at the quantity the account holds · S · closes A?sell-qty-account · needs —
  - `scripts/crypto_order.py`, `scripts/crypto_flatten.py`, their tests.
~~~
~~~ questions
- **Is a 4xx answer a refusal?** Default: no change. A send that raised stays `submit outcome unknown` and `refresh_pending` closes it as not received (D27). Recording a 4xx as a plain refusal would be shorter and is a change to D27: the owner's call.
- **Do the stock scripts back off too?** Default: no. The adapter records the three fields for stock sends as well (same line of code); the back-off is built for the crypto scripts only until a stock send is seen refused.
- **How long between probes?** Default: 30 minutes, a constant in the code, not a config key.
~~~

## Decisions
- **D?refusal-fields-not-message** · 2026-12-14 · (proposed) A send that raised records the HTTP status, Alpaca's code and the request id, and the message only after a scrub. *Why:* the type name alone hid a two-day broker refusal (`docs/experiments/crypto-broker-403-2026-12-14.md`); the three fields are numbers and an id and cannot carry a key or an account number. Confidence 85. `[needs-user-call]`: this loosens "a client exception names only the exception type".
- **D?refusal-probe-30m** · 2026-12-14 · (proposed) After 3 identical 4xx answers the crypto scripts probe once per coin every 30 minutes and the flatten always sends. *Why:* the owner asked for no blind resends "until the answer changes"; a probe is how the scripts learn that it changed, and the flatten must never be skipped. Confidence 70. `[needs-user-call]`.
- **D?refusal-asap** · 2026-12-14 · (proposed) The three chunks go on the Asap lane. *Why:* the crypto pot holds a coin with no stop and every session until this lands repeats the failure blind (owner, 2026-12-14). Confidence 80.

## Edit plan/README.md
~~~ old
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
~~~
~~~ new
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
- **37.?refusal-detail** · a send that raised records the broker's status, code and request id (owner, 2026-12-14; the 403 of 2026-12-13).
- **37.?sell-qty-account** · a crypto sell is capped at what the account holds (owner, 2026-12-14).
- **37.?refusal-backoff** · the crypto scripts stop resending into a refusing broker (owner, 2026-12-14).
~~~
