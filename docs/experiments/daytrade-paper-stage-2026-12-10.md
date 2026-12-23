# Day-trading experiment DT-0001: the AI day-trader paper stage, plumbing and gross-failure check

- id: DT-0001 (the first entry on the day-trading paper list; it takes no number of the daily register and no line of the intraday list)
- date written: 2026-12-10, before any session has run and before any order has been sent
- status: not run. Chunks 35.1 to 35.9 of plan 35 are built; 35.10 runs the dry session and, on the owner's word, the first session with paper orders; 35.11 arms the schedule, also on the owner's word (`docs/interview/round-9.md`).
- law: ADR-0048 and ADR-0049 (Accepted by the owner, 2026-12-10), the owner's answers in `docs/interview/round-8.md` and `round-9.md`, spec `plan/35-ai-day-trading-paper-stage.md`.
- kind: a paper run, not a backtest. Attempt count: none. The daily count (171, `docs/experiments/README.md`) and the intraday list (plan 29) do not move, and no rule of the daily loop changes (ADR-0048 item 4).
- the method: the day-trader-skill pack's steps (MIT licence), written in our words in `.claude/skills/day-trader/SKILL.md` and run by Claude on our data and order scripts. Nothing of the pack is installed in the repo or run. Where the pack reads Yahoo, Alpaca's free IEX data and SEC EDGAR are read instead (ADR-0049 item 6).

Everything above "Result" is fixed now. A changed rule, limit, window or pass mark is a new dated entry.

## Hypothesis

Run on live IEX prices, news and filings for a month of market days, the pipeline of a scheduled Claude session, one refusing order script, bracket orders held by Alpaca, a flatten job and a daily record sends and records every order, fill, refusal and flatten without a mismatch and without a breach of the pot's limits. This is a claim about plumbing. It would be wrong if any order left by another path, any limit was passed, a position stayed open overnight, or a day's record did not reconcile.

The AI's profit and loss is reported and is not tested for an edge: a month of one AI on a $2,000 pot cannot show one (ADR-0037, ADR-0049 evidence: no public AI agent beat buy-and-hold after costs over six months or more; plan 29's result for the fixed rule says nothing about this AI).

## What will run

- **Pot:** its own virtual $2,000 inside the existing Alpaca paper account (ADR-0049 item 1). Limits are read from `config/daytrade.yaml` and `config/limits.yaml`, never retyped here: risk a trade, trades a day, position cap, entry window, flat-by time, and the charter's drawdown stops read against the pot.
- **Session:** one scheduled Claude session each market day, over the whole regular session (owner, round 9, answer 3), on the owner's Claude allowance (ADR-0009). Long only, whole shares, one bracket (entry, stop, target) per trade.
- **Orders:** only `scripts/daytrade_order.py`. It sizes from the stop, runs the pot's limits and the governor, writes the decision record first and sends. Orders carry a `dt-` client order id.
- **Flatten:** `scripts/daytrade_flatten.py`, run by `.github/workflows/daytrade-flatten.yml`, closes what is left before the close and does not need the session.
- **Report:** `scripts/daytrade_report.py` writes the day's record under `results/daytrade/` and reconciles the pot's ledger with the account's `dt-` orders.
- **Stages, each waiting on the owner's word:**
  1. Dry session (A15, chunk 35.10): the whole procedure with `buy --dry`; nothing is sent.
  2. First session with paper orders (A16): after Claude reports the dry session and the owner says go (round 9, answer 1).
  3. The schedule (A17, chunk 35.11): after Claude reports the allowance the dry session used and the owner says go (round 9, answer 2).

## Metric

Counted and reported, none of them scored against a gate:

- Per market day: decisions written, orders sent, refusals (each with its code), fills, exits by stop, by target and by flatten; the pot's profit and loss; SPY's return the same day.
- Count of decisions, orders and fills by half hour of the session, and the running count of fills (round 9: "collect data on frequency of trades").
- Reconcile: orders in the account held by neither track's ledger; cash or position mismatch of the pot against the account; any day the daily paper run's reconcile differs with day-trading orders present.
- Allowance: the session's length, its count of commands and the share of the owner's Claude allowance it used, as the owner reads it from the account (measured in the dry session; reported before the schedule is armed).
- Process: sessions that failed or ended early, flatten runs that left a position, positions open at the next day's start.

## Pass/fail numbers

Gross-failure lines (ADR-0037 reads gross failure, not an edge). Any one of these found in the record is a failure of the plumbing and stops the stage until the owner decides:

- Any order in the account with a `dt-` id that the pot's ledger does not hold, or any order from this track sent by a path other than `scripts/daytrade_order.py`.
- Any position of the pot held past the close, or a flatten that exits non-zero without an issue opened.
- Any trade that passed a limit of the pot (risk a trade, position cap, trades a day) or an entry sent while a latch was set.
- The daily paper run's reconcile, slice or limits changed by the presence of day-trading orders.
- The pot's drawdown reaching the charter's halt line (`CHARTER.md` s4, ADR-0038), read from `config/limits.yaml`.

No profit line is set. A negative month is reported, and is not by itself a failure of the plumbing. The numbers of the owner's later look (for example any line for stopping a track that loses) are the owner's to set and are not set here.

## Data window

- Data: Alpaca's free real-time IEX bars, quotes and news, and SEC EDGAR filings, read at the time of each session and stamped with their fetch time. No past data, no SIP, no Yahoo.
- Window: from the first session with paper orders (date not set; it waits on the owner's word) for at least a month of market days, then the owner's call. The dry session is dated separately and is not in the window.
- Holdout (2024-12-03 to 2026-12-02): not touched and not named by any step.
- Limits files used: `config/daytrade.yaml` and `config/limits.yaml` as they stand on the day of each session; a change to either is noted in this entry.

## Change on 2026-12-11 (ADR-0051, `docs/interview/round-10.md`)

Written before the first session. What changed, and why: the owner's answers of round 10.

- **No dry session first.** The first session (2026-12-11) sends paper orders from the open. Stage 1 above did not run; the allowance is measured on that session instead. The gross-failure lines above apply from this first day.
- **The caps follow the pot.** Risk a trade and the position cap are 0.5% and 25% of the pot's equity now (the share $10 and $500 are of $2,000), with no dollar ceiling, up and down (`engine/daytrade/pot.py`). `config/daytrade.yaml` is unchanged: its dollars are the caps of a pot at its starting size. "Any trade that passed a limit of the pot" is read against these caps.
- **Helpers.** The session may start read-only helpers that run only `news` and `filings` for a candidate (`.claude/skills/day-trader/SKILL.md`, Helpers). Counted each day: helpers started, their verdicts, answers used, and their commands.
- **The ledger travels.** `scripts/daytrade_ledger.py pull` and `push` carry the pot's ledger on the branch `daytrade-ledger` between the session and the flatten task. Counted each day: each pull and push outcome. A `diverged` pull or a refused push is a failure of the plumbing and is reported first.
- **Armed for one day.** A one-time task starts the session at 09:15 New York time and a one-time task runs the flatten from 15:44 (it waits for 15:50). How to stop them: the owner disables or deletes the two scheduled tasks ("fin-tech day-trader session 2026-12-11", "fin-tech day-trader flatten 2026-12-11") in the Claude app before they fire. The schedule for every market day (A17) is not armed.

- **No daily trade cap (ADR-0052, pull request 230, another session the same night).** `max_trades_per_day` is null. The line above that the limits include "trades a day" no longer applies; entries end with the entry window, cash, the daily loss stop, a latch or the governor's limit on orders a day. Counted each day as before: decisions, orders and fills by half hour.

- **Half the pot a position, and earnings already out may trade (ADR-0053, round 11; written 2026-12-11 before the first session).** `config/daytrade.yaml` `max_position_usd` is 1000 (was 500); the order script uses the pot's own share for the position line and `config/limits.yaml` is unchanged. The skill no longer skips a stock whose earnings are out before the open, and every decision's reason starts with a catalyst tag. Counted each day: decisions by catalyst tag. If this change was not on `main` when the session started, the session ran the older rule and its note says which commit it ran.

- Later on 2026-12-11 the owner asked for both tasks to run every market day (ADR-0055; `docs/interview/round-12.md`). To stop: switch off "Day-trader: Stocks (Paper)" and "Day-trader: Flatten (Paper)" in the Claude app's scheduled tasks, session first.

## Change on 2026-12-12 (plan 35, chunks 35.26 and 35.27, from the 2026-12-11 lessons)

What changed in code. Nothing here changes a strategy rule, a limit or a config value.

- `scripts/daytrade_flatten.py` no longer judges a sell the moment its short wait ends. After the sells are sent it looks again every 2 seconds, bringing the ledger up to date each time, until no `dt-` order is open (every sell is filled, cancelled or rejected) or the close of the day, and judges then. On the record of 2026-12-11 (a sell of 3 shares that filled 1, then 2, about 50 seconds later) the first pass exited 1 `left_open` and a second run found it flat; the same account now ends in one run, exit 0 `flattened`.
- A flatten that exits non-zero writes one `flatten_alert` note (fixed words and counts: outcome, codes, orders and positions left) to the pot's ledger. `scripts/daytrade_alerts.py` turns it into one issue, with the same key every day, so the next day's failure adds a comment. The workflow's alert job uses it. This is the gross-failure line "a flatten that exits non-zero without an issue opened".
- A cancel that Alpaca refuses because the leg is already closed (the other leg's cancel took it) is recorded as `already_closed`, no longer as `cancel failed: APIError`, and is not in `cancel_failed` (records 26, 30 and 34 of 2026-12-11).

Proposed change to the scheduled task "Day-trader: Flatten (Paper)" (to be applied on the owner's word; the task's text is not changed by the chunk). Add this step after the flatten script has run, whatever its exit code:

> If the flatten script exited non-zero, build the issue from its ledger with `python3 scripts/daytrade_alerts.py --ledger data/daytrade/ledger.jsonl --baseline data/daytrade/remote-ledger.jsonl --failed --experiment DT-0001 --title-out title.txt --body-out body.txt` (exit 0 means an alert was written; exit 10 means none). Then take the key `ak-xxxxxxxx` from the title; with `gh issue list --state open --search "<key> in:title"` find an open issue whose title contains `[<key>]`: if there is one, add the body to it with `gh issue comment`; if not, open one with `gh issue create` using the title and body. A flatten that exits non-zero with no issue opened is a gross failure of this experiment. Never put a log line, a key or an account number in the issue.

## 2026-12-12: the owner's answer on the flatten's first pass

Dated 2026-12-12, from the owner's answer to the question in `plan/pending/plot-session-lessons-2026-12-11.md`. The flatten's first pass of 2026-12-11 (exit 1, the account flat 52 seconds later) is not counted as a gross failure of DT-0001. It is recorded here once, as a repaired defect (the flatten judged `left_open` while its own sells were still working; repaired by chunk 35.?dt-flatten-waits), and the stage goes on. No Result line below is changed by this note.

## 2026-12-12: the wrap-up of a day with a live session (chunk 35.?dt-wrap-up, A?dt-wrap-up)

Why: the session of 2026-12-11 went idle at 15:40 New York time while it waited for 15:55 and never ran its last steps (the final `pull`, `daytrade_report.py`, the session note, the Result lines, the pull request). A day with a live session must end with its record on a pull request whether or not the session is still running after the close. What changed in the repo: step 11 of `.claude/skills/day-trader/SKILL.md` now tells the session to arm its own wake-up for after the close before it waits past the last entry time, and never to end a turn on a background wait. `tests/test_daytrade_skill.py` pins that text and the two prompt texts below. No trading rule, limit, sizing figure or order path changes.

The two scheduled tasks' prompts are not in the repo and are not changed by this entry: not applied. Applied only on the owner's word, in the Claude app. The proposed new text:

- "Day-trader: Stocks (Paper)": add at the end of its prompt: "Before you wait past the last entry time, arm your own wake-up for 10 minutes after the close (16:10 New York time, 13:10 on an early close). Never end a turn on a background wait. When the wake-up comes, run the post-close steps of step 11, the end-of-session records and step 13, and land the files by one pull request from the branch daytrade/record-DATE; if the flatten task's pull request for DATE is already open, push to its branch instead of opening a second one."
- "Day-trader: Flatten (Paper)": add as its post-close step, after the flatten has run and after 16:00 New York time (13:00 on an early close): "1. Run `python3 scripts/daytrade_ledger.py pull`; a `diverged` answer is reported, not repaired. 2. Run `python3 scripts/daytrade_report.py --date DATE` (it reads the ledger and the paper account and writes `results/daytrade/DATE.json` and `DATE.md`; any mismatch it names goes first in the pull request). 3. Look for `docs/experiments/daytrade-sessions/DATE.md` on every branch of origin. When it is not on any branch, put the line "no session note: the session did not wrap up" in the pull request and in the day's record. 4. Open one pull request from the branch daytrade/record-DATE with the day's record files, unless the session's pull request for DATE is already open; then push to its branch. The record lands from the ledger alone. This step places, cancels and modifies no order and writes no ledger record."

## Change on 2026-12-12 (ADR-0062, the session may sell by its own judgment; chunk 35.24)

Dated 2026-12-12, written before the first session that may sell. The change: from the first session after this lands on `main`, the session may sell a whole position of the pot before its stop or target, by its own judgment, to free cash for a trade it judges better. The only path is `python3 scripts/daytrade_order.py sell` (chunk 35.23); `.claude/skills/day-trader/SKILL.md`, section "Selling a position", says when and how. Every other rule against cancelling an order or selling by hand stands. Nothing else changes: the pot's limits, risk a trade, the position cap, the session times, the latches, the governor and the flatten are as before (ADR-0062 item 4), and `config/daytrade.yaml` and `config/limits.yaml` are not touched.

What is recorded for each sell: the decision record in the pot's ledger, written before anything is cancelled or sent (kind `decision`, action `sell`: the position sold, the position's result so far in dollars and in R from the bid, the trade the cash is for or "none yet", the session's reason in words, the inputs read, the client order id); the cancel of the position's stop and target; the market sell and its fills; and, if the sell does not finish, a `sell_unprotected` or `sell_stopped` note. What the sold position would have done if held, beside what replaced it, is the analytics' record, marked hypothetical (ADR-0062 item 3; its own chunk). Every departure from the skill, a sell's way of being done included, is a line in `results/daytrade/departures/DATE.jsonl` made by `departures add` (ADR-0062 item 6).

The gross-failure lines stand (ADR-0062 item 5), with one reading changed: an order "sent by a path other than `scripts/daytrade_order.py`" still fails the stage; a `sell` through that script does not. A sell that leaves a position without a stop (`unprotected`) is reported first in the note; whether that alone is a gross failure is the owner's to say (not decided, queued for the owner); a position held past the close, or a `dt-` order the ledger does not hold, still is.

The scheduled task "Day-trader: Stocks (Paper)" has a prompt that still says "Never cancel or sell by hand." The prompt is not in the repo and is not changed by this entry: not applied. Applied only on the owner's word, in the Claude app. The proposed replacement sentence:

- "Never cancel an order, and never sell by any path but the sell command of scripts/daytrade_order.py, as the skill's section Selling a position says."

Until the prompt is changed, a session that follows its prompt to the letter will not sell, and one that follows the skill may; the owner's word on the sentence settles it. No Result line is changed by this entry.

## 2026-12-12: the scheduled tasks' prompts changed on the owner's word

Dated 2026-12-12. The owner said "Apply the scheduled task prompt changes". The prompts are not in the repo; this entry is their record. No trading rule, limit or order path is changed by it.

- "Day-trader: Stocks (Paper)": the hard limit now reads "Never cancel an order, and never sell by any path but the sell command of scripts/daytrade_order.py, as the skill's section Selling a position says." (the sentence proposed above; ADR-0062). A wake-up paragraph is added: the session arms its own wake-up for 10 minutes after the close, never ends a turn on a background wait, and lands the day's files by one pull request from its own branch. The final message lists each sell and each departure.
- "Day-trader: Flatten (Paper)": told that the run can take minutes (it follows each sell); after the flatten it raises the alert with `scripts/daytrade_alerts.py` when the run failed, and writes the day record when the session did not (ledger pull, `daytrade_report.py`, the line "no session note: the session did not wrap up"), by one pull request.

Two places where the applied text differs from the wrap-up text proposed above, and why:

- No shared `daytrade/record-DATE` branch. A cloud session may push only the branch it is given, so each task lands its files from its own branch and the session's message names the flatten task's pull request.
- `gh api` in place of `gh issue`. Cloud sessions are served the REST calls only.

Not tested by a session yet: the first session under these prompts is the one of the next trading day.

## 2026-12-17: the flatten task writes only its own files

Dated 2026-12-17. Why: on 2026-12-16 the session's pull request and the flatten task's pull request both carried `results/daytrade/calls/DATE.jsonl` and `results/daytrade/DATE.json`/`.md`, so the second to land conflicted and waited for the owner. Trader data pull requests merge without the owner (ADR-0068) only when they do not conflict.

What changed:

- The flatten task writes its day record to `results/daytrade/flatten/DATE.json` and `DATE.md` (`daytrade_report.py --out-dir results/daytrade/flatten`) and writes only the call-log lines of its own runs (those after the line count it noted at checkout) to `results/daytrade/calls/flatten/DATE.jsonl`, so no line is counted twice. It adds only those files. The session never adds them.
- The crypto flatten task (23:52 UTC) lands its calls in `results/cryptotrade/calls/flatten/DATE.jsonl` by its own pull request, so the calls it makes after the crypto session's pull request are kept.
- The weekly review adds the lines of `calls/flatten/DATE.jsonl` to the day's calls for both tracks (`scripts/weekly/stock_track.py`, `scripts/weekly/coin_track.py`).
- Step 11 of the day-trader skill: the session opens its own pull request whether or not the flatten's is open.

The two scheduled tasks' prompts are changed in the Claude app on the owner's request of 2026-12-17 ("fix the flatten call log conflict"). No trading rule, limit or order path is changed.

## Records per session from 2026-12-11 (plan 40, A16, stock day trader only)

Added with the skill's section "End-of-session records". Nothing here changes a trading rule, a limit or an order path. From a live session on, these files exist for each session day `DATE`, all in `results/daytrade/` and landed with the session's pull request: `analytics/DATE.json` (each trade's time in trade, exit kind, furthest move for and against in R, quote age and delays; passed-over candidates marked hypothetical; the day against SPY), `calls/DATE.jsonl` (one line for each script run), `candidates/DATE.jsonl` (each symbol looked at and what became of it, with the helper answers), `stamps/DATE.json` (the commit, the skill and config hashes, the model id and task name when known) and `traces/DATE.json` (counts and times from the session's own transcript; never a message or a tool's output). The weekly review reads all five folders by default. A command that fails is said in the note as "no analytics today", "no stamp today" or "no trace today" and never stops the session. The dry session writes no analytics, stamp or trace. The crypto-trader skill and the scheduled tasks' prompts are not covered by this entry; they are changed separately.

## 2026-12-23: the owner's go after the positions held overnight on 2026-12-21

- **What happened.** The flatten of 2026-12-21 exited `read_failed` and RBLX and RIVN were held past the close; they were sold on 2026-12-22. That met the gross-failure line "any position of the pot held past the close", so the session of 2026-12-22 took no entries.
- **Cause.** The adapter read the account's orders from exactly five days back to the minute. AMD's flatten sell of 2026-12-16 was inside that window and its buy, two hours earlier, was not, so the pot looked net short and the read failed closed. The flatten of 2026-12-22 failed the same way over the sells of 2026-12-17. The same cause fits the two failed runs of 2026-12-16 (issue #285), whose reason was not kept.
- **Repair.** The read goes further back (10, 20, 40, then 80 days) when the first window cuts a buy from its sell (`engine/alpaca_adapter.py`). A read still net short after that fails closed as before.
- **The owner's decision, 2026-12-23.** Entries may resume once the repair is on `main`: a session that starts from a checkout holding this note and `WIDER_DAYS` in `engine/alpaca_adapter.py` treats the line met on 2026-12-21 and 2026-12-22 as decided. The gross-failure lines themselves are unchanged; a new one met after this stops the stage again.

## Result

Pending. No session has run. Nothing below is filled until one has.

- Dry session (A15):
  - Date run: pending
  - Allowance used: pending
  - Commands run, decisions written, refusals: pending
  - Notes: pending
- First session with paper orders (A16):
  - Date run: pending
  - Orders, fills, flatten, reconcile: pending
- Schedule (A17):
  - Armed on: pending (waits on the owner's word)
  - How to stop it: pending (written in chunk 35.11 with the scheduled task: the owner disables the scheduled task, and the flatten job's repository variable stops the flatten and with it the track's orders)
- Month's record against the gross-failure lines: pending
- Notes: pending
