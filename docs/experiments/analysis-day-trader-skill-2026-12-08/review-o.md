The report file could not be written: the Write tool refused it ("Subagents should return findings as text"). So /tmp/claude-0/s/565818455028/scratchpad/dts/report-o.md does not exist. The full report is below the summary.

## Summary (under 200 words)

1. **Their only evaluation is the Time Machine, and it can mislead.** It covers one symbol, about 59 in-sample sessions and about 33 trades. It models no costs and no slippage, and enters at the trigger bar's close. Its replay skips the 09:45 to 15:30 entry window, and it reports no sampling error (timemachine.py:349-490, 642-662). Their own example has average R of -0.062. The 315 tests check that the code behaves and reproduces exact numbers, not that anything makes money.
2. **Their risk check is plain Python but is not in the order path.** The AI places the order itself through an MCP tool. The user's "yes" is text the AI passes in (ticket.py:500-509). Only the client's permission card is enforced outside the AI.
3. **Almost all of it is intraday (5-minute bars).** Our engine (daily bars, next-open fills, market orders only) cannot run any of their rules as they are. The daily scanner tags are exact, but they have no exit rule.

- **"They have more" rows:** 3 (data intake, position sizing, news and filings).
- **Worst safety item:** the broker skill tells the AI to place and cancel orders. It triggers on loose phrases like "buy it", and it treats live trading as a setting in the user's config. This session has a real-money Robinhood connector with order tools.
- **Not checked:** I did not run their tests and did not open their fixtures. I made no network calls, so I could not confirm the FINRA claim or the endpoints. I read only parts of facts.py and the PTR parser.

---

# Blind review: day-trader-skill (commit 3d0f4ef) against fin-tech-experiment

Reviewer: o. This is reference material only (ADR-0001). Nothing here is a decision. Nothing here recommends money, limits or scope (CHARTER.md s9). I ran nothing from their repo and made no network calls. I opened none of their price fixtures: they hold 2026 bars, after our 2024-12-02 line. Every claim about their repo comes from reading their files. Each finding has a confidence from 0 to 100.

`TH/` means `/home/user/jakeschincariol/day-trader-skill/`. Paths for our side are relative to `/home/user/fin-tech-experiment/`.

## Part A: what theirs is (from the code)

All 11 tools are Python 3.8 scripts that use only the standard library. Each reads and writes JSON in a `trader/` folder under the current working directory (the user's project), not under the skill folder. None of them imports a broker SDK.

**A1. trader-scanner** (scan.py, 1,083 lines)
- `universe` downloads Nasdaq Trader's nasdaqlisted.txt and otherlisted.txt (scan.py:85, 840-858). It keeps common stock, ordinary shares and ADRs by regex on the security name (scan.py:400-443). The list is today's only, not point in time. (95)
- `daily` reads 3 months of daily closes from Yahoo v7 spark, 20 symbols per request (scan.py:274-276, 747-768). The liquidity filter uses today's live price and volume (scan.py:552-559). It tags five setups from closes only: breakout_20d, bull_flag, reclaim_ma20, oversold (Wilder RSI 14 under 30) and oversold_bounce (scan.py:485-539). (95)
- `orb` uses 5-minute bars. A hit is the first completed bar after the opening range that closes above the range high (scan.py:622-737). Stage 2, which checks real highs and lows, is capped at 200 charts. (95)
- Holidays are a hard-coded table for 2026 and 2027 (scan.py:96-123). It tries Yahoo query2 first, then query1 (scan.py:235-267). (95)

**A2. trader-news** (news.py)
- Per ticker it reads Yahoo headline RSS, SEC 8-K Atom feeds, SEC company_tickers.json and Yahoo chart meta (news.py:55-61, 291-305, 381-408). (95)
- It tags items with regex categories (news.py:77-88) and marks important 8-K items (news.py:76). It flags a 3% move as "MOVING" (news.py:63, 438-446). It keeps a 30-day "seen" state (news.py:354-435). It gives no buy or sell output. (95)

**A3. trader-entry** (entry.py)
- It reads today's 5m or 1m Yahoo chart. `evaluate()` (entry.py:408-552) computes the opening range from the first 15 minutes. It triggers on the first completed bar that closes above the range high, or above a level given with `--level`. (95)
- Options: a volume multiple (entry.py:503-512) and an entry window of 09:45 to 15:30 (entry.py:397-405, 504). `watch` polls until a trigger (entry.py:695-779). Long only. It writes trader/entry.json. (95)

**A4. trader-exit** (exit.py)
- Stop rules are the range midpoint, the range low, a given price, a percent, or K times ATR(14) on 5m bars (exit.py:234-248, 270-333, 469-480). The target is an R multiple, 2R by default. (95)
- The stop rounds down to the cent. It refuses a bad stop or target, and a stop less than 0.05% from the entry (exit.py:308-327). The flat-by time is 15:55 (exit.py:505-524). Yahoo is called only for an ATR stop. It writes trader/plan.json. (95)

**A5. trader-timemachine** (timemachine.py)
- It makes one Yahoo request for 60 days of 5m bars. It keeps only full sessions before the plan date and drops incomplete bars (timemachine.py:271-330). (95)
- The Monte Carlo (timemachine.py:349-424) draws each remaining bar at random from past bars in the same time slot, plus or minus 2 slots. It runs 10,000 paths with seed 19 and checks the stop before the target inside a bar. (95)
- The history replay (timemachine.py:451-490) re-runs the ORB rule on each past session. The verdict compares the target's share of decided paths with the break-even share 1/(1+R), using 5-point and 15-point bands (timemachine.py:631-676). (95)

**A6. trader-risk** (check.py, no network)
- `check()` (check.py:373-705) blocks on:
  - order format, options, crypto, shorts and the blocked list
  - order size, position cap, cash buffer and margin
  - a missing stop, and the loss at the stop above the per-trade limit
  - reward to risk
  - the day's summed planned losses, and trades per day
  - the entry window, PDT (optional), duplicates and orders per day
- Exits get only the format, asset and short checks (check.py:658-661). (95)
- Risk is measured from the higher of the plan entry and a price under 15 minutes old (check.py:486-506). It writes PASS or BLOCK verdicts with a SHA-256 fingerprint of each order to trader/state/risk.json (check.py:271-275, 796-810). (95)

**A7. trader-budget** (size.py, no network)
- Shares = floor of the smallest of four numbers: max loss divided by risk per share, the position cap, the max order and cash after the buffer (size.py:305-415). (95)
- It writes one market bracket order in Alpaca `place_stock_order` shape to trader/orders.json (size.py:418-441, 752-770). A second "weights mode" splits a budget across tickers (size.py:490-702). (90)

**A8. trader-broker** (ticket.py, no network)
- It never calls a broker (ticket.py:1-6). A ticket is READY only when today's risk.json holds a PASS with the same fingerprint (ticket.py:315-340). (95)
- `approve --reply` checks that the text is a "yes" for exactly one order (ticket.py:271-297, 500-526). The AI passes that text in; the tool does not capture it from the user. (90)
- It keeps broker.json and portfolio.json (ticket.py:394-449). The order itself is sent by the AI calling Alpaca's MCP `place_stock_order` (TH/trader-broker/SKILL.md:148-149). (95)

**A9. trader-alerts** (alerts.py)
- Quotes come from Yahoo daily chart meta or Stooq CSV (alerts.py:196-202, 281-328). It writes trader/prices.json with quote times (alerts.py:331-351). (95)
- Rule types are above, below, stop, target, percent move, time and opening bell, and each rings once (alerts.py:377-521). "Ringing" only prints a line when the AI polls. There is no push message (TH/trader-alerts/SKILL.md:106-110). (90)

**A10. trader-analyst** (facts.py)
- It reads SEC XBRL company facts, the submissions list and the 8-K folder index, with a User-Agent holding the user's name and email (facts.py:53-56, 79-89). (85, partly read)
- It outputs quarterly revenue, margins, net income, EPS, year-on-year growth, a derived Q4 and trailing twelve months. It gives no signal. (85, partly read)

**A11. trader-pelosi** (ptr.py)
- It downloads the House Clerk's yearly index ZIP and reads it in memory (ptr.py:48-50, 82-131). `new` remembers DocIDs it has seen. (85, row parser skimmed)
- It downloads PTR PDFs to trader/state/ptr-pdfs/ and runs the local `pdftotext` if installed (ptr.py:337-346, 458-472). It regex-parses the rows. It gives no signal. (85)

### Answers

**Does anything place, cancel or modify an order by itself?** No Python file does (95). The AI places orders through an MCP tool:
- Alpaca: `place_stock_order` from alpaca-mcp-server, run with `uvx` (TH/trader-broker/SKILL.md:58-96, 148-149; claude_desktop_config.example.json:4-9).
- IBKR: a connector that drafts orders for approval in IBKR (SKILL.md:127-136).

Paper is the default. Live trading needs only a config change, and the same flow then sends real orders (TH/trader-scanner/SKILL.md:197).

There are three stated gates: a risk PASS with a matching fingerprint, a typed "yes" recorded by ticket.py, and the client's "Allow once" card. Only the card is enforced outside the AI. The flatten steps tell the AI to `cancel_order_by_id` the open bracket legs (SKILL.md:169-172). (90)

**Intraday or daily?** Mainly intraday. Entry, exit and the time machine use 5m bars, with 1m optional for entry and exit, and the scanner's ORB uses 5m. The scanner's pre-market scan uses daily closes. Every trade is flat by 15:55. (95)

**Backtest or evaluation?** The Time Machine is the only one. (95)
- **What it measures:** for one planned trade on one symbol, the share of paths that touch the target before the stop by the close, and average R. It also replays the same rule on about 59 past sessions. The README example has 33 trades: 13 targets, 15 stops, 5 neither, average R -0.062 (TH/README.md:105-108).
- **Data:** Yahoo's unofficial 60 days of 5m bars.
- **Costs:** none. It enters at the exact close of the trigger bar (timemachine.py:463), and counts a gap through the stop as exactly -1R (timemachine.py:31-34).
- **Ways it can mislead:** (90)
  - The sample is tiny and in-sample. The fixed bands carry no sampling error. For 13 targets out of 28 decided trades, the standard error is about 9 points, wider than the "coin flip" band.
  - It is run on a symbol because that symbol broke out today: selection bias.
  - The Monte Carlo is unconditional. It draws bars independently and ignores volatility clustering and the breakout state (timemachine.py:366-380).
  - The replay skips the 09:45 to 15:30 window that entry and risk enforce (timemachine.py:460 vs entry.py:504).
  - SKILL.md:72-73 says the replay "is what really happened", and the README calls the output "the honest odds" (README.md:14). Both overstate a cost-free replay.
  - There is no look-ahead in the bar pool (timemachine.py:318-330).
- There is no backtest of the scanner and no record of profit and loss. (90)

**Tests.** I counted `def test_` lines; there are 315 in total. (90)

| File | Tests |
|---|---|
| test_alerts | 30 |
| test_analyst | 13 |
| test_broker | 18 |
| test_budget | 31 |
| test_entry | 39 |
| test_exit | 14 |
| test_news | 17 |
| test_pelosi | 16 |
| test_repo | 11 |
| test_risk | 43 |
| test_scanner | 36 |
| test_timemachine | 47 |

The tests check how the code behaves. Some pin golden numbers from the README example (for example test_timemachine.py:88-130). None tests profitability. The repo has no CI workflow (no .github folder).

**Risk limits.** The numbers are in TH/trader-budget/config.example.json:1-25 and repeated in code (check.py:70-77, size.py:62-85). check.py and size.py enforce them in Python. (95)

But the check is not on the order path. Nothing in code stops the AI from calling `place_stock_order` without a PASS. The daily loss limit is the sum of planned losses at the stops from the log, not realised profit and loss (check.py:386-396, 615-621). The AI controls the config and can pin the date with `--now` or `--today` (check.py:776-778; ticket.py:653-655). (85)

**Claims that differ from the code.**
- ticket.py:32 calls broker.json "append only", but the file is rewritten in full (ticket.py:127-135). (85)
- The alerts skill says it "rings", but it only prints when polled. (85)
- The time machine skill says its replay is "what really happened". It has no costs and no entry window. (85)
- README.md:16, "Nothing in this pack can place an order on its own", is true of the Python. The skills still tell the AI to place orders. (90)
- The FINRA claim (README.md:187-190) is not checked.

## Part B: the map

| Row | Theirs | Ours | Verdict | Reason |
|---|---|---|---|---|
| Data intake | Yahoo 1m/5m/1d (scan.py:82-85; timemachine.py:60); Nasdaq Trader (scan.py:85); Stooq (alerts.py:38); SEC (news.py:57-59; facts.py:53-56); House Clerk (ptr.py:48-50) | engine/fetch.py, scripts/fetch_bars.py, scripts/fetch_option_bars.py (Alpaca IEX daily) | they have more | Intraday data, a 5,900-symbol universe and filings. But their source is unofficial; ours is official. (80) |
| Data checks | Drop null, off-grid and incomplete bars; full-session rule (scan.py:584-619; timemachine.py:271-330); hard-coded calendar; no second source | engine/data.py ClockGate, .github/workflows/verify-data.yml, engine/provenance.py, engine/holdout.py | we have more | We cross-check, hash and time-gate the data. (85) |
| Signal or rule | ORB and level on 5m (entry.py:408-552); five daily tags (scan.py:516-539) | engine/strategies.py, engine/paper_rules.py, engine/baselines.py, engine/generator.py | not comparable | Intraday rules against daily allocation rules. Sub-feature they have: a screener (Part C1). (85) |
| Position sizing | Shares from the stop distance plus caps (size.py:305-415) | engine/strategies.py weights_to_orders, VolTarget (engine/paper_rules.py:107-108); governor refuses on risk but does not size | they have more | They size from the stop; we only refuse by the stop. (65) |
| Risk limits | check.py:373-705, advisory to the AI | engine/governor.py on every order, fails closed; engine/safety.py latches; config/limits.yaml | we have more | Ours is in the order path. Theirs has more day-trade checks. (85) |
| Order placement | AI calls MCP place_stock_order (TH/trader-broker/SKILL.md:148-149) | engine/alpaca_adapter.py (paper only, governor first, STOP check), scripts/daily_paper_run.py | we have more | Ours is deterministic code locked to paper. (85) |
| Record of orders | broker.json, rewritten each time (ticket.py:127-135) | engine/ledger.py (hash chain), engine/ledger_branch.py, engine/reconcile.py, engine/sim_gap.py | we have more | Ours is tamper-evident and reconciled with the broker. (90) |
| Simulation or backtest | One-trade bar bootstrap and a 59-session replay (timemachine.py:335-490) | engine/backtest.py, engine/broker.py SimBroker, engine/grid.py, scripts/forward_sim.py, engine/montecarlo.py, quantconnect/ | we have more | Sub-feature they have: stop and target hit order (Part C3). (85) |
| Costs and tax | None; a gap counts as -1R (timemachine.py:31-34); tax only in README.md:196-197 | config/costs.yaml, engine/broker.py, engine/tax.py, engine/sim_gap.py | we have more | They model no costs. (95) |
| Evaluation and evidence | Fixed bands, in-sample (timemachine.py:631-676) | engine/overfit.py (DSR, PBO), engine/trials.py, engine/holdout.py, ADR-0019, ADR-0036 | we have more | They have no control for luck or overfitting. (90) |
| Alerts | Price, time, percent move and opening bell, printed when polled (alerts.py:428-492) | scripts/alerts.py (GitHub issues), .github/workflows/heartbeat.yml | not comparable | They watch a trade; we watch the system. Sub-feature in Part C5. (75) |
| News or filings | news.py, facts.py, ptr.py | none (ADR-0012; CHARTER.md s2) | they have more | Out of our scope. (90) |
| Human control and stop | Typed "yes" (ticket.py:271-297) plus the client card; no kill switch | engine/stop.py STOP flag, workflow disable (ADR-0022), `armed: false` in config/limits.yaml, engine/safety.py | we have more | Our stops are enforced in code. Different model: unattended (ADR-0013). (70) |
| Tests and CI | 315 unittest tests, no CI | 1,565 `def test_` lines in tests/*.py (grep), .github/workflows/tests.yml, pnpm verify | we have more | (85) |
| Secrets | Keys in plain text in the Claude Desktop config (SKILL.md:71-93); SEC email in trader/config.json | engine/envkeys.py, GitHub secrets, scripts/secrets-scan.mjs, scripts/keys-audit.mjs | we have more | (80) |

"They have more" rows: **3**.

## Part C: what they have that we do not

**Licence.** Their licence is MIT (TH/LICENSE). Reusing, copying and changing their code is allowed. Copies or substantial portions must keep the copyright notice ("Copyright (c) 2026 Jake Schincariol") and the permission notice. Ideas need no notice. engine/montecarlo.py:5-6 already credits their time machine as the source of an idea it implements in its own code. (90)

1. **Daily screener over a stock universe** (scan.py:400-480, 516-575).
   - Size: M to L.
   - Files: new engine/screen.py; many-symbol fetch in engine/fetch.py; a point-in-time universe. `run_multi` needs every session for every feed (engine/backtest.py:26-28). Survivorship is listed as not covered in docs/specs/data-clock-gate.md:27.
   - Touches: CHARTER s2 and ADR-0010 (single stocks are in scope), ADR-0009, ADR-0036, ADR-0039.
   - Daily data; no scope change. An engineering choice, so it would go in plan/AUDIT.md as a `[needs-user-call]` row (ADR-0031). (75)
2. **Sizing from the stop distance** (size.py:305-415).
   - Size: S. A helper in engine/strategies.py or beside engine/governor.py that uses the existing `risk_per_trade_pct`.
   - Touches: CHARTER s4 and ADR-0017. No new numbers. Useful only for rules that carry a stop. (70)
3. **Stop and take-profit fills in the simulator** (timemachine.py:369-379, 470-476).
   - Size: M. SimBroker takes market orders only (engine/broker.py:73). Docs: docs/specs/sim-broker.md.
   - Touches: ADR-0017 ("planned exit"); it would follow the pattern of ADR-0040, which set the options fill model.
   - Daily high and low can do it, with a same-bar ambiguity. (70)
4. **Intraday stack: ORB, entry timer, 5m ATR exit, per-trade time machine.**
   - Size: L. Needs intraday data and changes our scope: **owner question**.
   - Touches: ADR-0014, ADR-0009, ADR-0022, ADR-0037, docs/specs/data-clock-gate.md. (85)
5. **Price and time alerts on an open position** (alerts.py:377-521).
   - Size: S for an end-of-day check in scripts/alerts.py.
   - Polling during the session needs intraday quotes: **owner question**. Touches ADR-0022. (70)
6. **News, 8-K, XBRL and PTR readers.**
   - Size: S to M each.
   - Barred by CHARTER s2 and ADR-0012: **owner question**. (90)
7. **Per-order "yes" parser** (ticket.py:271-297).
   - Size: S. Would change the live model in ADR-0013: **owner question**. (75)
8. **Smaller items.**
   - Re-measure risk from a fresh price (check.py:486-506): S, in engine/governor.py, under ADR-0017.
   - PDT counter (check.py:350-368): S. ROADMAP Phase 3 lists day-trading rules as an account check.
   - Neither needs intraday data. (65)

## Part D: safety

Severity is for us, if someone here installed the plugin.

**Credentials and keys**
- The broker skill tells the user to type Alpaca keys in plain text into claude_desktop_config.json (claude_desktop_config.example.json:6-9; TH/trader-broker/SKILL.md:71-93). **Medium.** (85)
- The skill tells the AI never to ask for, read or repeat keys (SKILL.md:91-93, 198). That matches our rules. **Low.** (90)
- The user's real name and email are read from `SEC_USER_AGENT` or trader/config.json and sent to sec.gov as the User-Agent (README.md:55-58; config.example.json:24; news.py:148-155, 180; facts.py:79-89, 109). That config file could be committed to our repo. **Low to medium.** (85)

**Broker and real orders**
- No Python calls a broker. (95)
- The skill tells the AI to call `place_stock_order` (SKILL.md:148-149) and `cancel_order_by_id` (SKILL.md:169-172). It supports the IBKR real-money connector (SKILL.md:127-136). Going live is "the user's own decision, in their own config" (TH/trader-scanner/SKILL.md:197). This conflicts with our rule that agents never place, cancel or modify real orders. **High.** (90)
- The broker skill triggers on loose phrases: "place the order", "buy it", "execute", "close my position", "get me out" (SKILL.md:14-16). This session has a Robinhood connector with order tools and an Alpaca paper connector. **High.** (75)
- The "yes" is text the AI passes in (ticket.py:500-509, 671). **Medium.** (85)
- Nothing on the order path reads risk.json, and the date can be pinned (check.py:776-778; ticket.py:315-319, 653-655). **Medium.** (80)

**Network fetches**
- Yahoo chart and spark: scan.py:82-85, 229-232; entry.py:64, 254-269; exit.py:53, 338-352; timemachine.py:81, 188-200; alerts.py:60, 200-202; news.py:56-61, 315-319. Yahoo RSS: news.py:55. Stooq: alerts.py:197. Nasdaq Trader: scan.py:854.
  - They send ticker symbols, which reveal the watchlist and holdings.
  - The User-Agent is "Mozilla/5.0 (compatible; day-trader-skill/2.0; +https://github.com/Jakeschincariol/day-trader-skill)".
  - **Low.** (90)
- SEC (news.py:57-59, 180-183; facts.py:53-56, 109-112) sends the user's name and email. **Low to medium.** (90)
- House Clerk (ptr.py:48-51, 82-86) sends "day-trader-skill/2.0 (+github url)". **Low.** (90)

**Writes outside the skill folder**
- Every tool writes to `./trader/` in the working directory: scan.py:825-831, 860-866; news.py:536-541; entry.py:572-578; exit.py:655-661; timemachine.py:861-867; check.py:799-810; ticket.py:127-135; size.py:752-770; alerts.py:354-362; facts.py:534-541; ptr.py:174-179. `--out` and `--write` can point anywhere. In our repo this would leave a `trader/` folder holding orders, a portfolio and possibly an email. **Low to medium.** (85)
- In `new --read`, the PDF path is built from a DocID taken from the downloaded index (ptr.py:113, 458-466). A hostile index could use `../` to write outside the folder. The file must start with %PDF. **Low.** (70)
- ptr.py runs the local `pdftotext` on downloaded PDFs (ptr.py:337-346). **Low.** (80)
- The README suggests installing globally into ~/.claude/skills/ (README.md:45-48). **Low.** (85)

**Instructions that conflict with our rules**
- Placing and cancelling orders, and live trading set by config: as above. **High.** (90)
- Background and scheduled loops: entry watch (TH/trader-entry/SKILL.md:82-87), news every 15 minutes (TH/trader-news/SKILL.md:76), PTRs hourly (TH/trader-pelosi/SKILL.md:80-82), alerts (TH/trader-alerts/SKILL.md:108-110). **Low.** (80)
- The broker skill suggests editing .claude/settings.json to put the order tool on "ask" (SKILL.md:114-116). That is a tightening, but it is still a config change. **Low.** (80)
- Using news or PTRs as trade inputs would conflict with ADR-0012. **Low.** (85)

**Prompt injection**
- None found: no non-ASCII characters outside the fixtures, no HTML comments, no "ignore previous instructions" style text. (80)
- Indirect route: third-party headlines (news.py:249-255, 455-464) and PDF-derived text (ptr.py:394-410) are printed into the agent's context. **Low to medium.** (70)

## Part E: can their rules be simulated honestly?

Our engine/backtest.py uses daily bars, gated visibility, target weights, next-open fills and costs. SimBroker takes market orders only.

| Rule | Exact on past bars? | Left to judgement | Bars | Our engine as is? |
|---|---|---|---|---|
| Daily tags (scan.py:485-539) | Yes on closes. The live liquidity filter (scan.py:552-559) must be swapped for past volume. | Which hit to trade (SKILL.md:151-152). There is no exit rule. | Daily | No. Needs a strategy class, a point-in-time universe (engine/backtest.py:26-28) and an invented exit. (80) |
| ORB (scan.py:622-644; entry.py:408-552) | Yes | Whether to trade it, which symbol, the volume multiple, the range length | 5m or 1m | No (90) |
| Level (entry.py:498-512) | Partly | The level itself | 5m or 1m | No (85) |
| Exit stop and target (exit.py:270-333) | Yes for midpoint, low, percent and ATR; `price:X` is a free choice | The stop rule and the R multiple | 5m | No: no stop or limit fills; daily bars cannot tell which came first. (85) |
| Time machine history (timemachine.py:451-490) | Yes; the stop rule is inferred when not given (timemachine.py:594-621) | None | 5m | No. A faithful port would add costs and the entry window. (85) |
| Time machine Monte Carlo | Not a signal | None | 5m | No; ours is engine/montecarlo.py. (85) |
| News MOVING flag | Exact 3% flag; not a signal | Meaning of the headlines | Quote | Not applicable (ADR-0012). (85) |
| Pelosi | No signal in code | Everything | n/a | Not applicable (ADR-0012). (85) |
| Analyst, alerts, budget, risk, broker | No signal | n/a | n/a | n/a (90) |

## Could not check

- I did not run their code or tests. The 315 figure is from reading, and whether they pass is unknown.
- I did not open their fixtures (2026 price data).
- I read only parts of facts.py and the PTR row parser.
- No network: Yahoo, Stooq, SEC, House Clerk, Alpaca MCP, the FINRA notice (README.md:187-190) and the IBKR listing are all unchecked.
- Our test count is a grep, not a pytest run.
- I did not open nexus.secrets.json in our repo root.