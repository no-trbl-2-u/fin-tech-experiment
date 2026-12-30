# Decision records

One file per decision. Copy `0000-template.md`, take the next number, and set the status to Proposed. Only the owner accepts an ADR. Accepted ADRs are not edited; a new ADR supersedes an old one.

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-research-is-reference-not-decisions.md) | Research is reference material, not decisions | Accepted |
| [0002](0002-goal-small-steady-gains.md) | The goal is small, steady gains | Accepted; yardstick superseded by 0018 |
| [0003](0003-anthropic-shares-off-limits.md) | The owner's Anthropic shares are off limits | Superseded by ADR-0061 |
| [0004](0004-build-against-alpaca-practice-account.md) | Build and test against Alpaca's practice account first | Accepted |
| [0005](0005-budget-and-permanent-stop.md) | Budget $2,000, refills at the owner's discretion, permanent stop at $2,000 lost | Accepted |
| [0006](0006-first-live-stake.md) | First live stake $500, after at least one month of paper trading | Accepted |
| [0007](0007-index-fund-gate.md) | No real money until the system matches the S&P 500 with smaller drops | Accepted |
| [0008](0008-paper-engine-before-charter.md) | Build a paper-only engine now, before the charter | Accepted |
| [0009](0009-ai-usage-budget.md) | AI usage up to about half the owner's weekly Claude allowance | Accepted |
| [0010](0010-simulate-every-asset-class.md) | Simulate and paper-trade every asset class except shorting; real money only where the gate passes | Accepted |
| [0011](0011-count-attempts-and-holdout.md) | Count every attempt and keep the newest data for one final check | Accepted |
| [0012](0012-news-idea-dropped.md) | The news-trading idea is dropped | Accepted |
| [0013](0013-unattended-real-orders.md) | Real-money orders run unattended, with no human approval step | Accepted |
| [0014](0014-runs-on-github-actions.md) | The paper engine runs on GitHub Actions in this private repo | Accepted |
| [0015](0015-engine-stack.md) | Engine stack is a small Python core of our own plus four light libraries | Accepted |
| [0016](0016-github-ledger-branch-and-protection.md) | Tests gate every merge to main; the paper-run log lives on its own branch | Accepted |
| [0017](0017-dollar-limits.md) | Position, per-trade and daily limits, as dashboard dials | Accepted |
| [0018](0018-index-yardstick-only.md) | The S&P 500 test is the only yardstick | Accepted |
| [0019](0019-gate-numbers.md) | Gate numbers: match the S&P 500, with at most 75% of its largest drop | Accepted |
| [0020](0020-plan-infrastructure-and-dashboard.md) | Plan: deterministic infrastructure and dial-dashboard check-ins first, AI tried on paper inside sessions | Accepted |
| [0021](0021-kill-criteria-and-review.md) | Stake stop, review date and early-warning signs | Accepted |
| [0022](0022-cockpit-alerts-killswitch-data.md) | Cockpit, alerts, kill switch and data feed for the paper stage | Accepted |
| [0023](0023-engineering-choices-round-3.md) | Fractional shares, stored price data, weekly heartbeat, daily crypto, simple options model | Accepted |
| [0024](0024-paper-size-window-daily-stop-attempt-cap.md) | Paper size $2,000, all available history, daily stop blocks buys, 50 attempts per check-in | Accepted |
| [0025](0025-holdout-tax-failed-gate.md) | Two-year holdout, pre- and after-tax reports, failed gate goes back one stage | Accepted |
| [0026](0026-quantconnect-finalist-crosscheck.md) | Finalists are re-run on QuantConnect as an independent backtest | Accepted |
| [0027](0027-order-size-and-count-limits.md) | A buy may be up to 100% of current equity, exits never blocked by size; at most 50 orders a day | Accepted (owner, 2026-12-06) |
| [0028](0028-checkin-1-decisions.md) | Check-in 1 decisions: next grids, daily cadence, paper control, Monte Carlo knob | Accepted (owner, 2026-12-06) |
| [0029](0029-position-cap-exemptions.md) | QQQ, IWM, IEF, BTC and ETH may each be 100% of the account | Accepted (owner, 2026-12-06) |
| [0030](0030-daily-self-improving-paper-loop.md) | Daily paper loop, run at least daily; no attempt cap or pre-registration; holdout sealed. "Changes paper rules freely" is superseded by ADR-0036 | Accepted (owner, 2026-12-06) |
| [0031](0031-adopt-nexus-methodology.md) | Adopt the nexus methodology for building; `plan/` replaces `PLAN.md` | Accepted (owner, 2026-12-06) |
| [0032](0032-unattended-build-loop.md) | An unattended Claude build loop on GitHub Actions; it builds and opens pull requests, and never trades | Accepted |
| [0033](0033-review-on-pc-and-auto-merge.md) | Pull requests are reviewed by Claude on the owner's PC and merge when green; `plot` pull requests wait for the owner | Accepted (owner, 2026-12-06); the review as a merge condition superseded by ADR-0070 |
| [0034](0034-ai-trader-decision-file-unattended.md) | A scheduled Claude run, on the subscription and with no API key, may write the AI trader's daily decision file; the trader is scored in the simulator only | Accepted |
| [0035](0035-loss-spikes-cvar-gate.md) | Loss spikes are measured by CVaR95; the gate adds CVaR95 at most 0.75x SPY's beside the max drawdown ceiling | Accepted (owner, 2026-12-06) |
| [0036](0036-evidence-bar-for-rule-changes.md) | The daily loop changes a paper rule only past an evidence bar and a change budget | Accepted (owner, 2026-12-06) |
| [0037](0037-paper-stage-plumbing-and-gross-failure.md) | Paper trading checks plumbing and gross failure; the edge claim rests on long history and the forward record | Accepted (owner, 2026-12-06) |
| [0038](0038-runtime-drawdown-limits.md) | Daily stop 3%; cut to half at 15% below peak; halt at 22%, latched; permanent stop latches | Accepted (owner, 2026-12-06) |
| [0039](0039-sealed-holdout-file.md) | Holdout bars move to a sealed file; 0001 and 0002 exposed the holdout for SPY hold and trend | Accepted (owner, 2026-12-06) |
| [0040](0040-options-fill-model.md) | Option prices from a model checked on Alpaca's free quotes; fills at the far side (knob); expiry settles at the difference | Accepted (owner, 2026-12-06) |
| [0041](0041-quantconnect-crosscheck-method.md) | QuantConnect re-runs by hand on the free cloud; a gap over 1 pt/yr return or 3 pt drop blocks (knobs) | Accepted (owner, 2026-12-06) |
| [0043](0043-idle-cash-in-a-t-bill-fund.md) | Idle cash sits in a T-bill fund (BIL) in paper and earns the T-bill rate in the simulation | Accepted (owner, 2026-12-17, round 18) |
| [0044](0044-crypto-simulated-first-then-same-sleeve.md) | Crypto is simulated first, then traded inside the same $2,000 sleeve as the other trades | Proposed |
| [0045](0045-one-daily-simulation-after-midnight-utc.md) | One daily simulation, run after 00:00 UTC; the loop and the paper order run follow it | Proposed |
| [0046](0046-paper-limits-measure-the-slice.md) | In paper, the governor and the safety layer measure the virtual $2,000 slice, not the $100,000 account; limit values unchanged | Proposed (owner's answer, 2026-12-08) |
| [0047](0047-intraday-orb-test-on-past-data.md) | An opening-range day-trading rule is tested once on 5-minute bars before 2024-12-02, against SPY after costs; its attempts and files are kept apart from the daily work | Accepted (owner, 2026-12-08) |
| [0048](0048-day-trading-track.md) | A day-trading track is built beside the daily work: simulated first, then paper orders on the existing Alpaca paper account as a plumbing check; kept apart from the daily results | Accepted (owner, 2026-12-10) |
| [0049](0049-ai-day-trading-paper-stage.md) | The day-trading paper stage is an AI following the pack's steps in a scheduled Claude session, with news and filings, on its own virtual $2,000, checked by our governor; changes ADRs 0020, 0012 and 0028 for this stage only | Accepted (owner, 2026-12-10) |
| [0050](0050-tests-run-in-parallel-on-pull-requests-only.md) | The tests run in parallel and on pull requests only, not after each merge to `main`; supersedes ADR-0016's run on pushes to `main` | Proposed (owner's answer, 2026-12-10) |
| [0051](0051-first-day-trading-paper-day-growing-caps-and-helpers.md) | Day-trading paper orders start on 2026-12-11 without a dry session; the pot's risk and position caps follow its equity (0.5% and 25%, no dollar ceiling); read-only helpers read news and filings for the one session that decides; changes ADR-0049 item 2 and round 9 answer 1 | Accepted (owner, 2026-12-10, round 10 answer 6) |
| [0052](0052-day-trading-paper-no-daily-trade-cap.md) | The day-trading paper stage has no daily trade cap; replaces the 3 trades a day of ADR-0049 item 2 and the line of ADR-0051 that kept it | Accepted (owner, 2026-12-11) |
| [0053](0053-day-trading-half-pot-position-cap-earnings-gappers-second-batch.md) | Day-trading pot only: a position may be half the pot's equity; a stock whose earnings are already out may trade; one more counted past-data batch of up to 6 setups; data stays free; reading sub-agents; changes ADR-0049 item 2, ADR-0017 for this pot, and ADR-0047's one test | Accepted (owner, 2026-12-11) |
| [0054](0054-crypto-day-trading.md) | Crypto joins the day-trading track: tested on past bars first, a 24-hour day ending 00:00 UTC, any USD coin, its own $2,000 pot | Proposed (owner's answers, 2026-12-11) |
| [0055](0055-day-trading-paper-session-runs-every-market-day.md) | The day-trading paper session and its flatten run every market day from scheduled Claude tasks, on a model named by its exact id; changes ADR-0051 item 4 | Accepted (owner, 2026-12-11) |
| [0056](0056-crypto-day-trading-paper-stage-now.md) | A crypto day-trading paper stage is built now, beside the one past-data run: its own $2,000 pot, an AI session 13:00 to 21:00 UTC daily, a resting stop and a watched target, flat by 00:00 UTC, any USD coin, 0.5% risk and a 50% cap; judged against SPY, BTC beside; replaces ADR-0054 item 1 for paper orders | Proposed (owner's answers, 2026-12-11) |
| [0057](0057-pull-request-pushes-run-the-changed-area-tests.md) | A pull request's pushes run only the tests tied to its changed files; the full suite runs locally before every push and once on GitHub before merge | Proposed (owner's answer, 2026-12-11) |
| [0058](0058-paper-slice-compounds-from-its-own-equity.md) | The daily paper slice is a $2,000 starting stake that compounds: orders are sized from the slice's own equity; changes ADR-0024 | Proposed (owner's answer, 2026-12-11) |
| [0059](0059-weekly-review.md) | A weekly review: a script adds up the week for the three paper tracks and the running costs, a scheduled session builds one page with a combined view, a retro and at most 5 suggestions; it changes nothing | Proposed (owner's answers, 2026-12-11) |
| [0060](0060-public-repo-trusted-authors.md) | The repository can go public: agents read only the owner's and Claude's issues, and a pull request from anyone else waits for the owner's approval (`author-gate`) | Proposed (owner's answer, 2026-12-11) |
| [0061](0061-ant-trades-like-any-other-stock.md) | ANT trades like any other stock; no symbol is blocked by name; supersedes ADR-0003 | Accepted (owner, 2026-12-12) |
| [0062](0062-day-trader-may-sell-by-its-own-judgment.md) | The stock day trader may sell a position by its own judgment, to free cash for a trade it judges better | Accepted (owner, 2026-12-12) |
| [0063](0063-crypto-pot-per-coin-cap-from-50-to-25-percent.md) | The crypto pot's per-coin position cap goes from 50% to 25% of the pot's equity (the owner's number, round 18); amends only the cap in ADR-0056 item 5 | Accepted (owner, 2026-12-17, round 18) |
| [0064](0064-real-money-2000-a-track.md) | Real money is $2,000 a track, $6,000 at the start; each track goes live on its own gate (the two AI tracks on the paper stage alone); a track stop at 22% below its peak; a track ends under half the money put in; no experiment-wide stop; $800 a month to the best passing track; no ceiling. Replaces the money numbers of ADR-0005, ADR-0006 and ADR-0021 | Accepted (owner, 2026-12-12) |
| [0065](0065-crypto-shadow-cost-at-binance-us.md) | The crypto paper track reports every trade and every cost-refused candidate at two costs, Alpaca's and Binance.US's; no rule, order or limit changes; no real-money venue chosen | Accepted (owner, chat, 2026-12-13) |
| [0066](0066-cockpit-hosted-on-cloudflare.md) | The cockpit is a login-gated site on Cloudflare's free plan that only reads (GET to a fixed list of addresses); the Alpaca paper key is a Cloudflare secret the owner enters; Cloudflare deploys from `main`; both Robinhood accounts are copied in once a day by a Claude session; plain HTML, CSS and JavaScript | Accepted (owner, chat, 2026-12-14) |
| [0067](0067-crypto-stage-resumes-after-a-gross-failure-line.md) | After a CDT-0001 gross-failure line is met, the crypto paper stage resumes on its own once the cause has cleared (flat or stopped, the broker taking orders, no latch, block or `broker_refusing`); the owner is told once | Accepted (owner, chat, 2026-12-16) |
| [0068](0068-trader-data-pull-requests-merge-when-green.md) | A trusted pull request that only adds or changes files under the trader data folders (`.github/data-automerge.json`) gets GitHub's auto-merge switched on by `.github/workflows/data-automerge.yml`; it merges when its checks pass | Superseded by ADR-0070 |
| [0069](0069-options-spread-track-on-paper.md) | An options spread track on paper: two-leg debit and credit spreads held days to weeks, picked by a daily AI session, on its own $2,000 pot; a sold leg is allowed inside a spread; this pot's limits are 5% a spread, 75% in open spreads and a 10% day stop; changes ADR-0010 and `CHARTER.md` s4 for this pot only | Proposed (owner's answers, 2026-12-17) |
| [0070](0070-every-pull-request-but-a-plot-auto-merges.md) | Every pull request except a plot gets GitHub's auto-merge switched on by `.github/workflows/automerge.yml` and merges when its checks pass, `CHARTER.md` and `config/limits.yaml` included; supersedes ADR-0068 and ADR-0033's review as a condition | Accepted (owner, chat, 2026-12-24) |
| [0071](0071-session-pull-requests-must-be-complete.md) | A session records pull request auto-merges only when it holds every file its session must land (`scripts/session_pr_check.py`); adds one condition to ADR-0070 | Accepted (owner, chat, 2026-12-24) |
| [0072](0072-a-mistake-is-defined-and-a-daily-retro-logs-it.md) | A mistake is a broken rule or skipped step (process), a reviewer's verdict that a rule-following call was poor (judgment) or a passed-over candidate that would have hit its target (missed winner, hypothetical); a logged departure is not one; a daily retro for all four tracks, facts by a script and opinions by a separate reviewer session; system failures in a separate log; a code seen 3 times in 20 sessions becomes a weekly suggestion; the retro changes nothing | Proposed (owner's answers, 2026-12-30) |
