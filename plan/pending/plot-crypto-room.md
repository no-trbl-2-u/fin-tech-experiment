---
date: 2026-12-12
---

## Add plan/37-crypto-day-trading-paper-stage.md
~~~ acceptance
- **A?cpt-scan-wide** The crypto trader's scan lists more coins, and the number is read from one place. The owner, 2026-12-12: "does crypto only do the top 5 coins? I want crypto trader for allow for all coins which will provide more freedom to trade in instead of wrapping all the money up all day in the same coin". Facts: the top 5 belongs to the past-data test (plan 36) only; the live trader may already trade any Alpaca USD coin except stablecoins (ADR-0056 item 4); `scripts/crypto_data.py scan` already reads the bars of every coin it considers (33 on 2026-12-11) and only cuts the list it prints to `--top`, default 10. The owner chose a wider scan (the example shown was 25). `config/crypto_daytrade.yaml` gets a key `scan_top` (default 25), validated as a whole number from 1 to the coin count; `scan` with no `--top` prints that many; `--top N` still overrides it. `.claude/skills/crypto-trader/SKILL.md` runs `scan` with no number and says any coin the scan lists may be traded, as before, and that `--scan-rank` is the place in that list. No limit changes: risk, caps, hours and the latches are untouched, and `scan_top` is a width, not a limit. A test pins the config key, the default, the override and the skill text, and that the number appears in the config alone. Unknown keys are still refused.
- **A?cpt-cap-25** The crypto pot's `max_position_pct` is the figure ADR-0063 is accepted with (the example shown to the owner is 25; the owner sets it). The chunk waits for ADR-0063 to be Accepted and for the owner's number. It changes that one value in `config/crypto_daytrade.yaml` and the tests that pin 50, and nothing else: risk a trade stays 0.5%. A test shows `status` reporting `max_position_usd` as the new share of equity and a sizing at a 1% stop cut by the cap.
- **A?cpt-sold-early** The day's crypto analytics follow each coin the session sold early with `sell-target --now` to the flat-from time on the same one-minute bars and record what holding it would have given (stop, target or flatten, in dollars and in R), marked hypothetical, beside the result of the first buy filled after the sale on the same UTC day (or "none"; the sale does not say what the cash is for, so the pairing is by time and is labelled so). The target and stop are the position's own, from its decision file. This feeds no rule and no limit, and the session acts on none of it; acting on it would need a new ADR (the owner will decide after a day of evidence). The weekly review shows the count of early sells and the sum of both columns, each with the count it rests on. A skipped candidate's what-if is already built (spec 40, A11: `passed_over` in `scripts/crypto_analytics.py`, read by `scripts/weekly/coin_track.py`) and is not planned again. Tests on fixture ledgers and bars cover a stop, a target, a flatten and a position still open at the flat-from time; the same bytes on a second run; no change to `day`, `trades` or the pot's figures.
- **A?cpt-estimate-cmd** At each 15-minute check, the session logs one estimate by one command that sends nothing: `python3 scripts/crypto_estimate.py` (a new read-only script that imports no order path, reads no key and writes no ledger record). For each coin the pot holds it writes the result so far in dollars (after the sell fee) and in R (entry fill less the resting stop), the time held, the stop and the target. It also takes the session's own best other candidate (`--best COIN/USD --entry P --stop P --target P --reason "text"`, or `--best none --reason "text"`), checks that the coin is not held, not a stablecoin and that stop < entry < target, and logs it. One checked line goes to `results/cryptotrade/estimates/DATE.jsonl`, marked an estimate. This is record-only: it feeds no rule and no limit, the session acts on none of it (no buy, no `sell-target --now` is made because of it), and acting on it would need a new ADR (the owner will decide after a day of evidence). The skill's watch loop runs it after each `refresh`; a failure of it never stops a buy, a sell or the flatten and is not retried in a loop. Tests: each refusal writes nothing; no broker is built (an import test); a second call appends a second line; the skill text is pinned.
- **A?cpt-estimate-review** The day's crypto analytics count the estimate lines and carry, for each held coin, its last logged result so far in dollars and in R; the weekly review shows the count of checks, the count of coins estimated, the count of checks that named a best other candidate, and the sum of the last results in dollars and in R, each with the count it rests on. Record-only: it feeds no rule and no limit, and the session acts on none of it. A day with no estimate file shows "not recorded", never zero.
~~~
~~~ chunks
- [ ] **37.?cpt-scan-wide** The scan lists more coins, the width read from the config · S · closes A?cpt-scan-wide · needs —
  - `config/crypto_daytrade.yaml` (a new key `scan_top`, no limit),
    `engine/cryptotrade/config.py`, `scripts/crypto_data.py`,
    `.claude/skills/crypto-trader/SKILL.md`,
    `tests/test_crypto_trade_config.py`, `tests/test_crypto_trader_skill.py`.
- [ ] **37.?cpt-sold-early-analytics** What a coin sold early would have done is recorded beside what came next · M · closes A?cpt-sold-early · needs —
  - `scripts/crypto_analytics.py`, `engine/analytics_shapes.py` (reuse the
    stock track's sold-position shape if it has landed, else a new
    `sold_early` shape), `scripts/weekly/coin_track.py`,
    `scripts/weekly/analytics_blocks.py`, their tests.
- [ ] **37.?cpt-estimate-cmd** One command logs an estimate of each held coin and the best other candidate, record-only · M · closes A?cpt-estimate-cmd · needs 37.?cpt-scan-wide
  - New `scripts/crypto_estimate.py`, `.claude/skills/crypto-trader/SKILL.md`
    (the watch loop), `tests/test_crypto_estimate.py`,
    `tests/test_crypto_trader_skill.py`. It needs the scan chunk first only
    because both edit the skill and its test.
- [ ] **37.?cpt-estimate-review** The day's analytics and the weekly review show the estimates, with counts and sums · S · closes A?cpt-estimate-review · needs 37.?cpt-estimate-cmd, 37.?cpt-sold-early-analytics
  - `scripts/crypto_analytics.py`, `scripts/weekly/coin_track.py`,
    `scripts/weekly/analytics_blocks.py`, their tests. It follows the
    sold-early chunk because both edit the same readers.
- [ ] **37.?cpt-cap-25** The pot's per-coin cap is the figure ADR-0063 is accepted with · S · closes A?cpt-cap-25 · needs —
  - `config/crypto_daytrade.yaml` (`max_position_pct`), the tests that pin
    50 (`tests/test_crypto_trade_config.py`, `tests/test_crypto_costs_sizing.py`,
    `tests/test_crypto_trade_decision.py` as they name it). Held: it
    waits on ADR-0063 being Accepted and on the owner's number.
~~~
~~~ questions
- **How many coins should the crypto scan list?** Default: 25, the example the owner was shown; the owner did not state a number. Any listed coin may be traded; the scan already reads every coin and only the printed list is cut. The owner's to say.
- **What per-coin cap should the crypto pot have?** Default: 25% of the pot's equity (up to 4 positions at once), the example the owner was shown; the owner did not state a number. It is ADR-0063 (Proposed); chunk 37.?cpt-cap-25 is held until the owner accepts it with a number. The owner's to say.
- **Should the crypto session ever act on the estimates (sell a held coin for a better candidate, as ADR-0062 allows the stock trader)?** Default: no; the estimates are record-only. The owner: "we'll wait for a day to see if we should add/configure it". Acting on them needs a new ADR, the owner's call after the evidence.
~~~

## Decisions
- **D?cpt-scan-from-config** · 2026-12-12 · (proposed) The scan's width is one key, `scan_top`, in `config/crypto_daytrade.yaml`; the skill and the script read it and name no number. *Why:* the owner asked for the number to come from one place; a number in the skill, the script and a test drifts. Confidence 70.
- **D?cpt-scan-25** · 2026-12-12 · (proposed) The default width is 25. *Why:* it is the example the owner was shown; the owner did not state a number, and the scan already reads the bars of every coin, so a wider list adds no data cost. Confidence 50; the owner's to set.
- **D?cpt-cap-held** · 2026-12-12 · (proposed) The cap chunk sits in the Held lane until ADR-0063 is Accepted. *Why:* a limit is the owner's (`CLAUDE.md`, `CHARTER.md` s9) and ADR-0056, which holds the 50%, is itself Proposed. Confidence 90.
- **D?cpt-skipped-built** · 2026-12-12 · (proposed) No chunk is plotted for "what each skipped candidate did next": it is built (`passed_over` in `scripts/crypto_analytics.py`, spec 40 chunk 40.7; the weekly review shows its count and mean R in `scripts/weekly/analytics_blocks.py`). *Why:* plot only what is new. Its rule is fixed (stop at the lowest low of the prior 60 minutes, target at twice the risk, after fees), not a decision's own stop and target, because a skipped coin has no decision file. Confidence 85.
- **D?cpt-sold-next-buy** · 2026-12-12 · (proposed) "What the cash went to" for a coin sold early is the first buy filled after the sale on the same UTC day, labelled as paired by time. *Why:* the crypto `sell-target --now` takes a reason in words and no link to a later trade; adding an option would change the order script, which this record-only plot does not. Confidence 60.
- **D?cpt-estimate-own-script** · 2026-12-12 · (proposed) The estimate is a new script, `scripts/crypto_estimate.py`, not a subcommand of `scripts/crypto_order.py`. *Why:* it keeps the one order path free of a logging command, and an import test can show the new script holds no broker. `candidates add` is the other way (a local append in the order script); the owner can ask for that form. Confidence 65.
- **D?cpt-estimate-session-figures** · 2026-12-12 · (proposed) The best other candidate's entry, stop, target and reason are the session's own figures, checked by the script, not worked out by it. *Why:* the stock record is the session's own estimate (ADR-0062 items 2 and 3), and a fixed rule is already in the skipped-candidate what-if. Confidence 60.
- **D?cpt-estimate-no-action** · 2026-12-12 · (proposed) The session acts on no estimate; the skill says so and a test pins the text. *Why:* the owner asked for research and prediction logic to be configured and to wait a day before deciding more. Confidence 85.
- **D?cpt-estimate-cadence** · 2026-12-12 · (proposed) One estimate at each 15-minute check, after `refresh`, only while a coin is held or a best candidate is named. *Why:* the watch loop already runs at that rhythm; an hourly or per-minute log is a different cost. Confidence 75.
- **D?cpt-room-asap** · 2026-12-12 · (proposed) The scan and the record-only chunks are Asap, after the stock day trader's sell chunks. *Why:* the owner wants the evidence to start collecting; none of them is a limit or an order. Confidence 75.

## Edit plan/README.md
~~~ old
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
~~~
~~~ new
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
- **37.?cpt-scan-wide** · the crypto scan lists more coins, the width from the config (owner, 2026-12-12).
- **37.?cpt-sold-early-analytics** · what a coin sold early would have done, recorded, nothing acted on (owner, 2026-12-12).
- **37.?cpt-estimate-cmd** · a read-only estimate of each held coin and the best other candidate at each check (owner, 2026-12-12).
- **37.?cpt-estimate-review** · the estimates in the day's analytics and the weekly review (owner, 2026-12-12).
~~~

## Edit plan/README.md
~~~ old
- **24.8** · changes what the paper governor measures: needs ADR-0046 Accepted and the owner's answer to the order-sizing question (spec 25 question 6) · since: 2026-12-08 · until: ADR-0046 is Accepted and question 6 is answered · max_age: 14d
~~~
~~~ new
- **24.8** · changes what the paper governor measures: needs ADR-0046 Accepted and the owner's answer to the order-sizing question (spec 25 question 6) · since: 2026-12-08 · until: ADR-0046 is Accepted and question 6 is answered · max_age: 14d
- **37.?cpt-cap-25** · the crypto pot's per-coin cap needs ADR-0063 Accepted with the owner's number · since: 2026-12-12 · until: ADR-0063 is Accepted · max_age: 14d
~~~
