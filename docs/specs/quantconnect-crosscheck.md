# Spec: the QuantConnect cross-check

Code: `quantconnect/<rule>.py` (one self-contained port per rule), `scripts/crosscheck_gap.py` (the gap
check), `config/crosscheck.yaml` (the gap limits). Status: draft. Built by plan 06, chunks 06.1 and 06.2;
06.3 records the first result. Law: ADR-0026 (finalists are re-run on QuantConnect before the holdout; a large
gap blocks), ADR-0041 (how, and what counts as large). Evidence: `research/raw/19-lean-quantconnect.md`.

## What it is for

A finalist's rule is run a second time on a backtester we did not write, on price data we did not fetch.
If QuantConnect and our engine disagree by much, something is wrong in our code, our data or our costs, and
the finalist does not face the holdout until the gap is explained.

## Who does what

- **Claude** writes the port, `quantconnect/<rule>.py`, keeps it in the repo, runs our own backtest for the
  same window and costs, and saves that result under `results/`.
- **The owner** pastes the port into QuantConnect's free cloud editor, runs it (about 10 minutes), and hands
  back two numbers. This is the only step that touches QuantConnect. No account link, no API key, no orders.
- **Claude** runs `scripts/crosscheck_gap.py` with our result and the owner's numbers and records both, the
  gaps and the verdict in `docs/experiments/`.

Claude never contacts QuantConnect, never logs in, and never asks for QuantConnect credentials.

## The owner's paste-and-run steps

Each port repeats these in its header, with its own file name.

1. Sign in at quantconnect.com (free plan) and open **Algorithm Lab**. Create a new **Python** project.
2. Open the project's `main.py`, delete everything in it, and paste the whole port file.
3. Click **Backtest** (the play button). Wait for it to finish; the free plan runs one backtest at a time.
4. On the result page, open the **Overview** (or **Statistics**) panel and read:
   - **Compounding Annual Return** (a percent, for example `12.877%`)
   - **Drawdown** (a percent, for example `33.700%`)
5. Hand back those two numbers exactly as shown. Optionally also hand back the statistics JSON (result page,
   download or copy of the statistics); `scripts/crosscheck_gap.py --qc-json` reads it.
6. Do not change the dates, the cash or the cost lines in the file. If QuantConnect shows an error, hand back
   the error text instead.

## What is handed back

Two numbers, both percent, as QuantConnect prints them:

| QuantConnect label | Our field | Meaning |
|---|---|---|
| Compounding Annual Return | `metrics.strategy.cagr` (x100) | yearly return, compounded |
| Drawdown | `metrics.strategy.max_drawdown` (x100) | largest drop from a peak, end-of-day equity |

Both sides compute the yearly return over calendar time (ours: `(last / first) ** (365.25 / days) - 1`,
`engine/metrics.py`).

## The cost match

QuantConnect's default slippage is zero (`research/raw/19-lean-quantconnect.md`), so a port that kept the
defaults would measure cost models, not code. Every port sets, per security:

- **Fee:** `ConstantFeeModel(commission_usd)`, from `config/costs.yaml` (`us_equity`: $0).
- **Slippage:** `ConstantSlippageModel((half_spread_bps + slippage_bps) / 10000)`, from `config/costs.yaml`
  (`us_equity`: 0.5 + 1.0 = 1.5 bps adverse on every fill). Our `SimBroker` fills a buy at
  `open * (1 + (half_spread_bps + slippage_bps) / 10000)` and a sell at `open * (1 - ...)`; QuantConnect's
  constant slippage model moves the fill price the same fraction against the order. QuantConnect does not add
  a spread to daily trade bars, so the half-spread goes into the slippage number.
- **Fill timing:** our engine decides at a session's close and fills at the next session's open
  (`engine/backtest.py`). Ports use daily bars and place **market-on-open** orders after the close, so they
  fill at the next official open too.
- **Prices:** our CSVs are split- and dividend-adjusted (Alpaca `adjustment=all`); ports use QuantConnect's
  `DataNormalizationMode.ADJUSTED`, so dividends are in the price on both sides and neither pays them as cash.
- **Cash:** the same starting cash on both sides, earning nothing (our default; `cash_rate` off).

A port states its cost numbers as named constants at the top of the file; a test reads them and checks they
equal `config/costs.yaml`. A change to `config/costs.yaml` fails that test until the port is updated.

### Cash and whole shares

QuantConnect buys US equities in whole shares; our engine buys fractional shares (ADR-0023 D12). At $2,000
(our default capital) a whole-share SPY buy leaves up to about 8% of the cash idle, which alone could move the
yearly return by about a point. Ports therefore start with **$100,000** and our comparison run uses
`--capital 100000` too: with no commission and costs in basis points, our returns do not depend on the cash,
and QuantConnect's idle remainder falls under about 0.2%. QuantConnect's `set_holdings` keeps a 0.25% cash
buffer by default; ports size orders the same way and accept that small drag.

## The holdout rule

The holdout (2024-12-03 to 2026-12-02, ADR-0039) is never sent to QuantConnect:

- A port's window ends on or before 2024-12-02. The first port's window is 2016-01-04 to 2024-11-29.
- No date inside the holdout appears anywhere in a port file, not even in a comment; a test reads every port
  and checks.
- Our comparison run reads its bars through `engine.data.load_tuning_bars` (`scripts/run_backtest.py`),
  which never returns a bar after 2024-12-02.
- `scripts/crosscheck_gap.py` refuses a result file that touches the holdout (`engine.holdout.holdout_hits`).

## The gap limits

`config/crosscheck.yaml` (ADR-0041, owner, 2026-12-06; both are dashboard knobs):

| Key | Value | Blocks when |
|---|---|---|
| `max_return_gap_pts` | 1.0 | \|our yearly return - QuantConnect's\| is MORE than this many percentage points |
| `max_drawdown_gap_pts` | 3.0 | \|our largest drop - QuantConnect's\| is MORE than this many percentage points |

A gap equal to the limit passes: each gap is rounded to 6 decimals before it is compared, so a gap that
reads exactly the limit as typed is not blocked by float error. No limit changes. A block holds the finalist back from the holdout until the gap is explained
(ADR-0026); the explanation goes in the finalist's experiment page. The first control-rule port shows the
normal gap; if it sits near or above a limit, that is a `[needs-user-call]` on retuning the knobs or fixing
the cost match first (ADR-0041, "What would change this").

## `scripts/crosscheck_gap.py`

```
python scripts/crosscheck_gap.py --ours results/<our result>.json --qc-return 12.877 --qc-drawdown 33.7
python scripts/crosscheck_gap.py --ours results/<our result>.json --qc-json <statistics.json | ->
```

- `--ours`: a `scripts/run_backtest.py` result. It reads `metrics.strategy.cagr` and
  `metrics.strategy.max_drawdown` (fractions), or top-level `cagr` and `max_drawdown`.
- QuantConnect's numbers: either `--qc-return` and `--qc-drawdown` (percent; a trailing `%` is allowed), or
  `--qc-json`, a JSON object holding `"Compounding Annual Return"` and `"Drawdown"` at the top level or under
  `statistics` (values like `"12.877%"`). `-` reads it from stdin, so the owner's paste works as is. A negative
  drawdown is read as its size.
- `--config`: the limits, default `config/crosscheck.yaml`.
- `--qc-start` and `--qc-end` (together, `YYYY-MM-DD`) and `--qc-capital`: the window and the starting cash
  of the QuantConnect run, as the owner set them. Each given part is compared with our result's `start`,
  `end` and `capital`; one that differs blocks (exit 1) even when both gaps are inside, and the verdict names
  it (`window differs: ours ..., QuantConnect ...`, `capital differs: ...`). A part not given is said to be
  not compared: the verdict prints `window not compared` and `capital not compared`. Our result must record
  what is asked for (`start` and `end`, top level or under `metrics.strategy`; `capital`), or it is refused.
- Prints both values, both gaps and both limits, then `PASS` or `BLOCK` with the reasons.
- Exit 0 PASS, 1 BLOCK, 2 refused.

Fails closed (refused, exit 2, counts as BLOCK): only one of `--qc-start` and `--qc-end`; a date not in
`YYYY-MM-DD`; a capital that is not a number above 0; a missing, empty or non-numeric number; NaN or infinity; a
yearly return outside -100%..1000% or a drop outside 0%..100%; only one of the two hand-typed numbers; both
input forms at once; unreadable JSON or JSON without both labels; a result file without both metrics or that
touches the holdout; a limits file that is missing, lacks a key, or holds a limit that is not a number above 0.

It imports no network library and never calls QuantConnect.

## Ports

| Port | Rule | Window | Our result | Status |
|---|---|---|---|---|
| `quantconnect/spy_buyhold.py` | SPY buy-and-hold (control) | 2016-01-04 to 2024-11-29 | `results/0023-qc-spy-buyhold.json`: 14.87%/yr, largest drop 33.74% | waiting on the owner's run (06.3); `docs/experiments/0023-qc-crosscheck-spy-buyhold.md` |

Our side of the buy-and-hold port: `data/verified/spy_daily.csv` (Alpaca SIP, `adjustment=all`; tuning rows
only), `config/costs.yaml` us_equity (0.5 + 1.0 bps, $0 commission), `config/limits.yaml`, $100,000,
fractional shares, cash earning nothing. The result file pins the data hash, the costs used and the engine
commit.

Next: SPY weekly 26-week trend (plan 06, Design).
