"""The one real run of the options spread past-data test, O-0001 (plan 44, chunks 44.10 and 44.11). Past data only. No orders.

  python3 scripts/spread_test_run.py            # the one real run (refuses a second)

It is refused, before any price file is opened and with nothing written, when:
  - config/options.yaml has no `spread` block with the two measured leg half-widths (chunk 44.6 writes them);
  - no file under docs/experiments/ holds the entry `- id: O-0001` (chunk 44.8 writes it);
  - results/spreadtest/ already holds the guard file, the report, the limits table, or an attempt line of run O-0001.
Only then does it read the raw bars of data/options/raw/ (SPY, QQQ, IWM; 2024-12-02 at the latest), the SPY benchmark of
data/verified/spy_daily.csv, config/limits.yaml, config/options.yaml and the pot's limit numbers, write an attempt line for
each of the two versions, replay each at 1x and 2x costs and the limits table, and write the report, the table and, last, the
guard file, all under results/spreadtest/. The owner says go for the run (chunk 44.11); nothing runs this by accident today.
Nothing here reads a key or sends an order: the broker is the simulator.
"""
import argparse
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import data as engine_data  # noqa: E402
from engine import governor  # noqa: E402
from engine import options as opt  # noqa: E402
from engine.spreadtest import attempts, runner, score  # noqa: E402

ENTRY_LINE = re.compile(rf"^- id: {re.escape(runner.RUN)}\b", re.MULTILINE)


def find_entry(root):
    """The experiment entry of the run: a markdown file under docs/experiments/ with the line `- id: O-0001`, or None."""
    folder = Path(root) / "docs" / "experiments"
    for p in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        try:
            if ENTRY_LINE.search(p.read_text(encoding="utf-8")):
                return p
        except OSError:
            continue
    return None


def main(argv=None, root=None, today=None):
    root = Path(root) if root is not None else ROOT
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--label", default=None, help='set to "model-priced, not evidence" when the spread check missed (such a run cannot pass)')
    a = ap.parse_args(argv)
    try:
        options_cfg = opt.load_options_config(root / "config" / "options.yaml")
        runner.require_measured_costs(options_cfg)
        if find_entry(root) is None:
            raise runner.RunRefused(f"no experiment entry {runner.RUN} under docs/experiments/: chunk 44.8 writes it first")
        results = root / "results" / "spreadtest"
        runner.check_guard(results)
        pot = runner.load_pot(root / runner.POT_CONFIG)
        base_limits = governor.load_limits(root / "config" / "limits.yaml")
        bars = runner.load_bars(root / "data" / "options" / "raw")
        spy = engine_data.load_tuning_bars(str(root / "data" / "verified" / "spy_daily.csv"), symbol="SPY")
        out = runner.run_experiment(results_dir=results, bars=bars, spy_bars=spy, options_cfg=options_cfg,
                                    base_limits=base_limits, pot=pot, guard_path=results / runner.GUARD_NAME,
                                    recorded=(today or date.today()).isoformat(), label=a.label)
    except (runner.RunRefused, opt.OptionsError, attempts.AttemptsError, score.ScoreError, engine_data.DataError,
            governor.LimitsError, attempts.TrialsError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    res = out["result"]
    print(f"{runner.RUN}: attempts counted {res['n_attempts']}; experiment {'passes' if res['experiment_pass'] else 'fails'}")
    for v, r in res["versions"].items():
        dsr = r["deflated_sharpe"]
        print(f"  version {v}: {'PASSES' if r['passes'] else 'fails'} ({'; '.join(r['reasons']) or 'all limbs, both costs, bar met'}); "
              f"Deflated Sharpe {'n/a' if dsr is None else f'{dsr:.3f}'}")
    print(f"limits table: {len(out['table']['rows'])} rows, {out['table']['label']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
