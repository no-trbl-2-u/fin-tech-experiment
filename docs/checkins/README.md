# Check-in grids

Before each check-in (ADR-0020), register an experiment in `docs/experiments/` that states `grid size: N`, then run:

    python3 scripts/run_grid.py --spec docs/checkins/<date>-grid.yaml --experiment NNNN --out results/grid-NNNN.json

The dashboard artifact only reads that JSON; its knobs pick among saved results.

## Spec YAML

    symbols: [SPY]                    # list
    csv: data/verified/spy_daily.csv       # path, or {SPY: path, ...} for several symbols
    benchmark: {symbol: SPY, csv: data/verified/spy_daily.csv}   # optional if SPY is in csv
    window: {start: 2016-01-04, end: 2026-12-02}            # FULL window including holdout
    holdout_years: 2                  # default and minimum 2 (ADR-0019)
    capital: 2000
    limits: config/limits.yaml        # optional base; never modified
    costs: config/costs.yaml          # optional base
    strategies:
      - {name: buyhold}
      - {name: trend, months: [6, 8, 10, 12]}
    dials:                            # lists; omit a dial to use the base value
      max_position_pct: [10, 25, 50]
      daily_loss_stop_pct: [5, 10]
      risk_per_trade_pct: [0.25, 0.5]
      cost_multiplier: [1, 2, 3]

Grid size = symbols x strategy entries (trend counts once per month value) x product of dial list lengths. The experiment file must state the same number.

## Output

`{meta, dials, results: [{combo, metrics}], best}`. `meta.attempt_count` is the attempt count. All verdicts say "tuning-window only, not a pass". Holdout years are never run.
