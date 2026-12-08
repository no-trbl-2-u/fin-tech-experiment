# The day-trader-skill pack against this project (2026-12-08)

Reference material, not a decision (ADR-0001). Asked for by the owner on 2026-12-08. Nothing here changes a rule, a limit, a plan file or a config file. Nothing from their repository was run, installed or copied. No rule was tried, so the attempt count does not move. No price data was loaded, from either side.

Their repository: `github.com/Jakeschincariol/day-trader-skill`, pinned at commit `3d0f4ef6986f4984b7c6bd46f7ff4f87744c3abd`. Paths written `TH/...` are in that commit. Its files were treated as untrusted text: read, never executed, and no instruction in them was followed.

ADR-0028 (Accepted, 2026-12-06) already covers this pack: the Monte Carlo idea was borrowed (item 4), and the owner may install the pack for manual paper play, with results that do not count and no live keys (item 5). That ADR read only the README and two `SKILL.md` files. This file reads the code.

Each number carries a source and a confidence from 0 to 100.

## Method

| Step | Who | What |
|---|---|---|
| Claim check | this session | GitHub search API, a local clone, their `LICENSE` |
| Map and safety, twice, blind | reviewer S (Sonnet), reviewer O (Opus) | Same brief, neither saw the other. Reports: `analysis-day-trader-skill-2026-12-08/review-s.md`, `review-o.md`; brief: `brief.md` |
| Outside facts | web research agent | Papers, FINRA, Alpaca docs, third-party reviews. Report: `analysis-day-trader-skill-2026-12-08/sources.md` |
| Spot check | this session | 14 cited line ranges re-read in the clone; all matched |
| Reconcile | this session | Rows where S and O differ are marked |

What shows this is right, other than the authors: the two blind reviews agree on the three "they have more" rows, on every safety finding in the table below, and on the count of 315 tests. Their own tests pin the example numbers quoted here (`TH/tests/test_timemachine.py:88-130`). Every claim cites a file and line that anyone can open at the pinned commit.

## Short answers to the four questions

| Question | Answer | Conf |
|---|---|---|
| 1. Are we doing something similar? | No. Both use Claude, trading rules and an Alpaca paper account. Theirs helps a person day trade one stock at a time on 5-minute bars, and the person approves each order. Ours runs daily rules unattended on paper and tests whether a rule beats SPY after costs. | 90 |
| 2. What can we use? | Five small pieces fit our scope (list below). The rest needs an owner decision on scope first: intraday data, day trading, news and filings, a wide stock universe. | 80 |
| 3. Should we simulate it? | It cannot run in our engine as it is: their trade path needs 5-minute bars and stop and target fills, and our engine has daily bars and market orders only. Whether to build that is a scope and cost question for the owner. A protocol is written below; nothing was run. | 85 |
| 4. Is ours worse or better? | Not answerable on results: neither has shown a profit. Their pack publishes no return claim and no rerunnable trade record. Our rule in force fails the return limb against SPY in the tuning window (2.212 against 2.457; `analysis-loop-tightening-2026-12-08.md`). On checks, ours has more in 8 to 10 of 15 areas and theirs in 3. | 85 |

## 1. The claim: "highest rated and simplest"

| Fact | Value | Source | Conf |
|---|---|---|---|
| Stars | 11,425 | GitHub search API, 2026-12-08 | 95 |
| Forks, open issues, open pull requests, watchers | 2.8k, 54, 31, 164 | github.com page, read by the research agent 2026-12-08 | 85 |
| Commits, authors | 1 commit, 1 author, 2026-10-20 | local clone, `git log` | 99 |
| Licence | MIT, copyright 2026 Jake Schincariol | `TH/LICENSE` | 99 |
| Size | 85 files, 11 skills, one Python file each, standard library only | local clone; reviews S and O | 90 |
| Rank among Claude trading skill packs | First by stars for the searches "day trader skill" and "trading skills claude". Next: `tradermonty/claude-trading-skills` 10,265 | GitHub search API | 85 |
| Rank among AI trading repositories | Not first. `TauricResearch/TradingAgents` 125,807; `freqtrade/freqtrade` 57,686; `HKUDS/Vibe-Trading` 39,832; `QuantConnect/Lean` 22,935 | GitHub search API | 90 |
| Star history | 3.7k on 2026-10-31, 7,747 on 2026-11-14, 10.1k on 2026-11-29 | third-party snapshots in `sources.md` item 5 | 70 |
| Whether the stars are organic | Not assessed by anyone | `sources.md` item 5 | n/a |
| Published trade log or backtest that can be rerun | None. One seeded example (TSLA, 2026-10-19, seed 19) | `TH/README.md:96-108`; `TH/trader-timemachine/SKILL.md:116-131` | 90 |
| Profit or win-rate claim in the README | None. It says "Most people who day trade lose money" | `sources.md` item 5 | 90 |
| Independent hands-on evaluation | None found. Four third-party pages reviewed the documents only, and one says "I have not run the scripts myself" | `sources.md` item 5 | 75 |

So "highest rated" holds inside a narrow class (Claude skill packs for trading) and not for AI trading tools at large. "Simplest" is fair: it is small and has no dependencies. A star count measures attention, not results. The pack is 7 weeks old with one commit.

Their own example, which is the only result they print: the opening-range rule fired 33 times in 59 sessions, with 13 targets, 15 stops and 5 neither, and an average of -0.062 R per trade before any cost (`TH/trader-timemachine/SKILL.md:129-130`). The target in that example is 1R, so break-even is 50% of decided trades. They got 13 of 28, which is 46%. With 28 trades the sampling error is about 9 points, so the example cannot tell a small edge from a small loss (conf 85).

## 2. The map

Verdicts: "more" means more capability or more enforcement in that area. Both reviewers filled this table blind.

| Area | Theirs | Ours | S | O |
|---|---|---|---|---|
| Data intake | Yahoo 1-minute, 5-minute and daily bars (unofficial), Nasdaq symbol lists (about 5,900 names), SEC, House Clerk | Alpaca IEX daily bars (`engine/fetch.py`) | they have more | they have more |
| Data checks | Drops null and partial bars; hard-coded holidays for 2026 and 2027 | Clock gate, hashes, second-source cross-check (`engine/data.py`, `engine/provenance.py`) | we have more | we have more |
| Signal or rule | Opening-range breakout on 5-minute bars; 5 daily screens with no exit rule | Full daily allocation rules (`engine/strategies.py`, `engine/paper_rules.py`) | not comparable | not comparable |
| Position sizing | Shares from the distance to the stop, then caps (`TH/trader-budget/size.py:305-415`) | Target weights and a vol target; the governor refuses on risk per trade but does not size | they have more | they have more |
| Risk limits | Per-trade, daily, count and window checks in Python (`TH/trader-risk/check.py:373-705`), run when the AI chooses to run them | Governor on every order, fails closed (`engine/governor.py`, `engine/safety.py`) | we have more | we have more |
| Order placement | The AI calls a broker tool: bracket, limit and cancel | Code locked to paper, market orders only (`engine/alpaca_adapter.py`) | not comparable | we have more |
| Record of orders | A JSON file the AI rewrites | Hash-chained ledger, reconciled with the broker (`engine/ledger.py`, `engine/reconcile.py`) | we have more | we have more |
| Simulation | One trade, one symbol, 60 sessions | Multi-year backtest and a daily forward simulation | we have more | we have more |
| Costs and tax | None | `config/costs.yaml`, `engine/tax.py` | we have more | we have more |
| Evidence | Fixed bands on an in-sample replay | Trial count, deflated Sharpe, overfit check, sealed holdout | we have more | we have more |
| Alerts | Price and time alerts on a trade, printed when polled | Run-failure alerts on the system | not comparable | not comparable |
| News and filings | Headline tagger, 8-K feed, company facts, congress trades | None, by decision (ADR-0012) | they have more | they have more |
| Human control and stop | A typed yes per order and the client's approval card; no kill switch | STOP flag, latches, `armed: false`, workflow disable (ADR-0013, ADR-0022) | not comparable | we have more |
| Tests and CI | 315 tests, no CI | 2,903 tests pass in the local gate; CI on every pull request | we have more | we have more |
| Secrets | Keys typed into a plain-text desktop config | Environment only, with scan scripts | we have more | we have more |

Totals: "they have more" 3 and 3. "We have more" 8 (S) and 10 (O). "Not comparable" 4 (S) and 2 (O). The two split rows are order placement and human control, where the designs are opposite: theirs asks a person each time, ours is unattended behind a code gate (ADR-0013). Confidence 85 on agreed rows, 65 on split rows.

Intraday or daily: their whole trade path is intraday (5-minute bars, flat by 15:55). Only the pre-market scanner uses daily closes (conf 95). Real or paper: paper by default; live is one environment variable in the user's own config, with no code lock (`TH/trader-broker/SKILL.md:82`, `:199`; conf 90).

## 3. What is usable

Their licence is MIT: code may be copied or changed if the copyright and permission notice travel with it. Ideas need no notice. Not legal advice (conf 90).

Fits our scope today (daily bars, paper). None is adopted here; each would enter through `plan/pending/` like any other work.

| # | Piece | Their source | Size | Touches |
|---|---|---|---|---|
| U1 | Sizing from the stop distance, using the risk-per-trade limit we already have | `size.py:305-415` | Small | CHARTER s4, ADR-0017. No new number. Only useful for a rule that carries a stop |
| U2 | Stop and take-profit fills in the simulator | `timemachine.py:369-379` | Medium | `docs/specs/sim-broker.md`; needs a rule for a gap through the stop and for a bar that touches both |
| U3 | Daily screens as candidate rules (20-day breakout, flag, MA20 reclaim, RSI under 30, RSI bounce) | `scan.py:485-539` | Small to medium | ADR-0036. Their pack gives no exit, so the exit would be ours. Each variant adds 1 to the attempt count |
| U4 | Re-measure risk from a fresh price before an order | `check.py:486-506` | Small | `engine/governor.py`, ADR-0017 |
| U5 | Day-trade counter | `check.py:350-368` | Small | Low value now: see the FINRA row below |

Needs the owner first (scope, limits or money; CHARTER s9, `CLAUDE.md`):

| # | Piece | Size | Why it is the owner's |
|---|---|---|---|
| O1 | Intraday data intake (1-minute and 5-minute bars) | Large | The charter does not say whether intraday is in scope. ADR-0014 names intraday strategies as a reason to revisit where the system runs |
| O2 | Opening-range day trading with stop and target | Large | A new kind of strategy; needs O1 |
| O3 | A 5,900-name stock universe | Medium to large | Today's list only, so past tests would carry survivorship bias (`docs/specs/data-clock-gate.md:27`) |
| O4 | News tags, 8-K feed, company facts, congress trades | Small to medium each | ADR-0012 dropped news trading |
| O5 | New limits: minimum reward to risk, trades per day, entry window | Small | Limits are the owner's (CHARTER s4, s9) |
| O6 | A typed yes per order | Small | Would change the live model in ADR-0013 |

Outside facts that bear on these:

| Fact | Source | Conf |
|---|---|---|
| FINRA replaced the pattern-day-trader rule. The $25,000 minimum ended 2026-06-04 (Regulatory Notice 26-10; SEC Release 34-105226). Brokers may phase in until 2027-10-20. Their README states this correctly | finra.org/rules-guidance/notices/26-10; `sources.md` item 3 | 97 |
| Alpaca's free plan serves minute bars from IEX back to 2016. IEX is about 2.5% of market volume, so an opening range from IEX bars can differ from the full tape | docs.alpaca.markets; `sources.md` item 4 | 90 (data), 70 (effect) |
| Whether Alpaca paper accounts apply the new intraday margin checks | Not documented | 55 |
| Of 1,551 Brazilians who day traded for 300 days or more, 97% lost money and 1.1% earned more than the minimum wage | Chague, De-Losso, Giovannetti, "Day Trading for a Living?", SSRN 3423101 | 95, 85 |
| Fewer than 1% of day traders in Taiwan earned reliable profits net of fees | Barber, Lee, Liu, Odean, Journal of Financial Markets 18 (2014) 1-24 | 95 |

The two studies cover Brazilian futures and Taiwanese stocks, not US stocks with an AI helper. They set a prior, not a verdict on this pack (conf 60 that they transfer). ADR-0002 already rests on the same base rates.

## 4. Should we simulate it?

Not run. This is the protocol a fair test would need, and the case each way.

What can be coded from past bars alone:

| Their rule | Exact from past bars? | Left to the AI or the person | Runs in `engine/backtest.py` today? |
|---|---|---|---|
| Daily screens | Yes, on closes. The liquidity filter reads today's live price and must be replaced | Which hit to trade; the exit (none given) | No. Needs a strategy class and an exit we would invent |
| Opening-range entry | Yes | Whether to act, which symbol, volume multiple, range length | No. Needs 5-minute bars |
| Stop and target | Yes for midpoint, range low, percent, ATR | Which stop rule, which R multiple | No. No stop or limit fills |
| News, filings, congress trades | No signal in code | Everything | No (ADR-0012) |

The protocol, if the owner wants a test:

1. **Rule.** Fix every free choice in writing before any run: range length, stop rule, R multiple, volume multiple, and a mechanical way to pick the symbol. Their pack leaves the pick to judgement, so the tested thing is our reading of their rule, not their pack.
2. **Data.** 5-minute bars dated before 2024-12-02 only. Their Time Machine as shipped pulls the latest 60 days, which is all after that date. Running it unchanged would load data from the sealed window.
3. **Costs.** `config/costs.yaml` at 1x and 2x. Entry at the next bar's open, not at the trigger bar's close as theirs does (`timemachine.py:463`).
4. **Benchmark.** SPY buy-and-hold on the same dates (ADR-0007).
5. **Metric, fixed in advance.** The charter gate: total return and largest drop against SPY (CHARTER s1), after costs. Reported beside it: average R per trade with its interval.
6. **Attempt count.** Each fixed variant is one more attempt. The registry held 168 lines and 39 distinct rules on 2026-12-08 (`analysis-loop-tightening-2026-12-08.md`). More attempts raise the bar every later rule must clear (ADR-0036 limb 4).
7. **Build.** New intake, an intraday clock gate and a simulator with stop and target fills. Large.

| | Case for | Case against |
|---|---|---|
| Evidence | It would replace a guess with a costed number against SPY | Their own example averages -0.062 R before costs; the base rates above point the same way |
| Fidelity | Entry, stop and target are exact in code | The symbol pick is judgement, so the result tests our reading |
| Cost | Reuses the gate, costs and registry we have | A large build for a strategy type the charter has not put in scope |
| Side effects | Stop and target fills (U2) would be reusable | Raises the attempt count for every later test |

No favourite: this changes scope and spends the owner's allowance (rule 12).

A route that needs no build already exists: manual paper play under ADR-0028 item 5. Its results do not count, by that ADR.

## 5. Safety, if the pack were installed

Both reviewers found each row unless marked.

| Finding | Source | Severity for us | Conf |
|---|---|---|---|
| No Python in the pack calls a broker. Orders are placed by the AI through a broker tool (`place_stock_order`), and cancelled the same way (`cancel_order_by_id`) | `TH/trader-broker/SKILL.md:148-149`, `:169-172`; `ticket.py:1-6` | High with real keys, medium on paper | 93 |
| Of the three stated gates, two are not enforced in code. The risk pass is checked only if the AI runs `ticket.py`. The typed yes is a string the AI passes in. Only the client's approval card sits outside the AI, and only if the tool is set to "Needs approval" | `ticket.py:500-516`; `SKILL.md:22-31` | Medium | 88 |
| `"paper": true` in their config changes a label on the ticket. It does not choose the account | `ticket.py:355-356` | Medium | 90 |
| The broker skill loads on loose phrases: "buy it", "execute", "get me out" | `SKILL.md:14-16` | High in a session that has order tools (O only) | 75 |
| It installs `uvx alpaca-mcp-server` with no version pin, with keys in a plain-text config file | `SKILL.md:76-83` | High with live keys, medium on paper. ADR-0028 already notes this | 85 |
| The user's name and email are sent to sec.gov as the User-Agent, and stored in `trader/config.json` | `news.py:148-155`; `facts.py:79-89` | Low to medium | 85 |
| Every tool writes to a `trader/` folder in the working directory. Inside this repository that would add order and portfolio files | `ticket.py:127-135` and 10 others | Low to medium | 85 |
| A path built from a downloaded document id could write outside the folder | `ptr.py:113`, `:458-466` | Low (O only) | 70 |
| Risk limits are a JSON file the AI can edit; the date can be pinned by a flag | `check.py:776-778`; `ticket.py:653-655` | Medium | 80 |
| Hidden instructions to an AI in their files | None found: no non-ASCII text outside fixtures, no HTML comments, no override phrases | n/a | 80 |
| Indirect route: third-party headlines and PDF text are printed into the AI's context | `news.py:249-255`; `ptr.py:394-410` | Low to medium | 70 |

Two facts about our side that make the first and fourth rows matter:

- This project's rule is that agents do not place, cancel or modify real orders (`CLAUDE.md`). The pack's broker skill tells the AI to do both.
- The session that wrote this file has two broker connectors attached: an Alpaca paper connector whose order tool has the same name the pack tells the AI to call, and a Robinhood connector with order tools. Neither was called. Source: this session's tool list (conf 95).

ADR-0028's evidence line says the order skill "requires a risk pass, a typed yes and an approval card". The code reading narrows that: one of the three is enforced outside the AI. ADR-0028 names "the skill pack doing anything beyond its stated gates" as a reason to change the decision. Whether this finding meets that clause is the owner's call (question R1).

Not checked: their tests were not run; their fixtures were not opened (they hold 2026 prices); `facts.py` and the PDF row parser were read in part; the Alpaca tool's own behaviour was not tested.

## 6. Questions for the owner

A favourite is given only where the question is engineering or evidence (rule 11). None is given on scope, risk or money (rule 12).

**Scope**

| # | Question | Notes |
|---|---|---|
| S1 | Is intraday trading in scope, out of scope, or parked? | The charter is silent. O1 and O2 wait on this. No favourite |
| S2 | Does ADR-0012 (no news trading) stay as it is? | O4 waits on this. No favourite |
| S3 | Should rules ever pick from a wide stock list, or stay with a fixed short list? | A wide list needs point-in-time membership data to test honestly. No favourite |

**Evidence**

| # | Question | Notes |
|---|---|---|
| E1 | What must an outside tool show before we borrow a rule from it? | Favourite: a costed test on data before 2024-12-02 against SPY that we can rerun. Reason: it is the bar our own rules face (ADR-0036). Confidence 80. A published, audited live record would change it |
| E2 | If their rule is tested, does the test count toward the attempt count? | Favourite: yes. Reason: `docs/experiments/README.md` counts every changed idea. Confidence 75. A decision that the test can never become a paper rule would change it |
| E3 | Who fixes the choices their pack leaves to judgement (which symbol, which stop)? | Favourite: written down before the run and logged in the experiment entry. Confidence 80 |

**Risk**

| # | Question | Notes |
|---|---|---|
| R1 | Does "two of three gates are not enforced in code" meet ADR-0028's change clause? | A yes means a new ADR that supersedes item 5. No favourite |
| R2 | If the pack is installed, may it share a machine or session with this project's agents or with a real-money connector? | No favourite. Fact: this session type has both connectors |
| R3 | Should the broker tool be pinned to a version? | Favourite: yes, pin it. Reason: an unpinned install runs whatever is published that day with the keys in its environment. Confidence 80 |
| R4 | May a `trader/` folder ever be written inside this repository? | Favourite: no, keep it outside. Reason: it would hold order files and possibly an email, and the secrets scan does not cover it. Confidence 75 |

**Cost**

| # | Question | Notes |
|---|---|---|
| C1 | Is a large intraday build worth the allowance it would take (CHARTER s3)? | Waits on S1. No favourite |
| C2 | Should U1, U2 and U4 be queued as candidates? | Favourite: U2 first, then U4, then U1. Reason: U2 is needed before any rule with a stop can be tested; U1 is useless without such a rule. Confidence 65. No planned rule using stops would change it |
| C3 | Should U3 (their five screens with an exit we choose) be tried? | Each variant adds 1 to the attempt count. Favourite: not until the paired challenger test in spec 21 is built, so a new rule is judged against the rule in force. Confidence 60 |

## Cost of this analysis

| Agent | Model | Tokens |
|---|---|---|
| Reviewer S | Sonnet | 252,702 |
| Reviewer O | Opus | 364,124 |
| Web research | scout agent | 76,380 |
| Total | | 693,206 |

The session's own reading and writing is not in this total.
