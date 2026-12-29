---
date: 2026-12-28
---

## Add plan/41-cockpit.md
~~~ acceptance
- **A?credit-mark** The options pot at the account's leg prices values a credit unit at the sold leg's price less the bought leg's (what buying it back costs), a debit unit at the bought leg's less the sold leg's, both kept between 0 and the width. A test adds up the fixture's leg fills and leg prices with no page code and the pot's P&L equals it.
- **A?etf-fill-wait** A filled order of the daily ETF run that its ledger already names (an `order` record or the "order submitted" note) is waiting, not red, until the run's next scheduled time plus one hour; after that it is red. An ETF fill of an order the ledger does not name gets ten minutes. A ledger line later than the fill with no fill line is `missing_in_ledger` at once. The schedule is the one cron line of `.github/workflows/paper-run.yml`, carried in `architecture.json` (`schedules.etf_order_run`); the generator fails when they differ.
~~~
~~~ chunks
- [ ] **41.?red-checks** The money check values a credit unit as the engine does, and the ledgers check waits for the daily ETF run's next run · S · closes A?credit-mark, A?etf-fill-wait · needs —
  - `cockpit/public/core.js` (`spreadMarkOf`, `checkLedgers`, `nextEtfRunMs`), `cockpit/public/page.js`, `cockpit/public/views/checks-strip.js`, `scripts/cockpit_architecture.py`, `cockpit/architecture.src.json`, `cockpit/public/architecture.json`, `docs/experiments/fix-cockpit-red-checks-2026-12-28.md`. No order path, limit, config or strategy rule changes.
~~~

## Add plan/43-options-spread-paper-stage.md
~~~ acceptance
- **A?option-fees** The options pot counts the fees the broker bills for its orders (the account's option fee rows: OCC clearing, ORF, option TAF and option REG): the pot's ledger holds them, its cash and P&L are less them, and the cockpit puts each option fee row in the options pot and none in the stock or ETF pot. A test replays the fee rows of 2026-12-22 and 2026-12-23 (shapes as the broker sends them, ids changed) and the three pots' fees equal the rows by kind.
~~~
~~~ chunks
- [ ] **43.?option-fees** The options pot and the cockpit count the broker's option fee rows in the options pot · M · closes A?option-fees · needs —
  - Seen 2026-12-28: $0.22 of option fee rows for two spreads; the pot's ledger writes `fees_usd` 0 and `cockpit/public/core.js` (`attributeFees`) splits the rows over the day's stock and ETF fills ($0.08 ETF, $0.14 stock). The money total is right; each pot is off by cents, about 9 cents more a spread.
  - A fee row has no order id and is dated by settlement day: decide how a row is matched to a unit (by day and contract count, or to the pot as a whole) before the ledger's shape changes.
  - The comment "the broker bills no option fee row" above the spread functions of `cockpit/public/core.js` is false and goes.
~~~

## Notes
- Chunk 41.?red-checks is built in the same pull request as this plot, on the owner's word of 2026-12-28 (a screenshot of the red strip, then "A then B" and "Cockpit waits"). A chunk with no number cannot be closed, so its close file follows once it is numbered. Built with no claim, on the session's own branch (a cloud session does not push the `claims` branch). Tests: `cockpit/test/options.test.mjs`, `cockpit/test/live-shapes.test.mjs`, `cockpit/test/reconcile.test.mjs`, `cockpit/test/strips.test.mjs`, `tests/test_cockpit_architecture.py`.
- Checked against the live paper account after the fix, read only, three runs from 18:33 UTC on 2026-12-28: Positions pass, Money pass (+$0.04), Ledgers waiting for the two ETF fills until 2026-12-29 02:15 UTC. The write-up is `docs/experiments/fix-cockpit-red-checks-2026-12-28.md`.
- The owner asked on 2026-12-28 for a retro of each trader each day with a log of mistakes, and to agree what a mistake is first. Nothing binding defines one. The interview on the definition follows this pull request; no retro is plotted here.

## Decisions
- **D?cockpit-etf-fill-wait** · 2026-12-28 · The owner's choice, from three (the cockpit waits; a run after the open writes the fills sooner; both): the ledgers check holds a filled ETF order that the ledger names as waiting until the daily run's next scheduled time plus one hour. *Why:* the books were not wrong; the daily run writes a fill at its next run, so the ten minutes that fit the traders made the strip red for about ten hours on every day the ETF run traded. *Would change it:* a run that writes ETF fills when they happen, or scheduled runs seen more than an hour late. The one hour is the agent's number, said in the question the owner answered. Confidence 85.
- **D?cockpit-credit-mark** · 2026-12-28 · Engineering call (agent), a bug fix with no choice in it: the page values a credit unit as the engine does. Recorded because it moves the options pot's P&L on the page by the mark of every held credit unit (-$17.00 on the day it landed).
- **D?option-fees-plotted** · 2026-12-28 · The owner's choice, from three (plot it; move the rows in the cockpit only; leave it): option fee rows are plotted as one chunk of spec 43 for the pot and the cockpit together, in table order with no lane. *Why:* a cockpit-only move would make the page's options pot differ from the pot's own ledger by the fees; the amounts are cents. Confidence 80.

## Edit plan/README.md
~~~ old
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
~~~
~~~ new
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
- **41.?red-checks** · the money check values a credit unit as the engine does, and the ledgers check waits for the daily ETF run's next run (owner, 2026-12-28; built with its plot).
~~~

## Footguns
- **guarded-generator-takes-no-new-read** · the first build made `scripts/cockpit_limits.py` read a workflow file; its isolation test (the owner's condition for naming it an exception) refused the import and the path, found only by the full gate → before adding a read to a generator, grep `tests/` for an isolation test of that script; schedules and other facts tied to a file go through `scripts/cockpit_architecture.py` · seen 1× · last 2026-12-28 · open
- **test-takes-the-pages-number-as-the-brokers** · a reconcile test set the "broker's" figure to what the page itself worked out, so a wrong mark passed as agreement → a broker-side figure in a test is added up in the test from the fixture's raw rows, with no call to the code under test · seen 1× · last 2026-12-28 · open
- **check-clock-fits-one-writer** · a wait or freshness window sized for writers that log within seconds was applied to a job that logs once a day → size a check's window from each writer's own schedule, read from where the schedule lives · seen 1× · last 2026-12-28 · open
