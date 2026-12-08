# 29 — An opening-range day-trading rule is tested once on past 5-minute bars against SPY, kept apart from the daily work

> A costed replay of an opening-range breakout rule, on the top 3
> stocks of a morning scan by gap and volume, in six versions, on
> free IEX 5-minute bars dated on or before 2024-12-02, scored
> against SPY on the charter gate. Its attempts, data, results and
> code live apart; nothing in the daily path reads them. Every
> chunk waits for ADR-0047 to be Accepted by the owner.

## Why

The owner asked on 2026-12-08 whether day trading is worth it,
"separately ... so we don't mess up our data for our daily
trades", and chose six terms in a question dialog: a coded test on
past data, the charter gate as the pass mark, a separate attempt
list, a morning scan like the pack's, a grid of up to 6 versions,
and nothing decided after a pass. They are written as ADR-0047
(`docs/adr/0047-intraday-orb-test-on-past-data.md`, Proposed).

The comparison that led here is
`docs/experiments/analysis-day-trader-skill-2026-12-08.md`: the
pack's trade rule needs 5-minute bars and stop and target fills,
and our engine has daily bars and market orders only (section 4).
Checked in the code on 2026-12-08:

- **No intraday data path.** `engine/fetch.py:66-72` asks for
  `TimeFrame.Day` only; `engine/data.py` loads daily bars and its
  clock gate is a daily gate (`docs/specs/data-clock-gate.md:27`
  lists intraday bars as not covered).
- **No stop or target fill.** `engine/broker.py:12-16` fills
  market orders at the session open; there is no order that waits
  inside a day.
- **The holdout guard is for dates, not times.**
  `engine/holdout.py:20-23` holds `TUNING_END = 2024-12-02`;
  `clamp` compares a bar's `date`, which an intraday bar must
  supply as its New York date.
- **The trial registry is the daily bar's N.**
  `engine/trials.py:3-21` writes `log/trials.jsonl`;
  `scripts/loop_decision.py:235-239` adds
  `trials.from_results_dir(results/)`, which reads only top-level
  `grid-*.json` and `NNNN-*.json` files (`engine/trials.py:310-326`).
  A day-trading attempt must reach neither.

The experiment entry, fixed before any data is seen, is
`docs/experiments/intraday-orb-test-2026-12-08.md` (id I-0001). It
holds the rule, every free choice with the pack's default beside
ours (file and line), the grid, the scan, the universe and its
bias, the data window, fills, costs, sizing, the benchmark and the
pass mark. This spec builds what that entry needs and runs it once.

Learning metric this improves: whether a rule type outside the
daily loop's reach beats SPY after costs on the charter gate, with
its attempt count on the record. It changes no limit, no paper rule
and no threshold of the evidence bar.

## Design

### Decisions made upfront (do not ask)

1. **ADR-0047's six terms** (owner, question dialog, 2026-12-08):
   a coded test on past data; the charter gate (`CHARTER.md` s1,
   three limbs) after costs; a separate attempt list; a morning
   scan ranked by gap and volume, top few; at most 6 versions; no
   step after a pass is decided.
2. **All build chunks wait for ADR-0047 to be Accepted.** The whole
   spec is on the Held lane in `plan/README.md` until then (as spec
   23 waits for ADR-0043). Chunk 29.10, the run, is also held on
   questions 1, 2, 3 and 5.
3. **Past data only.** No bar dated after 2024-12-02 is requested,
   stored or loaded (ADR-0039). Nothing here reads
   `data/sealed/` or `data/forward/`.
4. **Paper and simulation only.** No order of any kind is placed,
   cancelled or changed. No chunk imports `engine/alpaca_adapter.py`
   or calls an order method. The only account call is reading the
   asset list (29.3), read-only.
5. **Prices and volume only** (ADR-0012). **Long only** (`CHARTER.md`
   s2). **Free data only** (`CHARTER.md` s3): IEX, `feed=iex` given
   explicitly.
6. **Nothing of the outside pack is run, installed, imported or
   copied.** Code is written from the plain-words rule in the
   experiment entry.
7. **No chunk edits** `config/limits.yaml`,
   `config/paper_rules.yaml`, `config/candidates.yaml`,
   `config/costs.yaml`, `.github/workflows/`,
   `.claude/settings.json` or `engine/trials.py`, or pushes
   `paper-config`, `paper-ledger` or `daily-sim`. Limits are read,
   never written.
8. **Prove first** (as specs 24 to 26): each chunk writes its test,
   sees it fail, then builds. Tests use made-up bars and fake
   clients: no network, no keys, no real price file.

### Engineering decisions (logged for the owner's review)

Each is a `(proposed)` decision, numbered at settle by the pending
file, and queued as a `[needs-user-call]` row in `plan/AUDIT.md`.
Each says its confidence (0 to 100).

- **D?orb-grid-dials** · The two dials are the range length (5, 15,
  30 minutes) and the target (1R, 2R); the stop is fixed at the
  range midpoint. They are the pack's two main settings with
  written defaults (15 minutes, 2R; 1R in its printed example),
  and the owner was shown 3 x 2 as the example. Confidence 60.
- **D?orb-scan** · Stage 1 before the open on daily bars: prior
  close at least $5, 20-session median IEX dollar volume at least
  $1,000,000, gap above 0, the 20 largest gaps. Stage 2 at 09:35 on
  the 09:30 bar: rank by gap and by relative volume (the bar's
  volume over an average 5-minute bar of the last 20 sessions), sum
  the ranks, take 3; ties by gap, then A to Z. One scan for all six
  versions. Gap-up only, because only long trades are taken.
  Confidence 50.
- **D?orb-tradable** · A version trades a scanned stock only if its
  own range bars are all present; the slot is not refilled. A
  missing bar after entry fills nothing; the next bar is checked
  with the gap rules. No filter uses end-of-day facts. Confidence
  50.
- **D?orb-universe** · Alpaca's asset list, active and inactive,
  `us_equity`, NYSE, NASDAQ or AMEX, plain tickers, drawn once and
  frozen with date and hash. It is the least biased list buildable
  free: it keeps the inactive names Alpaca knows. The bias left
  (missing delisted names) most likely pushes the result up.
  Confidence 45.
- **D?orb-adjust** · 5-minute and daily bars are split-adjusted
  only; the SPY benchmark is `data/verified/spy_daily.csv` as in
  the daily grids. Confidence 70.
- **D?orb-costs** · `config/costs.yaml` was measured on SPY and is
  not fit for a gapping stock in its first hour on IEX bars. Each
  fill pays the larger of the `costs.yaml` equity costs and a
  stated assumption of 10 bps half spread plus 5 bps slippage, in a
  new file `config/intraday_costs.yaml` marked ASSUMPTION. The gate
  is read at 1x and 2x; the plain `costs.yaml` run is reported only.
  Confidence 40.
- **D?orb-fills** · Entry at the next bar's open; both inside one
  bar, the stop first; a bar opening beyond the stop fills at its
  open; a bar opening beyond the target fills at the target; flat
  at the 15:55 bar's open (12:55 on a 1:00 pm close). Confidence 75.
- **D?orb-sizing** · Whole shares from the stop distance, cut to the
  position cap and cash; each order carries its stop and passes
  `engine/governor.py` with `config/limits.yaml` unchanged; a
  refusal is counted, never retried. Account size and risk per
  trade are parameters with no default (questions 1 and 2).
  Confidence 60.
- **D?orb-cash-zero** · Cash earns nothing in the gated run, as in
  the 2016-2024 daily grids; a cash-at-T-bill variant is reported
  beside. Confidence 60.
- **D?orb-dsr-bar** · A version passes only if it also has a
  Deflated Sharpe of at least 0.95 (`engine.overfit.dsr_of`, daily
  returns at 1x, N = the lines on the intraday list when read, 6
  here). It is the repo's own count correction and the value
  ADR-0036 uses. Confidence 55.
- **D?orb-attempt-list** · The list is
  `results/intraday/attempts.jsonl`, one line per version per run,
  with the fields of a registry line plus `source: "intraday"`,
  written by its own module. `engine.trials.check` keeps refusing
  that source, so a line cannot enter the daily registry.
  Confidence 75.
- **D?orb-store** · Bars go to `data/intraday/` (added to
  `.gitignore`: a few hundred MB); a manifest with hashes, the
  universe file and the results go to `results/intraday/`.
  Confidence 70.
- **D?orb-where-run** · The run is one command on the owner's
  machine (ADR-0014 allows heavy runs there; the keys are already in
  its `.env`). No workflow is added. Confidence 65.
- **D?orb-calendar** · Sessions and early closes come from
  `exchange_calendars` (XNYS). Tests that need it use
  `pytest.importorskip`, as `tests/test_data.py:96-97` does; slot
  arithmetic is tested without it. The real run refuses to start
  without the package. Confidence 75.
- **D?orb-entry-id** · The entry is
  `docs/experiments/intraday-orb-test-2026-12-08.md`, id I-0001, on
  its own list, so it takes no number of the daily register.
  Confidence 70.

### Workflow lines that change (owner merges)

None. The run is on the owner's machine (D?orb-where-run). If the
owner wants it on GitHub Actions instead, a new
`.github/workflows/intraday-orb.yml` (`workflow_dispatch` only,
secrets mapped as in `verify-data.yml:40-41`, the result uploaded
as an artifact) is a new owner-merged file and a change to 29.10.

### Owner steps (not chunks)

- Accept ADR-0047 (everything waits for this). Then delete the
  Held line for spec 29.
- Answer questions 1, 2, 3 and 5. Then delete the Held line for
  29.10. Question 4 can wait for the result.
- Run 29.10's command on your machine, once, or let a session on
  your machine run it with your go-ahead.
- Read the result once. A pass is not a real-money pass (ADR-0047);
  what follows is a new decision (ADR-0047 term 6).

### Later (not built by this spec)

- A forward paper run of a version, a second paper account, any
  account plumbing (ADR-0047: decided after the result).
- Any real money; a live day-trade counter (the pack's `check.py`,
  analysis row U5).
- Shorting, news, paid or SIP data (each needs a new ADR).
- More versions, other stop rules, a volume confirmation dial:
  each a new dated entry with new attempt lines.
- An out-of-sample check on the sealed 2024-12-03 to 2026-12-02
  window: only at the owner's call (ADR-0039).

## Contracts

**Isolation** (ADR-0047). Each point has a test, named by its
acceptance id.

- The daily trial registry (`log/trials.jsonl`) and the evidence
  bar's N do not change when the intraday run runs: same bytes, same
  `trials.counts` (A12).
- `trials.from_results_dir(results/)` and `loop_decision.registry_lines`
  return the same lines with `results/intraday/` full as with it
  empty (A12).
- The forward simulation, the daily-loop scripts
  (`scripts/loop_*.py`), the scorecard, the check-in and daily
  dashboards (`scripts/build_dashboard.py`), the paper run
  (`scripts/daily_paper_run.py`) and every workflow read no path
  under `data/intraday/`, `results/intraday/` or
  `config/intraday_costs.yaml`, and import nothing from
  `engine/intraday/` (A15).
- `engine/intraday/` imports no order path (`engine/alpaca_adapter.py`,
  `engine/ledger_branch.py`) and writes only under `data/intraday/`
  and `results/intraday/` (A1, A15).
- No intraday file names a date after 2024-12-02; the result files
  pass `tests/test_results_holdout.py`, which already reads every
  JSON file under `results/` (A1, A16).
- `config/limits.yaml` is read, never written; the paper account is
  never called (A10, A15).

**Data.** An intraday bar file is `datetime,open,high,low,close,volume`
with `datetime` in New York time on the 5-minute grid, regular
hours only, plus a meta file (symbol, feed, adjustment, timeframe,
first and last bar, rows, sha256, fetch date). Daily files keep the
format of `engine/fetch.py`.

**Attempt line.** The fields of `engine/trials.py` `FIELDS`, with
`source: "intraday"`, `run: "I-0001"`, `rule` holding the version's
dials and the cost multiplier, and `key` the version name.
Append-only; a line is never edited or removed.

## Acceptance

- **A1** The intake refuses, before any client call, a request
  whose end is after 2024-12-02, a timeframe other than 5 minutes
  or 1 day, a feed other than `iex` unless a flag the owner sets
  names another, and an output path outside `data/intraday/`. Tests
  use a fake client that fails if called.
- **A2** Each stored file has its meta, the folder has a manifest
  with hashes, and validation (ascending, positive prices, on the
  5-minute grid, 09:30 to 16:00 only, no bar after 2024-12-02)
  fails closed on load. The intake records the first date that
  returns 5-minute bars for SPY.
- **A3** The intraday clock gives the session's 5-minute slots, the
  1:00 pm closes, the entry window (09:45 to 15:30, moved earlier on
  a 1:00 pm close) and the flat time (15:55 or 12:55); slot tests
  run without `exchange_calendars`, calendar tests skip without it,
  and the run refuses to start without it.
- **A4** The universe builder writes `results/intraday/universe-<date>.json`
  with the rule, the counts dropped by each filter, the date drawn
  and a hash, from a fake asset list in tests; a check of five names
  delisted between 2016 and 2024 (named in the file) records whether
  Alpaca lists them and serves their bars.
- **A5** The universe file and the experiment entry state the
  remaining survivorship bias and its direction, in the same words.
- **A6** The scan implements the entry's two stages exactly: floors,
  gap, the 20, the rank sum, the ties and the 3, on made-up bars
  with a known answer; the same inputs give the same list.
- **A7** A look-ahead test: changing any bar that starts at or after
  09:35, or any later day, never changes a day's list; the scan's
  reader is never handed such a bar.
- **A8** Entry: the trigger is the first bar after the range to
  close above its high, closing between 09:45 and 15:30; entry at
  the next bar's open; one trade per stock per day; no trade when
  the open is at or below the stop or the stop is under 0.05% of
  the price, each counted.
- **A9** Exits: stop first when one bar holds both; a bar opening
  below the stop fills at its open; a bar opening above the target
  fills at the target; flat at the 15:55 bar's open (12:55 on a
  1:00 pm close); a missing bar fills nothing; a missing 15:55 bar
  exits at the last close before it. A test per case.
- **A10** Costs and sizing: each fill pays the larger of the
  `costs.yaml` equity costs and `config/intraday_costs.yaml`, at a
  multiplier of 1 or 2; shares are whole, from equity x risk over
  the stop distance, cut to the position cap and cash; each order
  carries its stop and passes `engine/governor.py` with
  `config/limits.yaml` (read-only); a refusal is counted, not
  retried. Account size and risk have no default: the run refuses
  to start without them.
- **A11** The attempt list's writer appends one line per version
  per run to `results/intraday/attempts.jsonl`, refuses to rewrite
  or remove a line, and `engine.trials.check` refuses a line with
  `source: "intraday"`.
- **A12** A test that appends a made-up run's six attempt lines and
  writes its result files under `results/intraday/` shows the daily
  registry file unchanged byte for byte, the same `trials.counts`,
  and the same `loop_decision.registry_lines` and
  `trials.from_results_dir(results/)` output.
- **A13** The scorer builds each version's daily equity curve and
  SPY's on identical dates with the same starting money, reads the
  gate with `engine.grid.verdict` at 1x and 2x, computes the
  Deflated Sharpe with N from the intraday list, and reads pass or
  fail exactly as the entry fixes it; a value that cannot be
  computed is a fail.
- **A14** The report holds every figure the entry lists beside the
  gate (trades by outcome, win rate, average R with a 90% interval,
  exposure, turnover, cost share, the year table, intraday
  drawdown, after-tax return, the T-bill variant, the skip counts).
- **A15** Static and run tests: no daily-path file (listed in
  Contracts) or workflow names an intraday path or imports
  `engine/intraday/`; `engine/intraday/` imports no order path and
  writes only its two folders.
- **A16** The run: one command on the owner's machine, after
  ADR-0047 is Accepted and questions 1, 2, 3 and 5 are answered;
  bars fetched, the six versions run at 1x and 2x, six attempt
  lines appended, results and manifest under `results/intraday/`;
  `tests/test_results_holdout.py` passes over them.
- **A17** The entry's "Result" is filled in once, from the result
  files; `docs/experiments/README.md` names the entry and the
  intraday attempt count beside the daily one; no paper rule,
  limit, candidate or ADR status changes.

## Open questions

Each is the owner's. No favourite on any of them: each is about
the owner's own money, risk, scope or charter (interview rules,
rule 12). The rows in `plan/AUDIT.md` carry the same wording.

1. **Question 1 (money): the virtual account size for the replay.**
   ADR-0024's $2,000 is the daily paper slice; it does not bind a
   separate past-data test by itself. With whole shares and the 25%
   position cap, a smaller account buys fewer shares and rounds more.
   - (a) $2,000 (the paper slice's figure): at most $500 a position.
   - (b) $25,000: at most $6,250 a position.
   - (c) $100,000 (the paper account's balance): at most $25,000 a
     position.
   - Not sure yet.
   - Holds 29.10.
2. **Question 2 (risk): the risk per trade, at or under the charter's
   0.5% of equity** (`CHARTER.md` s4, ADR-0017).
   - (a) 0.25% of equity: $5 a trade on $2,000.
   - (b) 0.5% of equity, the ceiling: $10 a trade on $2,000.
   - Not sure yet.
   - Holds 29.10.
3. **Question 3 (scope): should the replay obey a cap of 3 day trades
   in 5 business days?** A real margin account under $25,000 was
   limited this way (FINRA Rule 4210). A web check on 2026-12-08
   found the cap replaced by an intraday margin rule from
   2026-06-04 (FINRA Regulatory Notice 26-10; confidence 92; the
   experiment entry has the sources). It is checked again before
   any real-money reading (the first live stake is $500, ADR-0006).
   - (a) No cap: the replay trades every scanned signal.
   - (b) The cap: at most 3 entries in any 5 business days.
   - Not sure yet.
   - Holds 29.10 (under (b), 29.6 adds the cap as a flag first).
4. **Question 4 (charter): can a pass here count as charter stage 1
   for a later real-money choice?** `CHARTER.md` s5 stage 1 does not
   say whether a day-trading replay on IEX bars is that stage. The
   default reading until answered: no, a later ADR must say so.
   - (a) No: a later ADR decides what a pass is worth.
   - (b) Yes: a pass is stage 1, like a daily rule's backtest.
   - Not sure yet.
   - Holds nothing in the build.
5. **Question 5 (charter, data): IEX only, or Alpaca's free
   historical SIP bars?** `CHARTER.md` s3 reads "Free only (IEX
   data, GitHub Actions)". Alpaca's Basic plan lists SIP history
   older than 15 minutes at no fee, while a paper-only account is
   entitled to IEX data only (`docs/experiments/analysis-day-trader-skill-2026-12-08/sources.md`
   item 4). SIP holds all trades; IEX about 2.5%.
   - (a) IEX only, as the charter names it.
   - (b) Free historical SIP bars, if the account is entitled to
     them; a new ADR records it.
   - Not sure yet.
   - Holds 29.10. 29.1 is built for IEX with the feed as a flag.

Engineering, for review (no answer needed to build): every
`D?orb-*` decision above, in particular the universe rule and its
bias (D?orb-universe), the cost assumption (D?orb-costs) and the
Deflated Sharpe bar (D?orb-dsr-bar).

## Conflicts and ordering

- This plot's pending file is `plan/pending/plot-zz-intraday-orb-test.md`:
  settle takes pending files in date then name order and every plot
  of 2026-12-08 inserts its roadmap row at the same anchor, so the
  name sorts after `plot-vol-and-limit-pins.md` and row 29 lands last.
- Specs 24 to 26 (open pull requests) edit `engine/trials.py`
  (24.22 to 24.24, 25.6), `engine/overfit.py` (24.5, 25.15) and
  `engine/governor.py` (26.24). This spec edits none of them; it
  calls `trials.check`, `overfit.dsr_of`, `grid.verdict` and the
  governor. If one of those chunks lands first and changes a
  signature, the chunk here that calls it follows the new one.
- Spec 24's 24.5 (held) changes how the Deflated Sharpe's spread of
  Sharpes is set. If it lands before 29.8, 29.8 uses the new
  function and says so in the entry's notes.
- Spec 23 (ADR-0043, idle cash in a T-bill fund): the gated run
  keeps cash at zero (D?orb-cash-zero) whatever 23 decides; the
  T-bill variant is reported beside.
- `.gitignore` gains one line in 29.1 (`data/intraday/`).
  `tests/test_gitignore.py` gains its check there.
- `docs/experiments/README.md` gets its line in 29.10 only, so this
  plot does not edit the file other open branches edit.
- `tests/test_results_holdout.py` already reads `results/**/*.json`,
  so `results/intraday/` is covered with no edit.
- `needs` lists only chunks of this spec. ADR-0047 and the questions
  are held on the Held lane, not in `needs`.

## Chunks
Measure: 17 open · 0 closed · next A18

Every chunk waits for ADR-0047 to be Accepted by the owner. The
whole spec is on the Held lane in `plan/README.md`; chunk 29.10 is
also held there on questions 1, 2, 3 and 5. The `needs` fields name
chunks only.

- [ ] **29.1** 5-minute and daily IEX bars are fetched into their own folder, and a request past 2024-12-02 is refused · M · closes A1, A2 · needs —
  - New `engine/intraday/__init__.py`, `engine/intraday/intake.py`,
    `scripts/intraday_fetch.py`, `tests/test_intraday_intake.py`;
    `.gitignore` (`data/intraday/`) and its check in
    `tests/test_gitignore.py`; `docs/specs/intraday-orb.md` (new,
    the data section).
  - Fails first: a fake-client test asking for bars to 2024-12-03
    must raise before the client is touched (the module does not
    exist).
  - alpaca-py imported lazily, as `engine/fetch.py` does; keys only
    through `engine/envkeys.py`. `feed=iex` explicit; other feeds
    behind a flag that question 5 sets.
- [ ] **29.2** An intraday clock knows the 5-minute slots, the 1:00 pm closes, the entry window and the flat time · S · closes A3 · needs —
  - New `engine/intraday/clock.py`, `tests/test_intraday_clock.py`;
    `docs/specs/intraday-orb.md` (clock section).
  - Fails first: the slot of a 12:55 bar on a 1:00 pm close.
    Calendar tests use `pytest.importorskip("exchange_calendars")`.
- [ ] **29.3** The universe is drawn once from Alpaca's asset list and states its bias · M · closes A4, A5 · needs 29.1
  - New `engine/intraday/universe.py`, `scripts/intraday_universe.py`,
    `tests/test_intraday_universe.py`; D?orb-universe.
  - Read-only asset call through an injected client; a fake that
    raises on any other method proves no other call. The delisted
    check runs with the owner's keys in 29.10, not in CI.
  - Fails first: filter counts on a made-up list of 12 assets.
- [ ] **29.4** The morning scan picks 3 stocks a day by gap and volume, and cannot see past 09:35 · M · closes A6, A7 · needs 29.2, 29.3
  - New `engine/intraday/scan.py`, `tests/test_intraday_scan.py`;
    D?orb-scan, D?orb-tradable.
  - Fails first: the known-answer case, then the look-ahead case
    (bars after 09:35 changed, list unchanged).
- [ ] **29.5** The replay enters on the next bar after a breakout and exits at the stop, the target or the flat time · M · closes A8, A9 · needs 29.2
  - New `engine/intraday/sim.py`, `tests/test_intraday_sim.py`;
    D?orb-fills.
  - Fails first: one test per entry and exit case of A8 and A9 on
    hand-made bars, each with its expected fill price.
- [ ] **29.6** Each fill pays the intraday costs at 1x or 2x, and each order is sized from its stop and passes the governor · M · closes A10 · needs 29.5
  - `engine/intraday/sim.py`, new `config/intraday_costs.yaml`
    (ASSUMPTION lines), `tests/test_intraday_costs_sizing.py`;
    D?orb-costs, D?orb-sizing.
  - Reads `config/limits.yaml` through the governor's loader; never
    writes it. Account size and risk are required arguments.
  - Fails first: a fill at 2x pays twice the spread; an order whose
    risk is over the limit is refused and counted.
  - Under question 3 (b) only: a cap of 3 entries in 5 business
    days, as a flag.
- [ ] **29.7** Intraday attempts go to their own append-only list, which the daily registry refuses · S · closes A11, A12 · needs —
  - New `engine/intraday/attempts.py`, `tests/test_intraday_attempts.py`;
    D?orb-attempt-list. Does not edit `engine/trials.py`.
  - Fails first: `trials.check` on an intraday line must raise (it
    does today; the pin keeps it), and a run on made-up data must
    leave a copy of a daily registry byte for byte unchanged.
- [ ] **29.8** The scorer reads the charter gate against SPY at 1x and 2x, corrects for the attempt count and writes the report · M · closes A13, A14 · needs 29.6, 29.7
  - New `engine/intraday/score.py`, `tests/test_intraday_score.py`;
    D?orb-dsr-bar, D?orb-cash-zero.
  - Calls `engine.grid.verdict`, `engine.metrics`, `engine.overfit.dsr_of`
    unchanged.
  - Fails first: a made-up version that passes three limbs but has a
    Deflated Sharpe under 0.95 reads fail; a version with no trades
    reads fail.
- [ ] **29.9** Tests prove the daily loop, the bar, the dashboards, the paper run and the workflows read nothing of the intraday work · S · closes A15 · needs 29.1, 29.8
  - New `tests/test_intraday_isolation.py` (static reading of the
    daily-path files and workflows, plus an import check of
    `engine/intraday/`).
  - Fails first: a planted mention of `results/intraday` in a copy of
    a daily-path file is caught.
- [ ] **29.10** The six versions are run once on the owner's machine and the result is written into the entry · M · closes A16, A17 · needs 29.4, 29.9
  - Held also on questions 1, 2, 3 and 5.
  - New `scripts/intraday_run.py` (fetch, universe, scan, six
    versions at 1x and 2x, the attempt lines, the report, one
    command); `results/intraday/`; the entry's "Result"; one line in
    `docs/experiments/README.md`.
  - Run by the owner, or by a session on the owner's machine with
    the owner's go-ahead. Read once.
