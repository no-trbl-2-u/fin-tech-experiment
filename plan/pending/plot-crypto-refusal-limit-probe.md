---
date: 2026-12-14
---

## Add plan/37-crypto-day-trading-paper-stage.md
~~~ acceptance
- **A?limit-probe** While the pot is `broker_refusing`, the only buy sent is a labelled probe that cannot open a position. `buy` is refused with code `broker_refusing` and sends nothing, whatever the pot holds and however long it has been (the one market buy as the probe of chunk 37.21 is gone). `refresh` sends the probe when the state holds, the pot holds no coin (dust aside) and 30 minutes have passed since the run's last refused send: one limit buy, time in force gtc, with a limit price half the coin's bid (rounded down to the coin's price step) and a quantity worth about $10 at that limit (not under the coin's minimum order), under a client order id that starts `cdt-probe-`. When Alpaca takes the order, the script cancels it at once by its order id. The ledger labels it everywhere: the `order` record carries `probe: true`, and the notes are `probe_accepted` (with the order id), `probe_cancelled`, or `probe_cancel_failed` (with the order id, and `refresh` says so in a loud line and tries the cancel again on its next run). A probe that raised writes the usual `submit outcome unknown` note with the broker's status and code (chunk 37.20) and counts in the run as kind `probe`; an accepted probe ends the state. A probe is never an entry: it needs no decision file, it is not counted as an order, a trade or a position by the pot, `crypto_report.py`, the weekly review's counts or the alerts, and each of these that lists it calls it a probe. The probe passes the governor and the stop flag like any buy (a set stop flag sends nothing); a dry run sends nothing. The flatten cancels a probe left resting. With a coin held, nothing changes: the stop and the sell are their own probes. `docs/specs/alpaca-adapter.md` and the crypto-trader skill say the same. Tests: three 403 notes and nothing held: `buy` sends nothing before and after 30 minutes; `refresh` sends no probe inside 30 minutes and one after; the request is a limit buy at half the bid with the `cdt-probe-` id; an accepted probe is cancelled, ends the state and leaves no position, no open order and the pot's cash unchanged; a refused probe adds one to the count and moves the next try 30 minutes on; a failed cancel is reported and retried; a held coin sends no probe; the day's report does not count the probe as a trade.
~~~
~~~ chunks
- [ ] **37.?limit-probe** While the broker refuses, the probe is a labelled far-off limit buy, never a market buy · M · closes A?limit-probe · needs —
  - `engine/alpaca_adapter.py` (one probe send and its cancel), `engine/cryptotrade/refusing.py`, `scripts/crypto_order.py`, `scripts/crypto_flatten.py`, `scripts/crypto_report.py` and what else counts orders, `.claude/skills/crypto-trader/SKILL.md`, `docs/specs/alpaca-adapter.md`, their tests. Contract first: the probe's ledger records. No config, limit or strategy rule changes.
~~~

## Decisions
- **D?owner-probe-is-a-far-limit-buy** · 2026-12-14 · (owner) Changed: while the broker keeps refusing, no market buy is sent as the probe. The probe is a limit buy far below the market that is cancelled at once, and every ledger record and report line of it is labelled as a probe. This replaces D?refusing-buy-probe (chunk 37.21); chunk 37.?limit-probe builds it. *Why:* the owner's answer of 2026-12-14, "Probe with a far-off limit buy, but when this [...] reaches the log, label it". On 2026-12-13 Alpaca took a buy and refused its stop 3 seconds later, so a market buy as the probe can open a coin with no stop (`docs/experiments/crypto-broker-403-2026-12-14.md`). The dialog's marked favourite was to remove the buy probe; the owner chose this option. *Would change it:* a probe that fills, or a broker that takes limit buys and refuses market orders.
- **D?limit-probe-in-refresh** · 2026-12-14 · The probe is sent by `refresh`, not by `buy`. *Why:* the skill enters nothing while the broker refuses and runs `refresh` every 15 minutes, so a probe inside `buy` would never run; `buy` then has one rule (refused while the state holds). Confidence 80.
- **D?limit-probe-ends-state** · 2026-12-14 · An accepted probe ends `broker_refusing`, and the next `buy` is judged as on any day. *Why:* on 2026-12-14 a limit buy was refused like the sells (`docs/experiments/crypto-broker-403-2026-12-14.md`), so a taken limit buy is the best sign at hand that the refusal is over; it does not prove a stop will be taken. Confidence 70. `[needs-user-call]`.
- **D?limit-probe-size** · 2026-12-14 · The probe is about $10 at half the bid, the size and distance of the hand test of 2026-12-14. Constants in the code, not config keys. *Why:* the owner's chosen option named them. Confidence 85.
- **D?limit-probe-asap** · 2026-12-14 · The chunk goes on the Asap lane. *Why:* until it lands, a pot that holds nothing can send a market buy into a broker that may refuse the stop. Confidence 80.

## Edit plan/README.md
~~~ old
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
~~~
~~~ new
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
- **37.?limit-probe** · while the broker refuses, the probe is a labelled far-off limit buy, never a market buy (owner, 2026-12-14).
~~~
