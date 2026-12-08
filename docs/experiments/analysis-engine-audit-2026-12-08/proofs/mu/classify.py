# Manual classification of survivors: module line kind | class sev | what goes wrong / why harmless
# a = equivalent or harmless, b = real gap (sev 1 low .. 5 high). Unlisted survivors default to b2.
TABLE = r"""
backtest 43 const | a 0 | frozen dataclass flag; immutability only
backtest 52 index | b 2 | next-session map drops the penultimate date, so the month/week-end flag is False on the second-to-last session
backtest 53 const | b 2 | broker without sizing_buffer would get a 100% sizing buffer (AlpacaPaperBroker has none); no test uses such a broker
backtest 70 index | b 3 | run(): week-end flag compares (year,week,weekday): True every day, weekly rule would trade on partial weeks
backtest 70 cmp | b 4 | run(): week-end flag inverted; no test pins a weekly rule through backtest.run
backtest 89 const | b 2 | run_multi fractional default flipped to whole shares
backtest 90 guard | a 0 | empty feeds: IndexError follows anyway, only the message changes
backtest 91 raise | a 0 | same as above
backtest 98 const | b 2 | run_multi: same sizing-buffer default as line 53
backtest 101 guard | b 3 | run_multi with no sessions in the window returns an empty curve instead of raising
backtest 102 raise | b 3 | same
backtest 111 const | b 3 | run_multi: buys are cut to cash even when no sell came first
backtest 116 arith | b 3 | run_multi: cash-cut sizing buffer applied with the wrong sign
backtest 117 cmp | a 0 | equal qty replaced by equal room
backtest 120 guard | a 0 | zero-room order is then refused by the broker anyway
backtest 120 const | a 0 | same
backtest 120 cmp | a 0 | same
backtest 129 index | a 0 | all symbols share known_at in the tests; real feeds could differ but the clock is the same session
backtest 135 index | b 3 | run_multi weekday-in-week-key: week-end flag True every day
backtest 135 cmp | b 4 | run_multi week-end flag inverted
backtest 143 arith | b 3 | run_multi order sizing buffer sign (cost margin subtracted instead of added)
backtest 149 index | b 2 | dropped-orders note names the wrong sim_date
broker 66 const | a 0 | frozen dataclass flag
broker 98 const | a 0 | frozen dataclass flag
broker 143 cmp | b 1 | a 100% short_term_tax_rate is rejected
broker 213 raise | b 3 | starting_cash of 0 is accepted (every ratio on it divides by zero later)
broker 246 const | b 2 | option model uses a 100% rate before the first known cash rate
broker 248 const | a 0 | premium default only used when no options config, where options are refused anyway
broker 252 raise | b 2 | an option-model error is swallowed and None flows into equity
broker 258 const | a 0 | held options always have a position entry
broker 300 const | b 2 | cumulative loss floors at 1 USD even when in profit; feeds the permanent-stop test
broker 339 arith | b 3 | after-tax realised P&L subtracts interest instead of adding it (reported number only)
broker 349 arith | b 3 | sizing buffer subtracts slippage from spread: all-in buys can exceed cash
broker 360 cmp | a 0 | zero cash earns zero interest
broker 360 const | b 1 | interest skipped at cash <= 1 USD
broker 395 return | a 0 | caller's unpack fails, the generic fail-closed path refuses with another reason
broker 419 return | b 3 | fail-closed path returns None: no refusal is logged or counted when the governor check raises
broker 441 cmp | b 3 | an option expiring on the fill date is refused
broker 464 arith | b 3 | clipped buy is sized from cash + fee instead of cash - fee (only differs when commission > 0, tests use 0)
broker 474 const | a 0 | rounding digits
broker 477 return | b 3 | no-shorting refusal returns None: no refusal logged or counted
broker 481 const | a 0 | rounding digits
metrics 51 arith | a 0 | shifting every return by 2 leaves the variance unchanged
metrics 53 arith | b 4 | compute(): volatility uses (r+mean)^2; volatility is never asserted
metrics 53 const | b 1 | one-point curve variance
metrics 107 const | b 4 | calmar marked lower-is-better: every basket comparison involving calmar flips
metrics 119 const | a 0 | k floor only matters with fewer than 20 returns
metrics 162 cmp | b 2 | zero-day curve gives a ZeroDivisionError instead of None cagr
metrics 166 const | b 2 | basket_intervals default level 0.9 -> 1.9; no test uses the default
metrics 176 boolop | b 2 | n/block validation accepts bad values (and/or)
metrics 183 cmp | a 0 | extra draw is cut by out[:L]
metrics 184 const | b 3 | bootstrap never starts a block at the last possible start (biased intervals)
metrics 189 arith | b 3 | bootstrap calmar uses years = L * periods
metrics 190 cmp | b 1 | v[-1]==0 edge
metrics 190 const | b 3 | bootstrap CAGR exponent 0
metrics 190 index | b 3 | bootstrap CAGR uses the second-to-last value
metrics 194 const | b 4 | bootstrap interval quantiles wrong (lo/hi); intervals are never pinned numerically
metrics 194 arith | b 4 | same
metrics 197 arith | b 3 | quantile index off by two
metrics 201 const | a 0 | default n 200 -> 201 (callers pass n)
metrics 216 const | b 2 | reported bootstrap level label 0.9 -> 1.9
overfit 64 cmp | b 2 | DSR None boundary at exactly 2 trials / 3 returns
overfit 68 cmp | b 1 | trial with exactly 2 returns dropped
overfit 69 const | b 2 | DSR None when exactly 2 trial Sharpes
overfit 69 guard | b 2 | one trial Sharpe: sd of a single value instead of None
overfit 71 const | b 5 | dsr_of cubes the trial-Sharpe variance (sd**3) and no test notices: the DSR that loop_decision gates on is never pinned end to end
overfit 73 arith | a 0 | only feeds the den<=0 guard; the DSR itself is computed elsewhere
overfit 73 const | a 0 | same
overfit 79 const | a 0 | default S; pbo_of always passes S
overfit 83 index | a 0 | rows have equal length
overfit 95 arith | a 0 | scales every trial's variance equally; ranks unchanged
overfit 96 cmp | b 2 | zero-variance block: ZeroDivisionError instead of 0.0
overfit 110 arith | b 3 | PBO median_logit wrong for even counts
overfit 111 cmp | b 3 | pbo counts logit == 0 as overfit (tie boundary)
overfit 122 const | b 2 | PBO is None for exactly 2 trials
overfit 122 cmp | b 2 | same
governor 97 cmp | b 2 | a limit of 0 accepted where positive-only is required
governor 101 guard | b 2 | non-mapping limits not rejected cleanly
governor 128 cmp | b 3 | derisk_resume_pct == derisk_drawdown_pct accepted: de-risk flaps on and off
governor 135 boolop | b 2 | empty-string symbol accepted in the exempt lists
governor 245 cmp | a 0 | eq<=0 is already refused by the first test of the same condition
governor 245 arith | b 4 | de-risk exposure cap ignores the option multiplier (divides instead): options can exceed the de-risk cap 10000x
governor 253 arith | b 4 | risk_per_trade_pct check computes qty/|px-stop|: the stop-based risk limit is never enforced by any test
safety 37 boolop | b 2 | empty-string ledger path accepted
safety 62 raise | b 5 | a failed latch write is swallowed: ledger says latch set, no latch file exists, the run goes on (fail open)
safety 70 guard | b 2 | peak/derisk notes are also read from non-note ledger rows
safety 75 cmp | a 0 | equal peak
safety 75 boolop | b 3 | non-numeric or bool peak_equity in a note is accepted
safety 87 cmp | a 0 | rewrites an equal peak note
safety 89 cmp | b 1 | zero peak edge
safety 89 const | b 1 | peak between 0 and 1
safety 105 cmp | b 1 | zero peak edge
safety 105 const | b 1 | peak between 0 and 1
strategies 76 const | a 0 | frozen dataclass flag
strategies 96 const | b 2 | TSMOM default months 10 -> 11 (callers pass it)
strategies 121 const | b 2 | weekly trend default weeks 40 -> 41
strategies 142 cmp | b 2 | weekly trend: close equal to its average counts as in
strategies 193 cmp | b 2 | tsmom: equal close counts as in
strategies 193 arith | b 4 | tsmom compares the last close with closes[-1+months] (a later bar) instead of months back
strategies 198 cmp | b 1 | months=1 refused
strategies 215 cmp | a 0 | duplicate dates do not occur
strategies 263 const | a 0 | loop bound
strategies 263 index | b 3 | vol-target week trimming compares weekday as well: only the last day is trimmed
strategies 308 cmp | b 2 | zero price not refused (division by zero)
strategies 313 cmp | b 2 | liquidate flag with zero held
strategies 325 cmp | b 1 | minimum-notional boundary
grid 75 const | b 2 | Feb 29 fallback raises again
grid 80 return | b 3 | a validator returns None instead of its value
grid 88 boolop | b 1 | dial type check
grid 89 raise | b 2 | empty dial list accepted
grid 111 guard | b 3 | unknown spec keys silently ignored (a typo drops a dial)
grid 118 guard | b 2 | csv string with several symbols accepted
grid 122 raise | b 2 | bad csv spec accepted
grid 127 guard | b 2 | window without start/end accepted
grid 128 raise | b 2 | same
grid 135 guard | b 3 | unknown strategy names accepted
grid 157 const | b 2 | months 0 accepted
grid 157 guard | b 2 | bad dial values accepted
grid 169 cmp | b 3 | cost_multiplier 0 accepted: a zero-cost run goes through
grid 169 guard | b 3 | non-positive cost multiplier accepted
grid 170 raise | b 3 | same
grid 180 cmp | b 1 | bootstrap n=1 refused
grid 182 const | a 0 | default n
grid 239 cmp | b 3 | drawdown-ratio verdict boundary (<= vs <)
grid 278 cmp | b 2 | holdings column tracks sells as buys
grid 286 const | a 0 | rounding of a display column
grid 292 const | a 0 | keep_curves default only adds output
grid 380 index | b 4 | verdict uses the benchmark's CVaR for the strategy
grid 390 arith | b 3 | pre-tax P&L subtracts interest
grid 411 raise | b 3 | a doubled-cost run on mismatched benchmark dates is no longer refused
trials 52 const | b 2 | NaN allowed into canonical JSON
trials 87 arith | b 3 | stored return series is r+1 instead of r-1 (registry returns, hashes and DSR inputs wrong)
trials 104 raise | b 2 | non-object registry line accepted
trials 115 boolop | b 1 | empty run id accepted
trials 121 cmp | b 1 | window end == start accepted
trials 185 guard | a 0 | appending nothing writes nothing
trials 201 cmp | b 2 | correlation at exactly MIN_OVERLAP returns None
trials 219 const | a 0 | adds the diagonal, unused
trials 247 const | b 2 | empty registry counts effective N 1
trials 305 index | b 3 | forward trial end date recorded as the day before
trials 323 boolop | b 2 | result file name test accepts partial matches
holdout 74 guard | b 2 | empty input raises IndexError instead of returning nothing
holdout 75 return | b 2 | same
holdout 125 index | b 4 | the touch scan reads 11 chars of a date: ISO datetimes in a file are missed, so a holdout touch can go unseen
holdout 149 boolop | b 2 | non-list window value crashes the scan
holdout 151 index | b 3 | span test takes the second window item as start
holdout 158 cmp | b 2 | span test boundary
paper_rules 37 const | b 2 | default weeks 40 -> 41
paper_rules 39 const | b 2 | default months 12 -> 13
paper_rules 57 guard | b 2 | regime rule without tags accepted
paper_rules 66 guard | b 2 | non-mapping rules not rejected cleanly
paper_rules 67 raise | b 2 | same
paper_rules 78 const | b 2 | months up to 25 accepted
alpaca_adapter 145 boolop | b 3 | crypto symbol normalisation applied to the wrong symbols
alpaca_adapter 154 const | b 2 | symbol suffix strip never splits
alpaca_adapter 174 const | b 1 | deposited_usd of 0.5 accepted
alpaca_adapter 204 cmp | b 4 | the orders-today count counts every non-order ledger row (breaks the one-submit-per-day guard)
alpaca_adapter 213 const | b 2 | today_loss floored at 1 USD
alpaca_adapter 242 cmp | b 1 | minimum fractional order boundary
alpaca_adapter 249 return | b 3 | fail-closed path returns None: no refusal logged
alpaca_adapter 281 boolop | b 3 | reconcile treats foreign or unlabeled orders as ours
alpaca_adapter 317 cmp | b 2 | fill detection boundary
alpaca_adapter 348 cmp | b 2 | stale-order age boundary
alpaca_adapter 361 boolop | b 2 | order id lookup always calls the broker
ledger 86 cmp | a 0 | head-size boundary
loop_decision 46 const | a 0 | sys.path insert position
loop_decision 94 raise | b 3 | an unreadable forward file no longer stops the decision
loop_decision 185 not | a 0 | note text only
loop_decision 202 cmp | b 3 | DSR exactly at the bar fails the limb
loop_decision 220 index | b 5 | beats-shadow limb: challenger return measured from the wrong session
loop_decision 220 const | b 5 | beats-shadow limb: challenger ratio loses its -1 so it always beats the shadow
loop_decision 221 index | b 4 | shadow return measured from the wrong session
loop_decision 222 const | a 0 | rounding of a displayed value
forward_sim 219 cmp | a 0 | one-symbol feed through run_multi gives the same curve
forward_sim 219 const | a 0 | same
forward_sim 257 index | b 3 | forward end date label wrong
forward_sim 302 return | b 3 | 'no bars' path returns None (only forward_sim tests that fail at baseline reach it)
forward_sim 305 return | b 3 | same
forward_sim 307 return | b 3 | success path returns None (only reached by baseline-failing tests)
forward_sim 325 return | b 3 | 'no bars' row replaced by {}
daily_paper_run 26 const | a 0 | sys.path position
daily_paper_run 41 const | b 3 | stale-bar tolerance 5 -> 6 days
daily_paper_run 54 index | b 2 | session clock starts on the second row
daily_paper_run 92 guard | b 5 | the 'limits mode must be paper' refusal can be removed and no test notices
daily_paper_run 100 index | b 3 | staleness measured on the second-to-last completed bar
daily_paper_run 101 cmp | b 3 | stale boundary: refuses at exactly 5 days
daily_paper_run 108 cmp | b 3 | --strategy trend_weekly builds the monthly trend, any other value builds weekly
daily_paper_run 161 const | b 2 | fill count starts at 1
daily_paper_run 165 arith | b 2 | fill count goes down
loop_fence 168 guard | b 3 | a malformed change row is accepted without validation
loop_fence 196 const | a 0 | only changes the wording of a rename refusal
loop_fence 269 raise | b 3 | option-looking rev not rejected before git (defence in depth; --end-of-options still protects)
loop_fence 286 raise | b 3 | argparse errors no longer raise BadInput
loop_fence 312 boolop | b 3 | option-looking rev check weakened
"""
CLS = {}
for ln in TABLE.strip().splitlines():
    head, tail = ln.split("|", 1)
    p = head.split()
    mod, line, kind = p[0], int(p[1]), p[2]
    c, sev, note = tail.strip().split(" ", 2)
    CLS[(mod, line, kind)] = (c, int(sev), note)
