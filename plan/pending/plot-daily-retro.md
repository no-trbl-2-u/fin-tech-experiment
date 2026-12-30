---
date: 2026-12-30
---

## Notes
- Spec 45 (a daily retro for each track) is plotted from the owner's answers of `docs/interview/round-20.md`. ADR-0072 is Proposed, so 45.1 is held and nothing of the spec is built until the owner accepts it. The scheduled task (45.11) also waits for one day run by hand.
- The number 45 was not reserved with `scripts/claims.mjs`: the cloud session had no guard hook and the claim was refused. No open pull request and no file on `main` held a spec 45 on 2026-12-30.

## Edit plan/README.md
~~~ old
left |

> What was built before adoption is in
~~~
~~~ new
left |
| 45 | A daily retro for each track logs its mistakes by code, so a repeat can be seen and acted on | [45-daily-retro.md](45-daily-retro.md) | planned (**Asap**: each chunk) | 11 left |

> What was built before adoption is in
~~~

## Edit plan/README.md
~~~ old
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
~~~
~~~ new
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
- **45.1** · daily retro: the row shapes, the code lists, the config (owner, 2026-12-28: "the more important task")
- **45.2** · daily retro: the stock day trader's process mistakes
- **45.3** · daily retro: missed winners, hypothetical
- **45.4** · daily retro: the crypto and the options tracks
- **45.5** · daily retro: the ETF loop
- **45.6** · daily retro: the operations log
- **45.7** · daily retro: the reviewer's rows are merged or refused
- **45.8** · daily retro: repeats, the day's note, the fence
- **45.9** · daily retro: the reviewer's skill and the pull request check
- **45.10** · daily retro: the weekly review shows the counts and the repeats
- **45.11** · daily retro: one day by hand, then the nightly task
~~~

## Edit plan/README.md
~~~ old
## Specs

| # | Initiative | Spec | Status | Progress |
~~~
~~~ new
- **45.1** · the daily retro is built on ADR-0072, which is Proposed; every other chunk of spec 45 needs this one · since: 2026-12-30 · until: ADR-0072 is Accepted · max_age: 14d

## Specs

| # | Initiative | Spec | Status | Progress |
~~~

## Decisions
- **D?retro-held-until-adr** · 2026-12-30 · (proposed) Nothing of spec 45 is built while ADR-0072 is Proposed. *Why:* the codes and the row kinds are the ADR's definition; a change at acceptance would rewrite every chunk. Confidence 75. Queue as `[needs-user-call]`.
- **D?retro-fixed-code-list** · 2026-12-30 · (proposed) Every row has a code from a fixed list in `engine/retro_shapes.py`; a code is added only with a detector or a reviewer rule and two fixtures; what fits none is `other` with words. *Why:* free text cannot be counted, and a repeat is a count. Confidence 85. Queue as `[needs-user-call]`.
- **D?retro-refused-order-is-process** · 2026-12-30 · (proposed) An order the trader's own order script refused for a rule or a limit is a process row `order_refused`; a refusal for the broker's or the market's state is an operations row. *Why:* the guard worked, and the trader still asked for something its rules forbid. Confidence 60. Queue as `[needs-user-call]`.
- **D?retro-repeat-counts-days** · 2026-12-30 · (proposed) A repeat counts session days with at least one row of the code, not rows: 3 days in the track's last 20 day files. *Why:* five skips for one reason on one day are one event; ADR-0072 item 6 says "3 times" and does not say which. Confidence 65. Queue as `[needs-user-call]`.
- **D?retro-trade-result-not-cost** · 2026-12-30 · (proposed) A row tied to a trade carries that trade's result under the name `trade_result`; no field claims what the mistake cost. *Why:* the records hold the trade's result and nothing that says what the same trade would have made without the mistake. Confidence 80. Queue as `[needs-user-call]`.
- **D?retro-judgment-needs-then-evidence** · 2026-12-30 · (proposed) `merge` refuses a judgment row with no pointer into a record made at the time of the call; the result may be cited beside it, never alone. *Why:* the owner's definition is a call that was poor on what was known, and a result alone is hindsight. Confidence 75. Queue as `[needs-user-call]`.
- **D?retro-repeats-inside-weekly-cap** · 2026-12-30 · (proposed) Every repeat is listed on the weekly page; ADR-0059's cap of 5 suggestions stays, and the weekly session takes a repeat into its 5 or writes why not. *Why:* the owner chose "repeats get suggested" and ADR-0059 item 4 caps the list; this keeps both. Confidence 65. Queue as `[needs-user-call]`.
- **D?retro-one-nightly-session** · 2026-12-30 · (proposed) One scheduled session a day at 02:23 UTC reviews all four tracks and catches up at most 3 days. *Why:* one session costs less usage than four (ADR-0009), and 02:23 UTC is after the crypto flatten, the ETF loop and the paper run. Confidence 70. Queue as `[needs-user-call]`.
