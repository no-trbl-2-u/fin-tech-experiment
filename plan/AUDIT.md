# Audit

> Last pass: never
> Pass count: 0

Findings from `/iterate audit`: the Top 5 is rewritten each
pass, durable rows kept. The header above holds only these
lines (and a `> Bias:` line); what a pass did goes in its
commit body.

## Needs the owner

Logged at adoption, 2026-12-04. Answer through `/oversight`.

### [ ] [needs-user-call] ADR-0031 (nexus adopted, PLAN.md retired) is Proposed
- category: product
- context: it records your answers of 2026-12-04 and changes `CLAUDE.md` rank 4 and the "ask the owner" paragraph. Only you set it to Accepted.
- default taken: the pull request applies it as written. Rejecting it means reverting the `CLAUDE.md` edit and restoring `PLAN.md` from `plan/CURRENT-STATE.md`.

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
