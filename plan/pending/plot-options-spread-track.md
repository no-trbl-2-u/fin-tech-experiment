---
date: 2026-12-17
---

## Notes
- The options spread track is plotted and built under ADR-0069 while it is Proposed, on the owner's word "Plot and build now" (2026-12-17), as plan 37 was under ADR-0056. No option paper order is sent before the owner accepts it: 43.16 is held on that. The charter's s2, s3 and s4 are not edited here.
- The earlier estimate given to the owner was 20 to 25 chunks. The plot has 28 in two new specs and 3 added to specs 38 and 41. The difference is the past-data test: the price model was never checked on a spread and no two-strike option data is on disk, so spec 44 starts with a fetch and a check.

## Edit plan/README.md
~~~ old
left |

> What was built before adoption is in
~~~
~~~ new
left |
| 43 | An options trader holds two-leg spreads in a separate $2,000 paper pot, picked by a daily AI session, each spread one unit of risk with a capped loss | [43-options-spread-paper-stage.md](43-options-spread-paper-stage.md) | planned (**Asap**: each chunk) | 17 left |
| 44 | A written spread rule is tested once on past daily bars, after the price model is checked on real spreads and the simulator learns two legs | [44-options-spread-past-data.md](44-options-spread-past-data.md) | planned (**Asap**: each chunk) | 11 left |

> What was built before adoption is in
~~~

## Edit plan/README.md
~~~ old
**Held** (waits on a person's word; never picked until the
~~~
~~~ new
- **43.1** · options paper stage: the experiment entry (ADR-0069)
- **43.2** · options paper stage: the pot's config, the other pots' pinned
- **43.3** · options paper stage: the governor's spread check
- **44.1** · options past-data test: raw daily bars for SPY, QQQ, IWM
- **43.4** · options paper stage: the pot counts spreads as units, with marks
- **43.5** · options paper stage: decision file and sizing
- **43.6** · options paper stage: two-leg quotes, the floor and the mark
- **43.7** · options paper stage: the adapter's two-leg order
- **44.2** · options past-data test: option bars for strike pairs
- **44.4** · options past-data test: the simulator fills a spread
- **43.8** · options paper stage: the order script opens and shows
- **43.9** · options paper stage: the order script closes, cancels, refreshes, marks
- **44.5** · options past-data test: both legs settle, a sold leg is counted
- **44.6** · options past-data test: the cost sample from live quotes
- **43.10** · options paper stage: the guard and the ledger branch
- **43.11** · options paper stage: the daily run does not see the pot
- **44.3** · options past-data test: the model checked on real spreads
- **44.7** · options past-data test: the net-price fill, model version 3
- **43.13** · options paper stage: the day's report
- **43.14** · options paper stage: shadow units and what could have been
- **43.12** · options paper stage: the options trader skill with a dry mode
- **44.8** · options past-data test: the experiment entry
- **43.15** · options paper stage: isolation tests
- **43.17** · options paper stage: the feed's quote age, read in market hours
- **44.9** · options past-data test: the rule
- **44.10** · options past-data test: runner, scorer, attempts, limits table

**Held** (waits on a person's word; never picked until the
~~~

## Edit plan/README.md
~~~ old
## Specs

| # | Initiative | Spec | Status | Progress |
~~~
~~~ new
- **43.16** · the first option paper orders: needs ADR-0069 Accepted (it changes ADR-0010 and charter s4 for this pot) and the owner's go · since: 2026-12-17 · until: ADR-0069 is Accepted and the owner says go · max_age: 14d
- **44.11** · the one past-data run waits for the owner's go, as 29.10 and 36.10 did · since: 2026-12-17 · until: the owner says go · max_age: 14d

## Specs

| # | Initiative | Spec | Status | Progress |
~~~

## Add plan/38-weekly-review.md
~~~ acceptance
- **A?options-week** The weekly script adds up the options pot's
  week as a fourth track (`options_trader`) from the
  `spread-ledger` branch and `results/spreadtrade/`: spreads
  opened and closed, the week's result after fees, the open
  units at their last mark, the latches. A missing record is
  `no_record`. The combined total counts four tracks and names
  the absent ones. The skill and the page say four.
~~~
~~~ chunks
- [ ] **38.?options-week** The weekly review counts the options pot as a fourth track · M · closes A?options-week · needs 43.13
  - `scripts/weekly_review.py`, `tests/test_weekly_review.py`,
    `.claude/skills/weekly-review/SKILL.md`; the options pot's
    isolation test names the weekly reader as its exception.
~~~

## Add plan/41-cockpit.md
~~~ acceptance
- **A?options-pot** `cockpit/public/core.js` rebuilds the options
  pot from the broker's order list: the `osp-` prefix, two-leg
  orders, x100, net prices and a credit's held-back cash. A test
  runs the page's sums and `engine/spreadtrade/pot.py` on one
  ledger and fails on a cent of difference. The limits file
  holds the pot's numbers from `config/options_spread.yaml`.
- **A?options-views** The cockpit shows the options pot as a
  fourth track: its view and panels, the overview, the trends,
  the checks strip and the architecture page's cells. Every
  "three tracks" text says four, and the tests that pin three
  pin four.
~~~
~~~ chunks
- [ ] **41.?options-pot** Orders become four pots: the options pot's sums, checked against the engine · M · closes A?options-pot · needs 43.9
  - `cockpit/public/core.js`, `scripts/cockpit_limits.py` and its
    isolation test's import list, fixtures, tests.
- [ ] **41.?options-views** The options track's view, and four tracks on every page · M · closes A?options-views · needs 41.?options-pot
  - `cockpit/public/page.js`, the views, `cockpit/src/routes.js`,
    `cockpit/architecture.src.json`,
    `scripts/cockpit_architecture.py`, tests.
~~~

## Decisions
- **D?osp-now** · 2026-12-17 · (owner) The options spread track is plotted and built now, the paper stage (spec 43) and the past-data test (spec 44) at once, both on the Asap lane, under ADR-0069 while it is Proposed. *Why:* the owner's words, "Plot and build now" and "Both at once" (`docs/interview/round-19.md`). *Would change it:* the owner holding either part.
- **D?osp-two-specs** · 2026-12-17 · (proposed) Two new specs, 43 and 44, and three chunks added to specs 38 and 41; nothing is added to specs 35 or 37. *Why:* those two own surfaces that end flat each day with one leg and a resting stop; the weekly review and the cockpit own the surfaces a fourth track extends. Confidence 75. Queue as `[needs-user-call]`.
- **D?osp-numbers-unclaimed** · 2026-12-17 · Spec numbers 43 and 44 were taken without `claims.mjs claim`: the claim was refused because this cloud session loaded no project hooks, and the check was not skipped. No spec on `main` and no open pull request held either number. *Why:* the guard check is not one to switch off. Confidence 90 that both are free.
- **D?osp-orders** · 2026-12-17 · (proposed) A spread is sent as one Alpaca multi-leg limit order for the day, opening and closing; the net price is kept positive with a `net_side` of debit or credit; no script has a single-leg option order. *Why:* Alpaca refuses an order with an uncovered leg and has no stop order for a spread (Alpaca docs, read 2026-12-17); two separate orders could fill one leg only. Confidence 75. Queue as `[needs-user-call]`.
- **D?osp-governor** · 2026-12-17 · (proposed) The spread check is a new pure function `check_spread` in `engine/governor.py`; `check` does not change; `allow_short` stays false and is not read for a covered sold leg; a limits dict without the pot's two keys refuses every spread. *Why:* ADR-0069 item 2 allows the sold leg only inside a spread and for this pot only; a pot-wide `allow_short: true` would allow a naked sale. Confidence 75. Queue as `[needs-user-call]`.
- **D?osp-marks** · 2026-12-17 · (proposed) Each quote read writes the open units' net values to the ledger as a `marks` note; equity, the day's loss and the latches come from fills and marks only; a unit's value is kept between 0 and its width; a leg with no fresh quote keeps the last mark and flags the equity stale. *Why:* a spread held for weeks moves with no fill, and the free feed read $100 for a spread worth at most $100. Confidence 65. Queue as `[needs-user-call]`.
- **D?osp-floor** · 2026-12-17 · (proposed) The volume floor ADR-0069 item 5 leaves to the plan: a stock needs a 20-day median dollar volume of $500 million and a price of $20; every leg needs open interest of 500 contracts and a quoted width of at most 10% of its mid or $0.10. Each is a dial in `config/options_spread.yaml`. *Why:* the research found an average retail option spread of 12.6% (`research/raw/41-options-evidence.md`); none of the four numbers is measured. Confidence 50. Queue as `[needs-user-call]`.
- **D?osp-exits** · 2026-12-17 · (proposed) No resting order protects a spread. The session closes a unit at its target, stop or date; a scheduled guard from 15:15 New York closes any unit whose date is due and enforces nothing else. *Why:* Alpaca has no stop order for a spread; the most a unit can lose is fixed at entry. Confidence 65. Queue as `[needs-user-call]`.
- **D?osp-assignment** · 2026-12-17 · (proposed) On an assignment, exercise or expiry of one of the pot's contracts the guard writes a note and the pot halts until the owner clears it; no script sends a stock order for the pot. *Why:* ADR-0069 asks for a rule; the pot has no stock path and CLAUDE.md leaves a choice like the unwind to the owner. Confidence 60. Queue as `[needs-user-call]`.
- **D?osp-whatif** · 2026-12-17 · (owner's note; shape proposed) "What could have been" is a replay of the ledger's own decisions at other limit numbers, with a decision refused only for a limit kept as a shadow unit and marked daily. It is marked hypothetical and feeds no gate, rule or count. *Why:* ADR-0069 item 12; the replay is arithmetic on records the pot already writes. Confidence 75.
- **D?ost-check** · 2026-12-17 · (proposed) Before the past-data run the price model is checked on real two-strike prices of 2024, with the pass mark written first. On a miss the model's volatility becomes a straight line in moneyness, fitted on Feb to Jun 2024 only; if it still misses, the run is labelled "model-priced, not evidence" and cannot pass. *Why:* ADR-0040 says a model that misses by more than the cost changes; the model has one volatility for every strike and was checked on single contracts only. Confidence 60. Queue as `[needs-user-call]`.
- **D?ost-costs** · 2026-12-17 · (proposed) A simulated spread fills at the model's net mid moved by both legs' half-widths, each the larger of a dollar floor and a share of the leg's price, both taken from a sample of live quotes on three market days; the result is read at 1x and 2x; `OPTION_MODEL` goes to 3. *Why:* the single-option rule (6.3% of each leg's price) would cost 57% of a $5-wide SPY spread's value each way, against $0.125 on the quoted legs (one reading, 2026-12-17). Confidence 60. Queue as `[needs-user-call]`.
- **D?ost-rule** · 2026-12-17 · (proposed) The tested rule: weekly, with the 50-day trend, on SPY, QQQ and IWM, in a credit version and a debit version; two attempts on a list of their own (`O-0001`), apart from the daily registry and the intraday list. *Why:* ADR-0069 item 9 asks for a written rule and names none; two versions keep the luck allowance small. Confidence 55. Queue as `[needs-user-call]`.
