# Spec: the options fill model

Code: `engine/options.py`, `engine/broker.py` (`SimBroker`), `config/options.yaml`. Status: draft. Law: ADR-0040 (accepted 2026-12-06), ADR-0003 (superseded by ADR-0061), ADR-0039 (the holdout). Plan: `plan/05-options-fill-model.md`.

The simulator fills option orders with a simple model of our own (ADR-0023). There is no option price history to fill against: the price is calculated from the underlying's bars, and then moved to the far side of a modelled spread.

## Scope

- Long calls and long puts on US equities and ETFs, held or sold, or held to expiry. Order type `market` only. `asset_class: us_option`.
- A two-leg, 1:1 spread with a covered sold leg (plan 44, chunks 44.4 and 44.5; see "Spreads"). No other writing: a single order never sells to open.
- No early exercise, no assignment, no index options, no dividends.
- Options on a blocked symbol are refused by the governor (`docs/specs/governor.md`, rule 3a: an OCC symbol is blocked by its underlying). Nothing real is blocked since ADR-0061; the test blocks a made-up ticker, `ZZZT`, through the limits.

## The symbol

An OCC contract symbol: root (1 to 6 letters or dots), expiry `YYMMDD`, `C` or `P`, strike x 1000 in 8 digits, for example `SPY240315C00500000` (the padded form `SPY   240315C00500000` is the same contract). Parsing uses the governor's own pattern (`engine.governor._OCC`). A symbol that does not parse is refused.

**The key (27.11, D108, A20, A21).** One contract is one position, whatever its spelling. The key is the compact form: every whitespace character removed, in capitals (`engine.options.compact_occ`). `SimBroker.submit` rewrites an option order's symbol to it before the governor sees it, so the position, the average cost, the expiry settlement, the marks and the ledger's `order` and `fill` records all carry the compact form (`SPY240315C00500000`, `SPY 240315C00500000`, `SPY   240315C00500000` and `spy240315c00500000` are one position). The governor also adds up every spelling in `account_state.positions` when it works out the held quantity of an option, so the short check and the position cap see one contract. The compact form is Alpaca's own spelling of an option symbol; the repo holds nothing that says Alpaca reports the padded form (the adapter does not trade options).

## The model price (the "mid")

- Black-Scholes, European, no dividends.
- Spot `S`: the underlying's price the broker knows at that moment. A fill uses the underlying's open of the session the order fills in (the same bar an equity order fills at; never the signal bar). A mark uses the underlying's current mark: its open after `begin_session`, its close after `mark_close`.
- Volatility: the sample standard deviation of the last `vol_window_days` daily log returns of the underlying's closes dated before the session date, times sqrt(252), raised by the volatility premium (plan 05.6): times `(1 + vol_premium)` when `vol_premium_kind` is `mult`, plus `vol_premium` (annual volatility points as a fraction, 0.01 = one point) when it is `add`. All three are in `config/options.yaml`, fitted on the 2024 check (experiment 0025: 60 days, `add`, 0.01425; the first values were 20 days and no premium). It needs `vol_window_days + 1` closes; fewer is a refusal, never a guess. What the history allows (plan 27.6): the quote check's SPY fetch starts at `SPY_START` in `scripts/fetch_option_bars.py`, worked out from the first contract's first window day (2023-12-18) and the longest window the fit tries (`max(FIT_WINDOWS)` = 60, so 61 XNYS closes before that day): 2023-09-21. The first fetch started 2023-10-02, which left 54 closes, so the 60-day window priced 13 of the first contract's 20 days and `observations` with `FIT_WINDOWS` kept fewer days than with 20 days alone. The fitted values above were not refitted on the longer history; a refit is a new experiment.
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
- A single option order is long only: selling more contracts than held is refused, counting the contract under every spelling. A short position exists only as the sold leg of a spread (see "Spreads").
- No buy on or after the expiry date (24.26, D36, A48): a buy filled in a session dated the contract's expiry date or later is refused (source `broker`). On its expiry date the model price is the intrinsic value at the open, which a far out-of-the-money contract rounds to 0, so it could be bought for nothing. A buy whose fill price is 0, below 0 or not a number is refused too. Sells, marks and settlement are unchanged (a sell on the expiry date still fills; `OPTION_MODEL` stays 2: no price changed, only what is refused).
- Unadjusted underlying (24.26, A49): `engine.options.underlying_is_unadjusted(meta)` is True only when the bars file's meta says `adjustment: "raw"`; adjusted, missing or malformed meta is False. `require_unadjusted(meta)` raises `OptionsError` for anything else. Pure: it reads only its argument. No option runner calls it yet (the future one must); the broker does not read files.
- No options config (`SimBroker(..., options=None)`, the default) refuses every option order, the way a crypto order with no crypto costs is refused.
- Equity marks each option held at its model price (the mid) x 100 x contracts; a sold leg is a negative quantity and marks at minus that.
- Realised P&L uses average cost per contract, fees included, as for shares.
- The ledger: an option fill is a `fill` record like any other, with `asset_class: us_option` and `multiplier: 100` added; its `price` is per share and its `qty` is contracts. `engine.reconcile` multiplies by `multiplier` (1 when absent).

## Expiry

- On the first session dated after an option's expiry date, before anything else that session, each position in it closes in cash (ADR-0040). No shares are delivered.
- The settlement price is the intrinsic value at the underlying's close on the expiry date (the latest close the broker has on or before that date, when the expiry date had no session).
- In the money: credits `(S - K) x 100 x contracts` for a call, `(K - S) x 100 x contracts` for a put. At or out of the money: $0.
- It is a `fill` record: `side: sell`, `price` the intrinsic value per share, `fee` 0, `settlement: true`, with `expiry`, `underlying_close` and `underlying_close_date`, and the realised P&L. It does not pass the governor and does not count as an order: it is not a trade.

## Spreads

Plan 44, chunks 44.4 and 44.5 (docs/specs/sim-broker.md has the broker side). `SimBroker.submit_spread(SpreadOrder)` is one order of two legs, 1:1, a bought leg and a sold leg on the same underlying, expiry and right. The unit is a debit spread (the bought leg is the dearer; paid on the open, received on the close) or a credit spread (the sold leg is the dearer; received on the open, paid on the close), keyed as `engine.governor.spread_key`.

- Modelled: the governor's `check_spread` first; the bought leg a positive quantity and the sold leg a negative one, both keyed by compact OCC; a credit unit holding back width x 100 x contracts from free cash until it closes or settles; the most possible loss of the open units for the governor's rooms; a close that reverses both legs at once and must match a held unit; both legs settled on the first session after expiry at the intrinsic value of the expiry-date close (the bought leg receives it, the sold leg pays it, no fee), the unit removed and its held-back cash released, as `fill` records with `settlement: true`, `spread: true` and `units`; equity, positions and the reconcile counting the sold leg.
- Interim fill rule (`OPTION_MODEL` 2, while `config/options.yaml` has no `spread` block): each leg is priced by the model at the underlying's open and filled at the far side as a single option is (the bought leg at mid x (1 + half_spread), the sold leg at mid x (1 - half_spread)), each leg with its own fees as above. The net price a share is the difference. `fill_point` applies here only.
- Net-price fill rule (plan 44.7, `OPTION_MODEL` 3). It is on only when `config/options.yaml` carries a `spread` block with both numbers, which chunk 44.6 writes from `scripts/spread_cost_sample.py --summarise`: `spread.leg_half_width_usd` (a dollar floor a share) and `spread.leg_half_width_frac` (a share of the leg's model mid). One without the other, a negative or not-a-number value, or a share of 1 or more is refused when the config loads. A leg's half-width is `multiple x max(leg_half_width_usd, leg_half_width_frac x leg mid)`, with `multiple` 1 or 2 (`SimBroker(..., spread_cost_multiple=)`, default 1; the result is read at both). The net price a share is the model's net mid moved against the trader by both legs' half-widths: a debit open and a credit close pay it more, a debit close and a credit open receive it less. Each leg fills at its own mid moved by its own half-width (the bought leg up, the sold leg down), so the legs sum to the net price; the per-leg fees are as above, on those leg prices, at 1x and 2x alike (a fee does not scale with the multiple). `fill_point` and `half_spread` are not read. A sold leg never fills below 0: the part of its half-width its price cannot take is added to the bought leg, so the net price stays the net mid moved by both half-widths. The checks after the price (a bought-side leg price of at least `OPTION_MIN_TICK`, an open's net price above 0 and below the width, free cash) are unchanged. The ledger's spread `order` and `fill` records then carry `option_model: 3` and `cost_multiple`; with the block absent they do not. A single option's fill and fees do not change. No number is in the repo's config until 44.6 has read three market days.
- Refused: an expired leg; an open on or after the expiry date; a bought-side leg price under `OPTION_MIN_TICK` (on a close the bought-side leg is the sold leg being bought back); an open whose net fill price is not above 0 and below the width of the strikes; not enough free cash; a net mid whose sign does not match the unit's kind (the governor's estimate of the net price is the model's net mid, floored at one cent). A sold option with no covering bought leg is still refused: a single sell of more than is held, a single buy of a sold leg and a single sell of the bought leg of an open unit are all refused.
- Not modelled: early exercise and assignment (a sold call can be assigned before a dividend in real trading), dividends, a quoted-width model beyond the two sampled numbers (the same dollar floor and share for every underlying, strike and day), more than two legs, a ratio other than 1:1, margin beyond the width held back.

## The model's version

`engine.options.OPTION_MODEL` (an integer, 2 since plan 05.6 added the volatility premium) numbers the option price and fee rules above. A change to those rules raises it. A spread filled by the net-price rule is model 3 (`engine.options.OPTION_MODEL_SPREAD`); `engine.options.model_version(options_config)` gives 3 when the `spread` block is present and 2 when it is not, and the constant `OPTION_MODEL` stays 2 for every single option. `engine.broker.COST_MODEL` is unchanged by options: equity and crypto fills are as before.

## The quote check

`scripts/fetch_option_bars.py` (plan 05.5). Read-only market data, no orders.

- The fixed set: for each monthly expiry (third Friday) from February to November 2024, the SPY call and put whose strike is the whole dollar nearest SPY's unadjusted close 45 days before expiry: 20 contracts. Each contract's window runs from 60 to 30 days before its expiry (near the money, 30 to 60 days to run).
- `--fetch` gets SPY's unadjusted daily bars (IEX, from 2023-10-02, so the first window has a 20-day volatility) and each contract's daily bars in its window from Alpaca's free plan (option data starts February 2024). Keys come from the environment only (`engine/envkeys.py`); the script never reads `.env`. No request reaches past 2024-12-02, and a returned bar dated after it stops the run before anything is written (the holdout, ADR-0039). It writes `data/options/spy_raw_daily.csv` (+ meta), one `<OCC symbol>.csv` per contract and `data/options/meta.json`, and refuses to overwrite.
- `--compare` prices each contract on each day of its window with `engine.options` at SPY's close that day (volatility from the closes before it, with the config's window and premium; the rate from `data/long/rf_daily.csv` as the model uses it, or `--rate 0`) and reports the gap, (bar close - model) / model: median, quartiles, median absolute gap and the share of days within the half spread, overall, for calls and puts, and per half (`fit`: February-June expiries; `oos`: July-November). The 05.5 run (experiment 0024) used rate 0, the script's default then. The free plan's historical option data used here is daily bars, so the check compares the model with the bar close, not a quote, and says so. `--json FILE` also writes the summary.
- `--fit` (plan 05.6) fits the volatility premium on the `fit` half only: for each window (10, 20, 30, 40, 60 days) and kind (`mult`, `add`), the premium on a grid that makes the larger of the `fit` call and put median gaps smallest; then, among those within the half spread on the `fit` half, the setting with the smallest `fit` median absolute gap. The `oos` half is reported for every row, at the fitted premium and at 0, and never chooses.
- The result is a page in `docs/experiments/`; it changes no rule. Black-Scholes here ignores SPY's dividend (about 1.3% a year), which makes model calls a little dear and puts a little cheap; the page reads the gap with that in mind.

## Tests

- `tests/test_broker_spread_costs.py` (44.7, hand-worked, made-up cost numbers injected into a copy of the config): debit and credit, open and close, 1x and 2x, the floor binding and the share binding, the sold-leg floor at 0, fees, a partial or bad `spread` block refused, the absent-numbers path equal to the interim rule, model version 2 versus 3, the repo config carrying no numbers.

- `tests/test_options_config.py`: the repo file loads with the ADR-0040 values; every value is marked; each bad value is refused.
- `tests/test_options_price.py`: OCC parsing (compact and padded, agrees with the governor's pattern, bad symbols refused); Black-Scholes against published values (Hull's S=42, K=40, r=10%, vol=20%, T=0.5: call 4.7594, put 0.8086; S=K=100, r=5%, vol=20%, T=1: call 10.4506, put 5.5735); put-call parity; zero days is the intrinsic value; zero volatility; realised volatility of a known series and its minimum history; the rate conversion; a model price from synthetic bars; the volatility premium (times and plus points, bad values refused, a model price at the raised volatility).
- `tests/test_options_fill.py`: a call and a put round trip at the far side with fees, in the ledger and reconciled; each fill point; an option on a blocked made-up symbol (`ZZZT`) refused by the governor; a fraction of a contract refused; selling more than held refused; no options config refused; too little underlying history refused; the governor's x100 notional; equity marked at the model price; the rate from `cash_rate`; the config's volatility premium raises the fill; an expired contract cannot be bought; a contract bought padded is sold compact, four spellings are one position and one cap, and a padded buy settles once under the compact key (27.11). `tests/test_governor.py` (27.11): the held quantity and the position cap add up the spellings of one option contract.
- `tests/test_options_expiry.py`: a call and a put held to expiry, in, at and out of the money: nothing settles on the expiry date, the first session after pays the difference x 100 x contracts or $0, a `fill` with `settlement: true` and realised P&L, reconciled, once; settlement is not an order; an expiry date with no session uses the last close before it; a settled contract is gone. Also (24.26): a buy on or after the expiry date is refused, the day before still fills, a sell on the expiry date is unchanged, a buy that prices or fills at 0, below 0 or nan is refused, and `underlying_is_unadjusted` / `require_unadjusted` on raw, adjusted and malformed meta.
- `tests/test_fetch_option_bars.py` (a fake client, no network): the fixed set (expiries, strikes near the money, windows); the files written; a bar after 2024-12-02 stops the run with nothing written; no request past the cut; a failed fetch names the error type only; no keys in the environment is refused; the comparison finds a known gap; the command line writes the summary; the comparison splits by half and right and prices at a premium; the fit chooses from the first half alone and reports the second half's miss; `SPY_START` leaves 61 XNYS closes before the first window day, and on a made-up fetched set `observations` with `FIT_WINDOWS` keeps every contract day the 20-day window keeps (the old start of 2023-10-02 keeps 13 of 20).
