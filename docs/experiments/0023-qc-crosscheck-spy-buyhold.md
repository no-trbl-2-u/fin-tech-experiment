# Experiment 0023: QuantConnect cross-check, SPY buy-and-hold (control)

- id: 0023
- date written: 2026-12-06
- status: shakedown (a check of our engine against QuantConnect on a control rule, not a strategy try; no new attempt)
- attempt count so far: 159 (unchanged: SPY buy-and-hold is the benchmark, not a candidate)

## Hypothesis

Our engine and QuantConnect, given the same rule, window, cash and costs, agree within the ADR-0041 limits: yearly return within 1 point and largest drop within 3 points.

## Metric

Yearly return (compounding annual return) and largest drop (max drawdown, end-of-day equity) of SPY buy-and-hold, ours (`scripts/run_backtest.py`) against QuantConnect's (`quantconnect/spy_buyhold.py`, run by the owner on the free cloud). Both gaps in percentage points, from `scripts/crosscheck_gap.py`. Procedure: `docs/specs/quantconnect-crosscheck.md`.

## Pass/fail numbers

From ADR-0041 (owner, accepted 2026-12-06), `config/crosscheck.yaml`: pass if the return gap is at most 1.0 point and the drawdown gap at most 3.0 points; otherwise blocked until explained. This is the first port: ADR-0041 says it shows the normal gap, and a gap near the limits is a `[needs-user-call]` on retuning them.

## Data window

- Ours: `data/verified/spy_daily.csv` (Alpaca SIP, `adjustment=all`, split- and dividend-adjusted; tuning rows only, the holdout rows are sealed), read through `engine.data.load_tuning_bars`. QuantConnect: its own SPY daily data, `DataNormalizationMode.ADJUSTED`.
- Window: 2016-01-04 to 2024-11-29 (inside tuning; plan 06, Design).
- Holdout window (used once, at the end, not here): 2024-12-03 to 2026-12-02. No holdout date is in the port or in our result.
- Limits file: `config/limits.yaml` (SPY is an index ETF, exempt from the position cap; one buy). Costs file: `config/costs.yaml` us_equity: half-spread 0.5 bps, slippage 1.0 bps (an assumption, not measured), commission $0. The port sets the same: `ConstantFeeModel(0)`, `ConstantSlippageModel(0.00015)`.
- Cash: $100,000 on both sides, earning nothing (QuantConnect buys whole shares; see the spec, "Cash and whole shares"). Fractional shares on our side (the default).

## Result

### Ours (chunk 06.2)

- Date run: 2026-12-06
- Command: `python scripts/run_backtest.py --csv data/verified/spy_daily.csv --strategy buyhold --start 2016-01-04 --end 2024-11-29 --capital 100000 --experiment 0023 --limits config/limits.yaml --costs config/costs.yaml --out results/0023-qc-spy-buyhold.json`
- Result file: `results/0023-qc-spy-buyhold.json` (ledger beside it). It pins `data_sha256` of `data/verified/spy_daily.csv` (`d1cc636d...`), `costs_used` (half-spread 0.5 bps, slippage 1.0 bps, commission $0), `limits_version` and `engine_commit`.
- Numbers: yearly return (CAGR) 14.87%, largest drop 33.74%; total return 243.59%; one buy (582.89 shares at the 2016-01-05 open), no refusals. Frictionless SPY on the same closes: 14.92%, 33.79%.
- These are the two numbers QuantConnect's are compared with: 14.87 and 33.74 (`scripts/crosscheck_gap.py --ours results/0023-qc-spy-buyhold.json`).

### QuantConnect (chunk 06.3)

- Date run: 2026-12-07, by the owner on QuantConnect's free cloud (project "Hipster Violet Lemur"), `quantconnect/spy_buyhold.py` pasted unchanged.
- Numbers (Overview panel, as shown): Compounding Annual Return 15.004%, Drawdown 33.700%; start equity 100,000, end equity 347,546.93 (net profit 247.547%); total orders 1; fees $0.00.
- Gaps and verdict: `uv run --no-project --with-requirements requirements.txt python scripts/crosscheck_gap.py --ours results/0023-qc-spy-buyhold.json --qc-return 15.004 --qc-drawdown 33.700`

  |  | ours | QuantConnect | gap (pts) | limit |
  |---|---|---|---|---|
  | yearly return | 14.87% | 15.00% | 0.13 | 1 |
  | largest drop | 33.74% | 33.70% | 0.04 | 3 |

  PASS: both gaps within the limits (exit 0).
- Notes:
  - This is the normal gap ADR-0041 asked the first port to show: about a tenth of the return limit and about a seventieth of the drop limit, so the limits are not retuned and no `[needs-user-call]` row is filed.
  - QuantConnect ends about $3,955 higher (247.5% against our 243.6%). Not diagnosed; likely its own adjusted SPY series and open prices differ slightly from Alpaca's. Our frictionless SPY on the same closes is 14.92%, between the two.
  - The owner's screenshots were read in chat; the statistics JSON was not kept in the repo.
