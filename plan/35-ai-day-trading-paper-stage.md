# 35 — An AI day trader places paper orders each market day from its own virtual $2,000, inside limits the code enforces

> A scheduled Claude session follows the day-trader-skill pack's
> steps on live IEX prices, news and filings, and sends bracket
> paper orders through one script that sizes, checks and records
> every one. A separate job flattens the pot before the close.
> The daily track's paper record does not move. Paper only.

## Why

The owner accepted ADR-0048 and ADR-0049 on 2026-12-10
(`docs/interview/round-7.md`, `round-8.md`): a day-trading track
beside the daily work, whose paper stage is an AI that picks the
trades, started by a schedule, reading prices, volume, news and
filings, on its own virtual $2,000 in the existing Alpaca paper
account, under the past-data test's loss limits. The stage is a
plumbing and gross-failure check (ADR-0037), not evidence of an
edge. Plan 29's past-data test of the fixed rule failed against
SPY on 2026-12-10 (`docs/experiments/intraday-orb-test-2026-12-08.md`);
it says nothing about the AI.

Checked in the code on 2026-12-10:

- **Only market orders exist.** `engine/alpaca_adapter.py` sends
  us_equity and crypto market orders; there is no stop, target or
  bracket order, and no cancel.
- **The paper path is one daily run.** `scripts/daily_paper_run.py`
  and `.github/workflows/paper-run.yml` (cron `43 23 * * 1-5`)
  trade the daily rule once a day and reconcile the ledger with
  the whole account (`reconcile_with_broker`, `engine/reconcile.py`).
  A second set of orders in the same account is seen by that
  reconcile as a cash and position mismatch.
- **The slice is the daily track's.** `engine/slice.py` computes
  one virtual $2,000 from the `alpaca_paper` ledger's fills.
- **No intraday live data path.** `engine/intraday/` reads stored
  past SIP bars only and refuses any bar after 2024-12-02.
- **An AI decision check exists for the daily trial only**
  (`engine/ai_trader.py`: daily targets, replayed later).
- **The pack** (`github.com/Jakeschincariol/day-trader-skill`,
  commit `3d0f4ef`, MIT) reads Yahoo, which refused this
  project's cloud container (HTTP 429 on 2026-12-10), and sends
  orders through a person's yes.

Learning metric this improves: whether the order, fill, limit and
record plumbing of a day-trading track works on live prices, and
whether the AI's paper results show gross failure. It changes no
daily rule, no charter limit and no threshold of the evidence bar.

## Design

### Decisions made upfront (do not ask)

1. **The owner's terms** (ADR-0048, ADR-0049): its own virtual
   $2,000; 0.5% of the pot at risk a trade; at most 3 trades a
   day; at most $500 a position; the charter's drawdown stops
   (ADR-0038: daily loss stop 3%, de-risk 15%, halt 22%), read
   against the pot; long only; whole shares; a schedule starts
   the session; prices, volume, news and filings; the pack's
   steps; Alpaca's free real-time IEX feed; the existing paper
   account.
2. **Paper only.** Every client is built with `paper=True`
   (the adapter already refuses otherwise). Nothing here can
   reach a live account. No real-money step is in this spec.
3. **One order path.** The session places an order only by
   running `scripts/daytrade_order.py`. That script, plain code
   outside the AI, sizes the order, runs the governor and the
   pot's limits, sends it and writes the ledger, and fails
   closed (ADR-0013). The session is told not to use any other
   order tool (the Alpaca connector's order tools included), and
   the day's reconcile (A12) reports any order in the account
   that neither track's ledger holds.
4. **Every entry is a bracket.** The buy carries its stop and
   its target, held by Alpaca, so a position is protected when
   the session dies.
5. **The flatten does not need the session.** A GitHub Actions
   job cancels the pot's open orders and sells its positions
   before the close, every market day, and opens an issue when
   it fails.
6. **Kept apart.** Day-trading orders carry a `dt-` client order
   id. Their ledger, results and config are their own files and
   their own branch (`daytrade-ledger`). The daily loop, the
   evidence bar, the forward simulation, the dashboards and
   `log/trials.jsonl` read none of them. The daily paper run is
   changed only where A3 shows it must be, to leave day-trading
   orders out of its own reconcile.
7. **Free data only** (`CHARTER.md` s3): Alpaca IEX bars and
   quotes, Alpaca's news endpoint, SEC EDGAR. No Yahoo, no paid
   feed.
8. **Nothing of the pack is copied or installed in the repo.**
   Its steps are written in our words in the session's skill,
   with the pack and its licence named.
9. **No chunk edits** `config/limits.yaml`,
   `config/paper_rules.yaml`, `config/candidates.yaml`,
   `engine/trials.py` or the holdout, or pushes `paper-config`,
   `paper-ledger` or `daily-sim`. The charter's limits are read.
10. **Prove first:** each chunk writes its test, sees it fail,
    then builds. Tests use fake clients: no network, no keys.

### Shape

- `config/daytrade.yaml`: the pot and its limits (decision 1),
  the entry window, the flat-by time, the symbols floor. A
  validator refuses a missing or unknown key. The drawdown
  numbers are not retyped: they are read from
  `config/limits.yaml`.
- `engine/daytrade/pot.py`: the pot's state from its ledger
  (cash, realized profit and loss, open positions, trades today,
  loss today, peak and drawdown, latches).
- `engine/alpaca_adapter.py`: a bracket order, a cancel, and a
  position list by client order id prefix.
- `scripts/daytrade_order.py`: the one order path (decision 3).
- `scripts/daytrade_data.py`: scan, bars, quote, news and
  filings commands for the session.
- `scripts/daytrade_flatten.py` and
  `.github/workflows/daytrade-flatten.yml`.
- `scripts/daytrade_report.py`: the day's record and reconcile.
- `.claude/skills/day-trader/SKILL.md`: the session's steps.
- `docs/experiments/`: one entry for the stage.

## Contracts

- **Decision record** (one JSON object, written before the
  order is sent): `symbol`, `entry`, `stop`, `target`, `reason`
  (the AI's words), `inputs` (what it read: bars, news ids,
  filing ids, each with its time), `written_at`. An order with
  no valid record is refused.
- **Ledger:** append-only JSONL with the daily ledger's record
  shapes and hash chain, broker name `alpaca_paper_dt`, on
  branch `daytrade-ledger`.
- **Client order id:** `dt-<date>-<n>-<uuid>`.

## Acceptance

- **A1** `config/daytrade.yaml` holds the pot ($2,000), risk
  (0.5%), trades a day (3), position cap ($500), entry window
  and flat-by time; the validator refuses a missing key, an
  unknown key and a risk above the charter's
  `risk_per_trade_pct`.
- **A2** The pot's state is computed from its ledger alone: a
  test ledger of three round trips gives the expected cash,
  realized profit and loss, trades today and drawdown; the daily
  loss stop, de-risk and halt trip at the charter's numbers read
  from `config/limits.yaml`.
- **A3** With `dt-` orders and fills present in the account, the
  daily paper run's reconcile, its slice and its limits give the
  same result as without them; a test proves each, and fails
  first where the code today does not.
- **A4** The adapter sends a whole-share bracket (buy, stop,
  target) as one request, governor-checked, with a `dt-` id;
  a request that cannot be built is a refusal and nothing is
  sent; the ledger holds the order and each leg's fill.
- **A5** The adapter cancels an open order by id and lists
  positions and open orders by id prefix; neither touches an
  order without the prefix.
- **A6** `scripts/daytrade_order.py` refuses, sends nothing and
  writes a refusal when: the decision record is missing or
  invalid; the market is closed or the time is outside the entry
  window; three trades were taken today; the stop is at or above
  the entry or the target at or below it; the sized quantity is
  zero; the position would pass $500; the pot's cash is short;
  a latch is set; the governor refuses. A test per case.
- **A7** It sizes from the stop: a $20.00 entry with a $19.50
  stop on $2,000 gives 20 shares; with a $19.80 stop, 25 (the
  $500 cap).
- **A8** The decision record is in the ledger before the order
  record, and a failure to write it stops the order.
- **A9** `scripts/daytrade_data.py` returns: the morning scan on
  IEX (gap and relative volume, from an asset list with a price
  and volume floor), 5-minute and 1-minute bars, a quote, news
  for a symbol (Alpaca) and recent filings (SEC EDGAR), each
  stamped with its fetch time; every request names `feed=iex`;
  a test proves no other feed and no Yahoo host is asked.
- **A10** `scripts/daytrade_flatten.py` cancels every open `dt-`
  order and sells every `dt-` position, touches nothing else,
  writes the ledger, and exits non-zero when anything is left;
  on a day the market is closed it does nothing.
- **A11** `.github/workflows/daytrade-flatten.yml` runs it every
  weekday before the close in both winter and summer time, is
  gated by a repository variable, pushes `daytrade-ledger`, and
  opens one issue on failure. `workflow-lint` passes.
- **A12** `scripts/daytrade_report.py` writes the day's record
  under `results/daytrade/`: each decision, order, fill and
  refusal, the pot's profit and loss, SPY's return the same day,
  the running count of fills, the count of decisions, orders and
  fills by half hour of the session, and a reconcile of the pot's
  ledger against the account's `dt-` orders that names any order
  in the account held by neither track's ledger.
- **A13** Tests prove the daily loop, the evidence bar, the
  forward simulation, the dashboards and the daily workflows
  read nothing under `results/daytrade/`, `engine/daytrade/` or
  the `daytrade-ledger` branch.
- **A14** `.claude/skills/day-trader/SKILL.md` states the steps
  (scan, news, entry, exit, size, risk check, order, watch,
  report), the one order path, the limits, what to do at the
  start when a position is open, and when to stop; it names the
  pack and its licence.
- **A15** One session is run with `--dry` (no order sent) on a
  market day, and its record is written to the experiment entry
  with the Claude allowance it used.
- **A16** After the owner's go-ahead, one session places paper
  orders, the flatten job runs the same day, and the day's
  report reconciles.
- **A17** A scheduled task starts the session each market day
  before the open and does nothing on a market holiday; the
  experiment entry says how to stop it.

## Open questions

Each has a default the build takes; the owner may change it.

1. **What may the session cost?** The owner chose the whole
   regular session, "and collect data on frequency of trades"
   (`docs/interview/round-9.md`): entries from 09:35 ET until
   30 minutes before the flat-by time. Default for the cost: the
   measured allowance of A15 is reported before A17 is armed,
   and ADR-0009's half-allowance line applies.
2. **What happens when the session dies with a position open?**
   Default: the bracket's stop and target stand, and the flatten
   job closes what is left. Nothing restarts the session.
3. **Is news compared with no news (Q-R8-1)?** Default: not
   built here; it needs a second pot and its own spec.
4. **Are the paper keys available to a scheduled cloud
   session?** They are set in the cloud environment today. If a
   scheduled session does not get them, A17 stops and the owner
   is asked.

## Chunks
Measure: 17 open · 0 closed · next A18

- [ ] **35.1** The day-trading pot's limits live in one file the code reads · S · closes A1 · needs —
  - New `config/daytrade.yaml`, `engine/daytrade/config.py`,
    `tests/test_daytrade_config.py`. Drawdown numbers come from
    `config/limits.yaml` through the governor's loader.
- [ ] **35.2** The pot's cash, profit and loss, trade count and latches are computed from its own ledger · M · closes A2 · needs 35.1
  - New `engine/daytrade/pot.py`, `tests/test_daytrade_pot.py`.
    Reuses `engine/ledger.py` and the latch rules of
    `engine/safety.py`.
- [ ] **35.3** The daily paper run's reconcile, slice and limits ignore day-trading orders · M · closes A3 · needs —
  - `scripts/daily_paper_run.py`, `engine/reconcile.py`,
    `engine/slice.py` only where a failing test shows the need;
    `tests/test_daily_run_ignores_daytrade.py`.
  - Fails first: a fake account with a filled `dt-` round trip
    makes today's reconcile report a cash mismatch.
- [ ] **35.4** The adapter sends a bracket order, cancels by id and lists by id prefix · M · closes A4, A5 · needs —
  - `engine/alpaca_adapter.py`, `tests/test_alpaca_adapter.py`.
    Market orders keep their behaviour; a test pins it.
- [ ] **35.5** One script is the only way a day-trading order is sent, and it refuses outside the limits · M · closes A6, A7, A8 · needs 35.2, 35.4
  - New `scripts/daytrade_order.py`, `engine/daytrade/decision.py`,
    `tests/test_daytrade_order.py`.
- [ ] **35.6** The session's data commands read IEX prices, Alpaca news and SEC filings · M · closes A9 · needs 35.1
  - New `scripts/daytrade_data.py`, `engine/daytrade/data.py`,
    `tests/test_daytrade_data.py`.
- [ ] **35.7** A job flattens the pot before the close without the session · M · closes A10, A11 · needs 35.4
  - New `scripts/daytrade_flatten.py`,
    `.github/workflows/daytrade-flatten.yml`,
    `tests/test_daytrade_flatten.py`.
- [ ] **35.8** The day's record reconciles the pot with the account and stays apart from the daily work · M · closes A12, A13 · needs 35.2, 35.4
  - New `scripts/daytrade_report.py`,
    `tests/test_daytrade_report.py`,
    `tests/test_daytrade_isolation.py`.
- [ ] **35.9** The session's skill states the pack's steps against our tools · S · closes A14 · needs 35.5, 35.6
  - New `.claude/skills/day-trader/SKILL.md`; the experiment
    entry `docs/experiments/` for the stage.
- [ ] **35.10** A dry session, then one session with paper orders on the owner's go-ahead · M · closes A15, A16 · needs 35.3, 35.7, 35.8, 35.9
  - The dry session sends nothing. The first session with orders
    waits for the owner's word in chat.
- [ ] **35.11** A schedule starts the session each market day · S · closes A17 · needs 35.10
  - A scheduled task; the allowance measured in 35.10 is reported
    to the owner before it is armed.
