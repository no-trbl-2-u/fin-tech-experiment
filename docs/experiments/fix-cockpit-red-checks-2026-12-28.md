# fix-cockpit-red-checks: the money check was off by a credit spread's mark, and the daily ETF run's fills read as a late ledger

What the owner saw: on 2026-12-28 at 16:18 UTC the cockpit's checks strip showed Positions pass, Money fail +$17.04 and Ledgers fail -2 fills. Paper only. No order, limit, config file or strategy rule is changed by this fix, and no ledger line is written or back-filled.

How it was traced: the page's own code (the Worker's `handle`, the poller, `page.js` `assemble`) was run here against the live paper account and the four ledger branches, read only. It gave the same two numbers. The account's full activity list (172 fills, 74 fee rows) was then added up by pot with no cockpit code.

## Money, +$17.04

| Pot | The page | The broker's rows and prices |
|---|---|---|
| Daily ETF | +23.47 | +23.51 before fee rows |
| Stock day trader | -53.97 | -53.59 before fee rows |
| Crypto day trader | -98.66 | -98.66 |
| Options spreads | +4.00 | -13.00 before fee rows |

Root cause: `cockpit/public/core.js`, `spreadMarkOf`. It valued every unit at the bought leg's price less the sold leg's, kept between 0 and the width. That is right for a debit unit. A credit unit is worth the sold leg less the bought leg, what buying it back costs; the engine marks it that way (`engine/spreadtrade/quotes.py`). For the IWM 259/260 put credit unit (sold at 0.18) the bought leg was 1.12 and the sold leg 1.29: -0.17, kept at 0. The pot then read the whole 0.18 credit as won, +$18, where the broker's prices gave +$1. The other two units are debit units and were right (AMZN -4, SPY -10). 18 - 1 = $17.00 of the $17.04. The check has been off by this unit's mark since it opened on 2026-12-22.

The last $0.04 is inside the check's allowance (1 cent times the square root of the number of fills, $0.10 here).

What changed: `spreadMarkOf` takes the sold leg less the bought leg for a credit unit. One test held the wrong number: `reconcile.test.mjs` set the options account's result to 440, which was the page's own figure, not the broker's. It now adds the fixture's leg fills and leg prices up itself (200) and the page must match it.

## Ledgers, -2 fills

The two fills are the daily ETF run's orders of 2026-12-25 01:17 UTC (QQQ buy `a644e7ae`, BIL sell `cc6656ec`). The market was closed on 2026-12-25, so they filled at the open of 2026-12-28, 14:30:01 UTC. The `paper-ledger` branch names both orders (an `order` record and an "order submitted, not yet filled" note each) and its last line is 2026-12-26 01:17 UTC.

Root cause: the books are not wrong, the check's clock is. The daily run writes a fill's ledger line at its next run (`.github/workflows/paper-run.yml`, 01:15 UTC Tuesday to Saturday), not when the order fills. The ledgers check gave every track ten minutes, which fits the three traders that write a fill within seconds. So the check was red from ten minutes after any ETF fill until the next run, about ten and a half hours on a normal day.

What changed (the owner's choice of 2026-12-28, from three): a filled ETF order that the ledger already names is waiting until the next scheduled run plus one hour, then red. An ETF fill of an order the ledger does not name still gets ten minutes. Once the ledger has a line later than the fill and no fill line, it is missing at once, as before. The schedule is not typed in the page: `cockpit/architecture.src.json` names the workflow and its cron line, `scripts/cockpit_architecture.py` fails unless that file holds exactly that one cron line, and the page reads it from `architecture.json` (`schedules.etf_order_run`). Without the file the page gives an ETF fill ten minutes, as before. (The first build put the schedule in `limits.json`; the guard on `scripts/cockpit_limits.py`, which lets it read the config loaders only, refused that, and the guard was left as it is.)

## Result

- `cockpit/test/options.test.mjs`, `live-shapes.test.mjs`, `strips.test.mjs`: five new tests, each failed before the fix. All 427 cockpit tests pass.
- `tests/test_cockpit_architecture.py`: two new tests for the schedule.
- The fixed page run against the live paper account, three times from 18:33 UTC: Positions pass, Money pass (+$0.04 or +$0.05 against a $0.10 allowance), Ledgers waiting for 2 fills until 2026-12-29 02:15 UTC.

## Seen and not fixed here

- The broker bills option fee rows (OCC clearing, ORF, option TAF and REG: $0.22 for the first two spreads). The options pot's ledger writes `fees_usd` 0 and the page's comment says the broker bills none. The page splits those rows over the day's stock and ETF fills ($0.08 to the ETF pot, $0.14 to the stock pot). The money total is right; each pot is off by cents. Plotted as a chunk of spec 43 on the owner's word.
- One run here, with the two account reads about a second apart, showed -$0.96: an option leg moved one cent between reading the equity and reading the positions. Reading both at once, as the Worker does, 40 of 40 pairs agreed to the cent. If the live page shows about $1 for one poll, this is why.
