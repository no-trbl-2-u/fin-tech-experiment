

- Latch is a file beside the ledger (<ledger>.latch-permanent_stop), not a ledger record: the ledger is append-only, so a record could not be cleared. Each trip is also a ledger note.
- Brokers take an optional `safety`; off by default so backtests and grids are unchanged. scripts/daily_paper_run.py passes it.

- Spec governor.md rule 6 and the limit-keys table now name ADR-0038 and the value 3. No config edited.

- The peak and the de-risk state are ledger notes (`safety_peak`, `safety_derisk_on/off`), not the head record: the head record has a fixed shape pinned in ledger.md. Still from the hash-chained ledger, never the model.
- The governor cannot see the rule's own target, so the daily run halves the target weights (`Safety.scale_targets`) and rule 5b caps any buy at 50% of the position cap as a backstop.
- The four drawdown numbers (15, 10, 22, 0.5) are defaults in `engine/governor.py`, overridable by same-named keys in limits.yaml, which this lane may not edit. Owner to add them (AUDIT row).
- Safety is off by default for SimBroker (backtests and grids unchanged); the daily paper run turns it on. Two daily-run tests now ignore `safety_` notes when listing ledger records.

- The halt latches through the same mechanism as 13.4 (file `<ledger>.latch-halt` plus a ledger note); deleting the file clears it and the peak stays. Both are in the AUDIT row added with 13.6.
- The governor also refuses opening orders from peak and equity alone at 22%, so a missing latch file cannot hide a halt; the 13.6 commit already carried that governor part.

- 17.1 default: The test checks scripts under both meanings of `PY` in the skill. Plain `python` passes. The uv form (this PC's) is an expected failure naming the gap, per the spec's open question.
- 17.1 default: The `[needs-user-call]` row in `plan/AUDIT.md` lists the exact `.claude/settings.json` entries the owner must add; settings.json is not edited.

- 17.2 default: The check is a new helper `scripts/cloud/refused.mjs`, copied out before the agent runs like the other readers, run as the build job's last step (`if: always()`), so every other step finishes first.
- 17.2 default: A weekly-quota lockout is never a refusal (the quota status is passed in, and limit wording is skipped), so the pause issue is unchanged.
- 17.2 default: A long result that merely mentions a token is the agent's own report, not a refusal: only an error result or a short whole-result message counts.
- 17.2 default: The existing crash step opens the issue (one at a time, by its title search); its body gained a sentence about refused model calls and no secret name.

- 17.3 default: Only `tests/test_loop_idea.py` read live plan content (its `box` fixture split the real `CANDIDATES.md`); it now builds the file's layout itself. `test_build_dashboard.py` reads `docs/`, not `plan/`, and `test_pr_hold.py` only names paths.
- 17.3 default: The proof test copies the repo to a temp folder, adds made-up rows to `CANDIDATES.md`, `AUDIT.md` and `ARCHIVE.md` there, and runs every test file that names one of them; the live files are never touched.

- 17.4 default: The code was right and the spec text was right. The `ran` seen on 2026-12-05 came from a hand-dispatched run at 19:43 UTC on a Saturday, after the BTC/USD bar of the Friday session was complete; at 21:23 UTC on a weekday the entry reads `no bars`. No change to `engine/baselines.py` or `scripts/forward_sim.py`.
- 17.4 default: The `no completed bar` reading at the scheduled hour is left as it is (a later run or a different rule for the last point stays the owner's call, already a row in `plan/AUDIT.md`).

- 17.5 default: The three workflow comments now say `plan/bearings.md` and `.github/CLOUD_LOOP.md`; comments only, no step touched.
- 17.5 default: The grep skips `docs/adr/`, `plan/ARCHIVE.md`, this spec (`plan/17-after-the-first-real-runs.md`, which states the rule) and its own file; `data/` is not walked.
- 17.5 default: The `run_backtest.py` line reads "a flat rate; read from config/tax.yaml once the owner creates it, chunk 14.6; not in cash". It is text only: the script does not read `config/tax.yaml` yet (that is 14.6's).

- 17.6 default: The first run's transcript was not available, so each guess is covered from the spec's list: step 4 (commands for an empty branch, files from origin/main), step 5 (N-1 days of returns, `beat_benchmark` on change rows only), step 7 (`fragile` null reads "not known"), step 8 (first-day "not tracked" is expected; the no-reason case), step 9 (publishing tools, empty paper curve, confidence scale, push of the link), the git identity line.
- 17.6 default: with nothing to separate the choices, the AI trader's targets are the holdings of the rule in use (a view of its own would be invented).
- 17.6 default: the confidence score is a whole number 1 to 5 (1: under 20 forward days; 2: 20 to 59; 3: 60 or more, bar not met; 4 and 5 need a change that met the ADR-0036 bar).
- 17.6 default: The publishing step names the `Artifact` tool (in the allow-list) first and the claude-artifacts server's tools second, because this session offers the latter.
- 17.6 default: Step 4 uses `git -C <pc>`, which the allow-list does not cover; the entry is added to the 17.1 row in `plan/AUDIT.md`.

- 17.7 default: The loop cannot read the repo variable, so it reads each ledger `decision` line's `payload.dry_run` and `payload.rules`; "dry run: no paper orders are being sent" is shown when there is no fill or every decision since the last fill is a dry run, otherwise the fills are named. `PAPER_RUN_ACTIVE` is `true` as of 2026-12-06 (the owner's); nothing here sets it or edits `paper-run.yml`.
- 17.7 default: `docs/specs/loop-log.md` gains the section "Paper orders: sent or dry run"; no script changed.

- 18.1 default: The registry lives on paper-config as log/trials.jsonl; loop_decision.py --trials syncs the forward file and results/ into it.
- 18.1 default: A forward test counts once per rule and forward start, not once per day.
- 18.1 default: Stored result files keep no curves, so their rules count one each in effective N until re-run with --trials.
- 18.1 default: --trials is optional on run_grid.py and forward_sim.py; the daily-sim workflow is untouched and the loop's sync counts its entries.

Defaults taken in 18.10:
- Marked non-reproducible (cause found) rather than re-registered: 0013 is already the clean re-run, and today's engine reproduces 0013 under the limits it ran with.
- 0011 has no non-IEF rows to re-run; the check used the engine of 9a2addc and of 039afba in temporary worktrees, on bar copies cut at 2024-12-02 by date text.
- The repro script and its outputs live in `results/analysis-grid-0011-2026-12-06/`.

- 18.12 default: The regime tag uses the forward file's benchmark curve (trend against the 20-day mean, 20-day annualised volatility from 20%), so it reads unknown for the first 20 forward days.
- 18.12 default: One file, log/postmortem.json on paper-config, holds the tags, the 5 worst days and the episodes of at least 1%; the script reads the last one before it overwrites it.
- 18.12 default: The post-mortem is information only; skill step 5 runs it and the day's page cites what is new.

- 18.2 default: The PBO test pins check-in 2's stored figures and a seeded run of the pre-move code; it does not re-run the grids on bars.
- 18.2 default: The Sharpe spread behind the scorecard's DSR is that of the forward file's rules over the same days; N comes from the registry.
- 18.2 default: Under 20 forward days every DSR and PBO figure is null with a note; PBO uses 16, 8 or 4 blocks of at least 5 days.
- 18.2 default: The overfit section and the change records' overfit field appear only with --trials, so the scorecard without it is byte for byte what it was.

Defaults taken in 18.3:
- Rolling 21-day CVaR95 is the CVaR95 of overlapping 21-session returns (the spec names it, does not define it).
- Ulcer is reported as a fraction, not in percent points; time under water is the longest run in sessions.
- Intervals are 90%, block bootstrap of daily returns, blocks of 21, n 200, seed 0 (as the Monte Carlo view); Calmar inside a redrawn path uses days / 252.
- "Ranked by the basket": each grid result gets `loss_basket.rank`, the mean rank over the six figures; `best` stays gate then return.
- The dashboard card is new markup in the template; existing built pages are not rebuilt here.

Defaults taken in 18.4:
- A missing CVaR95, or a benchmark CVaR95 that is not a positive loss, fails the limb (fail closed).
- Dashboard rows from result files written before 18.4 keep the two-limb gate they ran with; no stored result is rewritten.
- The Monte Carlo view's per-path gate stays return and drawdown only (a view, not the gate); `scripts/analyze_checkin.py`'s own two-limb re-checks are analysis of old runs and are left as they are.

Defaults taken in 18.5:
- The sealed file is one CSV, `data/sealed/holdout.csv`, first column the source file; it holds every row after 2024-12-02 (the 2026-12-03 forward rows too), git-ignored (open question default, already queued in `plan/AUDIT.md`).
- The forward path keeps fetching look-back bars into `data/forward/`; `load_tuning_bars` refuses that folder (open question default, already queued).
- The holdout reader is named `scripts/run_holdout.py` and not written; `load_bars_csv` refuses any path under `data/sealed/`.
- `scripts/analyze_checkin.py` reads bars through the clamped loader too (an analysis is a tuning reader).
- Meta JSONs keep their fetch fields and gain `holdout_split`.
- The owner rebuilds the sealed file in the main checkout with `python scripts/seal_holdout.py --rev e292feb` after merge.

Defaults taken in 18.6:
- The exposure notes for 0001 and 0002 were already in their experiment files (2026-12-06); the test pins them instead of adding new text.
- "Ends inside" also catches a span that runs straight over the holdout (start before 2024-12-03, end after 2026-12-02).
- Files with no date keys (the audit's raw output) pass; `results/forward/` is skipped (git-ignored, starts 2026-12-03).

- 18.7 default: A limb that cannot be judged (no curve, no shadow, no registry, no fragile mark) fails the bar.
- 18.7 default: Dwell counts forward sessions after the last changed line's day; with no change logged, every forward session counts.
- 18.7 default: The challenger's DSR uses the forward file's rules over the same days for the Sharpe spread and the registry's N (every line).
- 18.7 default: Fragile is the forward file's mark; scale_costs already scales crypto (chunk 14.4), so nothing was added for crypto.
- 18.7 default: The override is recorded in a new optional decision-line field, evidence, carried by every changed line.
- 18.7 default: Skill step 7 keeps --new-rules-tried and --first-count in the command (ignored with --trials) to stay clear of the firstruns lane's edits.

- 18.8 default: The shadow rule is fixed in code (QQQ hold + vol target 15%, day one 2026-12-05), not read from a file, so no flag or candidate list moves it and the daily-sim workflow needs no change.
- 18.8 default: The shadow is a top-level key placed last in the forward file, not an entry of results, so no reader of results sees a duplicate rule.
- 18.8 default: The scorecard's shadow section appears only when the forward file has a shadow, so older forward files score byte for byte as before.

Defaults taken in 18.9:
- `limits_version` is `sha256:<hex>` of the limits file: `config/limits.yaml` has no version field.
- `engine_dirty` is added beside `engine_commit` (true when `engine/` or `scripts/` differ from that commit), so a commit pin is not over-trusted.
- The pins sit at the top level of both files; for the grid they are added by `scripts/run_grid.py`, so `engine.grid.run_grid`'s dict is unchanged.

Defaults taken in 05.1:
- Kept the SEC fee (a share of trade value on sells) beside the per-contract fees, because Alpaca passes it through.
- Alpaca's daily round-up of fees to the cent is not modelled.

Defaults taken in 05.2:
- Time to expiry is calendar days over 365; volatility is annualised with sqrt(252) trading days.
- The rate file's simple daily rate becomes a continuous annual rate, 252 x ln(1 + d).
- Volatility is the sample (n - 1) standard deviation of daily log returns.

Defaults taken in 05.3:
- A fill prices the option at the underlying's open of the fill session; marks use the underlying's current mark.
- Without an options config (SimBroker's default) every option order is refused.
- Option fills carry asset_class and multiplier 100 in the ledger; reconcile multiplies by it.

Defaults taken in 05.4:
- Settlement pays no fee: it is not a trade, so no order and no governor check.
- When the expiry date has no session close, the latest close before it is used.
- Settlement is a fill record with settlement true, dated the first session after expiry.

Defaults taken in 06.1:
- A gap equal to a limit passes (ADR-0041 says "more than" blocks).
- Bad input exits 2 and prints REFUSED (counts as BLOCK); BLOCK exits 1, PASS 0.
- QuantConnect numbers come typed (--qc-return/--qc-drawdown, percent) or as its statistics JSON (--qc-json, "-" for stdin).
- The script also refuses a result file that touches the sealed holdout (engine.holdout.holdout_hits).
- Ports start with $100,000 on both sides, not $2,000: QuantConnect buys whole shares (spec, "Cash and whole shares").

Defaults taken in 06.2:
- Our comparison run is experiment 0023 (shakedown, no new attempt): data/verified/spy_daily.csv tuning rows, config/costs.yaml us_equity, config/limits.yaml, $100,000, fractional; 14.87%/yr, largest drop 33.74%.
- The port uses QuantConnect's snake_case Python API (set_start_date etc.); the test accepts either casing.
- Half-spread goes into ConstantSlippageModel (1.5 bps total): QuantConnect adds no spread to daily trade bars.
- Fills by market-on-open order after the daily close, adjusted prices, 0.25% default cash buffer kept; a rejected buy retries next session.
- The holdout years 2025 and 2026 and December 2024 do not appear in any port file, even in comments (tests/test_quantconnect_port.py).

Defaults taken in 18.11:
- Experiment numbers 0021 (re-run of 0015) and 0022 (re-run of 0016); both shakedown, as the originals.
- 0022 is price only on both legs: S&P 500 price index (Yahoo ^GSPC, fetched to 2015-12-31) against the FRED Nasdaq-100; no free daily total-return Nasdaq-100 reaches 1986.
- Warmup is one year of bars before window.start (1927-07-01, 1987-01-02).
- Cash interest is credited on overnight cash before the open, fee-free, and taxed with realised gains in the after-tax column.
- The doubled-cost run is the gap-cost sensitivity; no separate gap model.
- No --trials on run_grid: the loop's registry picks up results/ files.

- Data fetched by the lead with the owner's paper keys laid in from `.env` through `engine.envkeys.with_env_file` (values never printed); 20 contracts, 377 contract-days, no date after 2024-12-02.
- The free plan has no historical option quotes: the check uses the daily bar close, as the script says.
- Result: the model misses by more than the half spread (experiment 0024), so a follow-up chunk changes the volatility input (`plan/AUDIT.md`, `[needs-user-call]`).
