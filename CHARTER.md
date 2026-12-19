# Charter

Binding (CLAUDE.md, rank 1). Signed by the owner by merging the pull request that added this file; GitHub records who merged it and when. Changes need a new ADR and a re-signed charter.

## 1. Goal and benchmark

| Field | Value | Source |
|---|---|---|
| Goal | Find a strategy that beats the S&P 500 in simulation and paper trading before any real money moves. In the owner's words: "I'm not trading a dime until we beat the index funds". | ADR-0007, ADR-0018 |
| The two AI tracks | The stock day trader and the crypto day trader may get real money after the paper stage alone (s5 stage 3) with one more condition, the paper pot worth at least its starting $2,000 at the end of the month that passes, without first beating the S&P 500. The goal above still binds the daily ETF track. | ADR-0064 |
| Benchmark | An S&P 500 fund (SPY). The S&P 500 test is the only yardstick; the savings-account goal of ADR-0002 is superseded. | ADR-0018 |
| Meaning of "beat" | After costs, over the same dates: return at least the fund's (0 points behind); largest drop at most 75% of the fund's largest drop (the ceiling); and CVaR95 of daily returns (mean of the worst 5% of days) at most 75% of the fund's. Also reported, not gated: rolling 21-day CVaR95, Ulcer index, worst 21-day return, time under water, Calmar. | ADR-0019, ADR-0035 |
| The money | Spare. Never needed back. Losing all of it would affect nothing else. | ADR-0002 |

## 2. Scope

| Field | Value | Source |
|---|---|---|
| Simulator and paper | ETFs, single stocks, crypto, options. | ADR-0010 |
| Shorting | Out. Parked until a buy-only strategy passes stage 1. One exception, on paper only: the options spread pot may sell an option inside a two-leg spread, where a bought option on the same underlying and the same expiry covers it, so the loss is capped. It never sells an option on its own and never shorts shares. | ADR-0010; Q4 (round 4); ADR-0069 |
| Real-money assets | Only an asset and strategy that passed the gate, each chosen by a later ADR. None chosen yet. | ADR-0010 |
| News trading | Dropped. Prices only. | ADR-0012 |
| Off limits by symbol | Nothing. ANT trades like any other stock, in simulation, paper and live. The owner's own Anthropic shares are held at another broker, which this system has no order path to. | ADR-0061 (supersedes ADR-0003) |
| Broker for build and test | Alpaca paper account. Real-money broker: a later ADR. | ADR-0004 |
| Where it runs | GitHub Actions in this private repo; heavy runs may use the owner's machine. | ADR-0014 |
| Plan | Deterministic infrastructure and dial-dashboard check-ins first. Buy-and-hold and a trend rule as controls. AI tried on paper only, inside sessions; no unattended AI and no API key. | ADR-0020 |
| Second backtester | Finalists only are re-run on QuantConnect, with no account link. No outside app gets order permission. | ADR-0026 |

## 3. Money

| Field | Value | Source |
|---|---|---|
| Budget | $2,000 for each of the three tracks (daily ETF loop, stock day trader, crypto day trader), $6,000 at the start. Each track keeps its own gains and losses. No ceiling on the total put in. | ADR-0064 |
| Top-up | The owner may pay $800 a month, in total, into the best live track whose last 1 month passes both tests: return after costs at or above SPY's; and not worth less than 75% of the same money held in SPY for more than 3 days in a row, nor on more than half the days. | ADR-0064 |
| Paper size | A virtual $2,000 inside the Alpaca paper account. | ADR-0024 |
| Options spread pot | A fourth paper pot: its own virtual $2,000 inside the Alpaca paper account, with its own ledger, apart from the other three. Paper only; real money for it is not decided. | ADR-0069 |
| Live stake | $2,000 a track, when that track has passed its own gate and at least 1 month of paper trading. Tracks may go live at different times. | ADR-0064, ADR-0006 |
| AI usage | About half of the owner's weekly Claude allowance. | ADR-0009 |
| Data and hosting | Free only (IEX data, GitHub Actions). Paid data or hosting needs a new ADR. | ADR-0009, ADR-0022 |
| Reports | Return before tax and after tax. The tax rate is a dashboard dial, starting at 24%. | ADR-0025 |

## 4. Hard limits

All live in `config/limits.yaml`, which the risk governor reads. The first three are dashboard dials, locked per experiment before it runs.

| Limit | Value | Source |
|---|---|---|
| Largest single position | 25% of equity. Broad index ETFs (SPY, VOO, VTI, IVV) exempt. The T-bill fund that holds idle cash (BIL) exempt. | ADR-0017, ADR-0043 |
| Risk per trade | 0.5% of equity to the trade's planned exit. | ADR-0017 |
| Daily loss stop | 3% of equity. When hit, new buys are blocked for the day; sells still allowed. | ADR-0038 |
| De-risk | At 15% below the equity peak, exposure is cut to 50% until equity is back within 10% of the peak. | ADR-0038 |
| Drawdown halt | At 22% below the equity peak, all buys are blocked until the owner clears it. Sells still allowed. | ADR-0038 |
| Experiment-wide stop | None. Nothing adds the three tracks' losses together. Until the code changes, `config/limits.yaml` still carries the old $2,000 stop and the governor enforces it for each pot. | ADR-0064 |
| Track end | A live track worth less than half the money put into it (under $1,000 on $2,000) ends for good. The other tracks carry on. | ADR-0064 |
| Track stop | A live track 22% below its peak ($440 on a fresh $2,000) goes back to paper. This is the drawdown halt of this section; on a live track it ends the live run and is not a pause. | ADR-0064, ADR-0038 |
| Order size and count | A buy may be up to 100% of current equity; a sell that reduces a position is never blocked by size. At most 50 orders a day, buys and sells together. | ADR-0027 |
| Order check | The risk governor, plain code outside the AI, checks every order and fails closed. | ADR-0013 |
| Live trading | Unattended once armed. Armed by the owner only. Not armed. | ADR-0013 |
| Kill switch | Disabling the workflow in GitHub; also the `config/STOP` flag. | ADR-0022 |
| Options spread pot | Its own limits, each a share of the pot's equity, in place of risk per trade and the daily loss stop: one spread may lose at most 5% ($100 at the start); all open spreads together at most 75% ($1,500); new spreads are blocked for the day at a one-day loss of 10% ($200), closing stays allowed. The de-risk at 15% and the drawdown halt at 22% apply unchanged. Every spread is closed before its expiry day. | ADR-0069 |

## 5. Stages and gates

Each stage uses the gate in section 1. Every run and rule change is logged in `docs/experiments/`; pre-registration is not required (ADR-0030). Simulations run at least daily and their results are used to change the paper rules (ADR-0030).

| Stage | What | Source |
|---|---|---|
| 1. Backtest | Rules only, costs included, all available history. Newest 2 years held back, used once on the finalist the owner picks. No attempt cap; the attempt count is reported. | ADR-0011, ADR-0019, ADR-0025, ADR-0030 |
| 2. AI on paper | Scored on data after the model's training cutoff only. | ADR-0020 |
| 3. Paper trading | At least 1 month on live prices. A plumbing and gross-failure check, not an edge test: at least 30 paper fills, drawdown at most 75% of SPY's on the same dates, return shortfall inside the tracking-error interval. | ADR-0006, ADR-0037 |
| 4. Live stake | $2,000 a track. Broker statement matches the ledger. | ADR-0064 |
| A failed gate | Back one stage. The failure counts as an attempt. | ADR-0025 |

## 6. Kill criteria and review

| Field | Value | Source |
|---|---|---|
| Review date | 3 months after signing. If nothing has passed by then, re-scope by a new ADR. | ADR-0021 |
| Early warning 1: engine or AI not good enough | Sign: no engine or AI improvement shipped in a month. Stop: pause new strategies until fixed. | ADR-0021 |
| Early warning 2: drift | Signs: a check-in week with no review; no pass by the review date. Stop: forced review — continue, re-scope or stop. | ADR-0021 |
| Missed runs | A weekly checker opens a GitHub issue if an expected run did not happen. | ADR-0023 |

## 7. Check-ins

| Field | Value | Source |
|---|---|---|
| Cadence | Daily at first, then weekly, then monthly. | ADR-0020 |
| Format | Claude runs the grid beforehand, publishes a dashboard artifact with knobs and a "what did best and why" section, and asks questions. | ADR-0020 |
| Owner time | About 1 hour a week once runs are weekly. | Round 4 |
| Alerts | One GitHub issue per alert. SMS before real money. | ADR-0022 |

## 8. Roles

| Role | Duty | Source |
|---|---|---|
| Owner | Sets limits, chooses any real-money strategy, accepts ADRs, arms live trading, holds the keys as GitHub secrets. | CLAUDE.md, ADR-0013, ADR-0030 |
| Claude | Builds, backtests, paper-tests. Runs the paper loop at least daily (ADR-0030) and changes the paper rule only past the evidence bar (ADR-0036). Never places, cancels or modifies real orders. Never moves money. | CLAUDE.md |
| Risk governor | Code that refuses any order breaking `config/limits.yaml`. Not a person. | ADR-0013 |

## 9. Not decided (not limits until an ADR says so)

- Real-money broker, live keys, live runtime, SMS service, taxes for filing (Q6, Q10 filing side, Q11).
- How a track returns to real money after a track stop (Q-R15-1). Early-warning signs for a software or broker fault and for a track that went live on luck (Q-R15-2). Which track is "best" for the top-up, and what a "month" is (Q-R15-3). How a top-up moves a live track's peak (Q-R16-1).
- Real money for the options spread pot (Q-R19-1). Whether its session may read news and filings (Q-R19-2); prices and volume only until answered.

## 10. Signature

Signed by the owner: the merge of the pull request that added this file is the signature. Date: the merge date. Review date: 3 months after it (ADR-0021).
