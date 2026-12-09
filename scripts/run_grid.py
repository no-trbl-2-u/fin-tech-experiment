"""Run the check-in simulation grid (ADR-0020) on the tuning window only. Paper simulation only.

  python3 scripts/run_grid.py --spec docs/checkins/2026-12-grid.yaml --experiment 0003 \
      --out results/grid-0003.json

Needs a registered experiment (docs/experiments/NNNN-*.md, status shakedown or counts) whose
text states the grid size as "grid size: N" matching the spec. Refuses to overwrite --out.
Never modifies config/limits.yaml. See docs/specs/grid.md.
The file also carries engine_commit, engine_dirty, limits_version and data_sha256 (engine/provenance.py, 18.9).
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from engine.grid import GridError, expand, load_spec, run_grid  # noqa: E402
from engine.provenance import pins  # noqa: E402
from run_backtest import find_experiment  # noqa: E402

from engine import trials  # noqa: E402

GRID_SIZE = re.compile(r"grid\s*size\**\s*:?\**\s*(\d+)", re.I)


def registry_series(res):
    """Each result's weekly return series for the trial registry (18.1), from its weekly curve, which is
    then taken out of `res` so the result file is what it was without --trials."""
    out = []
    for r in res["results"]:
        curve = r.pop("curve", None) or []
        out.append(trials.returns_from_curve([[p[0], p[1]] for p in curve]) or None)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--spec", required=True)
    ap.add_argument("--experiment", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--experiments-dir", default=str(ROOT / "docs" / "experiments"))
    ap.add_argument("--trials", help="optional: the trial registry (log/trials.jsonl, plan/18); one line per "
                                     "combination, with its weekly return series, is added to it")
    a = ap.parse_args(argv)
    try:
        exp, status = find_experiment(a.experiment, a.experiments_dir)
        spec = load_spec(a.spec, root=ROOT)
        n = len(expand(spec))
        m = GRID_SIZE.search(exp.read_text(encoding="utf-8"))
        if not m:
            raise ValueError(f"{exp.name} must state the grid size, e.g. 'grid size: {n}'")
        if int(m.group(1)) != n:
            raise ValueError(f"{exp.name} states grid size {m.group(1)} but the spec has {n} combinations")
        out = Path(a.out)
        if out.exists():
            raise ValueError(f"{out} already exists; choose a new name")
        if a.trials:
            trials.read(a.trials)                       # a registry that cannot be read stops the run before it starts
    except (ValueError, GridError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    try:
        res = run_grid(spec, experiment=a.experiment, keep_curves=bool(a.trials),
                       progress=lambda i, t: print(f"\r{i}/{t}", end="", file=sys.stderr))
    except GridError as e:
        print(f"\nREFUSED: {e}", file=sys.stderr)
        return 2
    series = registry_series(res) if a.trials else None     # the curves go to the registry, not the file
    res["meta"]["experiment_status"] = status
    res["meta"]["counts_as_result"] = status == "counts"
    # 18.9: what the file was made from. Top-level keys added; every older key is as it was.
    csvs = [spec["csv"][s] for s in sorted(spec["csv"])] + [spec["benchmark"]["csv"]] + ([spec["cash_rate"]] if spec.get("cash_rate") else [])
    res.update(pins(csvs, spec["limits"]))
    # 26.9 (D78): the tries are counted first. If the append fails nothing is written; if the write fails
    # after it, the rerun adds 0 (a line already in the registry is skipped by its identity).
    if a.trials:
        try:
            added = trials.append(a.trials, trials.from_grid(res, returns=series))
        except (ValueError, OSError) as e:             # TrialsError is a ValueError
            print(f"\nREFUSED: trial registry not written, so no result file: {e}", file=sys.stderr)
            return 2
        print(f"\ntrial registry: {len(added)} line{'' if len(added) == 1 else 's'} added -> {a.trials}")
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, indent=1, sort_keys=True), encoding="utf-8")
    except OSError as e:
        print(f"\nREFUSED: could not write {out}: {e}; a rerun counts each combination once", file=sys.stderr)
        return 2
    b = res["best"]
    print(f"\nexperiment {a.experiment} ({status}): {res['meta']['attempt_count']} attempts, tuning window "
          f"to {res['meta']['tuning_end']}; holdout untouched.")
    print(f"best (gate then return): {b['combo']} return {b['metrics']['total_return']:.2%}, "
          f"gate_pass {b['metrics']['gate_pass']} [{b['verdict_label']}]")
    print(f"at {res['results'][0]['stressed']['cost_multiplier']}x costs: "
          f"{sum(1 for x in res['results'] if x['fragile'])} of {len(res['results'])} results fragile")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
