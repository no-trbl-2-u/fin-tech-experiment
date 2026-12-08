# 20 — Crypto rules run in the daily simulation, and the simulation runs once after 00:00 UTC

> Crypto rules are scored every day in the forward simulation,
> next to the stock rules, from one run that starts shortly
> after 00:00 UTC. No crypto order is sent.

## Why

The owner asked for crypto to be traded alongside the other
trades in one $2,000 virtual sleeve, but to simulate only for
now (owner, question dialog, 2026-12-08). Two things block even
the simulation. Checked in the code on 2026-12-08:

- **A crypto rule cannot be a candidate.** `paper_rules.check`
  accepts one to five capital letters as a symbol
  (`engine/paper_rules.py:59`), so `BTC/USD` is refused, and two
  tests pin the refusal (`tests/test_paper_rules.py:31`,
  `tests/test_loop_log.py:151`). The same `check` is called by
  `loop_log._check_rule` (`engine/loop_log.py:66`) and so by the
  trial registry and the scorecard. It is also what
  `scripts/daily_paper_run.py` loads, which matters for the
  guard in Design.
- **The simulation treats every candidate as a US stock.**
  `_curve` calls `_run` with the default runner and no asset
  class (`scripts/forward_sim.py:97-99`), and `simulate` loads
  candidate bars as `us_equity` (`scripts/forward_sim.py:326-336`).
  A weekend bar then fails the XNYS calendar
  (`engine/data.py:84-92`, "is not an XNYS session"). Only the
  fixed `btc-trend` baseline has a crypto path
  (`scripts/forward_sim.py:169,197-201`).
- **The run is too early for Bitcoin.** `daily-sim.yml` runs at
  21:23 UTC (line 8). A BTC/USD daily bar for day D is known at
  00:00 UTC on D+1 (`engine/data.py:84-87`), so at 21:23 the
  last session has no completed bar and `btc-trend` reads `no
  bars` every day (`docs/specs/loop-log.md:713`; AUDIT row
  "The daily simulation does not fetch the bars two baselines
  need (15.3)", whose points 1 and 2 are out of date: the
  workflow now fetches those bars at `daily-sim.yml:80-83`).

Experiment 0012 (`docs/experiments/0012-crypto-grid.md`) is why
nothing here sends an order: BTC and ETH, held or on the weekly
26 trend rule, all failed the drawdown limb (1.6x to 3.2x SPY's
against a 0.75x limit). `config/costs.yaml` says crypto spread
and slippage are guesses, "no crypto run counts until measured".

Learning metric this improves: the number of distinct rules the
loop has evidence on (spec 19), here in a second asset class.
It does not change a limit.

## Design

### Decisions made upfront (do not ask)

1. Crypto is **simulate only** for now: crypto rules run in the
   daily forward simulation and are scored by the daily loop. No
   crypto order is sent (owner, question dialog, 2026-12-08).
2. The end state is crypto traded alongside the other trades in
   the **same** virtual $2,000 sleeve: one portfolio, several
   symbols, `us_equity` and `crypto` mixed. Not a second sleeve
   (owner, question dialog, 2026-12-08).
3. The **one** daily simulation moves from 21:23 UTC to shortly
   after 00:00 UTC, so the BTC/USD daily bar is complete when it
   runs. Not a second crypto-only run. The owner chose this
   knowing stocks are then priced at 4 pm ET and BTC at 7 pm ET
   in the same daily snapshot (owner, question dialog,
   2026-12-08).
4. The owner's PC is on most weekdays at about 7:30 pm ET, so
   the daily loop moves from 5:40 pm ET to about 7:30 pm ET
   (owner, question dialog, 2026-12-08).
5. This work lands on its own branch and pull request,
   `plot/crypto-forward-sim` (owner, question dialog,
   2026-12-08).

These are owner answers, not ADRs. The owner may want an ADR
for 2 (the same-sleeve end state) and 3 (the time move), since
both change what an earlier ADR-0030 run looked like. Until
then they bind this spec only.

### Engineering decisions (logged for the owner's review)

- **Stages.** Stage 1 moves the clock and everything keyed to it.
  Stage 2 makes crypto a candidate. Stage 3 (orders in a mixed
  sleeve) is not built here; see "Later". Stage 1 comes first
  so that crypto's bar is complete the first day a crypto
  candidate is scored.
- **The loop's "today" is the ET date.** The loop deciding on
  Monday's session at 7:30 pm ET is already Tuesday in UTC. The
  decision, the log page and `--date` use the date of the
  session being decided (the ET date); the forward file keeps
  its UTC run date as its name and the scorecard keeps reading
  `last_date`, not the name (`scripts/loop_scorecard.py`,
  `scripts/loop_decision.py:97`). Why: one date per day on the
  loop's own files, and it matches `ai_decision --session`, which
  is set by New York time (`SKILL.md` step 8). The alternative
  (the UTC date) would give Monday's decision a Tuesday label.
- **Cron.** `23 21 * * 1-5` becomes `10 0 * * 2-6`: the Monday to
  Friday sessions are run on Tuesday to Saturday UTC. Ten
  minutes past midnight leaves time for the BTC/USD bar to post.
  GitHub cron can start late; `workflow_dispatch` stays.
- **Paper run follows the loop.** `paper-run.yml` is at 23:43 UTC
  "after the loop" (line 20) and takes its rules from
  `paper-config` (line 89). With the loop at about 00:30 UTC, a
  paper run left at 23:43 UTC would trade the previous night's
  rules. It moves to after the loop (proposed 01:15 UTC, Tuesday
  to Saturday). Its week-end and month-end flags compare the last
  bar with `now.date()` in UTC (`scripts/daily_paper_run.py:59-69`)
  and `orders_logged_today` counts by UTC date (`:72-74`). Past
  midnight UTC both would change answer, so they use the ET date
  of `now`. At 23:43 UTC and at 01:15 UTC the ET date is the same
  session day, so the behaviour is exactly what it was.
- **Guard before relax.** `paper_rules.check` will accept
  `XXX/USD`, but `daily_paper_run` would then fetch such a rule
  as `us_equity` (`recent_bars` passes no asset class,
  `scripts/daily_paper_run.py:52`) and size it as a stock
  (`:143`). While crypto is simulate only, the loader of
  `config/paper_rules.yaml` and `daily_paper_run` refuse a
  crypto symbol with a plain message. Candidates, the decision
  log, the trial registry and the scorecard accept it.
- **Crypto path for candidates.** The same as the `btc-trend`
  baseline already has: load with `asset_class="crypto"`, run
  with `partial(run, asset_class="crypto")`, orders stamped
  `crypto` (so the 25 bps fee and the crypto cost section apply
  and the crypto position-cap exemption in `config/limits.yaml`
  is the one used), and the curve cut to the benchmark's dates
  (`scripts/forward_sim.py:200-201`; `engine/grid.py:342-345`).
  The weekend is simulated inside Friday to Monday and only the
  benchmark's dates show, as the baseline does today. The
  doubled-cost run needs the same cut, or `compare` raises
  "curves must cover identical dates" (`engine/metrics.py:74`) and
  stops the whole file.
- **Missing bar.** A crypto candidate with no completed bar on a
  benchmark date is reported as not run, with the reason, as a
  baseline is (`scripts/forward_sim.py:182-190`). It never stops
  the other candidates. The builder picks the shape that
  `load_forward` accepts and writes it in
  `docs/specs/loop-log.md`.
- **Scorecard adjustment check.** `price_series` returns
  adjustment `unknown` for a crypto file
  (`scripts/forward_sim.py:137`), and `benchmark_series` refuses a
  series whose adjustment differs from the benchmark's
  (`scripts/loop_scorecard.py:296-300`). A BTC candidate would
  break the scorecard every day. The series entry says crypto
  and the check skips crypto: no adjustment applies to it.
- **`VolTarget` on crypto.** It annualises with 252
  (`engine/strategies.py:235`) and reads 21 calendar-day
  closes, so on 7-day bars it understates volatility. Until
  that is fixed, `check` refuses `vol_target` on a crypto symbol.
  The first crypto candidates are `buyhold` and `trend_weekly`
  only, the two experiment 0012 ran. Fixing the annualisation is
  an open question.
- **Costs are guesses.** Spread and slippage for crypto are
  assumptions (`config/costs.yaml`, crypto section). Every crypto
  entry in the forward file and the scorecard is marked costs
  assumed, and no crypto result is cited as evidence until the
  costs are measured. That rule is kept.
- **Trial registry.** `trials.from_forward`
  (`engine/trials.py:293-307`) already writes a line per entry
  of `results` that has a curve. Once `check` accepts the
  symbol, each evaluated crypto rule is a line in
  `log/trials.jsonl` and counts in N (ADR-0036). A test
  proves it; no new code is expected.
- **Who adds the line.** A build chunk changes code only.
  `config/candidates.yaml` is an owner file and a seed; the
  workflow overwrites it from `paper-config:candidates.yaml`
  every run (`daily-sim.yml:52`), and the daily loop owns that
  file (`SKILL.md` step 6). So the crypto candidate line is
  added by the loop or the owner, not by a chunk (open question).

### Workflow lines that change (owner merges)

`.github/workflows/` files are fenced (`scripts/loop_fence.py`,
agents.md rule 7). This spec says a build chunk may propose
exactly these edits on its branch; the owner reads and merges
them, and the loop's auto-merge never does.

- `daily-sim.yml:8` the cron, and its comment (the "before the
  5:40 pm ET loop" text). The `persist` job is not touched: a
  test pins its text by sha1
  (`tests/test_cloud_loop_workflows.py:266-268`).
- `daily-sim.yml:68-76` the symbol list and the loop over it:
  allow a `/` in a symbol, choose `crypto` for a symbol with
  a `/`, write the file as `BTC_USD`, and skip a file the
  baseline step already wrote (`write_bars` refuses to
  overwrite). The tests that pin these exact lines
  (`tests/test_cloud_loop_workflows.py:243-262`) change with
  them.
- `daily-sim.yml:85` is unchanged in text: the file is named for
  `date -u +%F`, now the day after the session.
- `paper-run.yml:20` the cron (proposed `15 1 * * 2-6`) and its
  comment.
- `march.yml:36-37` the comment naming 21:23 and 23:43 UTC.
- `tests/test_cloud_loop_workflows.py:265` pins the old cron
  string and changes with it.

### Owner steps (not chunks)

- Set the daily loop's schedule on the PC. It lives outside the
  repo (plan row 10.3). It must start after about 00:15 UTC.
  7:30 pm EST is 00:30 UTC, which works. 7:30 pm EDT is 23:30 UTC,
  which is **before** the simulation: in summer the loop would
  need to start at about 8:15 pm ET or later. (Engineering note:
  GitHub cron is UTC and does not follow daylight saving.)
- Merge the workflow edits above.
- After the first three runs at the new time, run the bar check
  of A1. If it shows disagreement, the cron moves later.

### Later (not built by this spec)

Stage 3 is the mixed one-sleeve **paper rule that sends crypto
orders**. It is out of scope here and needs owner decisions and
a crypto rule that passes the gate first (experiment 0012
failed it). What it would take, from the scoping read:

- `run_multi` (`engine/backtest.py:89-150`) stamps one asset class
  on every order and uses the first feed's dates as sessions, so
  a mixed run cannot stamp per symbol; no multi-symbol strategy
  mixes classes (`engine/grid.py:321-323` refuses it).
- `paper_rules` and `daily_paper_run` are single-symbol and one
  class; `weights_to_orders` raises on a held symbol with no
  price (`engine/strategies.py:274`).
- The adapter already supports crypto orders
  (`engine/alpaca_adapter.py:94-96,140-146,246`), but
  `paper-run` runs only Monday to Friday and the clock is a
  stock clock.
- Limits: there is no portfolio-level exposure sum, and
  `daily_loss_stop` uses equity at the session start
  (`engine/broker.py:303`), which has no meaning for a 24/7
  asset. These are the owner's.

## Contracts

- The forward file's existing keys keep their meaning. New keys
  are added (`last_bars`, a crypto note on a crypto entry) and
  `load_forward` and the scorecard ignore what they do not know,
  proved by a test that loads an old file.
- `log/trials.jsonl` lines for a crypto rule use `label` and
  `distinct_key` from `paper_rules` unchanged ("BTC/USD weekly
  26").

## Acceptance

- **A1** The forward file records the benchmark's last two bars
  (date, close, volume), and `scripts/` has a check that reads two
  forward files and says whether they disagree on the same date.
  Tests cover agree, disagree and an old file with no such key.
  The owner's run of it over the first three sessions after the
  move finds no disagreement, or the cron moves later.
- **A2** The simulation workflow's cron is `10 0 * * 2-6`,
  `tests/test_cloud_loop_workflows.py` pins it, and the test of
  the `persist` job's text still passes unchanged. The comments in
  `daily-sim.yml`, `march.yml` and `docs/specs/` that name
  21:23 UTC are corrected.
- **A3** With a run at 00:10 UTC, `btc-trend` reads a number
  (`status: ran`) on the first forward file after the move, shown
  by a test at 00:10 UTC next to the existing 21:23 test
  (`tests/test_forward_sim.py:988-1018`), which stays as a unit
  test of an early run.
- **A4** The daily-loop skill's step 2 compares `last_date` with
  the last US session that completed by New York time, and does
  not dispatch a second run when the newest file was written on
  the UTC date after that session.
- **A5** The skill says the loop's date is the ET date, for
  `--date`, the log page and the idea's `date`, and why; a loop
  run after 00:00 UTC on a Monday evening writes a line dated
  Monday.
- **A6** `paper-run` runs after the loop (proposed cron
  `15 1 * * 2-6`), and a test shows that `week_end_flag`,
  `month_end_flag` and `orders_logged_today` return the same
  answers for the same bar at 23:43 UTC on the session day and
  at 01:15 UTC the next day.
- **A7** `paper_rules.check` accepts an equity ticker or a pair
  `XXX/USD` (capitals), refuses `vol_target` on a pair, and
  `label` gives "BTC/USD weekly 26". The two old refusal tests
  are rewritten to the new rule.
- **A8** The loader of `config/paper_rules.yaml` and
  `daily_paper_run` refuse a crypto symbol with a message that
  says crypto is simulate only; candidates, the decision log,
  the trial registry and the scorecard accept one. Tests cover
  each.
- **A9** A candidate `{symbol: BTC/USD, strategy: trend_weekly,
  weeks: 26}` runs in `simulate` as `crypto`: its bars load as
  crypto, its orders are stamped `crypto`, it pays the crypto
  costs, and a weekend bar does not raise.
- **A10** A crypto candidate's curve, and its doubled-cost curve,
  cover exactly the benchmark's dates. A candidate with no bar on
  a benchmark date is reported as not run, with the reason, and
  every other entry is still scored.
- **A11** A forward file with a crypto candidate passes
  `loop_scorecard` (exit 0), with the crypto series described as
  crypto and no adjustment mismatch raised.
- **A12** The workflow's fetch step fetches a crypto candidate's
  bars as `crypto` into `BTC_USD.csv`, once, and rejects a symbol
  that is neither a ticker nor a pair; the tests that pin its
  lines are updated.
- **A13** Every evaluated crypto rule is a line in
  `log/trials.jsonl` and counts in the day's N, shown by a test
  on a forward file with a crypto entry.
- **A14** Every crypto entry in the forward file and the
  scorecard is marked costs assumed, and the daily-loop skill
  says no such entry is cited as evidence.

## Open questions

Each is the owner's unless marked engineering.

- BTC/USD only, or ETH/USD as well? (Experiment 0012 ran both;
  both failed.) Default: BTC/USD only, one line, fewer trials.
- Weekdays only, or seven days once crypto is in? The cron here
  is Tuesday to Saturday UTC, so Saturday and Sunday sessions of
  crypto are simulated inside the Friday to Monday step and only
  Monday's value shows. Default: weekdays.
- Who adds the crypto candidate line: the loop (it owns
  `paper-config:candidates.yaml`) or the owner (seed
  `config/candidates.yaml`)? Default: the owner adds it to the
  seed once A9 to A11 are built, and the loop copies it.
- Is Alpaca's equity daily bar final by 00:10 UTC? The repo does
  not say (`docs/ACCOUNT-FACTS.md` has only "IEX only, recent SIP
  15-minute limit"; `docs/specs/data-clock-gate.md` calls the
  crypto UTC-midnight boundary "an assumption, not verified").
  A1 is the way to find out; the first chunk comes before the
  move for that reason. Default: if it disagrees, move the cron
  later.
- Engineering: the loop's date is the ET date (above). Say if you
  want the UTC date.
- Engineering: `VolTarget` on 7-day bars. Default: refuse it on
  crypto (A7). A fix would annualise by the bar spacing.
- In summer (EDT) 7:30 pm ET is before the simulation. Move the
  loop to about 8:15 pm ET then, or move the cron later all
  year?
- An ADR for decisions 2 and 3?
- Crypto spread and slippage are guesses. Measuring them is not
  in this spec; until then A14 holds.
- Stage 3: limits for a mixed sleeve, the weights between stocks
  and crypto, the day boundary for the daily loss stop, and
  weekend running. Not queued until a crypto rule passes the
  gate.

## Chunks
Measure: 14 open · 0 closed · next A15

- [ ] **20.1** The forward file keeps the benchmark's last two bars, and a check compares two files · S · closes A1 · needs —
  - `scripts/forward_sim.py` adds `last_bars`; a new script in
    `scripts/` compares two files. Ships before the move so the
    first three runs after it can be checked.
- [ ] **20.2** The simulation runs at 00:10 UTC, Tuesday to Saturday · M · closes A2, A3 · needs 20.1
  - Edits `.github/workflows/daily-sim.yml` (line 8 and its
    comment), the comment in `march.yml`, the pin at
    `tests/test_cloud_loop_workflows.py:265`, the 21:23 wording
    in `docs/specs/loop-log.md:713-714`,
    `docs/specs/strategies.md:212` and `engine/baselines.py:21`.
    Does not touch the `persist` job. The owner merges it.
- [ ] **20.3** The daily-loop skill reads the new clock and uses the ET date · S · closes A4, A5 · needs 20.2
  - `.claude/skills/daily-loop/SKILL.md` steps 2, 7 and 8 and its
    test. Hard limits stay word for word.
- [ ] **20.4** The paper run follows the loop and keeps its flags · M · closes A6 · needs 20.3
  - `paper-run.yml` line 20 (owner merges), the three functions
    in `scripts/daily_paper_run.py`, and tests that run them at
    both times. No order logic changes.
- [ ] **20.5** A crypto pair is a valid candidate and cannot reach the paper rules · S · closes A7, A8 · needs —
  - `engine/paper_rules.py`, the loader of `paper_rules.yaml`,
    `scripts/daily_paper_run.py`, and the tests that pinned the
    refusal. List which callers accept a pair in the commit.
- [ ] **20.6** A crypto candidate runs as crypto in the forward simulation · M · closes A9, A10 · needs 20.5
  - `scripts/forward_sim.py`: the baseline's path
    (`:169,197-201`) reused for candidates; the cut and the
    missing-bar answer apply to the base and the doubled run.
    Update `docs/specs/loop-log.md` with the shape chosen.
- [ ] **20.7** The scorecard accepts a crypto series · S · closes A11 · needs 20.6
  - `scripts/forward_sim.py:124-144` and
    `scripts/loop_scorecard.py:268-300`.
- [ ] **20.8** The workflow fetches a crypto candidate's bars · S · closes A12 · needs 20.2, 20.6
  - `daily-sim.yml:68-76` and its pins in
    `tests/test_cloud_loop_workflows.py:243-262`. The owner
    merges it. Comes after 20.2 so two edits to one file do not
    collide.
- [ ] **20.9** Crypto entries count as trials and are marked costs assumed · S · closes A13, A14 · needs 20.7
  - A test over `engine/trials.py`, the mark in the forward file
    and the scorecard, and one line in the skill.
