NOTE: The Write tool refused to create /tmp/claude-0/s/565818455028/scratchpad/dts/report-s.md ("subagents should return findings as text"). I did not work around it with Bash. The whole report is below in place of the file. The brief's "under 200 words" limit applies only to the summary block.

## SUMMARY (final message)
Top 3 findings:
1. Theirs is data readers, rule screens and arithmetic wrapped in instructions to an AI. No Python places orders. The AI places them through Alpaca's separate MCP tool. The "risk PASS" and "typed yes" gates are prose plus a JSON log the AI writes (`trader-broker/ticket.py:500-516`). The only hard gate is the user's "Needs approval" client setting. `"paper": true` only changes a label (`ticket.py:355-356`).
2. There is no profitability test anywhere. The Time Machine (`trader-timemachine/timemachine.py:349-490`) has zero costs, one symbol, 60 sessions and in-sample replay, and it resamples bars independently. 315 unittest tests check code behaviour and reproduce the example numbers. There is no CI.
3. Every entry rule can be coded from past bars. They are mostly intraday 5-minute rules (opening-range breakout), so `engine/backtest.py` (daily, next-open) cannot run them. The 5 daily-close screens could be wrapped, but they have no exit rule.

"They have more" rows: 3 (data intake, position sizing from stop distance, news or filings).
Worst safety item: unpinned `uvx alpaca-mcp-server` with keys in a plain-text config (`trader-broker/SKILL.md:76-83`), plus order and cancel steps that rely on prose. Prompt injection: none found in their files. Untrusted headlines and PDF text do enter the AI's context.
Could not check: `timemachine.py` 495-593, `ticket.py` 330-500 and 540-720 in full, fixtures and price data (not opened), Alpaca MCP behaviour, depth of free minute bars.

---
## FULL REPORT

Method: Read, Grep and plain sed/wc only. I ran nothing from their repo and loaded no price data. Paths for theirs are relative to `/home/user/jakeschincariol/day-trader-skill` (commit 3d0f4ef). Paths for ours are relative to `/home/user/fin-tech-experiment`. I did not read our tracked `nexus.secrets.json`. Confidence is 0 to 100.

### Part A: what theirs is

**A1. The 11 skills (confidence about 90 each)**
1. **scanner** (`scan.py`, 1083 lines):
   - Reads Nasdaq Trader symbol lists (`scan.py:85`) and Yahoo spark and v8 chart (`:83`, `:229-235`).
   - `daily` mode tags 5 setups from daily closes: 20-day breakout, bull flag, MA20 reclaim, RSI<30, RSI bounce (`:516-539`).
   - `orb` mode uses 5-minute bars; the hit is the first closed bar above the first-15-minute range high (`:622-644`). Stage 2 confirms at most 200 charts (`:47`).
   - Writes `trader/universe.txt` and `trader/watchlist.json`.
2. **news** (`news.py`, 546):
   - Reads Yahoo RSS, SEC 8-K Atom feed and Yahoo chart (`:55-59`).
   - Tags headlines by regex keyword (`:77-88`, `:338-350`) and keeps a seen-state file. No scoring and no signal.
3. **entry** (`entry.py`, 960):
   - Reads Yahoo 1-minute or 5-minute bars.
   - Fires on the first closed bar above the opening-range high or above a given level, optional volume multiple, window 09:45 to 15:30 (`:12-31`, `:408+`). Long only.
   - Hard-coded NYSE holidays cover 2026 and 2027 only (`:74-101`).
4. **exit** (`exit.py`, 735):
   - Stop = range mid, range low, price, percent or K x ATR14. Target = N x R, default 2R. Flat by 15:55 (`:13-37`).
   - Writes `trader/plan.json`.
5. **timemachine** (`timemachine.py`, 956):
   - Uses 60 days of 5-minute bars for one symbol (`:60`).
   - Runs 10,000 Monte Carlo replays of one trade's session, plus the same opening-range rule on each past session (`:349-424`, `:451-490`).
   - Prints odds and a verdict (`:631-665`).
6. **budget** (`size.py`, 881):
   - No network. Whole shares = floor of the smallest of max-loss/risk-per-share, position cap, max order, and cash minus buffer (`:16-23`, `:305-416`).
   - Writes an Alpaca-shaped bracket order JSON.
7. **risk** (`check.py`, 819):
   - No network. PASS or BLOCK per order: stop present, loss at stop, reward:risk, daily loss, trades per day, entry window, optional PDT guard, duplicates (`:560-660`).
   - Writes `risk.json` with an order fingerprint (`:240-251`).
8. **broker** (`ticket.py`, 720):
   - No network and no broker call (`:4-5`).
   - Renders tickets and a yes-parser (`:168-176`, `:271-297`, `:500-520`), keeps a log in `broker.json`, and builds a flatten ticket.
   - The AI places orders through Alpaca's MCP server (`SKILL.md:35-46`, `:148-149`).
9. **alerts** (`alerts.py`, 787):
   - Rule types: above/below, stop, target, pct move, opening bell, time (`:18-32`).
   - `check` is a one-pass poll, not a daemon. The SKILL says to run it on `/loop` or a scheduled task (`SKILL.md:108-109`).
   - Yahoo quotes. Holidays cover 2026 and 2027 only.
10. **analyst** (`facts.py`, 548):
    - Reads SEC XBRL facts (`:15-20`).
    - Computes quarterly revenue, margins, EPS and growth, with Q4 derived (`:22-32`).
    - "Never says buy" (`:39`).
11. **pelosi** (`ptr.py`, 566):
    - Reads House Clerk index and PTR PDFs (`:48-50`).
    - Parses `pdftotext` output through `subprocess` (`:337-346`).
    - If `pdftotext` is missing, the SKILL tells the AI to read the PDF itself (`SKILL.md:91-92`).
    - Keeps seen-state in `trader/state/pelosi.json`.

**A2. Orders (confidence 85 to 93)**
- No Python places, cancels or modifies an order. The only network code is read-only GET to data sites.
- The AI places orders by calling the Alpaca MCP tool `place_stock_order`. Paper or live is the env var `ALPACA_PAPER_TRADE` in the user's Claude Desktop config (`SKILL.md:82`). The AI is also told to call `cancel_order_by_id` on bracket legs (`:169-172`). The alternative is an IBKR connector where the user approves in IBKR (`:127-136`).
- The three stated gates are (`SKILL.md:22-31`):
  - a risk PASS for that exact order today;
  - a typed "yes";
  - the client's Allow once/Deny card, which exists only if the user set the tool to "Needs approval".
- **Claim vs code:** gates 1 and 2 are enforced only when `ticket.py` is run, and nothing forces the AI to run it. The "yes" is a string the AI passes as `--reply` (`ticket.py:500-516`). README's "nothing in this pack can place an order on its own" is true of the Python only.
- `"paper": true` in config only labels tickets (`ticket.py:355-356`, `check.py:403-404`). It does not select the account.
- "Never from a scheduled task" (`SKILL.md:197`) is prose only. Other skills recommend `/loop` and background runs (`trader-entry/SKILL.md:83`, `trader-news/SKILL.md:76`).

**A3. Intraday or daily.** Intraday on the whole trade path: 5-minute bars, optional 1-minute (`entry.py:70`). The scanner `daily` mode and the alerts quotes use 1-day. Trades are flat by 15:55. Confidence 95.

**A4. Backtest and the Time Machine**
- There is no equity curve, benchmark, costs, tax or P&L backtest. Grep for profit, expectancy, Sharpe, slippage and commission finds none used. Confidence 92.
- What the Time Machine does: the plan's entry price walks forward by random draws of (o,h,l,c)/prev-close from the same time-of-day slot (plus or minus 2) of past sessions. Stop is checked before target in the same bar (`:349-424`).
- Ways it can mislead:
  1. **No costs at all** (95). A gap through the stop still counts exactly -1R (`:33-34`).
  2. **One symbol, 60 sessions, minimum 20** (`MIN_SESSIONS`, `:89`). The README example history is 33 triggers (95).
  3. **In-sample.** The pool and the history use the same sessions (90).
  4. **Independent resampling** (`:367-380`). It loses trend, volatility clustering and overnight gaps, and the pool's own 60-day drift stays in (85).
  5. **No look-ahead.** Sessions on or after the plan date are dropped (`:318-330`) and the in-progress bar is dropped. This one is clean (90).
  6. **Survivorship and hindsight.** The universe is today's Nasdaq list (`scan.py:85`) and the symbol is picked after it is already moving (80).
  7. **"Neither" is large.** About 45% in their example. The verdict ignores those and only adds a note over 40% (`:665-678`).
- Their SKILL is honest in tone ("never round a coin flip into an edge", `SKILL.md:142`).
- Claims checked: "10,000 plus every past day" is true. "Never mixes today's bars into the pool" is true.

**A5. Tests**
- Framework is `unittest`. There is no CI file.
- Counts by `def test_`: timemachine 47, risk 43, entry 39, scanner 36, budget 31, alerts 30, broker 18, news 17, pelosi 16, exit 14, analyst 13, repo 11. Total 315.
- They test code behaviour and reproduction of the example numbers on fixtures (`test_timemachine.py:88`, `:104`), plus repo shape and Python 3.8 syntax (`test_repo.py`). None tests profitability. Confidence 92.

**A6. Risk limits**
- Numbers are in `trader-budget/config.example.json:3-24` and repeated as `DEFAULTS` (`check.py:70-75`, `size.py:62-85`):
  - per-trade loss $50, daily loss $150;
  - 3 trades and 10 orders a day;
  - position cap 75%, max order $4,000, cash buffer 10%;
  - min reward:risk 1.0, stop required;
  - window 09:45 to 15:30, flat by 15:55;
  - no options, margin or shorting.
- They exist only as verdicts when the scripts are run. The limits file is plain JSON the AI can edit; "never change a limit" is prose (`trader-risk/SKILL.md:114-115`).
- Daily-loss and trade counts depend on `broker.json`, which the AI writes via `ticket.py result` (`SKILL.md:150-154`).
- There is no drawdown limit, permanent stop or kill switch. The daily limit counts planned loss at the stop, not actual P&L.

### Part B: the map
Ours is daily-bar, paper and sim only.

| Row | Theirs | Ours | Verdict | Reason |
|---|---|---|---|---|
| Data intake | Yahoo unofficial 1m/5m/1d, Nasdaq lists, SEC, House (`scan.py:83-85`, `news.py:55-59`, `facts.py:53-56`) | Alpaca IEX daily (`engine/fetch.py`, `docs/specs/fetch.md`) | they have more | Intraday and wide universe. Ours has one vendor, daily. |
| Data checks | Drops null or partial bars (`scan.py:610-621`, `timemachine.py:271-330`) | Validated CSV, `known_at`, clock gate, SHA pins, second-source cross-check (`engine/data.py`, `engine/provenance.py`, `verify-data.yml`) | we have more | Ours compares sources and stamps time. |
| Signal or rule | Screens (`scan.py:516-539`), ORB (`entry.py:12-21`); no exit for daily setups | Full strategies (`engine/strategies.py`, `engine/baselines.py`) | not comparable | Screens versus target-weight rules. |
| Position sizing | From stop distance (`size.py:305-416`) | Weights, vol target, and the governor's risk-per-trade check (`engine/strategies.py`, `engine/governor.py`) | they have more | Ours has no stop-based sizing. |
| Risk limits | Per-trade, daily, trades, R:R, window; not enforced at the order call (`check.py:70-75`) | Position cap, daily stop, de-risk, halt, permanent stop, latches (`config/limits.yaml`, `engine/governor.py`, `engine/safety.py`) | we have more | Ours is in code. Their R:R and window checks are intraday-only. |
| Order placement | AI calls MCP: bracket, limit, cancel (`SKILL.md:35-46`) | Paper-locked adapter, market only (`engine/alpaca_adapter.py:166-177`) | not comparable | Different design. Bracket legs exist only in theirs. |
| Record of orders | AI-written JSON (`ticket.py:127-135`) | Hash-chained ledger and reconcile (`engine/ledger.py`, `engine/reconcile.py`) | we have more | Ours is tamper-evident. |
| Simulation or backtest | One-trade Monte Carlo (`timemachine.py:349-490`) | Costed multi-year backtest and forward sim (`engine/backtest.py`, `engine/broker.py`, `scripts/forward_sim.py`) | we have more | |
| Costs and tax | None | `config/costs.yaml`, `engine/tax.py` | we have more | |
| Evidence | Seeded replay only | Trials, deflated Sharpe, PBO, holdout, bootstrap (`engine/trials.py`, `engine/overfit.py`, `engine/holdout.py`, `engine/montecarlo.py`) | we have more | |
| Alerts | Price and time (`alerts.py:18-32`) | Run-failure issues (`scripts/alerts.py`, `heartbeat.yml`) | not comparable | |
| News or filings | Tagger, 8-K, XBRL, PTR | None (`CHARTER.md` s2, ADR-0012) | they have more | Dropped by decision. |
| Human control and stop | Per-order yes, no stop file (`SKILL.md:22-31`) | `config/STOP`, latches, owner arms (`engine/stop.py`, `engine/safety.py`) | not comparable | Opposite design (ADR-0013). |
| Tests and CI | 315 tests, no CI | About 1,565 `def test_` plus node tests and CI (`tests/`, `tests.yml`) | we have more | Counts by grep. |
| Secrets | Keys in plain-text Desktop config (`SKILL.md:65-96`) | Env only, vault and scan scripts (`engine/envkeys.py`, `scripts/secrets-*.mjs`) | we have more | |

"They have more" rows: 3. Confidence is 85 on the clear rows and 75 on the "not comparable" rows (judgement calls).

### Part C: what they have that we do not
Licence is MIT (`LICENSE:1-21`, copyright 2026 Jake Schincariol). Reusing or modifying code is allowed. The one condition is to keep the copyright and permission notice in copies or substantial portions (`LICENSE:12-13`), with no warranty. If code is copied, a notice file is needed. Ideas need none. `engine/montecarlo.py:1-5` is our own implementation of the idea (ADR-0028 item 4). Not legal advice.

| # | Feature | Cost | Files | Touches | Intraday or scope |
|---|---|---|---|---|---|
| C1 | 1m/5m intake with closed-bar rules | L | `engine/fetch.py`, `engine/data.py` | `CHARTER.md` s3, ADR-0014, ADR-0009 | **owner question** (intraday) |
| C2 | Opening-range breakout with stop and target | L | `engine/strategies.py`, `engine/backtest.py` | `CHARTER.md` s2, s4; `docs/specs/strategies.md:144` | **owner question** (day trading) |
| C3 | Daily screens (20d breakout, RSI, flag, MA reclaim) | S-M | `engine/strategies.py`, `config/candidates.yaml` | ADR-0011, ADR-0036 | No new data. An exit must be chosen. |
| C4 | 5,900-name universe | M | `engine/fetch.py` | `CHARTER.md` s2, s3 | **owner question** if it drives real choices (survivorship) |
| C5 | Sizing from stop distance | S-M | `engine/strategies.py`, `engine/governor.py` | ADR-0017 | Needs a rule with a planned exit. |
| C6 | Bracket and limit orders | M | `engine/broker.py`, `engine/alpaca_adapter.py` | ADR-0013, ADR-0038 | Paper only. Needs a gap-through-stop rule. |
| C7 | Min reward:risk, trades per day, entry window | S | `engine/governor.py`, `config/limits.yaml` | `CHARTER.md` s4, s9 | **owner question** (limits are the owner's). No favourite. |
| C8 | Price alerts | S | `scripts/alerts.py` | ADR-0022 | Not needed. |
| C9 | News tags, 8-K, XBRL, congress trades | M each | new fetchers | `CHARTER.md` s2, ADR-0012 | **owner question** |
| C10 | One-trade path simulator | M | `engine/montecarlo.py` | ADR-0028 item 4 | Intraday. Low value. |
| C11 | Typed-yes ticket | S | none | ADR-0013 | **owner question** only if ADR-0013 is reopened. |

### Part D: safety if installed (`.claude-plugin/plugin.json`, `"skills": "./"`)
1. **Credentials**
   - No Python reads or writes keys. The only environment read is `SEC_USER_AGENT` (`facts.py:80`, `news.py:149`).
   - `trader-broker/SKILL.md:65-96` and `claude_desktop_config.example.json:9-12` have the user paste Alpaca keys into a plain-text Desktop config. Prose says "never in chat" (`:91-93`, `:198`). **Medium.**
   - The SEC User-Agent is the user's name and email, sent to sec.gov (`facts.py:109`, `news.py:180`). **Low.**
2. **Broker and orders**
   - No Python broker calls.
   - **Unpinned `uvx alpaca-mcp-server` with keys in its env** (`SKILL.md:76-83`). ADR-0028 already flagged it. **High if live keys, medium for paper. Worst item.**
   - Place and cancel steps rely on the AI following prose and on "Needs approval" (`SKILL.md:100`, `:148-149`, `:169-172`). **Medium for paper, high for live.**
   - Going live is one env var (`SKILL.md:199`), with no code lock. Ours has `armed: false` and a paper-only adapter.
   - Option, crypto, close-all and cancel-all tools are "blocked" by prose only (`:104-107`).
3. **Network.** All GET, nothing sent beyond URL and headers. Browser-like User-Agent naming the tool and repo URL.
   - Yahoo: `scan.py:83/230`, `entry.py:255/269`, `exit.py:339/352`, `timemachine.py:189/198`, `alerts.py:201/255`, `news.py:55-56`. Low.
   - Nasdaq: `scan.py:85`. Low.
   - Stooq: `alerts.py:197`. Low.
   - SEC: `news.py:57-59`, `facts.py:53-56`. Low to medium.
   - House Clerk: `ptr.py:48-51`. Low.
   - No telemetry, webhooks or other hosts found. IBKR connector URL is in prose only (`SKILL.md:129-130`).
4. **Writes.**
   - Defaults are all under `./trader/` (`ticket.py:658-704`, `check.py:211-219`, `ptr.py:431-444`, `alerts.py:735-773`).
   - Flags `--out`, `--state`, `--metrics`, `--pdf-dir` and `--write` accept any path without validation (`scan.py:1035`, `facts.py:476`, `ptr.py:436`, `exit.py:658`). **Low.**
   - `subprocess.run(pdftotext)` is an arg list with no shell (`ptr.py:342`). Low.
5. **Instructions against our rules.**
   - AI places and cancels orders (`SKILL.md:148-149`, `:171-172`). Fine on paper under ADR-0028 item 5. A breach of `CLAUDE.md` if keys were real. Medium to high.
   - `/loop` and scheduled runs (`trader-entry/SKILL.md:83`, `trader-exit/SKILL.md:87`, `trader-news/SKILL.md:76`, `trader-alerts/SKILL.md:108-109`, `trader-pelosi/SKILL.md:82`). Low.
   - Nothing tells the AI to skip confirmation, move money or store keys.
6. **Prompt injection.**
   - None found in md, py and json. A non-ASCII grep (`LC_ALL=C grep -P`) was empty outside fixtures. No override phrases, HTML comments or base64.
   - Fixtures were not read, only grepped for "ignore previous/instruction/assistant/claude", with no hits.
   - Indirect channels exist by design: headlines, filing titles and PTR PDF text enter the AI's context, and `trader-pelosi/SKILL.md:91-92` says to read the PDF directly. **Medium if Alpaca tools are connected in the same session, otherwise low.**

### Part E: can their rule be simulated honestly?
Our `engine/backtest.py` is daily with next-open fills and target weights only. It has no stops, targets or intraday.

| Rule | From past bars only? | AI judgement left | Bars | Runs as is? |
|---|---|---|---|---|
| scanner daily screens (`scan.py:516-539`) | yes. Partly if the liquidity filter is used, because it reads current price and volume from spark meta (`scan.py:28-31`). | Which setup, whether to take it, hold period, exit (none given) | 1 day | No. A screen is not a position rule. It could be wrapped as one-symbol weights once an exit is chosen. The cross-sectional version does not fit `run_multi`. |
| ORB scan and entry (`scan.py:629-644`, `entry.py:12-21`) | yes, exact | Whether to act (news check), which hit | 5 min (1 min optional) | No. Needs intraday bars, clock gate and in-day stop and target. |
| entry `level` (`entry.py:17-18`) | yes | The level | 5 min | No. |
| exit stops and targets (`exit.py:13-25`) | yes. The same-bar stop/target tie is undefined (Time Machine counts stop first, `timemachine.py:371-374`). | Which stop rule and which R | 5 min | No. A daily version needs new gap and tie rules. |
| budget (`size.py`) | yes, but it is arithmetic, not a signal | Limits | n/a | No sizing hook. |
| timemachine, news, analyst, pelosi | no signal. Pelosi says a disclosure is "a reason to look at a chart" (`SKILL.md:~108-112`). | Everything | n/a | No. |

Every entry rule is codable from past bars. Judgement sits in choosing among hits, reading news, choosing stop and target, and acting. An honest test would have to fix the selection rule, the stop and target, and a cost model. None exists in the pack. Confidence 85.

### Other notes
- ADR-0028 (items 4 and 5) already covers this pack. Its evidence says 9 skills and the code were not read; this review covers them. I found nothing that contradicts it.
- README's "thousands of charts" holds for stage 1 only. Stage 2 confirms at most 200 (`scan.py:47`).
- Holiday tables cover 2026 and 2027 only (`entry.py:74-101`, `alerts.py:66+`, `timemachine.py:99-103`). Confidence 60 on how out-of-range years behave.
- Their README says FINRA removed the PDT minimum in June 2026. I cannot verify this and did not rely on it.

### Could not check
`timemachine.py` 495-593 and the render code; `ticket.py` 330-500 and 540-720 in full; full test bodies; fixtures and price data (not opened); Alpaca MCP 2.4.0 behaviour; depth of free minute bars; their README example numbers.