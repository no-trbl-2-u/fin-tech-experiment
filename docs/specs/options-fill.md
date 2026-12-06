# Spec: the options fill model

Code: `engine/options.py`, `engine/broker.py` (`SimBroker`), `config/options.yaml`. Status: draft. Law: ADR-0040 (accepted 2026-12-06), ADR-0003 (no ANT), ADR-0039 (the holdout). Plan: `plan/05-options-fill-model.md`.

The simulator fills option orders with a simple model of our own (ADR-0023). There is no option price history to fill against: the price is calculated from the underlying's bars, and then moved to the far side of a modelled spread.

## Scope

- Long calls and long puts on US equities and ETFs, held or sold, or held to expiry. Order type `market` only. `asset_class: us_option`.
- No writing (selling to open), no spreads, no early exercise, no assignment, no index options, no dividends.
- Options on ANT are refused by the governor (ADR-0003; `docs/specs/governor.md`, rule 3a: an OCC symbol is blocked by its underlying).

## The symbol

An OCC contract symbol: root (1 to 6 letters or dots), expiry `YYMMDD`, `C` or `P`, strike x 1000 in 8 digits, for example `SPY240315C00500000` (the padded form `SPY   240315C00500000` is the same contract). Parsing uses the governor's own pattern (`engine.governor._OCC`). A symbol that does not parse is refused.

## The model price (the "mid")

- Black-Scholes, European, no dividends.
- Spot `S`: the underlying's price the broker knows at that moment. A fill uses the underlying's open of the session the order fills in (the same bar an equity order fills at; never the signal bar). A mark uses the underlying's current mark: its open after `begin_session`, its close after `mark_close`.
- Volatility: the sample standard deviation of the last `vol_window_days` (20) daily log returns of the underlying's closes dated before the session date, times sqrt(252). It needs `vol_window_days + 1` closes; fewer is a refusal, never a guess.
- Rate: when the run has a risk-free file (`SimBroker(..., cash_rate=...)`, from `data/long/rf_daily.csv`), the daily simple rate `d` for the latest date on or before the session, as a continuous annual rate `252 x ln(1 + d)`. Without one, 0.
- Time to expiry: calendar days from the session date to the expiry date, over 365. On the expiry date itself the time is 0 and the price is the intrinsic value: `max(S - K, 0)` for a call, `max(K - S, 0)` for a put.
- Early exercise is ignored. Only long options are held, and a long American option on a stock with no dividend is never worth exercising early, so the European price is close. The quote check (below) says how close.

## The fill price

`half_spread` (0.063) is a fraction of the model price, an assumption from the 12.6% average retail spread (`research/raw/41-options-evidence.md`). `fill_point` is the dashboard knob of ADR-0040:

| `fill_point` | Buy fills at | Sell fills at |
|---|---|---|
| `far` (default) | mid x (1 + half_spread), the ask | mid x (1 - half_spread), the bid |
| `half` | mid x (1 + half_spread / 2) | mid x (1 - half_spread / 2) |
| `mid` | mid | mid |

The price is per share of the underlying. One contract is 100 shares: a fill of `n` contracts at price `p` costs or returns `n x 100 x p`.

## Fees

No commission (ADR-0040). The regulatory fees Alpaca passes through, from `config/options.yaml` (source: Alpaca's brokerage fee schedule, read 2026-12-06):

- Each buy and each sell, per contract: `commission_per_contract` (0) + `orf_per_contract` + `occ_per_contract` + `cat_per_contract`.
- Each sell, in addition: `taf_per_contract_sell` per contract (0 today), and `sec_fee_rate_sell` x the trade value (`n x 100 x p`). This one fee is a share of value, not per contract; it is kept because Alpaca passes it through.
- Alpaca rounds each day's total up to the cent; the model does not.

## Orders and positions

- Quantities are whole contracts: a fraction is refused (source `broker`), before the governor.
- Every order goes through the governor, which prices a `us_option` order's notional at est_price x 100 (`engine/governor.py`). When an order carries no est_price, the broker hands the governor the model price.
- Long only: selling more contracts than held is refused.
- No options config (`SimBroker(..., options=None)`, the default) refuses every option order, the way a crypto order with no crypto costs is refused.
- Equity marks each option held at its model price (the mid) x 100 x contracts.
- Realised P&L uses average cost per contract, fees included, as for shares.
- The ledger: an option fill is a `fill` record like any other, with `asset_class: us_option` and `multiplier: 100` added; its `price` is per share and its `qty` is contracts. `engine.reconcile` multiplies by `multiplier` (1 when absent).

## Expiry

- On the first session dated after an option's expiry date, before anything else that session, each position in it closes in cash (ADR-0040). No shares are delivered.
- The settlement price is the intrinsic value at the underlying's close on the expiry date (the latest close the broker has on or before that date, when the expiry date had no session).
- In the money: credits `(S - K) x 100 x contracts` for a call, `(K - S) x 100 x contracts` for a put. At or out of the money: $0.
- It is a `fill` record: `side: sell`, `price` the intrinsic value per share, `fee` 0, `settlement: true`, with `expiry`, `underlying_close` and `underlying_close_date`, and the realised P&L. It does not pass the governor and does not count as an order: it is not a trade.

## The model's version

`engine.options.OPTION_MODEL` (an integer, 1) numbers the option price and fee rules above. A change to those rules raises it. `engine.broker.COST_MODEL` is unchanged by options: equity and crypto fills are as before.

## The quote check

A script (`scripts/fetch_option_bars.py`) fetches daily bars of a small fixed set of SPY contracts (near the money, 30 to 60 days to expiry, expiries February to November 2024) from Alpaca's free indicative feed, keys from the environment only (`engine/envkeys.py`), into `data/options/` with a meta file. It refuses any date after 2024-12-02 (the holdout, ADR-0039). If the free feed has daily option bars but no historical quotes, the check compares the model with the bar close and says so. The result is a page in `docs/experiments/`; it changes no rule.

## Tests

- `tests/test_options_config.py`: the repo file loads with the ADR-0040 values; every value is marked; each bad value is refused.
- `tests/test_options_price.py`: OCC parsing (compact and padded, agrees with the governor's pattern, bad symbols refused); Black-Scholes against published values (Hull's S=42, K=40, r=10%, vol=20%, T=0.5: call 4.7594, put 0.8086; S=K=100, r=5%, vol=20%, T=1: call 10.4506, put 5.5735); put-call parity; zero days is the intrinsic value; zero volatility; realised volatility of a known series and its minimum history; the rate conversion; a model price from synthetic bars.
- `tests/test_options_fill.py`: a call and a put round trip at the far side with fees, in the ledger and reconciled; each fill point; an ANT option refused by the governor; a fraction of a contract refused; selling more than held refused; no options config refused; too little underlying history refused; the governor's x100 notional; equity marked at the model price; the rate from `cash_rate`; an expired contract cannot be bought.
- `tests/test_options_expiry.py`: a call and a put held to expiry, in, at and out of the money: nothing settles on the expiry date, the first session after pays the difference x 100 x contracts or $0, a `fill` with `settlement: true` and realised P&L, reconciled, once; settlement is not an order; an expiry date with no session uses the last close before it; a settled contract is gone.
