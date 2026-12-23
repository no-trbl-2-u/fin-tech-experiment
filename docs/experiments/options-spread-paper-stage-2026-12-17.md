# Options spread experiment OSP-0001: the AI options spread paper stage, plumbing and gross-failure check

- id: OSP-0001 (the first entry on the options spread paper list; it takes no number of the daily register and no line of the intraday list)
- date written: 2026-12-17, before any option paper order has been sent and before any code of the stage is built
- status: not run. Nothing has run. ADR-0069 is Accepted (owner, chat, 2026-12-19) and the owner said go the same day (the session task's OWNER GO line reads GIVEN 2026-12-19). No option paper order is sent before the dry session is on record. Chunks 43.2 to 43.15 of plan 43 build the stage; 43.16 runs the dry session and, on the owner's word, the first session with paper orders, then writes the two scheduled tasks, which the owner arms.
- law: spec `plan/43-options-spread-paper-stage.md`; ADR-0069 (Proposed); ADR-0010 and `CHARTER.md` s2, s3 and s4 (ADR-0069 changes them for this pot only, once accepted and the charter is re-signed); ADR-0049 item 4 (the paper stage is judged at the charter's stage 3); `CHARTER.md` section 5, stage 3 (paper trading); the owner's answers in `docs/interview/round-19.md`.
- kind: a paper run, not a backtest. A plumbing and gross-failure check only. Attempt count: none. No attempt on any list: the daily count and the intraday list do not move, and no rule of the daily loop changes. The holdout stays sealed.

Everything above "Result" is fixed now. A changed rule, limit, window or pass mark is a new dated entry.

## Hypothesis

Run on the free Alpaca option feed for at least a month, the pipeline of a scheduled Claude session, one refusing order script, a guard that closes by date, and a daily record sends and records every two-leg order, fill, refusal and close without a mismatch, without a breach of the pot's limits, and with no spread held to its expiry day. This is a claim about plumbing. It would be wrong if any order left by another path, any limit was passed, a spread was held to its expiry day, or a day's record did not reconcile.

The AI's profit and loss is reported and is not tested for an edge: a month of one AI on a $2,000 pot cannot show one (ADR-0037, ADR-0048 item 2). The charter's stage 3 is "a plumbing and gross-failure check, not an edge test".

## The pot

- **Money:** $2,000 of virtual money, apart from the daily sleeve, the stock pot (prefix `dt-`) and the crypto pot (prefix `cdt-`), inside the one Alpaca paper account.
- **Names:** every order's client order id starts with `osp-`; every ledger record carries the broker `alpaca_paper_osp`; the ledger travels on the branch `spread-ledger`.
- **A spread is one unit:** its key is underlying, expiry, right and the two strikes. The pot, the governor, the reports and the ledger count units, never single legs. No script has a single-leg order path.
- **Counted by the pot's own fills:** units come from the `osp-` orders' fills, never from the account's position list.
- **Idle cash:** stays cash (ADR-0069 item 11). A credit spread's width times 100 a contract is held back from free cash until it closes.

## Limits

The pot's numbers are in `config/options_spread.yaml` (chunk 43.2) and are passed to the governor in memory. `config/limits.yaml` is not edited. The numbers fixed here (ADR-0069 item 7, spec Design item 5), each a share of the pot's equity:

- Most one spread may lose: 5% ($100 at the start). It stands in for the charter's 0.5% risk a trade.
- Most all open spreads together may lose: 75% ($1,500 at the start).
- New spreads are blocked for the day at a one-day loss of 10% ($200 at the start). Closing stays allowed. It stands in for the charter's 3% daily loss stop.
- Exposure is cut to half at 15% below the peak, until within 10%; both the 5% and the 75% halve with it.
- All opening orders halt at 22% below the peak until the owner clears it (ADR-0038).
- A spread's most possible loss: debit, the net price; credit, the width less the net price; times 100, times contracts. It must fit the 5% room, the 75% room and the pot's free cash. The script, not the session, sets the number of contracts: the most that fits, at least 1.
- Paper only. The sold leg is allowed only inside a two-leg order where the bought leg of the same underlying and expiry covers it (ADR-0069 item 2). It never sells an option on its own.

## Session and guard times

- **The day:** the New York date.
- **Session:** one scheduled Claude session each market day. Orders may be sent from 10:00 to 15:30 New York; the scheduled start is 10:15.
- **Guard:** `scripts/spread_guard.py` acts from 15:15 New York to the close on a market day.
- **Why 15:30:** Alpaca stops new orders and may close or exercise positions from 15:30 New York on expiry day (Alpaca docs, read 2026-12-17). No spread is held to that day.

## Orders

- One Alpaca multi-leg order (`order_class: mleg`): limit, `day`, two legs at ratio 1:1, whole contracts. Opening buys one leg and sells the other; closing is the reverse, again as one order.
- The price is the net price a share, always positive in our records, with `net_side` debit or credit.
- An order that does not fill lapses at the close. The session may cancel it and send a new decision at a new price.
- Spread kinds: debit and credit. Two legs, one expiry, two strikes. At entry the expiry is 14 to 42 days away (2 to 6 weeks).
- The decision file carries 13 keys: `underlying`, `kind`, `right`, `expiry`, `long_strike`, `short_strike`, `limit_net`, `target_net`, `stop_net`, `exit_by`, `reason`, `inputs`, `written_at`. Orders go only through `scripts/spread_order.py`.

## Exits

- There is no resting order: Alpaca has no stop order for a spread.
- `status` lists each open unit with its mark, target, stop and `exit_by` and says which are due. The session closes a due unit with `close`. The target and the stop are the session's.
- `exit_by` is no later than the last market day before the expiry. The guard closes any unit whose `exit_by` is today or past, writes the closing marks and reads the account's option activities. The guard enforces only the date.
- The 5% a spread is the backstop when a session is missed.
- Assignment, exercise or expiry of an `osp-` contract: the guard writes a note, the pot halts, and the report says so. No stock order is sent; the owner decides the unwind.

## Underlyings and the floor

SPY, QQQ and IWM always. A stock passes when its 20-day median dollar volume is at least $500 million and its price at least $20. Every leg needs open interest of at least 500 contracts and a quoted width of at most 10% of its mid or $0.10, whichever is larger. Each number is a dial in the pot file, and none is measured (confidence 50, plan 43 open question 2).

## Feed and marks

- **Feed:** Alpaca's free option feed (`indicative`). $0. `CHARTER.md` s3 (free data only) is unchanged.
- **An open needs:** both legs quoted, neither crossed, each no older than `max_quote_age_s` (set from one reading in chunk 43.6), each leg inside the floor, and a net mid inside 0 and the width. The script refuses when the net mid has moved past the decision's limit by more than 10% of the width.
- **Marks:** a spread held for weeks moves without a fill, so the script writes a `marks` record with every open unit's net value each time it reads quotes. A unit's value a share is the bought leg's mid less the sold leg's mid, kept between 0 and the width. Equity, the day's loss and the latches come from fills and marks alone. A leg with no fresh quote keeps the unit's last mark and the equity is flagged `stale`.
- **Prices are 2026-12-17 readings** of the free feed (round 19): one reading each, confidence 60.

## The stage 3 gate

From `CHARTER.md` section 5, stage 3, and spec 43 Design item 16, unchanged and not re-set here:

- at least 1 month on live prices;
- at least 30 filled spread orders;
- drawdown at most 75% of SPY's on the same dates;
- return shortfall inside the tracking-error interval.

It is a plumbing and gross-failure check, not an edge test. A failed gate goes back one stage and counts as an attempt (charter, ADR-0025).

## Yardstick

SPY on the same dates decides the gate, the charter's gate unchanged (ADR-0069 item 13, ADR-0018).

## Metric

Counted and reported, none of them scored against a gate other than the one above:

- Per day: decisions written, orders sent, refusals (each with its code), fills, closes by target, by stop, by `exit_by` and by the guard; the pot's profit and loss; each open unit's mark; SPY's return the same day.
- Reconcile: `osp-` orders in the account that the ledger lacks, and the reverse, leg by leg; the pot's cash against the account's `osp-` fills.
- Process: sessions that failed or ended early, guard runs missed, assignments, exercises and expiries seen.
- What could have been (ADR-0069 item 12): a decision refused only for a limit is kept as a shadow unit and marked daily. `scripts/spread_whatif.py` replays the ledger's decisions at other limit numbers (2.5, 5 and 10% a spread; 50, 75 and 90% in open spreads; 3, 6 and 10% day stop). It is arithmetic on the ledger, marked hypothetical, and feeds no gate, rule or count.

## Gross-failure lines

Any one of these found in the record is a failure of the plumbing and stops the stage until the owner decides:

- A spread held into its expiry day, or a guard run that exits non-zero without an issue opened.
- An order sent outside paper, or an order of the pot sent by a path other than `scripts/spread_order.py` and `scripts/spread_guard.py`, or any single-leg order.
- A sold leg sent without its covering leg in the same order.
- A fill in the account with an `osp-` id that the ledger lacks, or a leg that does not reconcile.
- The pot breaking a limit: the 5% a spread, the 75% in open spreads, an opening order while the 10% day stop or a latch was set, or the drawdown reaching the 22% halt without the halt holding.
- An assignment, exercise or expiry of a pot contract that the guard did not see.
- The daily loop, the paper run, the stock pot or the crypto pot changed by the presence of `osp-` orders.

No profit line is set. A negative month is reported and is not by itself a failure of the plumbing. Halts are expected (ADR-0069 Consequences): at 75% invested with every spread pointing one way, a day SPY moves 2% the wrong way reaches the 22% halt.

## Data window

- Data: Alpaca's live option quotes, open interest, stock and ETF bars, read at the time of each session and stamped with their fetch time. No past data; plan 44's past-data test is a separate entry.
- Inputs: prices and volume only. No news or filings are read until Q-R19-2 is answered (`docs/QUESTIONS.md`, `CHARTER.md` s2, ADR-0012).
- Window: from the first session with paper orders (date not set; it waits on the owner accepting ADR-0069 and saying go) for at least a month, then the owner's call. The dry session is dated separately and is not in the window.
- Holdout (2024-12-03 to 2026-12-02): not touched and not named by any step.

## Known biases

- The free feed's error on a narrow spread: on 2026-12-17 two spreads $1 wide read $35 and $100, and $100 is the most such a spread can be worth. The feed's error can be as large as a narrow spread's price, so marks and entry prices can be off by that much.
- Paper fills are Alpaca's simulation, not real fills; a paper two-leg order may fill better than a real one.
- No news is read: the session sees prices and volume only, so a stock spread may be held through an earnings date.
- The picks are an AI's, not a fixed rule: a month of them cannot be repeated or tested for an edge.
- A short month: 30 filled orders and one month show plumbing, not skill.
- The simulator's option price model (ADR-0042, Proposed) was fitted on SPY only and has not been checked on spreads; this stage does not use it for fills.
- The floor numbers and the pot's daily swings (about 15% of the money in near-the-money debit spreads on a day SPY moves 1% the wrong way) are one reading and a straight line, not measured.
- Average retail option bid-ask spread is 12.6% (`research/raw/41-options-evidence.md`); stock options may cost more than the three ETFs'.

## Change on 2026-12-23 (the owner's answer; plan 43, A?osp-guard-levels)

- **Exits.** The two lines of "Exits" that say the target and the stop are the session's and that the guard enforces only the date no longer hold alone. The session still closes at both first; from 15:15 New York the guard also closes a unit whose mark has reached its target or its stop, on the two legs' quotes read at that moment. With no fresh quotes the guard judges the date only and says so. Why: the session of 2026-12-22 died after its entry (10:20 to 10:21 New York) and nothing watched the open IWM unit until the guard. The owner chose "guard closes them" over date only.
- **The session stays alive.** It waits in the foreground in one turn, no longer on a scheduler that dies with it (`docs/specs/options-schedule.md`).
- **Stock underlyings.** The one stock decision so far was refused `bars_unavailable` (AMZN, 2026-12-22), and any other would have been: the request for daily bars ran to the present, which Alpaca's free plan does not serve for the whole market's feed. It now ends 16 minutes back and names the feed. The floor's number is unchanged.
- Counted each day as before: closes by target, by stop, by `exit_by` and by the guard (`why.source`).

## Result

Pending. Nothing has run and no option paper order has been sent.

- Dry session: pending
- First session with paper orders: pending (ADR-0069 accepted and the owner's go given on 2026-12-19; waits on the dry session)
- Schedule: pending
- Month's record against the gross-failure lines and the stage 3 gate: pending

## Records per session from 2026-12-19 (plan 40, A16, options trader)

2026-12-19: the options-trader skill gained the sections "Candidates (spec 40)" and "End-of-session records (spec 40)", so from a live session on the pot's own folder `results/spreadtrade/` holds, for each New York session day, `calls/` (one line for each pot script run, names only, the guard's in `calls/guard/`), `candidates/` (each underlying looked at and what became of it, written through `spread_order.py candidates add`), `analytics/`, `stamps/` and `traces/`; all five are git-ignored and landed by name with `git add -f`. Nothing here changes a trading rule, a limit or an order path. The dry session writes no analytics, stamp or trace. These records are data about what the session did, not a rule, a limit or evidence of an edge.

2026-12-19: the options-trader skill gained the sections "Logging a hold (spec 42, 42.?osp-hold-skill)" and "Departures from the skill (spec 40, 40.?osp-departures)". The session runs `spread_order.py hold add` for each open unit it reviews and keeps, and `spread_order.py departures add` at each departure from a skill step; the latter writes `results/spreadtrade/departures/<NYdate>.jsonl` (git-ignored, landed by name with `git add -f`), which the day's analytics and the weekly review show. A refusal or failure of either never stops or delays a close or an open. Nothing here changes a trading rule, a limit or an order path.
