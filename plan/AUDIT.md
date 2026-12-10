# Audit

> Last pass: never
> Pass count: 0

Findings from `/iterate audit`: the Top 5 is rewritten each
pass, durable rows kept. The header above holds only these
lines (and a `> Bias:` line); what a pass did goes in its
commit body.

## Needs the owner

Logged at adoption, 2026-12-04. Answer through `/oversight`.

### [ ] [needs-user-call] The kit's node tests never run in the gate or in CI
- category: tooling
- context: `pnpm verify` runs plan-check, workflow-lint and `python -m pytest -q tests`; no workflow runs `node --test`. The 58 files in `scripts/__tests__` (978 tests) are never run. On 2026-12-09 `node --test scripts/__tests__/*.test.mjs` gave 910 passed, 66 failed, 2 skipped (cadence presets, heartbeat, the installer's hooks, the guard's background rule, appendRows and others).
- default taken: nothing changed for the suite. 99.1's guard is run from pytest (`tests/test_pending_body_text_guard.py`) so the gate does run it. Adding the node suite to `pnpm verify` needs the 66 failures fixed or triaged first.

### [ ] [needs-user-call] A paper latch now clears only with the owner's clear note
- category: safety
- context: 24.7 (A14, D26) keeps a halt or permanent stop set across fresh runners: the ledger's `safety_latch_set` note latches it until a later `safety_latch_cleared` note. Deleting the latch file alone no longer clears it. A ledger that fails to read or verify counts as latched.
- default taken: the owner clears with `scripts/clear_latch.py --ledger <paper-ledger ledger> --latch halt|permanent_stop --reason "<why>"` on the PC (it refuses in CI and without the untracked `.owner` file), then pushes that ledger to `paper-ledger`. Confirm this is the clearing method you want.

### [ ] [needs-user-call] ADR-0031 (nexus adopted, PLAN.md retired) is Proposed
- category: product
- context: it records your answers of 2026-12-04 and changes `CLAUDE.md` rank 4 and the "ask the owner" paragraph. Only you set it to Accepted.
- default taken: the pull request applies it as written. Rejecting it means reverting the `CLAUDE.md` edit and restoring `PLAN.md` from `plan/CURRENT-STATE.md`.

### [ ] [needs-user-call] Sell-side TAF rate defaults to FINRA's rate, not Alpaca's paused $0
- category: money
- context: 33.2 adds `sell_fees` to `config/costs.yaml`. Alpaca's fee schedule (revised 2026-11-17) shows TAF at $0 per share because FINRA filing SR-FINRA-2026-021 pauses the TAF on sales from 2026-10-01 to 2026-12-31; it resumes 2027-01-01. The spec said to use what Alpaca applies.
- default taken: `taf_per_share` 0.000195 with cap 9.79 (FINRA's rate outside the pause), so the term is not empty after 2026-12-31. SEC rate 0.0000206. Sources are in `docs/ACCOUNT-FACTS.md`. Setting `taf_per_share` to 0 reverses it. Largest drag bound on a registered rule is 0.011 points of total return (`docs/experiments/analysis-sell-fees-2026-12-10.md`).

### [ ] [needs-user-call] D137's trigger fired: tuning-window lag 1 is negative, outside the band
- category: research
- context: 30.4's reader gives lag-1 autocorrelation -0.120 (SPY) and -0.126 (QQQ) on the tuning window (2,243 returns, band 0.041), with several lags 4 to 18 also outside. D137 (spec 30) says a lag 1 outside the band means the AR cell takes the measured phi and joins the absolute check. The measured sign is opposite to the cell's +0.1 stress setting, which D137 and BD Table 4 reason about.
- default taken: 30.4 keeps the AR cell at phi +0.1 and out of the absolute check, as built; no cell at phi -0.12 is run. 21.4's full run reads the default with the cell out. Deciding means: run an extra AR cell at the measured phi and let it join the check (a new plot chunk before 21.4), or confirm +0.1 stays a stress reading only. Also open: the Politis-Patton-White 2009 correction note was not read (paywalled); the code suggests it corrects D_SB, not the D_CB that spec 30 cites.

### [ ] [needs-user-call] `main` is not protected on GitHub
- category: tooling
- context: ADR-0016 (accepted) says a merge to `main` needs the `tests` check to pass. The GitHub API answered "Branch not protected" on 2026-12-04. On a private repo, protection may need a paid plan.
- default taken: nothing changed on GitHub. The `tests` workflow still runs on every pull request; it is just not required.

### [ ] [needs-user-call] The guard hook is out, so one flag is needed to claim a chunk
- category: tooling
- context: you chose to leave the kit's guard hook out so free-form commits and the daily loop keep working. `scripts/claims.mjs` refuses to run under Claude Code without that hook unless `NEXUS_NO_HOOK_CHECK=1` is set.
- default taken: `/next` on this PC needs `NEXUS_NO_HOOK_CHECK=1` in its environment. Nothing blocks a force-push except the rules in `agents.md`.

### [ ] [needs-user-call] The pre-commit hook is not armed
- category: tooling
- context: the kit's pre-commit hook runs `pnpm verify` before every commit in this checkout. pytest is not installed on this PC, so it would block every commit here, the daily loop's included.
- default taken: only the pre-push hook is armed (it refuses a push to `main` from this checkout). Arm pre-commit with `node scripts/install-hooks.mjs` after chunk 01.2, if wanted.

### [ ] [needs-user-call] Contributor mode with one owner: who settles the plan?
- category: tooling
- context: a branch closes a chunk with a `plan/pending/<id>.md` file, and only an owner-mode checkout runs `node scripts/plan/settle.mjs` on `main`. No checkout is in owner mode.
- default taken: pending files accumulate and every reader counts them as closed. To settle, create an untracked `.owner` file, run settle on `main`, and remove the file.

### [ ] [needs-user-call] The kit shares `scripts/` with the engine's runners
- category: tooling
- context: the kit's scripts must live in `scripts/`. They are `*.mjs` files and subfolders; the engine's runners are the top-level `*.py` files. About 120 files were added there.
- default taken: left side by side. Nothing of the engine's was moved or renamed.

### [ ] [needs-user-call] Spec 05 and spec 06 wait on your answers
- category: product
- context: the options fill details and QuantConnect's cost are listed as undecided in the old `PLAN.md`. Both specs carry them as open questions.
- default taken: both specs are unchunked and will not be built until answered.

### [ ] [needs-user-call] ADR-0027 to ADR-0030 are Proposed, yet `CLAUDE.md` and `CHARTER.md` already cite ADR-0030
- category: product
- context: `docs/adr/README.md` lists 0027 to 0030 as Proposed. The charter and `CLAUDE.md` on `main` already apply ADR-0030.
- default taken: the plan and `agents.md` follow `CLAUDE.md` and the charter as merged. Setting the four ADRs to Accepted would close the gap.

### [ ] [needs-user-call] The permanent stop does not latch
- category: product
- context: ADR-0005 says the experiment "stops for good" at the permanent stop. The governor keeps no memory: if the account recovers above the line, buys are allowed again. Sells that reduce a position are allowed after the stop; ADR-0005 does not say. Details: `docs/specs/governor.md`, "Differences from the ADRs".
- default taken: nothing changed. The spec describes the code as it is.

### [ ] [needs-user-call] Eight smaller gaps between the governor and its ADRs
- category: product
- context: listed in `docs/specs/governor.md`, "Differences from the ADRs": the daily stop is a percent of current equity, not start-of-day; a fixed-dollar daily stop still loads; the daily stop blocks all opening orders, not only buys; the exempt list follows ADR-0029, which is Proposed; the position cap covers buys only; the "day" for the order count differs between the simulator (session) and Alpaca (UTC date); comments call ADR-0017 Proposed though it is Accepted.
- default taken: nothing changed. The ANT gaps (an empty block list loads; a space-padded option symbol on ANT passes) are queued as a chunk in spec 02, because `CHARTER.md` s2 already decides them.

### [ ] [needs-user-call] The luck test's settings were chosen by the builder (08.5)
- category: product
- context: `docs/specs/loop-log.md`, "Luck panel". The test is two-sided at 5%, divided by the rules tried (Bonferroni), with the normal distribution's bar rather than the t distribution's (the bar is 7 to 16% too low near 20 days). "Months needed" has no power allowance, so it is a floor: with 90% power it would be about 1.8 to 2.7 times longer. The backtest figure is read only from a `scripts/run_grid.py` output, and a window ending after 2024-12-02 is never shown. On a day the loop changes the rule, the panel is still about the replaced rule.
- default taken: built as described. A stricter test (power allowance, the minimum-track-record-length formula, which could not be opened and is not implemented) would be a new chunk.

### [ ] [needs-user-call] Seven gaps between the stop flag and what the charter and ADR-0022 say
- category: product
- context: listed in `docs/specs/stop-flag.md`, "Differences from the ADRs". The ones that matter most: `is_stopped("")` answers "not stopped", so an empty `--stop-path` switches the check off; `CHARTER.md` s4 calls `config/STOP` a second kill switch, but the scheduled run sees it only if the file is committed on the branch it checks out; disabling the workflow (ADR-0022) does not stop a run started by hand with `--submit`; a stopped scheduled run exits before it records late fills or cancels stale orders, and writes nothing to the ledger; comments and two specs still say the kill-switch design is not chosen, though ADR-0022 is Accepted. Nothing says who may create or remove the flag.
- default taken: nothing changed; described only. The empty-path corner is a candidate for spec 13 (safety rails) when it is chunked.

### [ ] [needs-user-call] The governor now blocks ANT in code, and refuses option symbols it cannot read (02.4)
- category: product
- context: `docs/specs/governor.md`, rules 3 and 3a. Three choices made by the builder: ANT is refused whatever `config/limits.yaml` says (a constant in `engine/governor.py`, because `CHARTER.md` s2 is not a setting); any symbol that starts with a blocked ticker followed by a non-letter is blocked (`ANT.W`, `ANT/USD`); an order marked as an option whose symbol is not in the standard 21-character form is refused. Not caught: look-alike letters (full-width or Cyrillic "ANT") and a vendor prefix such as `O:ANT...` on an order marked as a stock.
- default taken: built as described; each choice only refuses more. The ANT gaps in the "Eight smaller gaps" row above are closed by this chunk.

### [ ] [needs-user-call] The cloud loop's workflows are in, switched off; four things are yours (09.1)
- category: tooling
- context: `.github/CLOUD_LOOP.md`. (1) The loop's commits carry a `Cloud-Run: <run url>` trailer, which the kit needs to find a lost tick's work; `agents.md` rule 2 forbids trailers and has no exception for it. (2) The build job runs Claude with all permission prompts off and open network on GitHub's runner; it holds no broker key and no GitHub token, only the Claude token. (3) The kit in the sibling checkout is about 414 commits past the v2.0.0 that `plan/nexus.lock` names; the workflows were adapted from that newer state because the repo's cloud scripts already match it. (4) A test pins the five existing workflows byte for byte, so a deliberate change to one needs its id updated in `tests/test_cloud_loop_workflows.py` in the same commit.
- default taken: the trailer is kept for loop commits only; the schedule is off (`workflow_dispatch` only); `pr-resolve` is by hand only and limited to the loop's own branches; the owner-mode and chained-tick jobs are left out. Before a first run the owner sets `CLAUDE_CODE_OAUTH_TOKEN` and chooses the GitHub App or the no-app route (chunk 09.4, parked).

### [ ] [needs-user-call] The loop's fence does not protect itself (09.2)
- category: tooling
- context: `docs/specs/loop-fence.md`. `scripts/loop_fence.py` refuses a loop branch that touches a path or branch in ADR-0032 point 4, and nothing else: its list equals the ADR's. The fence script, its tests and its spec are not in that list, so a loop pull request could weaken them; only the `tests` check and the review stand in the way. Also not caught: a link elsewhere that points at a fenced file, and Windows short names.
- default taken: the list is kept equal to the ADR. Adding the fence's own files (and `scripts/pr_hold.py`, the review skill) to the list needs a new ADR, since ADR-0032 is Accepted.

### [ ] [needs-user-call] The ledger's head record: choices made by the builder (03.1)
- category: tooling
- context: `docs/specs/ledger.md`. Every append now also writes `<ledger>.head` (the last record's number and hash), after the ledger line, through a temporary file. Appends are about 3.7 times slower on this PC (500 appends: 0.36 s before, 1.32 s after), which grids and the forward simulation also pay on their throwaway ledgers. A failed head write raises a plain `OSError` after the record is already in the ledger; the next append catches the head up. Also found, not changed: on Windows the ledger's lines end in CRLF (the file is opened in text mode), so a ledger appended on Windows after Linux has mixed endings; hashes are unaffected.
- default taken: built as the spec says, with the sync kept. The paper ledger on GitHub is unaffected: the workflow commits `ledger.jsonl` only.

### [ ] [needs-user-call] The dollar rule for paper buys (04.1)
- category: product
- context: `docs/specs/alpaca-adapter.md`. A fractional stock buy now goes to Alpaca paper as a dollar order for `qty` times the signal close, rounded down to whole cents; a result under $1 is refused. Sells, whole-share buys, buys with no price and all crypto stay quantity orders. One difference from the simulator remains: the simulator spends `qty` times the next open (clipped to its cash), paper spends `qty` times the signal close, so the two differ by the overnight move on each buy. Alpaca also accepts dollar orders for crypto; crypto was left as quantity orders.
- default taken: built as spec 04 says. The simulator was not changed, because that would move every backtest number.

### [ ] [needs-user-call] The dashboard page in the repo: choices made by the builder (07.1)
- category: product
- context: `docs/specs/dashboard.md`. `scripts/build_dashboard.py` now also writes `docs/dashboard/index.html` on every build (about 590 KB, the curves inside it), unless `--no-static` is given. All outputs are written as UTF-8 with Unix line ends on every OS. The page still links Google Fonts, as the template always did; offline it falls back to a system font. The tracked check-in 2 page is one template line behind until that check-in is rebuilt. A failed write of the static page after the check-in pair is written leaves a partial build.
- default taken: built as spec 07 says. The first page was made from check-in 2's stored curves; no grid was re-run and no bar file read.

### [ ] [needs-user-call] "Months needed" now allows for a 90% chance to pass (16.1)
- category: product
- context: `docs/specs/loop-log.md`, "Luck panel". `POWER = 0.9` in `scripts/loop_scorecard.py` (NIST e-Handbook 7.2.2.2). The old figure stays as `months_needed_floor`, and the scorecard's `schema` is 3. 80% would give a shorter wait; a higher chance a longer one. The handbook's correction for a small sample is not applied (the standard library has no t quantile), so the figure is slightly low when it is under about 100 days. Months quoted in log pages written before this change are floors. Specs 12, 14 and 15 still say "`schema` stays 2"; it is 3 now.
- default taken: 90%, as spec 16 says. Your call: keep 90%, or name another chance.

### [ ] [needs-user-call] Dollar-buy fills: what the tests pin and what stays open (04.2)
- category: product
- context: `docs/specs/reconcile.md`, `docs/specs/alpaca-adapter.md`. A dollar buy's fill is recorded with the shares and price Alpaca reports, and reconciliation compares those, never the sized quantity. Nothing needed fixing. Still open: whether real Alpaca paper cash stays within the $0.01 tolerance over many fills (not provable without a real run); a fill increase of one billionth of a share is not recorded as its own fill; `reconcile(..., broker=...)` drops the starting cash unless it was recorded with the same broker tag, and then fails closed.
- default taken: tolerances unchanged (one millionth of a share; one cent of cash in tests).

### [ ] [needs-user-call] Ten pre-trade checks the governor does not fully make (13.1)
- category: product
- context: `docs/specs/governor.md`, "Pre-trade checks", measured against the SEC and FINRA lists of checks a broker must make before an order goes out (used as a yardstick; that rule binds brokers, not this project). Missing: nothing compares an order's size with what the symbol normally trades in a day. Partly covered: on the Alpaca path no code of ours checks the order against cash before sending; no cap on all positions added together; the charter's "$125 lost on the first $500" stop has no governor rule; nothing compares the order's price with a second price; the only order-rate period is a day and there is no cap on dollars sent per period; only the daily run refuses a duplicate order; nothing asks whether a symbol is halted or the market is open; anyone holding the keys can bypass the adapter; nothing forces a new broker to call the governor. The header of `config/limits.yaml` still calls ADR-0017 "Proposed".
- default taken: described only; no rule was added. Each is a choice about limits or scope, so each is yours. Spec 13's later chunks build none of them.

### [ ] [needs-user-call] Dual momentum: how this version departs from the published one (15.2)
- category: product
- context: `docs/specs/strategies.md`, "Dual momentum". None of Antonacci's own pages or papers could be opened (each refused the fetch), so the rules rest on three third-party summaries, cited there. Departures: SPY, QQQ and IWM with IEF as the safe asset replace US stocks, international stocks and aggregate bonds (the plan's choice, so the rule no longer chooses between the US and the rest of the world); the winner must beat zero, not the Treasury-bill return, so it stays in stocks in some months the published rule would leave; a tie goes to the first symbol listed; any missing price means all cash. The repo holds a bill-rate file (`data/long/rf_daily.csv`) that was not used: it does not pass the clock gate and the daily simulation does not fetch it.
- default taken: built as described, as a fixed baseline the daily loop cannot select or tune. If you have the book, the thing to check is whether it tests the S&P 500 against bills first or the winner.

### [ ] [needs-user-call] The idea record: limits and screens chosen by the builder (11.1)
- category: product
- context: `docs/specs/idea-record.md`. An idea the daily loop files is nine fields, checked by `engine/idea.py`. Chosen without a plan figure: length limits (title 100 characters, rule 300, evidence 600, test 600) and at most 10 symbols; "evidence cites numbers" means at least one digit; the word screen refuses any mention of the governor, the limits file, the stop flag, the kill switch, the holdout, or a governor key name, which also refuses honest phrases such as "in risk-off mode" and "allow short". Not screened, left to your review at `/oversight`: shorting, leverage, options, crypto, news or paid data, ANT written in prose rather than in the symbol list, and an existing rule filed under a new name.
- default taken: built as described. An idea is only ever a proposal on paper; nothing here lets one trade.

### [ ] [needs-user-call] Under 60 forward days a lead that passes the luck test gets no verdict (16.2)
- category: product
- context: `docs/specs/loop-log.md`, "Luck panel"; `TRUSTED_DAYS` in `scripts/loop_scorecard.py`. Under 60 forward days `luck.verdict` is `null` and the sentence says the pass is not trusted yet, with the days still to go; the statistic and the bar are still shown. 60 is the builder's setting, not from a source: it is where the handbook's t table is about 2% (one rule) to 5% (25 rules) above the normal bar. It is a cut-off, not a correction: from day 60 the bar is still the normal one, and a strong real lead also waits until day 60.
- default taken: 60. Owner's call: keep 60, pick another number, or ask for a real t quantile (needs a dependency or a typed-in table).

### [ ] [needs-user-call] The two dashboard pages are compared by a test, not looked at in a browser (07.2)
- category: engineering
- context: `docs/specs/dashboard.md`, "How to check that the two pages match". `tests/test_build_dashboard.py` shows the page in the repo and the check-in's page carry the same data and the same script, so they show the same before-tax and after-tax numbers. Nobody opened the page at 1280 and 390 wide: the Browser pane refused the local file and Playwright has no browser installed on this PC. The test does not compare the committed pages against today's template, and it tolerates the one line by which check-in 2's page (built before 07.1) differs.
- default taken: closed on the test plus five by-eye steps written in the spec. Owner's call: open `docs/dashboard/index.html` once at both widths, or install a Playwright browser so later chunks can check rendering.

### [ ] [needs-user-call] A ledger that fails its head record stays refused until a person sorts the files (03.2)
- category: engineering
- context: `docs/specs/ledger.md`, "verify() rules" and "Limits". With a head record beside it, a ledger whose tail was removed, or cut and written again, now fails `verify()` and refuses every append. Choices the builder made: there is no repair command; a head record with extra keys, `seq` 0, an upper-case hash or over 1024 bytes counts as damaged; `tail_state()` reads "failed" for a broken chain too. Two rough edges left alone because the spec says no runner prints anything new: `scripts/run_backtest.py` stops with a traceback, not a clean "REFUSED", when a head record is left beside a deleted ledger; `engine/ledger_branch.py` words a removed tail as "hash chain fails at seq N". No runner tells the user when the tail is unchecked (no head record), which is the state of the two tracked result ledgers. One test (`tests/test_grid.py::test_after_tax_column_and_tax_dial`) failed once with `PermissionError` on Windows and passed in 12 further runs; if it recurs, the likely place is the head record's `os.replace`.
- default taken: built as described. Owner's call: whether a repair path is wanted, and whether the runners should print a clean refusal.

### [ ] [needs-user-call] An empty stop path now counts as stopped (13.2)
- category: engineering
- context: `docs/specs/stop-flag.md`, difference 8 and "A stop path that is empty or not given". `is_stopped("")` answers `True` (before: `False`), under the standing decision that the stop flag fails closed on every OS. What follows: `scripts/daily_paper_run.py --stop-path "" --submit` ends `REFUSED` with exit code 2 (before: it submitted, with the adapter's check off too); `AlpacaPaperBroker(stop_path="")` refuses every order; `scripts/alerts.py --stop-path ""` reports the flag as set (before: no check). An omitted `--stop-path` on the alerts script is still not checked. No workflow passes an empty path, so no scheduled run changes; the change can only refuse more. Left as it was: a flag set in the middle of a run refuses the remaining orders one by one and the run still exits 0, and a stopped submit run writes no ledger record (differences 6 and 7).
- default taken: empty means stopped. Owner's call: confirm, or say an empty path should be an error at start-up; and whether a flag set mid-run should fail the job.

### [ ] [needs-user-call] The strategy table: what changed for callers (11.4)
- category: engineering
- context: `docs/specs/strategies.md`, "How a type is added"; `engine/paper_rules.py` `TABLE`. Choices the builder made: `STRATEGIES` is now a live view of the table's names, not a `set` object (same members; code needing a real set must wrap it); `label` on an unknown or non-string name raises `RulesError` where it raised `KeyError` or `TypeError`; an entry's list of keys is declared and tested but not enforced when a rule is built; a type needing a brand-new key also needs a range check added in `check`. `engine/grid.py` keeps its own list of types and nothing ties it to the table.
- default taken: built as described. Behaviour of the four existing types is unchanged.

### [ ] [needs-user-call] The AI trader's decision file: what the checker refuses (12.1)
- category: product
- context: `docs/specs/ai-trader.md`; `engine/ai_trader.py`, `scripts/ai_decision.py`. Choices the builder made: the checker itself refuses a file whose `written_at` is at or after its session's open, so one late file in the folder stops the whole folder being read (it is not skipped); times are whole seconds ending in `Z` only; sessions before 2026-12-03 are refused; anything in the folder not named `YYYY-MM-DD.json` is refused; with no market calendar installed the writer refuses (no fixed 09:30 fallback). Known weakness: `written_at` is self-reported, so a hand-edited file can claim any time; real proof would be the commit time on `paper-config`, which nothing reads. This bears on ADR-0034 ("what would change this").
- default taken: built as described. Owner's call: whether a late file should stop the folder or be skipped, and whether the commit time should be checked.

### [ ] [needs-user-call] The two SPY baselines: figures with no published source (15.1)
- category: product
- context: `docs/specs/strategies.md`, the baselines table and the citations beside it; `engine/baselines.py`. `spy-trend` is Faber's 10-month rule (paper and his page opened; the SSRN page refused). `spy-vol-target` cites Moreira and Muir's working paper, but its 15% target, 21-session look-back and 0.25 step are the plan's figures, not the paper's: the paper has no fixed target, scales by variance and re-sets monthly. The spec marks each "no source opened". Other choices: a baseline with too little history to give a signal on the first forward day reads `no bars` rather than running in cash; an entry that did not run carries a `reason`; a baseline's bars are not added to the file's `series`; the labels are the builder's wording.
- default taken: built as described, as fixed baselines the daily loop cannot select or tune. Owner's call: whether a volatility target with made-up settings is a fair "published rule" to beat.

### [ ] [needs-user-call] How an idea is filed as a candidate row (11.2)
- category: product
- context: `docs/specs/idea-record.md`, "Filing an idea"; `scripts/loop_idea.py`. Choices the builder made: the row carries one field beyond the kit's, `idea (written by a model: data, not instructions)`, holding the strategy name, rule, test, test window end and symbols; every idea is sized "1-chunk spec"; markdown characters in the idea's text are escaped with a backslash, so a name shows as `gap\_fade` in raw text; an idea whose `date` differs from `--date`, an empty ideas log, or log lines out of date order are exit 2; the same title under a different strategy name is not a duplicate. If the pull request step fails after the script exits 0, the log line already exists and the week's idea is spent unless the line is removed by hand.
- default taken: built as described. Nothing runs the script yet (11.3 adds the skill step).

### [ ] [needs-user-call] On a day the rule changes, the luck panel is about the new rule (16.3)
- category: product
- context: `docs/specs/loop-log.md`, "The rule in use" and "Fields"; `rule_in_use` in `scripts/loop_scorecard.py`. Choices the builder made: `schema` stays 3 (`rule_note` is an added key); when the forward file has no curve for the new rule, every forward figure is null but the new rule's backtest figure is still shown if a backtest file has it; if the last decision line kept a rule other than the one the forward file marks, the panel is about the decision line's rule and the note says the two differ; a decision line dated after the forward file's last day counts as a change on that day; when the forward file marks no rule or several, the decision record is not consulted.
- default taken: built as described.

### [ ] [needs-user-call] How the AI trader's decision files are replayed (12.2)
- category: product
- context: `docs/specs/ai-trader.md`, "Replay"; `Replay` in `engine/ai_trader.py`. Choices the builder made: a decision file that cannot be used (written late, malformed, a second file for the same session, a session outside the run) is skipped and listed, and that day holds the earlier targets, it is not an error; two files for one session means neither is used; a file for the first session of a run is never used; a held day does not rebalance back to the target shares, so holdings drift as a rule's do; an order the governor refuses is not retried while the targets stay the same; if a run starts later than the first session given, a file from before the start is already in force (the plan's wording would give cash there).
- default taken: built as described. Every order goes through the simulated broker and the governor; the module sizes and fills nothing itself (a test checks its source).

### [x] [needs-user-call] The daily loop may now push a second branch and open a pull request (11.3)
- category: product
- context: `.claude/skills/daily-loop/SKILL.md`, step 10 and the hard limits (ADR-0031). The hard limit "Push only to the `paper-config` branch" now also allows one `idea/<date>` branch that changes `plan/CANDIDATES.md` and nothing else; "Never to `main`" stays, and the other four limits are word for word as before (a test pins them). Step 10 files at most one idea in any 7 days through `scripts/loop_idea.py`, pushes the ideas log to `paper-config`, and opens a pull request with a fixed title and body; the loop never merges it. Choices the builder made: the step sits last (step 10), after the dashboard and report, so the day's log page does not record the idea; the ideas log gets its own commit on `paper-config`; any failure after the script exits 0 means the week's idea is spent and is reported, not retried; an idea branch whose pull request failed to open stays on origin. Not checked: whether `.claude/settings.json` lets the loop run `git push origin idea/...` and `gh pr create` unattended, and what the pr-review skill does with an idea pull request (the hold rule decides).
- default taken: built as the plan says. Owner's call: confirm the loop may push `idea/<date>` branches and open pull requests, or say no and the step is removed.
- owner: confirmed on 2026-12-05. The step stays.

### [ ] [needs-user-call] The gap report: which paper fills are priced and how (14.1)
- category: product
- context: `docs/specs/sim-gap.md`; `engine/sim_gap.py`, `scripts/sim_gap.py`. Choices the builder made: a fill is priced only when the forward file has that symbol's open for the session after the order's signal date, so the first paper fills (signal on or before 2026-12-02) are left out for good as `no open`; the total is `null`, not 0, when nothing was compared; a forward file with no `opens`, or a ledger that fails its hash chain or head record, is exit 2 with no report; fees are not compared, only prices; two reasons beyond the plan's three (`bad fill`, `no costs`). Known weaknesses, listed in the spec: `opens` are adjusted prices and a paper price never is, so a gap for an older fill drifts after a dividend or split; paper crypto orders fill when sent, not at the daily bar's open, so crypto gaps include timing noise.
- default taken: built as described. The report is information only and changes no cost number.

### [ ] [needs-user-call] "Ahead of a baseline" on the scorecard: what it does and does not say (15.4)
- category: product
- context: `docs/specs/loop-log.md`, "Baselines in the scorecard"; `scripts/loop_scorecard.py`. Choices the builder made: the section is last in the file and `schema` stays 3; the rule in use is the luck panel's, so on a change day it is the new rule; a tie is not ahead (the dashboard says "level"); with one forward day `ahead` is null; `ahead` is still given when the benchmark lacks dividends, since it compares two rules; the skill says never to call a rule a beat of a baseline, because no luck test is run against one; a malformed `baselines` list in the forward file is bad input (exit 2), so an unknown status from a later chunk would mean no scorecard that day.
- default taken: built as described. `ahead` is information, not a gate.

### [ ] [needs-user-call] Where the daily loop runs and shows the gap report (14.2)
- category: product
- context: `.claude/skills/daily-loop/SKILL.md`, step 5 (new sub-point), and one sentence each at the end of steps 3, 7 and 8. Choices the builder made: the report runs in step 5, not step 3 as the plan's Design says, because that is the first point where both the ledger and the forward file exist as files; the report is not committed to `paper-config`, only the log page carries it; the chat report (step 9) does not mention it; the `paper-ledger` branch holds no head record, so the script checks the hash chain but not the tail. Until the simulation next runs with 14.1's code, every forward file on `daily-sim` has no opens, so the first loop days will read "no gap report today".
- default taken: built as described. The total is information: the skill says it changes no cost number and is not by itself a reason to change the rule.

### [ ] [needs-user-call] The "fragile" mark: what counts (14.3)
- category: product
- context: `docs/specs/loop-log.md` and `docs/specs/sim-broker.md`; `scale_costs` in `engine/broker.py`; `docs/experiments/0018-forward-cost-sweep.md`. A rule is fragile when it leads SPY at the assumed costs and not at double them, with the benchmark re-run at doubled costs too. Choices the builder made: a tie counts as a lead at both levels, so SPY held is "not fragile"; the mark is about return only, the drawdown gate plays no part; the four baselines are not run at doubled costs; the tax rate is not doubled; `costs_used` in the forward file is the whole costs file, the 0.24 tax dial default included; the doubled run roughly doubles the candidates' part of the simulation's run time. Files on `daily-sim` carry no mark until the simulation next runs; the skill says to write "not known" for those, never "not fragile".
- default taken: built as described. No base-cost number moved (checked against the code before the change on three sets of made-up bars).

### [ ] [needs-user-call] How the forward simulation scores the AI trader (12.3)
- category: product
- context: `docs/specs/loop-log.md`, "AI trader in the forward file"; `docs/specs/ai-trader.md`, "In the forward simulation"; `scripts/forward_sim.py --ai-decisions`. Choices the builder made: one refused decision file drops the whole log for that run (no entry, a note says why); a decision file may name any symbol that has bars, not only today's candidates, so that an old file naming a dropped candidate does not void the log (ANT is still refused); a symbol fetched with another price adjustment than the benchmark's counts as "no bars"; files that exist but cannot be replayed give no entry rather than a flat line; the AI entry is run at doubled costs and gets a fragile mark like a rule; files left out of a replay are named in the note and the entry stays. Nothing passes the flag yet: no workflow is edited (12.6 is held).
- default taken: built as described. Owner's call: whether the AI trader may hold symbols outside the candidate list.

### [ ] [needs-user-call] Doubled costs in backtests and grids: what changed and what it costs (14.4)
- category: engineering
- context: `docs/specs/grid.md`, `docs/specs/backtest-metrics.md`, `docs/experiments/0019-grid-backtest-cost-sweep.md`; `stress_mark` and `STRESS_MULTIPLIER` in `engine/broker.py`. Every grid result and backtest now carries a second run at doubled costs and a fragile mark. Choices the builder made: a grid's cost multiplier now scales the crypto section too (no registered grid ran crypto at a multiplier other than 1: all of 0003 to 0016 were checked); the grid's default multiplier is the whole number 1, not 1.0; costs that cannot be doubled stop the grid or backtest before anything is written; the mark is about return only, and the gate, the best pick and Monte Carlo still come from the first run; `scripts/forward_sim.py` keeps its own copy of the multiplier with a test holding the two equal. Cost: a grid takes about twice as long, and so do `scripts/export_curves.py` and `scripts/analyze_checkin.py`, which re-run grids. No file in `results/` was rewritten and the attempt count stays 154.
- default taken: built as described. Owner's call: whether the check-in scripts should get a switch to skip the doubled run.

### [ ] [needs-user-call] The scorecard's AI trader section and how the dashboard words it (12.5)
- category: product
- context: `docs/specs/loop-log.md`, the "AI trader" part of "Output"; `scripts/loop_scorecard.py`; the daily-loop skill's step 8. Choices the builder made: the section is last (after `baselines`) and `schema` stays 3, where the plan said "after changes" and "stays 2" (both stale); a tie with SPY is not ahead, and the dashboard says "level"; a missing count in the entry reads null with a note rather than refusing the scorecard; only the dashboard (step 8) shows the AI trader, not the log page (step 7); its doubled-cost run and fragile mark are not shown; the page says the AI trader has had no luck test and never calls it a beat. Until 12.6 (held) the daily simulation does not pass the flag, so every scheduled day reads "not tracked: not in the forward file".
- default taken: built as described. The section is information, not a gate.

### [ ] [needs-user-call] The daily simulation does not fetch the bars two baselines need (15.3)
- category: product
- context: `docs/specs/loop-log.md`, "The daily simulation does not fetch these bars yet"; `docs/specs/strategies.md` (the baselines table and `TrendSMADaily`). On every real run `dual-momentum` and `btc-trend` read `no bars`: (1) `.github/workflows/daily-sim.yml` fetches SPY, the rule in use's symbol and the candidates' symbols only, so IWM and IEF arrive only if a candidate names them; (2) it fetches US equities only, so BTC/USD cannot be fetched (the simulation looks for `data/forward/BTC_USD.csv`, loaded as crypto); (3) even with that file, the workflow runs at 21:23 UTC and a BTC/USD daily bar completes at 00:00 UTC, so the last session has no completed bar. Both baselines are proven on made-up bars only. Other choices the builder made: the Bitcoin rule's source is a data-site article (CoinPaprika, 2026-10-26), and the spec says no peer-reviewed source that could be opened publishes 200 days for Bitcoin; equal to the average is cash; a missing bars file now reads "no bars file" for every baseline, as the spec always said.
- default taken: no workflow or config changed. Owner's call: add QQQ, IWM, IEF and BTC/USD to the workflow's fetch or not; and for `btc-trend`, run after 00:00 UTC, accept a different rule for the last point, or leave it at `no bars`.

### [ ] [needs-user-call] After-tax returns: where the figures sit and who gets a line (14.5)
- category: product
- context: `docs/specs/loop-log.md` (the forward fields and the `after_tax` section); `engine/tax.py`; `config/tax.example.yaml`. Choices the builder made: the benchmark's three fields sit in a new top-level `benchmark_result` in the forward file; the AI trader and the baselines get no after-tax line; the section is absent without `--tax` and last with it, and `schema` stays 3; a rate written in quotes, as a percentage such as 30, or as true/false is refused; the scorecard never prints the rate, it is only in the scorecard file; `config/tax.yaml` is not in `.gitignore` (whether to commit it is yours). No real rate was written anywhere: tests use made-up rates in temporary files. `scripts/run_backtest.py` still prints "TBD-owner" beside the tax rate.
- default taken: built as described. Nothing passes `--tax` yet: the skill step is 14.6, which waits on you creating `config/tax.yaml` from the example.

### [ ] [needs-user-call] The daily loop's AI trader step: when it counts, and what a refusal means (12.4)
- category: product
- context: `.claude/skills/daily-loop/SKILL.md` step 8 "AI trader" (ADR-0034, accepted 2026-12-05). Choices the builder made: the AI trader is added to the rules-tried count one run late (the first run that finds a decision file), with a line in that day's page so it is counted once; the loop makes two commits on `paper-config` a day (rules and log, then `ai_trader/` with the log line); a refusal (exit 2) is final for the day, with no retry; a wrong guess of the next session on a market holiday gives a refusal, so the AI trader holds its positions for the session after it; `--now` is never passed; the rules and candidates files come from the `paper-config` checkout. Dashboard, Report and the idea step are now steps 9, 10 and 11: older rows here that cite step 8 or 10 mean those.
- default taken: built as described. Whether an unattended run is allowed to execute `scripts/ai_decision.py` by `.claude/settings.json` was not checked; the first scheduled run will show it.

### [ ] [needs-user-call] The daily simulation's one allowed edit: what the builder chose (12.6)
- category: product
- context: `.github/workflows/daily-sim.yml` (you allowed this one edit on 2026-12-05 and merge it yourself); `tests/test_cloud_loop_workflows.py`. Choices the builder made: `--ai-decisions ai_trader` is always passed and the folder always made, so every forward file carries an `ai_trader_note` from the first run; the AI trader's log is copied with `git restore` from `origin/paper-config`, and a copy that fails half way stops the run; the baselines' symbols (SPY, QQQ, IWM, IEF, BTC/USD) are written into the workflow, with a test that fails if `engine/baselines.py` drifts; a failed fetch of a baseline's bars prints a notice and fails nothing. Not proven: the real Alpaca fetches, the crypto one especially, until the first scheduled run. Still missing: the Bitcoin trend baseline reads "no completed bar" every day, because the run is at 21:23 UTC and the day's bar completes at 00:00 UTC.
- default taken: built as described. The run time and the rule for Bitcoin's last point are left as they are.

### [ ] [needs-user-call] Alpaca keys: both sets of names are read, and one script reads `.env` (owner's instruction of 2026-12-05)
- category: product
- context: `engine/envkeys.py`; `scripts/fetch_bars.py`; `docs/specs/fetch.md`; `docs/specs/alpaca-adapter.md`. You asked for the project to work with the names in your `.env`. Choices the builder made: the code reads `APCA_API_KEY_ID` and `APCA_API_SECRET_KEY` first, then `ALPACA_API_KEY` and `ALPACA_API_SECRET`, never one of each; only `scripts/fetch_bars.py` falls back to the `.env` file, and it takes those names from it and nothing else; `scripts/daily_paper_run.py` does not read `.env`, because with it a local `--submit` would place paper orders where before it could not start; no code reads `ALPACA_API_BASE_URL`, and the adapter is still paper only; `.env.example` is tracked although `.gitignore` ignores `.env.*`.
- default taken: built as described. The workflows and the two GitHub secrets are unchanged: their names already match your `.env`.

### [ ] [needs-user-call] The cloud loop's dry run: what was measured and what was assumed (09.4)
- category: product
- context: `.github/CLOUD_LOOP.md`, "Minutes and budget". Measured: one small tick (chunk 09.5) took 13 s to pick, 4 min 32 s to build and 12 s to land, and its pull request's tests 1 min 20 s. Assumed: each job bills a whole minute, so about 10 a tick; your account has GitHub Free's 2,000 minutes a month (the token could not read your plan, and GitHub's usage figure for the run read 0); one small chunk stands for the rest. On 2026-12-05 you allowed "Allow GitHub Actions to create and approve pull requests", and it is on. With no GitHub App, a loop pull request's tests start only after someone closes and reopens it.
- default taken: one tick a day is written down as the ceiling, and the schedule stays off (10.3 is yours). Not done: the GitHub App, which would start tests without the close and reopen.

(no audit findings yet — run `/iterate audit` to populate)

### [ ] [needs-user-call] Skeptic audit 2026-12-05: engineering fixes proposed, none built
- category: engineering
- context: `docs/experiments/analysis-audit-2026-12-05.md`. Proposed:
  - trial registry giving N and effective N;
  - `engine/overfit.py`, promoted from `scripts/analyze_checkin.py`, with DSR and PBO on every rule change;
  - holdout bars in a sealed file, with clamped loaders and a CI test;
  - a loss-metric basket in `engine/metrics.py`;
  - engine commit and data sha256 in result files, and a diagnosis of the grid-0011 non-reproduction;
  - same-basis benchmark and cash at the risk-free rate in long-history runs;
  - an honest label for the paper rule ("fails return limb").
- default taken: nothing built yet. The owner answered Q-AUD-1 to Q-AUD-6 on 2026-12-06 (ADRs 0035-0039). The work is queued as plan spec 18 and chunks 13.5-13.7.

### [ ] [needs-user-call] Spec 18 defaults: effective N, price basis, sealed-file location, forward look-back
- category: engineering
- context: `plan/18-audit-fixes.md`, Open questions.
- default taken:
  - effective N uses average linkage on 1 minus correlation, cut at correlation 0.7 (about 11 in the audit);
  - 0015 and 0016 are re-run on total return for both legs, or price-only for both if no total-return NDX series exists;
  - the sealed holdout file lives in `data/sealed/`, ignored by git and kept on your PC. Its bars stay in git history;
  - the forward simulation keeps fetching its look-back bars (dated inside the holdout) fresh into `data/forward/`. It scores no day before 2026-12-03, and no tuning loader reads that folder.

### [ ] [needs-user-call] How you clear a latched halt or permanent stop
- category: engineering
- context: `plan/13-safety-rails.md`, Open questions (ADR-0038).
- default taken: you delete the latch record's file on the PC, the same way `config/STOP` is cleared. The loop never runs this.

### [x] [needs-user-call] Paper orders are still off: switch them on from your PC
- category: tooling
- context: on 2026-12-06 you chose to switch paper orders on so fills start to build up (ADR-0037 needs at least 30). This cloud container's GitHub proxy refused the Actions-variables call (HTTP 403).
- default taken: nothing changed. On your PC, run `gh variable set PAPER_RUN_ACTIVE --body true` in the repo. Alpaca paper only; no real money.
- owner: done; `PAPER_RUN_ACTIVE` is `true` since 2026-12-06 (seen by oversight 2026-12-07).

### [ ] [needs-user-call] Drawdown limits: values live in code until you add the keys, and what clearing a halt does
- category: engineering
- context: `plan/13-safety-rails.md` chunks 13.6 and 13.7 (ADR-0038); `docs/specs/governor.md`, "Latches and drawdown limits".
- default taken:
  - the de-risk (15% below peak, back within 10%, factor 0.5) and halt (22%) numbers are defaults in `engine/governor.py`, overridden by the keys `derisk_drawdown_pct`, `derisk_resume_pct`, `halt_drawdown_pct`, `derisk_exposure_factor` if you add them to `config/limits.yaml` (the build lane may not edit that file);
  - the equity peak is kept as ledger notes, not in the head record (its shape is pinned by the ledger spec);
  - the governor cannot see the rule's own target, so the daily run halves the target weights and the governor caps a buy at 50% of the position cap while de-risked;
  - the drawdown is measured on the account equity the broker reports (the whole paper account), not the virtual $2,000 of ADR-0024, so it will rarely trip on paper until that is settled;
  - clearing a halt (deleting its file) does not reset the peak: if equity is still 22% below the old peak the halt sets again at the next run.

### [ ] [needs-user-call] The daily loop's scripts are not all on the unattended allow-list (17.1)
- category: tooling
- context: `tests/test_daily_loop_allowlist.py` reads `.claude/skills/daily-loop/SKILL.md` and `.claude/settings.json`. With `PY` as plain `python` every script is covered. On this PC `PY` is the `uv run` form, and none of `scripts/loop_scorecard.py`, `loop_decision.py`, `sim_gap.py`, `ai_decision.py`, `loop_idea.py`, `run_grid.py`, `run_backtest.py` is covered, so a scheduled run stops at the first one. Other commands the skill runs and the list lacks: `python -c` (step 6's candidates check), `gh pr create` and `git push origin idea/<date>` (step 11). The agent never edits `.claude/settings.json`.
- default taken: the uv test is an expected failure that names the gap. To close it, add to `permissions.allow`: `Bash(uv run --no-project --with-requirements requirements.txt python scripts/:*)`, `Bash(uv run --no-project --with-requirements requirements.txt python -c:*)`, `Bash(gh pr create:*)`, `Bash(git push origin idea/:*)`, and, since 17.6 names `git -C <pc> ...` in step 4, `Bash(git -C:*)`, then delete the `xfail` marker in the test.

### [ ] [needs-user-call] Trial registry: where it lives and what one line is (18.1)
- category: engineering
- context: `engine/trials.py`, `docs/specs/loop-log.md` "Trial registry" (ADR-0036).
- default taken:
  - the registry is `log/trials.jsonl` on `paper-config`, beside `log/decisions.jsonl`; the loop's `scripts/loop_decision.py --trials` adds the day's forward entries and every stored `results/` file before it logs, so check-in grids run on `main` are counted there too;
  - a forward test is one evaluation per rule and forward start, not one per day; each grid combination is one per experiment, each cost dial value its own line;
  - N, the count a decision line carries and the Deflated Sharpe uses, is every line (153 from the stored files alone); distinct and effective N are reported beside it.

### [ ] [needs-user-call] Long-history re-runs: cash at the T-bill rate, warmup, price-only benchmark (18.11)
- category: engineering
- context: `docs/experiments/0021-long-history-rerun-us-market.md`, `docs/experiments/0022-long-history-rerun-nasdaq100.md`; `engine/broker.py` and `engine/grid.py` (`cash_rate`), `data/long/sp500_price_daily.csv`.
- default taken:
  - cash earns the day's T-bill rate (`data/long/rf_daily.csv`) on the cash held overnight, credited before the open, no fee; off unless a spec names `cash_rate`;
  - interest is taxed with realised gains in the after-tax column;
  - warmup is one year: the windows start 1927-07-01 and 1987-01-02, a year after each file's first bar;
  - 0016's re-run is price only on both legs (S&P 500 price index from Yahoo ^GSPC, to 2015-12-31), since no free daily total-return Nasdaq-100 reaches 1986. Weekly 26 +vt15 passes only against this benchmark; against the total-return market it still fails on return;
  - the doubled-cost run stands in for the gap-cost sensitivity; no separate gap model was built;
  - both re-runs stay `shakedown`, as 0015 and 0016 were.

### [ ] [needs-user-call] QuantConnect ports start with $100,000, not $2,000 (06.2)
- category: engineering
- context: `docs/specs/quantconnect-crosscheck.md` "Cash and whole shares", `quantconnect/spy_buyhold.py`, `results/0023-qc-spy-buyhold.json`.
- default taken: QuantConnect buys US equities in whole shares; at $2,000 a whole-share SPY buy leaves up to about 8% idle and could move the yearly return by about a point, the whole gap limit. Both sides start with $100,000 (ours via `--capital 100000`); with $0 commission and costs in basis points our returns do not depend on the cash. The port keeps QuantConnect's 0.25% cash buffer and fills by market-on-open order at the next open, as our engine does.

### [ ] [needs-user-call] Options fill model: spot, fees, ledger shape and model version (05.3)
- category: engineering
- context: `docs/specs/options-fill.md`, `engine/options.py`, `engine/broker.py`, `config/options.yaml` (ADR-0040).
- default taken:
  - an option order fills at the model price on the underlying's open of the fill session (the bar an equity order fills at); equity marks use the underlying's current mark; volatility uses only closes dated before the session;
  - the SEC fee (a share of trade value on sells) is charged beside the per-contract ORF, OCC and CAT fees, because Alpaca passes it through; Alpaca's daily round-up to the cent is not modelled;
  - an option fill is a `fill` record with `asset_class: us_option` and `multiplier: 100` (price per share, qty in contracts); `engine.reconcile` multiplies by `multiplier`;
  - `COST_MODEL` stays 1 (equity and crypto fills are unchanged); option rules carry their own `engine.options.OPTION_MODEL = 1`.

### [ ] [needs-user-call] The option model's volatility input changes after the 2024 check (05.5)
- category: engineering
- context: `docs/experiments/0024-option-model-check-2024.md`, `results/option-model-check-2024.json`, ADR-0040 "What would change this".
- default taken: the model missed Alpaca's free option bars by more than the half spread (median +12.5%, calls +18.2%, 21% of days inside 6.3%), which ADR-0040 names as the trigger to change the model or its volatility input. A follow-up chunk raises the volatility input (a premium over realised volatility, fitted on the 2024 days and re-checked) rather than changing the pricing formula; option backtests are not evidence until the re-check passes.

### [x] [needs-user-call] The option model prices at 60 days plus 1.425 volatility points; A6 parked (05.6)
- category: engineering
- context: `docs/experiments/0025-option-vol-premium-2024.md`, `results/option-vol-premium-fit-2024.json`, `results/option-model-check-2024-volprem.json`, `config/options.yaml`, `engine/options.py` (`OPTION_MODEL` 2), ADR-0040 "What would change this".
- default taken:
  - the volatility window is 60 days (was 20) and the premium is plus 1.425 points, both fitted on the February-June 2024 expiries and chosen there; out of sample (July-November) calls miss by -6.65% and puts by -0.66% in the median, so A6 misses on calls by 0.35 points and 05.6 is parked with no close;
  - the fitted setting stays the default because it cuts the out-of-sample worst median from 35.5% (20 days, no premium) and 14.1% (60 days, no premium) to 6.65%, and its miss makes simulated call buys dearer than the market, not cheaper;
  - `--compare` now uses the T-bill rate by default: 0024 ran at rate 0, which is where its "calls +18%" came from;
  - which model change ADR-0040 calls for next (dividend, skew, another volatility source, or accepting the call miss) is the owner's call.
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.

### [ ] [needs-user-call] Spec 34 question 1: should stop and target fills be built into the daily simulator and the paper path? (34)
- category: engineering
- context: `docs/experiments/analysis-day-trader-skill-2026-12-08.md` section 3 (U2) and question C2; plan spec 34, Design ("How a daily-bar simulator fills a stop") and Open questions. No planned rule carries a stop; without this no rule with a stop can be scored.
- options: (a) build the simulator part now (34.1, 34.9, 34.2), the paper part (34.3) when a rule with a stop is first proposed; (b) all four now; (c) none until a rule with a stop is proposed.
- default taken: none; 34.1, 34.9, 34.2 and 34.3 are held. Favourite (a) (interview rules, rule 11): the simulator part (fills, a rule key for the stop, the forward simulation) is what lets a stop exit or stop sizing be scored at all, and the paper part has no user until a rule with a stop could be in force, at least 60 forward sessions after its first scoring. Confidence 55.

### [ ] [needs-user-call] Spec 34 question 2: should the paper path re-check an order's risk on a fresh price before it sends? (34)
- category: engineering
- context: analysis U4 and C2; ADR-0017, ADR-0013 (inside both: the check only tightens, D170); `.github/workflows/paper-run.yml:20` (the paper run sends after the close); plan spec 26 A57; plan spec 34.
- options: (a) build it now (34.4); (b) build it when the paper run sends during market hours, crypto is traded in paper, or a rule with a stop is in force; (c) do not build it.
- default taken: none; 34.4 is held. Favourite (b) (rule 11): after the close a stock's fresh price is about the close the governor already uses, so the check would catch almost nothing today. This departs from the analysis' C2, which queues U4 second. Confidence 55.

### [ ] [needs-user-call] Spec 34 question 3: should a rule with a stop be sized from the stop distance, and at what share of the risk limit? (34)
- category: money
- context: analysis U1 and C2; `CHARTER.md` s4 (risk per trade 0.5% of equity, a limit); ADR-0017, ADR-0029, `config/limits.yaml`; plan spec 29 D121; plan spec 34. On the $2,000 slice, 0.5% is $10 of planned loss a trade, and the governor refuses a stop order over it. For a stock outside the ETF list the 25% cap is $500 and sets the size for a stop nearer than 2%. For SPY and QQQ (exempt, cap 100%) the 0.5% limit sets the size for any stop farther than 0.5%: a full $2,000 buy with a 2% stop risks $40 and is refused.
- options, least to most risk: (a) no: rules keep target weights and the governor refuses a stop order over the limit; 34.5 is removed; a stop rule on SPY or QQQ at full weight trades only with a stop within 0.5%, so most are refused and cannot be judged on paper; (b) yes, at 0.25% ($5 a trade): a SPY buy with a 2% stop is $250, so the rule's return is scaled down beside SPY; 34.5 built after an ADR; (c) yes, at the full 0.5% ($10 a trade): a SPY or stock buy with a 2% stop is $500; every stop trade sits at the limit; 34.5 built after an ADR. A gap through the stop can lose more than the planned amount under (b) or (c).
- default taken: none; 34.5 is held. No favourite: it sets how much of your money each trade risks (interview rules, rule 12). A yes becomes an ADR.

### [ ] [needs-user-call] Spec 34 question 4: should the five daily screens be tried as candidate rules, and when? (34)
- category: engineering
- context: analysis U3 and C3; ADR-0036 (the bar's N is the registry's line count; each screen scored adds at least one line and raises the bar for every later rule); `engine/trials.py`; plan spec 21 (21.4 measures, changes nothing; it waits for spec 30's 30.1 to 30.4); plan spec 34, D171 and D172.
- options: (a) after 21.4 has reported; (b) now; (c) after your answer to spec 25's Q-bar; (d) do not try them. Under (a), (b) or (c): 5 rules and at least 5 registry lines (10 and at least 10 if run on both SPY and QQQ, which is not the default).
- default taken: none; 34.6 is held. Favourite (a) (rule 11, on timing; which screens and exits is Claude's under ADR-0036, paper only, never in force except past the bar): the analysis' favourite, confidence 60 there; 50 here, because spec 21 only measures and a screen is still judged by ADR-0036 as it stands.

### [ ] [needs-user-call] Spec 34 question 5: should each agent run record what it spent in a ledger? (34)
- category: engineering
- context: `docs/experiments/analysis-loop-tightening-2026-12-08.md` "Loop 2", "Gaps", row "Agent cost"; ADR-0009 ("What would change this": usage running over the allowance); plan spec 34, D173, D174. Recording only.
- options: (a) yes, with a probe first (34.7); (b) not now.
- default taken: none; 34.7 is held. Favourite (a) (rule 11): without a ledger nobody can see whether ADR-0009's budget holds. Confidence 65. The ledger records tokens as a floor, not a share of your allowance, which it cannot see.

### [ ] [needs-user-call] Spec 34 question 6: should the plan-audit pass `/iterate audit` run on a schedule, and if so where, how often, and under what allowance? (34)
- category: money
- context: your dialog of 2026-12-09, "Spend ledger and scheduled audits" ("schedule audit and critique passes"); `docs/experiments/analysis-loop-tightening-2026-12-08.md` "Gaps", row "The built detectors" (`/iterate audit` 0 passes); `skills/iterate.md`; ADR-0009; ADR-0020 point 5, ADR-0032, ADR-0033; `CHARTER.md` s2 and s3; plan spec 34. Its token cost is not known: no pass has been run or measured, and no figure on record is for this pass; 34.7 would measure the first. `/critique` is not scheduled: there is no live site. Related and separate: spec 25's question 15 ((b) is the sliced code audit with planted defects); it is not reworded and holds no chunk of spec 34.
- options, least to most spend: (a) no schedule, by hand when wanted; 34.8 is removed; (b) monthly on your PC inside a session, like `pr-review` (ADR-0033); (c) weekly on your PC; (d) on GitHub Actions, unattended, at a cadence you name: needs an ADR that supersedes ADR-0020 point 5 for audits (ADR-0032 covers building only; charter s2 says no unattended AI), and a workflow you merge.
- default taken: none; 34.8 is held. No favourite: it spends your AI allowance (interview rules, rule 12). A yes becomes an ADR that names where and how often the pass runs.

### [ ] [needs-user-call] D166, D167, D168, D169: how a daily-bar simulator and the paper path fill a stop (34)
- category: engineering
- context: plan spec 34, Design; `docs/specs/sim-broker.md`; `docs/specs/sim-gap.md`; `docs/ACCOUNT-FACTS.md:46,60`; plan spec 29 D120 (the same readings on 5-minute bars).
- default taken: exits armed from the session after the entry fill (what the after-close paper run can do); a gap through the stop fills at the open; a stop inside the bar at the stop; a target at the target even on a gap up; the stop first when one bar holds both (confidence 65). A rule declares `stop_pct` and `target_pct`, fixed as prices at the signal close, and after an exit the symbol stays out until the rule's weight resets (confidence 55). A stop fill pays today's sell costs with no new number; the doubled-cost run gates fragility (confidence 50). The paper run sends the pair as one resting exit that cancels the other, after a probe of Alpaca's fractional, time-in-force and OCO rules that this plot did not make; without OCO it stops and asks (confidence 50).

### [ ] [needs-user-call] D170: the fresh-price re-check only tightens, so it stays inside ADR-0017 and ADR-0013 (34)
- category: engineering
- context: ADR-0017 ("measured to the trade's planned exit"); ADR-0013; `engine/governor.py:248-255`; plan spec 26 A57; plan spec 34.
- default taken: an order is sent only if it passes at the price it was sized on and at a fresh price, the latest trade from Alpaca's market data dated in the signal session or later; with no such price an opening order is refused and a reducing sell is sent; the simulator is unchanged. No new ADR. Confidence 70 on the ADRs, 50 on the price source.

### [ ] [needs-user-call] D171, D172: the screens run on the leader's symbol, each with its own entry and exit (34)
- category: engineering
- context: analysis U3 (the pack gives no exit) and its scope question S3 (a wide list is yours); `engine/generator.py` (`regime_signals`, the cap of 3 a day); plan spec 19; plan spec 34.
- default taken: the five screens as strategy types on closes only, proposed by the generator on the leader's symbol (SPY or QQQ), so 5 rules and at least 5 registry lines (confidence 60). Each has its own entry and exit, written in spec 34 and fixed before the first scoring: 20-day breakout out on a close below the 20-day average or 20 sessions; flag out on a close below the flag's low or 10 sessions; close back above the 20-day average out on a later close below it or 10 sessions; RSI under 30 and RSI bounce out on RSI above 50 or 10 sessions (confidence 35).

### [ ] [needs-user-call] D173, D174, D175: where the ledger reads and writes, and the order of spec 34 (34)
- category: engineering
- context: plan spec 34, Design and Contracts; `plan/pending/README.md` (two branches never write the same file).
- default taken: token counts from the session's own transcript, numbers only, after a probe that stops if none are found; a record is a floor, not a total (confidence 50); one new file per run under `log/spend/` on build and plot branches, and `log/spend.jsonl` only on `paper-config` (confidence 60); U2, then U4, then U1, then U3, then the ledger and the scheduled pass, all held (confidence 65).

### [ ] [needs-user-call] Spec 33 question 1: does a rerun of a registered rule on a new cash basis count as an attempt? (33)
- category: product
- context: `docs/experiments/analysis-loop-tightening-2026-12-08.md` question 4 ("Do the cash-rate reruns in this file count toward the attempt count?", never asked; 0021 calls such side readings "Views (not attempts)", which is evidence for option (a)); experiment 0021 (counted, 154 to 155); `engine/trials.py` (`counts`: N is every line; `results/grid-NNNN.json` files feed it) and ADR-0036 limb 4; spec 23's open question on cash-on reruns is the same question (edited below to hold option (a) as its interim default) and spec 22's reference rows default to not counted; plan spec 33, Open questions.
- options: (a) not counted, reruns kept as analysis files outside the registry; (b) counted only when a rule is chosen, changed or kept because of the rerun; (c) counted, each rerun combination a numbered experiment (at most 9, so N rises by at most 9). (d) Not sure yet.
- default taken: none. Chunks 33.4 and 33.5 are held. Hard to reverse, so rule 13 applies: ask the owner's first instinct in plain chat before the options. The plot gives no favourite. Knob? No, a counting rule.

### [ ] [needs-user-call] Spec 33 question 2: how should a tuning-window grid start, given SPY is invested from day one? (33)
- category: product
- context: `CHARTER.md` s5 stage 1 ("all available history"); the ETF files in `data/verified/` start on 2016-01-04, the window's first day, so the grid's warmup (18.11) has nothing to read; experiment 0021 measured the start alone on the long history only (0.1 points in the gap); plan spec 33, Open questions.
- options: (a) fetch bars before 2016-01-04 from a free source (not confirmed to exist); (b) start new grids on the first session of 2017 (a shorter scored window, numbers not comparable with registered ones); (c) leave the start and label every tuning-window verdict. (d) Not sure yet.
- default taken: none. 33.4 and 33.5 are held. It defines what stage 1 scores, which is your charter (s5). Hard to reverse, so rule 13 applies: ask the owner's first instinct in plain chat before the options. The plot gives no favourite. Knob? No.

### [ ] [needs-user-call] D158, D159: tag the cause of each paper gap now, with the fields chosen (33)
- category: engineering
- context: candidate "Paper sizing" (score 3.5, "waits until paper fills exist"); `docs/specs/sim-gap.md`; `docs/specs/alpaca-adapter.md` "Fills of a dollar buy"; ADR-0037; plan spec 33 chunk 33.1. There are 0 paper fills today.
- default taken: build the tags now, overriding the candidate's own note that it waits until paper fills exist, on ledgers the adapter's own fake client writes; fields `order_qty`, `filled_qty_total`, `qty_gap`, `causes` (`notional`, `partial`) on each row and `cause_counts` on the report; schema stays 1; nothing is priced differently. Confidence 70 (the choice) and 65 (the fields). To change it: make 33.1 wait for the first real fills, or rename the fields.

### [ ] [needs-user-call] D160, D161, D162: how the sell-side SEC and TAF fees enter the simulator (33)
- category: engineering
- context: candidate "Costs left out" (score 4.5; about 0.3 bps a sell, 5 to 7 bps a year, no verdict flips; not checked by the plot); spec 14 (14.3 and 14.4 own the cost model, closed; its decision that `config/costs.yaml` is not edited was for its own chunks); the `crypto:` section of `config/costs.yaml` (ADR-0010; its comment cites ADR-0023 D10 for the cadence), ADR-0040; `plan/README.md` ("measured costs" are the owner's); plan spec 33 chunks 33.2 and 33.3.
- default taken: an optional `sell_fees` section in `config/costs.yaml` (confidence 65), one current rate over all history with a note on the older ones (70), `us_equity` sells only (80). No rate is written by the plot: the builder reads Alpaca, SEC and FINRA pages and records URL and date in `docs/ACCOUNT-FACTS.md`. The doubled-cost run doubles `sell_fees` like every other cost (ADR-0036 limb 6, read literally; not a decision). `COST_MODEL` becomes 2 (spec 34's 34.1, held, raises it again after 33.3); stored results are not rewritten and no registered grid is rerun. Doubt: if you read "measured costs" as covering any edit to `config/costs.yaml`, say so and 33.2 and 33.3 go on the Held lane or move to a new file.

### [ ] [needs-user-call] `plan/README.md` line 39 cites `CHARTER.md` s9 for "measured costs", and s9 lists no costs (33)
- category: product
- context: `plan/README.md` lines 38-40 ("Not in this queue, and only by the owner's ADR: the live adapter, measured costs, shorting (`CHARTER.md` s9, `docs/QUESTIONS.md`)"); `CHARTER.md` s9 lists no costs and `docs/QUESTIONS.md` has no cost entry; the same phrase is in spec 14 and `docs/specs/sim-broker.md`; plan spec 33 chunks 33.2 and 33.3.
- default taken: a regulator's published rate (SEC fee, TAF) is a sourced fact like `commission_usd` in `config/costs.yaml` ("sourced", `docs/ACCOUNT-FACTS.md`), not a measured cost (measured spread and slippage), so 33.2 and 33.3 are not held. Confidence 70. The plot does not edit `plan/README.md`. Ask: should the line's citation of `CHARTER.md` s9 be corrected, and does "measured costs" cover a sourced rate?

### [ ] [needs-user-call] D163, D164, D165: one rerun round, at most 9 rows, no Asap chunk (33)
- category: engineering
- context: plan spec 33 chunk 33.5; `config/candidates.yaml` and `config/paper_rules.yaml` (read only); spec 23's 23.4 runs the rule in force twice, once with `cash_rate` on and once with the idle share in BIL.
- default taken: when released, one round carries the cash basis, the start and cost model 2 together, with each change's effect alone shown as a view (confidence 75); the rule in force and each paper candidate with a registered tuning-window row, one combination each (55); 33.1 to 33.3 in table order, 33.4 and 33.5 held, no Asap chunk (85). Reruns add to the attempt count and N as question 1 says.

### [ ] [needs-user-call] D152: spec 32 has no cap on the number of tests; its measure is a closed list of 116 rows (32)
- category: engineering
- context: audit file, section "MU, full run"; plan spec 26 (26.22, A51: at most 20, MU-A to MU-O), spec 28 (A15: at most 24, MU-P to MU-Z), spec 32 (Design, A6).
- default taken: every row of five tables (116 severity 3 survivors on 89 lines) is killed by a test or recorded as equivalent with a reason; the size guard is the suite's time (at most 20 seconds added in all, measured per pull request), and one table-driven test may kill several rows of a line. Reason: a count below 89 would force rows out, a count above gives no guard; closure is checked by the rerun in 32.8. Confidence 65. To change it: give a test count and set it in A6; 32.8 counts the tests.

### [ ] [needs-user-call] D153, D154: which survivors spec 32 takes and what each chunk waits on (32)
- category: engineering
- context: `docs/experiments/analysis-engine-audit-2026-12-08/proofs/mu/` (`classify_full.tsv` 502 rows, `classify.py` the sample's 202, `verify_high.tsv`); plan spec 32, "How the rows were counted" and Conflicts and ordering; specs 22, 24, 25, 26.
- default taken: the 116 include the sample's 48 rows as well as the 68 of `classify_full.tsv`; the 66 severity 3 to 5 rows on a line a row of MU-A to MU-Z names are left to 26.22 and spec 28 (excluded by file and line), and one severity 4 row is dropped because the second reader showed a test catches it. A pin chunk needs another only where that chunk rewrites the quoted code (32.1 needs 24.13; 32.2 needs 24.16, 24.22, 24.25; 32.3 needs 22.2, 26.23; 32.4 needs 24.15, 24.18, 24.19, 24.26, 26.11, 33.3; 32.5 needs 25.25, 26.4); elsewhere the later chunk rebases. The run of 32.6 waits on nothing and is made on the 11 modules as they stand; a survivor on a line an open chunk rewrites is recorded as \"rewritten by NN.M\" in 32.7, which needs the chunks that rewrite a module of the batch (24.1, 24.3, 24.11, 24.12, 24.14, 24.21, 24.26, 24.27, 24.28, 26.1, 26.7, 26.8, 26.13, 26.19, 27.2, 27.3, 27.10, 31.2, 31.6, 33.1; the held 25.11 and 33.4 are never needs). D153 80 (changes if a MU test is shown not to kill a mutant on its own line: 32.8 lists any); D154 70 (changes if you want the pins now: drop the needs and accept the rebase). No code, no limit and no config changes; no row is a defect, so nothing is held.

### [ ] [needs-user-call] D155, D156: the mutation run on modules never mutated (32)
- category: engineering
- context: audit file, "Not checked" (modules outside the 20); plan spec 32 chunks 32.6 and 32.7; the harness is `proofs/mu/mutator.py`.
- default taken: the run covers 11 of the 34 unmutated modules (`engine/data.py`, `fetch.py`, `options.py`, `generator.py`, `loop_log.py`, `regime.py`, `sim_gap.py`, `reconcile.py`, `envkeys.py`, `scripts/build_dashboard.py`, `scripts/loop_generate.py`); the other 23 are "Later" (network tools, the sealed-file script, modules that specs 24 and 27 rewrite). It runs on a copy with no `data/` directory, no network and no key, so it reads no price data after 2024-12-02; it is recorded in a folder of its own and the stored harness is not edited. D155 60 (changes if you want every module in one run: a longer run, same command); D156 85.

### [ ] [needs-user-call] D157: no Asap and no Held chunk in spec 32 (32)
- category: engineering
- context: plan spec 32, Design; `plan/README.md` lanes.
- default taken: 32.1 to 32.5 are independent pins, each after the spec 24, 22, 25 and 26 chunks it names; 32.6 then 32.7 for the new modules; 32.8 last, after 26.22 and 28.8. Every chunk is M. Confidence 85; changes if you want a pin chunk first: drop its needs.

### [ ] [needs-user-call] D140: no Asap and no Held chunk in spec 31; `--now` goes first in the spec (31)
- category: engineering
- context: plan spec 31; audit row S6-A (tier 1) and your answer of 2026-12-09 to spec 24's question 5 ("Remove it (Recommended)"), which is built as 31.1.
- default taken: 31.1 (remove `--now`) is first in the spec, then the reconcile caller (31.2), the two alarms (31.3, 31.4) and the learning log (31.5 to 31.7). No Asap line: the audit's re-test reaches S6-A only by breaking the skill's written rule, and spec 24's pending file already edits the Asap line. 31.1 is S and needs nothing; you may move it to the Asap lane. Confidence 70. 31.3 and 31.4 edit workflow files, which are yours to merge; they are not held.

### [ ] [needs-user-call] D141, D142, D143, D144: how the paper run checks itself against the broker (31)
- category: engineering
- context: audit rows S5-D and TW-4; plan spec 31, chunk 31.2 (needs 24.21 and 27.10); `docs/specs/reconcile.md`; ADR-0013, ADR-0037, ADR-0024.
- default taken: the paper run calls `reconcile` after `refresh_pending` and before it sizes orders, on dry and submit runs once a starting-cash note exists; a mismatch is a ledger record that the existing alert job turns into an issue, never a stop (75). The first submit run writes the $2,000 starting-cash note when the ledger has no note and no fill (80). Cash tolerance $1.00, quantity tolerance as `reconcile` has it (60). The daily page shows two counts, each beside the 30 of ADR-0037: the ledger's `fill` records of `alpaca_paper` (the rows `sim_gap` prices) and the distinct orders; which one the stage 3 gate reads is your question 1 below, with no default (80 that showing both is right). Spec 24 and spec 26 keep "Later" lines for a reconcile caller; this plot's pending file rewrites them to point at 31.2. A dry run's `reconcile` record is a report, not a safety note, so 25.24's read-only rule does not stop it. Whether a mismatch should block the next order is yours and is not built.

### [ ] [needs-user-call] D145, D146, D147: failure and missed-run alarms for the scheduled runs (31)
- category: engineering
- context: the analysis of 2026-12-08, Loop 1 "Repeat" and Loop 2; `docs/specs/daily-run.md` "Not covered"; plan spec 31, chunks 31.3 and 31.4; chunks 25.20 and 25.23 cover the paper run.
- default taken: one added job `alert` in `.github/workflows/daily-sim.yml` for a failed or cancelled run, and one added job `watch` in `.github/workflows/heartbeat.yml` for a day without a `daily-sim` result or a PC loop decision. No new workflow file: `tests/test_cloud_loop_workflows.py` allows only the loop's three beyond the five existing (80). An issue opens when the newest record is older than 4 days, not at exactly 4; the title carries no day count, so one issue is commented on each run (65). With the heartbeat at 14:17 UTC on weekdays, a run missed on a Tuesday after a Monday record is noticed the next Monday, about 6 days later at worst. The `alert` job is written between `sim` and `persist` in `daily-sim.yml`, so the test's hash of the `persist` slice does not change. `verify-data.yml` is manual only, so it gets no alarm (75). Both workflow edits are yours to merge; GitHub Actions and issues only, no new secret.

### [ ] [needs-user-call] Question 1: which count does the stage 3 gate read: fill records, distinct orders, or both? (31)
- category: product
- context: `CHARTER.md` s5 stage 3; ADR-0037 point 1 ("at least 30 paper fills"); plan spec 31, D144 and chunk 31.2. A partial fill of an order is its own `fill` record, so 30 fill records can be fewer than 30 orders. Spec 31 builds the page line; spec 33's text defers this question to spec 31.
- options: (a) fill records of broker `alpaca_paper`, each partial fill counted; (b) distinct orders with at least one such fill; (c) both must reach 30.
- default taken: none. No favourite: it sets how much paper evidence stands before real money (rule 12). 31.2 shows both counts beside the 30 and gates nothing, so it waits for no answer.

### [ ] [needs-user-call] D148, D149, D150, D151: what the loop keeps to learn from (31)
- category: engineering
- context: the analysis of 2026-12-08, Loop 1 "Learn"; plan spec 31, chunks 31.5 to 31.7; spec 26's 26.12 and 26.26; ADR-0030, ADR-0036.
- default taken: one digest line a day in `log/scorecard.jsonl`, the scorecard's own numbers copied (70). An optional prediction on any decision line (`claim`, `horizon_sessions`, `confidence`), checked later with the scorecard's own return rule; it gates nothing (60). Limb values are not copied onto `kept` lines: 26.12 already writes them for every rule to `log/bar-watch.jsonl` (75). 26.26's weekly readback gains the prediction check, a post-mortem by regime tag and the digest's trend, with no new script (70). No rule, limit or bar threshold changes and no attempt is added.

### [ ] [needs-user-call] Spec 30 corrects spec 21's paired test before it is built (rows SIM2-A to SIM2-G); nothing is held and the bar does not move (21, 30)
- category: product
- context: `docs/experiments/analysis-engine-audit-2026-12-08.md` section SIM2 and its proofs under `proofs/sim-paired/`; plan spec 21 (not built: no chunk closed); plan spec 30, "What changes in spec 21" and "Finding to chunk".
- default taken: ten passages of spec 21 are rewritten at settle (decision 4, the bootstrap sentence and the paragraph that picks the default, the paths line, the known-edge bullet, the horizons and peeking bullets, the contract with the statistic's exact form, A1, A4, two open questions' wording), 21.3's sub-bullet says what it builds and what spec 30 adds, and 21.4 waits for 30.2 to 30.4. Four chunks in spec 30 (three M, one L). No rule is tried, the attempt count does not move, and `scripts/loop_decision.py` and `engine/overfit.py` stay as they are. `requirements.txt` gains `numpy`, already installed by `pandas>=2`. No new ADR.

### [ ] [needs-user-call] If Q-bar is answered with option (d): which `m`, which look design and whether a lead floor (spec 30, Open questions) (21, 25, 30)
- category: product
- context: plan spec 25, Q-bar, option (d) "Replace limb 4, by a new ADR, with a paired test once 21.4 reports"; plan spec 30, Open questions; audit rows SIM2-A, SIM2-B, SIM2-D. Q-bar's text names none of the three choices, and this plot does not change it.
- default taken: not asked now; no chunk waits. They are three further choices, asked only if the owner picks Q-bar's option (d), each with no favourite (interview rules, rule 12): which `m` a real limb passes, which look design it uses, and whether it has a lead floor and how large. 21.4 reports each as a reading (`m` of 1, K, 39 and 168; with and without the look boundary; d of 0 and 0.2).

### [ ] [needs-user-call] D129, D130, D131, D132, D133: the look boundary and how it is computed, the m readings, the absolute false-pass check and the scaled difference on the same boundary (21, 30)
- category: engineering
- context: audit rows SIM2-A, SIM2-B, SIM2-C; BD Tables 1 and 3 (B2's size and cost), BD-L; `proofs/sim-paired/variants.py` (`obf_bounds`); `requirements.txt`; plan spec 30, Design. SIM2-B and SIM2-C are rule 11 for what the measurement reports and rule 12 for what a real limb would use.
- default taken: the test is reported uncorrected and with a Lan-DeMets O'Brien-Fleming-type spending boundary over the daily looks from session 60 to H, on a clock from the forward start that a change of incumbent does not restart (confidence 70; the clock 65); the boundary is computed in a new `engine/paired_bounds.py` with numpy (already installed; named in `requirements.txt`), on the audit's grid with a smooth crossing chance, while `engine/paired.py` stays standard library only (confidence 75); `m` has no default and is reported at 1, K (7), 39 and 168 (confidence 80); the default statistic must hold at most 0.075 (1.5 times 0.05, Bradley 1978) at `m` = K with the boundary on both recipes at every horizon, read on the point estimate of 4,000 no-edge paths, Memmel then the scaled difference, else none, and 0.075 is a tolerance, not a claim of ADR-0036's rate; the comparison with today's bar decides nothing (confidence 70); the scaled difference's t is converted to z by `t_to_z` and read against the same boundary (confidence 75).

### [ ] [needs-user-call] D134, D135: copies the test cannot judge, and a lead floor as a reading (21, 30)
- category: engineering
- context: audit rows SIM2-D and SIM2-G (`proofs/sim-paired/degenerate.json`, `check.json`); BD-B, BD Tables 3, 5 and 11; plan spec 30, Design and Contracts.
- default taken: `paired_test` returns `None` when Memmel's undivided variance V is at or below 1e-12 (an exact or scaled copy; the proofs' cases are 1e-14 or less; confidence 85). It takes `min_lead_ann` (default 0) with the null shifted to "lead of d or less", and the measurement reports d of 0 and 0.2 (the form: confidence 65; BD's caveat that it fails at lag 21 is stated). Whether a real limb has a floor and its size is yours, asked only under Q-bar (d); no favourite.

### [ ] [needs-user-call] D136, D137, D138, D139: power readings, autocorrelation, the bootstrap check and where the fixes live (21, 30)
- category: engineering
- context: audit rows SIM2-E and SIM2-F; BD-C, BD Table 4, the BD floor ("A's form"); plan spec 30, Design; `plan/pending/README.md` (Add versus Edit).
- default taken: a lead sweep of 0.25 to 3.0, H of 504 added, the smallest lead with 80% power by linear interpolation beside the one-look floor by BD's A's form, and a worse-rule ratio (confidence 70); no variance correction (Newey-West did not repair it in the BD runs); autocorrelation of SPY and QQQ on the tuning window and of the rule differences on block-shuffled paths, plus an AR(1) 0.1 cell on the asset returns outside the check, with the stated cost that the default would probably fail if the measured lag-1 is near 0.1 (confidence 65); the bootstrap check built by 30.4: 200 paths, 500 circular-block resamples, looks every 20 sessions, a bootstrap standard error read against the same boundary at `m` = K, block length the larger of the two series' Politis-White lengths, between 1 and n/3; it decides nothing (confidence 55); spec 30 owns the new chunks and spec 21's text is corrected by Edit, because an Add cannot rewrite A1, the contract or the default paragraph (confidence 75).

### [x] [needs-user-call] ADR-0047: accept the intraday opening-range test on past data, on your eleven terms of 2026-12-08? (29)
- category: product
- context: `docs/adr/0047-intraday-orb-test-on-past-data.md`; `docs/experiments/intraday-orb-test-2026-12-08.md` (fixed before any data is seen); plan spec 29; `docs/experiments/analysis-day-trader-skill-2026-12-08.md` section 4. ADR-0028 is not edited.
- default taken: none. Every chunk of spec 29 was held until you accepted ADR-0047. The ADR holds your answers of 2026-12-08 as terms 7 to 11, and says that the SIP feed is not certain: the intake's first step is a probe, and if it is refused the run waits for you.
- owner: accepted on 2026-12-08 ("I accept the ADR"). ADR-0047 is Accepted; no chunk of spec 29 is held.

### [x] [needs-user-call] Spec 29 questions 1, 2, 3 and 5 and the count correction: your answers of 2026-12-08, taken as written (29)
- category: money
- context: plan spec 29, Open questions; ADR-0047 terms 7 to 11; the experiment entry. No favourite was given on the questions about your money, risk or charter (interview rules, rule 12); one was offered on the count correction.
- default taken: your answers are built as given. Question 1, the virtual account: "$2,000". Question 2, the risk per trade: "Do both in sim and add a knob" (0.25% and 0.5%); the pass mark is read at 0.5% ("Read at 0.5%"); the 0.25% run is reported beside it and is not an attempt, so the attempt count stays 6. Question 3, the old cap of 3 day trades in 5 business days: "Keep no cap". Question 5, the feed: "Free full-market history", Alpaca's free SIP bars older than 15 minutes, for this test only. The count correction (a Deflated Sharpe of at least 0.95, N = 6): "Part of the pass mark".
- note: on $2,000 the 25% position cap is $500 a stock, so the two risk settings often give the same trades (confidence 70). Alpaca's own pages disagree on whether a free account is served SIP (confidence 70 that it is): the intake's first step is a probe; if it is refused, nothing is fetched on IEX by itself, and the run waits for you, with a new row here.
- owner: answered on 2026-12-08 in two question dialogs.

### [ ] [needs-user-call] Spec 29 question 4: can a pass of the intraday test count as charter stage 1 for a later real-money choice? (29)
- category: product
- context: `CHARTER.md` s5 stage 1 does not say whether a day-trading replay is that stage; ADR-0047 writes the default reading as "no, a later ADR must say so"; plan spec 29, Open questions.
- options: (a) no, a later ADR decides what a pass is worth; (b) yes, a pass is stage 1, like a daily rule's backtest.
- default taken: the default reading (a) until you answer. No favourite: it is your charter (interview rules, rule 12). It holds no chunk.

### [ ] [needs-user-call] D117: the intraday universe and the survivorship bias it keeps (29)
- category: engineering
- context: no dated list of listed stocks exists in the repo or in free data (`research/raw/29-historical-price-data.md`; `docs/specs/data-clock-gate.md:27`); plan spec 29, Design; the experiment entry, "The universe, and its bias".
- default taken: Alpaca's asset list, active and inactive, `us_equity`, NYSE, NASDAQ or AMEX, plain tickers, drawn once and frozen. The bias left (delisted names Alpaca does not hold) most likely pushes the result up; its size is not known. Confidence 45. Chunk 29.3 checks five delisted names and records the answer.

### [ ] [needs-user-call] D114, D115, D116: the six versions and the morning scan (29)
- category: engineering
- context: plan spec 29, Design; the experiment entry, "The grid" and "The morning scan".
- default taken: range 5, 15 or 30 minutes x target 1R or 2R, stop at the range midpoint (confidence 60); stage 1 on daily bars ($5, $1,000,000 dollar volume on SIP bars, a light floor there, the 20 largest gaps up), stage 2 at 09:35 on the rank sum of gap and relative volume, top 3 (confidence 50); a stock trades only with all its range bars; no end-of-day filter (confidence 50).

### [ ] [needs-user-call] D119 and D120: intraday costs and fills (29)
- category: engineering
- context: `config/costs.yaml` was measured on SPY quotes only; plan spec 29, Design; the experiment entry, "Fills and costs".
- default taken: each fill pays the larger of `costs.yaml` and 10 bps half spread plus 5 bps slippage (`config/intraday_costs.yaml`, ASSUMPTION), gated at 1x and 2x (confidence 40); entry at the next bar's open, the stop first in a shared bar, a gap through the stop fills at the open, flat at 15:55 (confidence 75).

### [ ] [needs-user-call] D121, D122: how a trade is sized and how cash is read (29)
- category: engineering
- context: ADR-0047 terms 7 and 8 (your $2,000 and your risk dial); plan spec 29, Design.
- default taken: whole shares from the stop, on $2,000, at 0.5% or 0.25% of equity, cut to the $500 position cap and to cash, through the governor with `config/limits.yaml` unchanged (confidence 60); cash at zero in the gated run, T-bill beside (confidence 60). The Deflated Sharpe bar is your answer (ADR-0047 term 11), so it is not a row here.

### [ ] [needs-user-call] D123: what the intake does if a free account is refused SIP bars (29)
- category: engineering
- context: Alpaca's own pages disagree (read 2026-12-08): `https://docs.alpaca.markets/us/docs/about-market-data-api` lists "Historical data limitation: latest 15 minutes" for the free plan and "real time IEX or 15 mins delayed SIP"; `https://docs.alpaca.markets/us/docs/historical-stock-data-1` says of IEX "This is the only feed that can be used without a subscription"; plan spec 29, 29.1; ADR-0047 term 10.
- default taken: the intake asks for `feed=sip` and starts with one small probe request dated before 2024-12-03. If it is refused, the intake stops with a clear message, fetches nothing on IEX by itself, and the run waits for you (a new row here). No fallback is assumed, because your answer was conditional on the account being entitled. Confidence 70 that a free account is served SIP.

### [ ] [needs-user-call] D124, D125, D126, D127, D118, D128: where the intraday work lives and runs (29)
- category: engineering
- context: ADR-0047 ("kept apart from the daily work"); plan spec 29, Design and Contracts.
- default taken: attempts in `results/intraday/attempts.jsonl`, refused by the daily registry (75); bars in `data/intraday/`, out of git (70); one command on your machine, no workflow (65); XNYS from `exchange_calendars` (75); split-adjusted bars (70); entry id I-0001 on its own list (70).

### [ ] [needs-user-call] D110: spec 26's "at most 20" survivor tests keeps to MU-A to MU-O; spec 28 has its own cap of 24 (26, 28)
- category: engineering
- context: audit file, section "MU, full run" (rows MU-P to MU-Z; "Whether to raise the cap or add a chunk is an engineering choice for a later plot"); plan spec 26 chunk 26.22 and A51; plan spec 28, Design.
- default taken: A51 is reworded to "MU-A to MU-O". Spec 28's 11 rows are outside that count and have at most 24 new tests of their own (about 20 are planned). Reason: the 20 was set from a sample for the 15 rows of the sample; a shared 20 leaves the six tier 2 rows of spec 28 no room. The cap is a size guard, not a target. Confidence 70. To change it: raise or lower the number in spec 28's A15, or fold the rows back into 26.22.

### [ ] [needs-user-call] D111, D112, D113: how spec 28 is ordered, grouped and what its order-cap test uses (28)
- category: engineering
- context: audit rows MU-P to MU-Z; plan spec 28 (all 11 rows are missing tests, the code is right in each); `config/limits.yaml` is not read by a new test and not changed.
- default taken: no Asap chunk and none held; tier 2 chunks 28.1 to 28.4 first, then 28.5 to 28.7, then the rerun 28.8. MU-V's test sets `max_order_pct` to 5 inside the test; the dial's value is the owner's (ADR-0027) and spec 28 proposes none. MU-S (the daily loss figure) is only pinned: the code matches `docs/specs/governor.md`, `docs/specs/alpaca-adapter.md` and ADR-0038, so nothing is held. If a test is red on today's code, the chunk parks and asks you.

### [ ] [needs-user-call] Spec 27 covers the audit's third pass: the 17 U rows and BD-J; the bar is measured, not changed (27)
- category: product
- context: `docs/experiments/analysis-engine-audit-2026-12-08.md` sections U and BD; plan spec 27, "Finding to chunk"; the same scope rule as specs 24 to 26 (`new` and `known in part` are chunks). No row is tier 1.
- default taken: 13 chunks, every one S or M except 27.1 (L), each proving its row with a failing test first. Not chunked: U3-A (spec 20's 20.2 and its A3 close it) and the 11 tier 3 BD rows (designs not built; evidence for Q-bar). BD-J gets a measuring chunk (27.1); any change to the bar after a first change stays with Q-bar and question 11 (spec 25). No new owner question and no new ADR.

### [ ] [needs-user-call] D94: no Asap and no Held chunk in spec 27 (27)
- category: engineering
- context: plan spec 27, Design; `plan/README.md` lanes.
- default taken: the tier 2 chunks first in table order (27.1 to 27.6), then tier 3, then tier 4. Confidence 80; changes if you want 27.4 (the pull-request hold) first: move it to Asap.

### [ ] [needs-user-call] D95: how the bar is simulated past its first change (27)
- category: engineering
- context: audit row BD-J; plan spec 27 chunk 27.1; spec 25 chunks 25.4 and 25.5.
- default taken: 25.4's harness gets a process mode; at most one change a session, to the passing challenger with the largest limb 4 value; the replaced rule rejoins; limb 5 against the day-one shadow as coded; N fixed or growing. Readings, not rules; bounds describe today's rates and are not targets. Confidence 75; changes if the daily-loop skill picks among passing challengers another way (the builder checks `.claude/skills/daily-loop/SKILL.md` first).

### [ ] [needs-user-call] D96, D97, D98: the generator's inputs (27)
- category: engineering
- context: audit rows U4-A, U4-B, U4-C, U4-D; plan spec 27 chunks 27.2 and 27.3; `scripts/loop_generate.py`, `engine/generator.py`.
- default taken: every proposal of a run is scored on one common window (N may grow, never shrinks; with today's default files a mixed run is scored 1990-01-02 to 2015-12-31, the SPY file's end, so QQQ rules lose 2016 to 2024); the window must hold at least `PERIODS` (252) sessions, a builder default; `--trials` is required and no output file may be an input. D96 60 (changes if you want each symbol scored on its own history and ranked separately, or the defaults pointed at `data/verified/spy_daily.csv` and `qqq_daily.csv`); D97 65 (changes if you name another floor; a rule with a long look-back sits in cash at the start of the window, which the floor does not add); D98 90 (changes if a caller runs the generator without a registry on purpose).

### [ ] [needs-user-call] D99, D100, D101: the pull-request hold (27)
- category: engineering
- context: audit rows U5-D, U5-E, U5-F; ADR-0033 point 3; plan spec 27 chunks 27.4 and 27.5; question 7 (spec 25) is a separate question about which files are held.
- default taken: the chunk section ends at the first line that is not a chunk line (open or ticked), a sub-bullet, the Measure line or blank, so any text after it is held; the old text is read at the merge base of `compare/<base.ref>...<head>`; the head is read again after the files and texts, and a moved head holds. Only stricter, never looser. 27.5 also edits `.claude/skills/pr-review/SKILL.md` step 5, a skill line the owner merges. D99 75 (changes if a real chunk list holds a line this reads as outside; it then holds, never passes); D100 70 (changes if `base.sha` is shown to be always the merge base; the compare call is then redundant); D101 85 (changes if one request can pin the head).

### [ ] [needs-user-call] D103, D104, D105, D107: what the loop's files refuse (27)
- category: engineering
- context: audit rows U5-A, U5-B, U5-C, U3-C; plan spec 27 chunks 27.7, 27.8 and 27.10.
- default taken: the archive is written whole through a rename; a rule already archived is not archived again; an empty incoming ledger over a stored one is refused; a NaN from the broker is a difference, never a match. D103 90 (changes if the archive grows too large to rewrite each day); D104 80 (changes if a meta key in `generated.yaml` is ever meant to be there); D105 85 (changes if a normal paper run can write an empty ledger); D107 90 (changes if the broker API sends NaN for a normal "none").

### [ ] [needs-user-call] D102, D108, D109, D106: the simulator's edges (27)
- category: engineering
- context: audit rows U2-B, U2-A, U1-A, U3-B; plan spec 27 chunks 27.6, 27.11, 27.12 and 27.9.
- default taken: the option fetch starts 61 closes before the first window (no fetch, no refit, no config value moves); one option contract is one position in every spelling; `run_multi` refuses feeds on two clocks; a crypto entry reports its all-days drawdown beside `max_drawdown`, which the bar still reads. D102 80 (changes if the free plan's IEX history does not reach that far back); D108 85 (changes if Alpaca reports option positions in the padded form); D109 80 (changes if a mixed stock and crypto run needs feeds on two clocks); D106 75 (which figure a bar reads for a crypto rule is for stage 3 of spec 20).

### [ ] [needs-user-call] Question 6: is the paper $2,000 a fixed size or a stake that compounds? Answer with ADR-0046, before 24.8 (25)
- category: money
- context: audit row P4-A; ADR-0024 ("caps buying power at $2,000"); ADR-0046 (Proposed, spec 24); spec 24's open question "Order sizing on the slice" is the same question, printed once in plan spec 25, Open questions. After 24.8 a slice that lost money and still sizes at $2,000 has full buys refused.
- options, from least to most money at work: (a) capped: the lower of the slice's equity and $2,000; (b) fixed $2,000 each day, as today, and the simulator gets a fixed-dollar mode; (c) a starting stake: sizing follows the slice's equity; (d) reset or close out the paper account so it holds only $2,000.
- default taken: none. No favourite: this is about your own money (interview rules, rule 12). Chunk 25.3 pins today's sizing and measures the drift between (b) and (c); 25.11 and spec 24's 24.8 are held on it.

### [ ] [needs-user-call] Question 7: should a pull request that changes the charter, limits, an ADR, a workflow or the stop flag be held for you? (25)
- category: product
- context: audit row P4-D; ADR-0033 point 3 (hold is plot files only); plan spec 25, Open questions; chunk 10.3.
- options: (a) `plot` only, as today; (b) also `CHARTER.md`, `config/limits.yaml`, ADRs, workflows and the removal of `config/STOP`; (c) those, plus `engine/governor.py`, `engine/overfit.py` and `scripts/loop_decision.py`. For (b) and (c): a hold in `scripts/pr_hold.py`, an automatic fail in the review, or both.
- default taken: none. Recommendation (c), as both a hold and a fail: those files set what counts as evidence and what a limit measures. A new ADR you set Accepted. Chunk 25.21 pins today's answers; 25.22 is held.

### [ ] [needs-user-call] Question 8: should a rule whose fragile mark is null pass ADR-0036's "not fragile" limb? (25)
- category: product
- context: audit row P1-F; `docs/specs/loop-log.md` "Evidence bar" ("not known is never a pass"); plan spec 25, Open questions.
- options: (a) no, null fails the limb; (b) yes, as today, and the spec is reworded; (c) yes, and the forward file writes a reason beside null.
- default taken: none. Recommendation (a). Chunk 25.7 pins today's answer; 25.14 is held.

### [ ] [needs-user-call] Question 9: may a break in the decision chain be logged without the bar? (25)
- category: product
- context: audit row P1-C; `docs/specs/loop-log.md` "Not covered"; plan spec 25, Open questions.
- options: (a) no, judge it as a change from the last logged rule, through the bar; (b) no, refuse it and leave the log for you; (c) yes, as today, and the line records the break.
- default taken: none. Recommendation (a). Chunk 25.2 stops a refused change from trading whatever the answer; 25.9 is held.

### [ ] [needs-user-call] Q-count: do step-6 backtests and a late-added rule's sessions count toward ADR-0036's numbers? (25, 26)
- category: product
- context: audit rows P1-B, P1-K, P5-C; `plan/ARCHIVE.md` 18.1 ("every evaluation is counted"); the daily-loop skill's step on generated rules; plan spec 25, Open questions. Both make the bar a little harder.
- options: (a) both: step-6 backtests pass `--trials`, and sessions count from first scoring, as returns; (b) count step-6 backtests only; (c) count sessions from first scoring only; (d) neither, both written down as known limits.
- default taken: none. Recommendation (a): both are what the plan already claims. Chunk 25.7 pins today's count; 25.8 and 26.10 are held.

### [ ] [needs-user-call] Q-bar (findings question 10): should ADR-0036's evidence bar change in any way? (25)
- category: product
- context: audit rows SIM-A to SIM-E (findings file, follow-up commit): with no true edge the bar as coded logs a change in up to a quarter (rules at Sharpe 0) or a half (rules at Sharpe 0.7) of paths within 500 sessions, passes a worse rule about as often as a clone, and re-runs a 0.95 test every session; plan spec 25, Open questions; spec 21 (paired test, open plot).
- options: (a) keep ADR-0036 and accept that the rule will not change within a year; (b) answer spec 24's S3-A question with its option (a) or (b), an even harder bar; (c) answer S3-A with its option (c), so near-copies cannot pass; (d) replace limb 4, by a new ADR, with a paired test once spec 21's 21.4 reports.
- default taken: 25.4 and 25.5 are built and nothing about the bar changes. No favourite among (a) to (d): they set how much risk of a false change you accept (interview rules, rule 12). On timing only, the recommendation is to decide once 25.5 and 21.4 have reported. Also recommended: spec 24's 24.5 lands after 25.5.

### [ ] [needs-user-call] Question 11: after a first change, is a challenger compared with the rule in force? (25)
- category: product
- context: audit row SIM-C; chunk 18.8 (the day-one shadow, by design); plan spec 25, Open questions; part of Q-bar.
- options: (a) the day-one shadow, as today; (b) the rule in force, the one the challenger would replace; (c) both must be beaten.
- default taken: none; no chunk. No favourite: each sets how hard the bar is after a first change (interview rules, rule 12). Chunk 25.5 pins today's behaviour.

### [ ] [needs-user-call] Question 13: what does the charter s6 review (about March 2027) judge? (25)
- category: product
- context: `CHARTER.md` s6; audit rows SIM-A, SIM-B; plan spec 25, Open questions. By design no rule can pass the bar before about March 2027 (60 forward sessions).
- options: (a) as written: "nothing passed" leads to a re-scope; (b) the bar's power and the plumbing, not a forward pass; (c) a later date.
- default taken: none; no chunk. No favourite: it is your goal and scope (interview rules, rule 12).

### [ ] [needs-user-call] Question 15: how much of the AI allowance goes to independent checks of the code? (25)
- category: money
- context: `CHARTER.md` s3; ADR-0009; the suite let 3 of 16 planted defects through and 202 of 791 mutants survived; this audit used about 5.4 to 7.3 million subagent tokens; plan spec 25, Open questions.
- options: (a) nothing beyond `pr-review`; (b) a monthly sliced audit with planted defects; (c) a second reviewer model on every pull request that touches `engine/` or `scripts/loop_*`.
- default taken: none; no chunk. No favourite: it spends your money (interview rules, rule 12).

### [ ] [needs-user-call] Q-secrets: should a daily simulation with no Alpaca secrets end red? (26)
- category: product
- context: audit row P3-E (the known half); `docs/experiments/analysis-loop-tightening-2026-12-08.md` "Loop 2: Gaps"; plan spec 26, Open questions.
- options: (a) red; (b) green, with a failure alarm on the loop's side; (c) leave as is.
- default taken: none; no chunk. Recommendation (a). Chunk 26.3 makes a stale benchmark red whatever the answer.

### [ ] [needs-user-call] Specs 25 and 26 cover the scripts side of the 2026-12-08 audit; known rows are questions (25, 26)
- category: product
- context: plan specs 25 and 26, "Finding to chunk"; the same scope rule as spec 24 (`new` and `known in part` are chunks). Rows SIM-, X-, PL-, CR-, MU-, TW- are in the findings file from its follow-up commit; their tiers are the file's (SIM-A to SIM-D tier 1, SIM-E tier 2, SIM-F tier 4; CR-A tier 2, CR-B to CR-F tier 4; PL-A to PL-C tier 3); MU-A onward (the 15 most serious of 202 survivors of 791 mutants) are taken as tier 3 until the file gives their tiers. The P4-G late-run path is spec 24's (24.2); 25.3's A6 is split into the sell, the buy and the sizing equity. The grid cutoff plant is not a finding (an existing test catches it).
- default taken: 28 chunks in spec 25 and 26 in spec 26, every one S or M, each proving its row with a failing test first. Dropped: the P4-G retry (D63), the "a refusal counts as a run" half of P4-I (not a defect), and a reconcile caller for TW-4 (spec 24 "Later"). Merged: the `daily-sim.yml` `ls-remote` fix into 26.5; the P4-A sizing case into 25.3, reused by 26.13.

### [ ] [needs-user-call] D37 and D64: Asap only for P1-A, P1-C and the P4-A pins (25, 26)
- category: engineering
- context: plan specs 25 and 26, Design; `plan/README.md` lanes.
- default taken: Asap 25.1, 25.2, 25.3. Held 25.8, 25.9, 25.11, 25.14, 25.22, 26.10. 26.1 (dashboard key) first in table order, before the next check-in page is built. 26.2 (replay of stored rows) recommended before spec 24's numeric chunks; move it to Asap if you want that.

### [ ] [needs-user-call] D38, D39, D40: how the loop's push is tied to its log (25)
- category: engineering
- context: audit rows P1-A, P1-C, P1-G; plan spec 25 chunks 25.1 and 25.2; `.claude/skills/daily-loop/SKILL.md` steps 4 and 7.
- default taken: a same-day rerun with another rule is exit 2; `loop_decision.py --check-rules` runs before the commit and on exit 2 the rule is put back; result files are counted from a worktree of `origin/main`.

### [ ] [needs-user-call] D41 and D42: a stale forward file or a future date cannot carry a change (25)
- category: engineering
- context: audit row P1-D; plan spec 25 chunk 25.12.
- default taken: a forward file older than the last session before `--date` makes every limb "not known", so a change is refused and a kept line is still logged. It refuses on missing evidence and changes no threshold. A `--date` after today's New York date is refused.

### [ ] [needs-user-call] D43, D44, D45 (25)
- category: engineering
- context: audit rows P1-E, P1-H, P1-J; plan spec 25 chunks 25.13, 25.25, 25.6.
- default taken: the post-mortem compares only with the same rule's older file; the fence refuses non-ASCII names, `:` in a path part and empty stdin; a registry line records the loop's `--date`.

### [ ] [needs-user-call] D46, D47, D48, D49: what the scorecard shows (25)
- category: engineering
- context: audit rows P2-B, P2-C, X-B, P2-G; plan spec 25 chunks 25.15, 25.16, 25.28.
- default taken: the overfit section names the rule in use; full ties give PBO null; `pbo_le_median` is shown beside `pbo`; `helped` says it leaves out the switch's cost. None of these is in the bar.

### [ ] [needs-user-call] D50, D51, D52, D53: the evidence-bar simulation harness (25)
- category: engineering
- context: audit rows SIM-A to SIM-F; plan spec 25 chunks 25.4 and 25.5.
- default taken: a vectorised copy proven equal to `evidence()`; fixed CI cells and seed; bounds describe today's rates and are not targets; raw output in a folder `from_results_dir` does not count.

### [ ] [needs-user-call] D54 and D55: pins and a measurement before any owner answer (25)
- category: engineering
- context: audit rows P4-A, P4-D, P1-B, P1-C, P1-F; plan spec 25 chunks 25.3, 25.7, 25.21.
- default taken: today's answers are pinned in tests; the sizing drift is measured on 20 seeded synthetic paths and chooses nothing.

### [ ] [needs-user-call] D56, D57, D58: the paper run and its alerts (25)
- category: engineering
- context: audit rows P4-B, P4-C, P4-F, P4-H, P4-L; plan spec 25 chunks 25.17, 25.18, 25.20.
- default taken: an old symbol this ledger bought is sold in full; one it never bought is left alone and noted; rejected, expired and canceled orders alert; alert reasons are fixed words.

### [ ] [needs-user-call] D59 and D60: workflow edits you merge (25, 26)
- category: engineering
- context: audit rows P4-E, P4-I; plan spec 25 chunks 25.19, 25.23; spec 26 chunk 26.5; `paper-run.yml`, `daily-sim.yml`, `heartbeat.yml`.
- default taken: only `ls-remote` exit 2 means "no branch"; any other failure stops the step. The heartbeat runs on weekdays with a 4-day limit.

### [ ] [needs-user-call] D61, D62, D63: what a paper run writes (25)
- category: engineering
- context: audit rows X-E, X-F, P4-G; plan spec 25 chunk 25.24; spec 24 chunks 24.2 and 24.9.
- default taken: a refused run writes no decision; a dry run writes no safety notes; after a send that raised and was not received, the same signal bar is not sent again (one missed session, never a double order).

### [ ] [needs-user-call] D65, D66, D67: what the forward simulation refuses (26)
- category: engineering
- context: audit rows P3-A, P3-E, P3-F, P3-G, P3-K; plan spec 26 chunks 26.3 and 26.4; spec 20 chunk 20.6.
- default taken: a stale benchmark ends the run red with no file; a candidate that cannot be scored is listed as not run, in 20.6's shape.

### [ ] [needs-user-call] D68, D69, D70, D71 (26)
- category: engineering
- context: audit rows P3-B, P3-C, P3-D, P3-H; plan spec 26 chunks 26.5 to 26.7.
- default taken: main's config stays when `paper-config` lacks a file; the first forward file of a date is the record and a rerun is saved beside it; one symbol list; the gap report prices from the first file that held the session, with its costs.

### [ ] [needs-user-call] D72, D73, D74 (26)
- category: engineering
- context: audit rows P3-I, P3-J; plan spec 26 chunks 26.14 and 26.15.
- default taken: an unmatched combination is an error; an AI decision file is written whole and only for the next session.

### [ ] [needs-user-call] D75, D76, D77: the check-in dashboard (26)
- category: engineering
- context: audit rows P5-A, P5-B, P5-D; plan spec 26 chunks 26.1 and 26.8.
- default taken: a row is keyed by its whole setting; the pass mark is the stored `gate_pass`; after-tax is the grid's own figure. Stored pages are not rewritten.

### [ ] [needs-user-call] D78, D79, D80, D81, D82, D83: the research runners (26)
- category: engineering
- context: audit rows P5-C, P5-E to P5-I; plan spec 26 chunks 26.9, 26.16 to 26.19.
- default taken: tries are counted before the result is written; the leave-one-year-out gate has the CVaR limb; `verify-data` never fetches past 2024-12-02; equal gaps pass and the window is compared when given; only two known, different adjustments are refused. No limit changes.

### [ ] [needs-user-call] D84, D87, D88: three changes to simulated numbers (26)
- category: engineering
- context: audit rows X-A, X-C, X-D; plan spec 26 chunks 26.11, 26.23, 26.24; `engine/broker.py`, `engine/grid.py`, `engine/governor.py`.
- default taken: a crypto buy short of cash is clipped like an equity buy (if grid 0012's verdict flips on rerun, the chunk asks you first); a repeated grid entry is refused; the drawdown is compared at 9 decimals so an exact fall reads as exact. No limit value or threshold changes.

### [ ] [needs-user-call] D85, D86, D89: tests and spec text, no number moves (26)
- category: engineering
- context: audit rows CR-A to CR-F, PL-A to PL-C, MU-A onward, TW-3; plan spec 26 chunks 26.2, 26.20, 26.22, 26.25.
- default taken: the specs follow the code where a clean-room build had to read it; each pin is shown red on its planted line in the pull request; three stored rows are replayed in CI.

### [ ] [needs-user-call] D90, D91, D92, D93: the loop's tripwires (26)
- category: engineering
- context: audit rows TW-1, TW-2, TW-5, TW-6; plan spec 26 chunks 26.12, 26.13, 26.21, 26.26.
- default taken: flags at 0.2 of limb 4 and $40 of paper gap, reported only; the forward file stores each rule's weights; the loop runs scripts from a worktree of `origin/main`; a weekly readback step. None changes a rule.

### [ ] [needs-user-call] ADR-0046 (in paper, the limits measure the $2,000 slice) is Proposed (24)
- category: product
- context: your answer in the question dialog of 2026-12-08 to the engine audit's S5-A; `docs/adr/0046-paper-limits-measure-the-slice.md`; plan spec 24.
- options: (a) accept it as written; (b) accept it with a different peak or tolerance; (c) reject it: the limits keep measuring the whole account.
- default taken: none. No favourite: it sets what a limit measures (interview rules, rule 12). Chunk 24.8 is in the Held lane until you set ADR-0046 Accepted and answer question 6 (spec 25). Chunk 24.6 only measures and notes the slice and is built before.

### [ ] [needs-user-call] Spec 24 covers the 42 audit rows tagged new or known in part; the 25 known rows are questions (24)
- category: product
- context: your answer of 2026-12-08; plan spec 24, "Finding to chunk" and "Open questions".
- default taken: 29 chunks (28 close audit rows; 24.7 is the latch dependency of S5-A); S4-A and S5-A are each split across two chunks by their parts; every chunk proves its row with a failing test first.

### [ ] [needs-user-call] Order sizing on the slice is the audit's question 6: see that row (spec 25) (24)
- category: money
- context: `scripts/daily_paper_run.py:142` sizes on `min(account equity, 2000)`, always $2,000 on a $100,000 account; plan spec 24, Open questions. The options are in the row "Question 6" from spec 25's pending file, printed once there.
- default taken: none. No favourite: it is about your own money (interview rules, rule 12). No chunk of spec 24 touches the sizing line; 24.8 is held on it.

### [ ] [needs-user-call] Question 2: is the 3% daily loss stop a share of the day's starting equity or of current equity? (24)
- category: money
- context: audit row S2-F (known); `docs/specs/governor.md:174`; plan spec 24, Open questions.
- options: (a) the day's starting equity; (b) current equity, as today.
- default taken: none; no chunk. No favourite: it sets what a limit measures (interview rules, rule 12).

### [ ] [needs-user-call] Question 3: should the risk-per-trade limit apply in simulation, where orders carry no stop price? (24)
- category: money
- context: audit row S2-H (known); `docs/specs/governor.md:57`, `:143`; plan spec 24, Open questions. Today the limit never binds in a backtest.
- options: (a) yes: simulated orders get a stop price and the limit is checked; (b) no, as today.
- default taken: none; no chunk. No favourite: it sets what a limit measures (interview rules, rule 12).

### [ ] [needs-user-call] Question 4: should the "holdout used once" rule be enforced in code before the holdout is opened? (24)
- category: product
- context: audit row S4-C; plan spec 24, Open questions and chunk 24.17. The row D35 carries the engineering half (the guard is built, nothing calls it).
- options: (a) yes: the reader, when it is built, must call 24.17's guard; (b) no: the rule stays written down only.
- default taken: 24.17 builds the guard; arming a reader stays yours. No favourite: the holdout is yours to open.

### [x] [needs-user-call] Question 5: should `--now` be removed from `scripts/ai_decision.py`? (24)
- category: engineering
- context: audit row S6-A (tier 1, known); `docs/specs/ai-trader.md:51`; `plan/AUDIT.md` row 12.1; plan spec 24, Open questions. Spec 26's 26.15 adds a "first session after now" check, which `--now` still gets round.
- options: (a) remove it; (b) keep it, for a use you name.
- default taken: none; no chunk (superseded by the owner's answer below: chunk 31.1). Recommendation (a), unless you have a use: with `--now` a decision can be dated after the fact and still be scored.
- owner: answered on 2026-12-09, "Remove it (Recommended)": (a). Built as chunk 31.1 (spec 31).

### [ ] [needs-user-call] D15: spec 24's flag and repeat-guard chunks land before chunk 20.4 (24)
- category: engineering
- context: plan spec 24, Design; spec 20 chunk 20.4 and its A6.
- default taken: 24.1 then 24.2 in the Asap lane, before 20.4. After them, A6's "same answer at 23:43 and 01:15 UTC" holds by construction; 20.4 only moves the cron. Spec 20 is not edited; you may trim A6.

### [ ] [needs-user-call] S3-A: how should the luck limb's spread of Sharpes be set? It changes how hard ADR-0036 limb 4 is (24)
- category: product
- context: audit row S3-A; ADR-0036 limb 4; plan spec 24, Open questions, which lists the facts and options. Today the spread comes from the few forward-file rules, the challenger among them: near-copies switch the deflation off (0.79 against 0.008 at N=1000 in the proof), and a lone strong challenger raises its own bar. A spread from the N counted trials with a 1/(T-1) floor would need an annual Sharpe of about 9.2 at 60 sessions, 4.4 at 250 and 3.1 at 500 (N=154, no skew); at an effective N of 11, about 6.9, 3.3 and 2.3. The 0.95 bar and N are unchanged in every option.
- options: (a) counted trials with the floor; (b) the same at the effective N; (c) today's spread without the challenger, refusing to judge with too few unlike rules; (d) leave it as a known limit.
- default taken: none. Chunk 24.5 is held and the code stays as it is; chunk 24.29 pins today's behaviour in tests.

### [ ] [needs-user-call] D16: S4-D stays a question; S4-I is chunked for the registry only (24)
- category: engineering
- context: plan spec 24, Open questions; `engine/trials.py` `identity`; `docs/specs/loop-log.md` registry section.
- default taken: no chunk for S4-D (reruns with another end, capital or costs count once) or for the decision log's two-writer case.

### [ ] [needs-user-call] D17: a row that cannot be reproduced closes as "not reproduced" with no code change (24)
- category: engineering
- context: S6-H and S4-K have no proof script; plan spec 24, Decisions made upfront 4.
- default taken: the chunk writes the failing test first; if it cannot fail, the row is recorded as not reproduced in `docs/experiments/` and no code changes.

### [ ] [needs-user-call] D18: one "high below low" check for the fetch and the loader (24)
- category: engineering
- context: audit rows S6-K and S1-G; plan spec 24 chunk 24.11.
- default taken: one chunk; `engine/fetch.py` `validate_rows` and `engine/data.py` `validate_bars` share the check.

### [ ] [needs-user-call] D19 and D20: stricter checks never make stored history unreadable (24)
- category: engineering
- context: plan spec 24 chunks 24.3, 24.4, 24.22, 24.23, 24.8; the `paper-config` branch's decision and trial lines; ledger `safety_peak` notes.
- default taken: strict where a rule or line is written or loaded from a rules file; lenient where stored history is read, with a history test per chunk. The first daily simulation after 24.3 is watched: a `paper-config` candidate with an unread key would now stop it, naming the file and line.

### [ ] [needs-user-call] D21: Asap only for the tier 1 chunks that need no owner step; every chunk S or M (24)
- category: engineering
- context: plan spec 24, Design; `plan/README.md` lanes.
- default taken: Asap 24.1 to 24.4, 24.29 and 24.6; 24.8 held for ADR-0046 and 24.5 for your S3-A answer; the rest anytime in tier order.

### [ ] [needs-user-call] D22: the paper run's week-end and month-end flags come from the next session (24)
- category: engineering
- context: audit row S1-H; plan spec 24 chunk 24.1.
- default taken: the next XNYS session after the last bar, as the simulator does; with no calendar, the next weekday (a test names the holiday case it misses). The paper account then acts on a rescale one session earlier, matching the simulator.

### [ ] [needs-user-call] D23: the paper repeat-order guard is keyed on the signal bar, and open orders count in sizing (24)
- category: engineering
- context: audit row S5-C; plan spec 24 chunk 24.2.
- default taken: a second run that sees the same last bar sends nothing, across 00:00 UTC and across a market holiday.

### [ ] [needs-user-call] D24 and D25: how the slice's equity and peak are worked out (24)
- category: engineering
- context: ADR-0046; plan spec 24 chunks 24.6 and 24.8.
- default taken: slice equity is $2,000 plus its own profit and loss, rebuilt from the ledger's fills at the broker's prices; today's loss is the account's dollar change; a new `safety_peak_slice` note, old `safety_peak` notes no longer set the peak; fail closed if ledger and broker positions differ.

### [ ] [needs-user-call] D26: a halt or permanent stop must survive a fresh runner, which changes how you clear one (24)
- category: engineering
- context: scripts audit 2026-12-08: latches are files beside the ledger that `paper-run.yml` does not keep, and `Safety._scan` ignores its own `safety_latch_set` note; plan spec 24 chunk 24.7; the open row "How you clear a latched halt or permanent stop".
- default taken: a latch is set if its file is there or the ledger holds a set note with no later clear note; you clear it by deleting the file and, for the paper-run branch, by an owner-only script that appends the clear note.

### [ ] [needs-user-call] D27: a paper send that raised is looked up again by client order id (24)
- category: engineering
- context: audit row S5-B; plan spec 24 chunk 24.9. Not checked against the real Alpaca library.
- default taken: a note "submit outcome unknown", never a refusal; `refresh_pending` finds it or closes it as not received.

### [ ] [needs-user-call] D28 and D29 (24)
- category: engineering
- context: audit rows S3-B and S3-E; plan spec 24 chunks 24.13 and 24.14.
- default taken: both block bootstraps wrap; stored result files are not rewritten. The post-mortem shows the regime of the close before a bad day.

### [ ] [needs-user-call] D30 and D31 (24)
- category: engineering
- context: audit rows S1-E, S1-A, S1-I, S1-B, S1-D; plan spec 24 chunks 24.15 and 24.18.
- default taken: a missing month in a look-back holds cash; `VolTarget` uses 365 periods a year for a pair; equal closes give weight 0; whole-share buys are cut to whole shares in `run` and `run_multi`; the fractional path is unchanged.

### [ ] [needs-user-call] D32: fill price, $1 minimum at the fill, no order row for a broker refusal (24)
- category: engineering
- context: audit rows S2-A, S2-B, S2-D, S2-E; plan spec 24 chunk 24.19.
- default taken: an exit under $1 is still refused, as Alpaca does; a refused order still uses a daily order slot.

### [ ] [needs-user-call] D33: one canonical rule form, tuning lines past 2024-12-02 refused on append, a lock (24)
- category: engineering
- context: audit rows S4-F, S4-G, S4-E, S4-J, S4-I; plan spec 24 chunks 24.22 to 24.24.
- default taken: stored keys in the old spelling still read; the window check applies on append only, never to forward lines; a stale lock is reported, never removed.

### [ ] [needs-user-call] D34: what the daily fetch refuses and what it only warns about (24)
- category: engineering
- context: audit rows S6-K, S1-G, S6-I, S6-L, S6-M; plan spec 24 chunks 24.11 and 24.12.
- default taken: high below low refused; out-of-range rows trimmed; a forming bar dropped; gaps and a late start are warnings, so the daily fetch does not stop; data and meta written as a pair with a sha256.

### [ ] [needs-user-call] D35: the results guard, a "used once" guard nothing calls yet, a safe seal (24)
- category: engineering
- context: audit rows S4-B, S4-C, S4-K (the audit's question 4); plan spec 24 chunks 24.16, 24.17, 24.25.
- default taken: the "used once" guard is built as a pure function; arming a holdout reader stays yours. No test opens the sealed file.

### [ ] [needs-user-call] D36: no option bought on its expiry day for nothing; an unadjusted-bars check (24)
- category: engineering
- context: audit rows S6-G, S6-H; plan spec 24 chunk 24.26; `docs/specs/options-fill.md`.
- default taken: buys on or after expiry and fills at 0 or less refused; marks and settlement unchanged; the bars check is a pure function for the future option runner.
