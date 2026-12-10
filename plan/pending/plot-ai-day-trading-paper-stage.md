---
date: 2026-12-10
---

## Edit plan/README.md
~~~ old
| 34 | Stops in the daily simulator, five daily screens as candidates, and an agent spend ledger, each held on the owner's word | [34-held-stops-screens-spend.md](34-held-stops-screens-spend.md) | planned | 9 left |
~~~
~~~ new
| 34 | Stops in the daily simulator, five daily screens as candidates, and an agent spend ledger, each held on the owner's word | [34-held-stops-screens-spend.md](34-held-stops-screens-spend.md) | planned | 9 left |
| 35 | An AI day trader places paper orders each market day from its own virtual $2,000, inside limits the code enforces | [35-ai-day-trading-paper-stage.md](35-ai-day-trading-paper-stage.md) | planned (**Asap**: each chunk) | 11 left |
~~~

## Edit plan/README.md
~~~ old
- **99.2** · automate footgun `crlf-broker-py` (seen 2×), spec 99's ladder chunk.
~~~
~~~ new
- **35.1** · day-trading paper stage: the pot's limits file (ADR-0049)
- **35.3** · day-trading paper stage: the daily paper run ignores day-trading orders
- **35.4** · day-trading paper stage: bracket order, cancel and list by id prefix
- **35.2** · day-trading paper stage: the pot's state from its ledger
- **35.5** · day-trading paper stage: the one order path
- **35.6** · day-trading paper stage: IEX, news and filings commands
- **35.7** · day-trading paper stage: the flatten job
- **35.8** · day-trading paper stage: the day's record and isolation tests
- **35.9** · day-trading paper stage: the session's skill
- **35.10** · day-trading paper stage: a dry session, then paper orders on the owner's go-ahead
- **35.11** · day-trading paper stage: the schedule
- **99.2** · automate footgun `crlf-broker-py` (seen 2×), spec 99's ladder chunk.
~~~

## Decisions
- **D?dt-one-order-path** · 2026-12-10 · (proposed) The session sends an order only through `scripts/daytrade_order.py`; the Alpaca connector's order tools are not used, and the day's reconcile names any order held by neither ledger. *Why:* ADR-0013 wants plain code outside the AI to check every order, and a connector call skips the governor and the ledger. Confidence 80. Queue as `[needs-user-call]`.
- **D?dt-bracket-and-flatten** · 2026-12-10 · (proposed) Every entry is a bracket held by Alpaca, and a GitHub Actions job flattens the pot before the close. *Why:* ADR-0049's consequences ask for an end-of-day flatten that does not depend on the session; a bracket also covers a session that dies mid-day. Confidence 75. Queue as `[needs-user-call]`.
- **D?dt-own-ledger-branch** · 2026-12-10 · (proposed) Day-trading orders carry a `dt-` client order id and are written to their own ledger (broker name `alpaca_paper_dt`) on branch `daytrade-ledger`. *Why:* ADR-0048 item 4 keeps the two tracks' records apart while they share one account. Confidence 75.
- **D?dt-news-sources** · 2026-12-10 · (proposed) News comes from Alpaca's news endpoint and filings from SEC EDGAR; Yahoo is not used. *Why:* free sources only (`CHARTER.md` s3), and Yahoo refused the cloud container on 2026-12-10. Confidence 70.
- **D?dt-daily-run-edit** · 2026-12-10 · (proposed) The daily paper run may be edited, behind a test that fails first, only so that its reconcile, slice and limits leave `dt-` orders out. *Why:* the owner chose the existing paper account (round 7), and today's reconcile compares the ledger with the whole account. If the test cannot be made to pass cleanly, the stage moves to its own paper account (ADR-0048, "What would change this"). Confidence 65. Queue as `[needs-user-call]`.
- **D?dt-first-orders-on-go-ahead** · 2026-12-10 · (proposed) The first session that sends paper orders (35.10) waits for the owner's word in chat, and the schedule (35.11) is armed only after the dry session's allowance cost is reported. *Why:* ADR-0049 leaves the session's length and allowance budget undecided. Confidence 70. Queue as `[needs-user-call]`.
