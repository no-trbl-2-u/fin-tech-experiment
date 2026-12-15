---
date: 2026-12-14
---
## Edit plan/README.md
~~~ old
left |

> What was built before adoption is in
~~~
~~~ new
left |
| 42 | The three ledgers record why: refusal facts, the inputs behind an ETF weight, an exit reason and an agent's hold | [42-ledger-reasons.md](42-ledger-reasons.md) | planned | 11 left |

> What was built before adoption is in
~~~

## Edit plan/README.md
~~~ old
- **24.8** · changes what the paper governor measures: needs ADR-0046 Accepted and the owner's answer to the order-sizing question (spec 25 question 6) · since: 2026-12-08 · until: ADR-0046 is Accepted and question 6 is answered · max_age: 14d
~~~
~~~ new
- **24.8** · changes what the paper governor measures: needs ADR-0046 Accepted and the owner's answer to the order-sizing question (spec 25 question 6) · since: 2026-12-08 · until: ADR-0046 is Accepted and question 6 is answered · max_age: 14d
- **42.10** · spec 42 question 1: telling the two traders to log a hold changes what a live session does; the owner is asked · since: 2026-12-14 · until: the owner answers spec 42 question 1 (a "no" removes the chunk) · max_age: 14d
- **42.11** · waits on the reason sheet chunk of spec 41 (in `plan/pending/plot-reason-sheet.md`, no number yet) · since: 2026-12-14 · until: that chunk is closed, then add its number to 42.11's `needs` · max_age: 14d
~~~

## Decisions
- **D?ledger-fields-are-added-only** · 2026-12-14 · (proposed) The ledger writers add fields to payloads and never change or remove one; an old line stays valid, a reason is written when the code or agent acts, and nothing is back-filled. *Why:* the hash chain, the readers and the owner's rule that the record is not rewritten. Confidence 90.
- **D?exit-reason-on-the-order-record** · 2026-12-14 · (proposed) A stop's and a flatten's reason is written on the `order` record, and the cockpit joins the fill to it by `client_order_id`; the fill record is not changed. *Why:* the adapter would otherwise read the ledger at every refresh to copy it. Confidence 70. Queue as `[needs-user-call]`.
- **D?hold-is-a-note-with-a-cap** · 2026-12-14 · (proposed) An agent's hold is a ledger `note` (`agent_hold`) written by `hold add` in the two order scripts, one per symbol per gap and a count per session, both keys of the track's config; the ledger `KINDS` stay closed. *Why:* the ledger must not fill with holds, and a new kind is a contract change. Confidence 60. Queue as `[needs-user-call]`.
- **D?spec-42-number-unclaimed** · 2026-12-14 · Spec number 42 was taken without `claims.mjs claim`: the tool refuses in this session. No spec file, no ARCHIVE line and no `claims` branch entry held 42 at the time. *Why:* the guard is not one to switch off. Confidence 85 that 42 is free.
