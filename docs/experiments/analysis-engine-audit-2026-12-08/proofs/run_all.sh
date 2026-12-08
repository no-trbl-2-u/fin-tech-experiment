#!/usr/bin/env bash
# Reruns every proof script of the 2026-12-08 engine audit. Run from the repo root:
#   bash docs/experiments/analysis-engine-audit-2026-12-08/proofs/run_all.sh
# Hand-built data only: no network, no broker, no real bars. Output goes to /tmp/engine-audit-proofs/logs/.
set -u
here="docs/experiments/analysis-engine-audit-2026-12-08/proofs"
work="/tmp/engine-audit-proofs"
mkdir -p "$work/logs"
for d in "$here"/*/; do mkdir -p "$work/$(basename "$d")"/{out,work,s1,tmp}; done
export PYTHONPATH="$PWD"
export PYTHONDONTWRITEBYTECODE=1   # no __pycache__ folders left in the checkout
fail=0
for f in "$here"/*.py "$here"/*/*.py "$here"/*/*.sh "$here"/*/*.js; do
  [ -e "$f" ] || continue
  folder="$(basename "$(dirname "$f")")"
  base="$(basename "$f")"
  name="$folder-${base%.*}"
  # helper modules imported by the proofs, not proofs themselves
  case "$base" in common.py|h.py|dailyh.py|mk.py|harness.py|sim_core.py|_common.py|variants.py) continue;; esac
  # the mutation test (section MU) takes about an hour on a copy of the repo: see mu/README.md
  [ "$folder" = mu ] && { echo "skip  $name (mutation test: see mu/README.md)"; continue; }
  # long simulations and multi-step runs (sections SIM and CR): their commands are in the findings file
  case "$folder/$base" in
    sim-opus/sim.py|sim-opus/robust.py|sim-opus/edge_inputs.py|sim-opus/summarize.py|sim-sonnet/run_table*.py|\
    sim-sonnet/edge_inputs.py|sim-sonnet/build_results.py|cleanroom/compare.py|cleanroom/ablate.py|cleanroom/gen.py|\
    sim-paired/sim2.py|sim-paired/robust2.py|sim-paired/summarize.py|sim-paired/report_tables.py)
      echo "skip  $name (long run: see the findings file)"; continue;;
  esac
  case "$f" in
    *.py) cmd=(python "$f");;
    *.sh) cmd=(bash "$f");;
    *.js) command -v node > /dev/null || { echo "skip  $name (no node)"; continue; }; cmd=(node "$f");;
  esac
  # temporary files of a proof go under its own folder in $work, never into the checkout
  if [ "$folder" = proofs ]; then tmpd="$work/tmp"; else tmpd="$work/$folder/tmp"; fi
  mkdir -p "$tmpd"
  if TMPDIR="$tmpd" timeout 300 "${cmd[@]}" > "$work/logs/$name.log" 2>&1; then echo "ran   $name"; else echo "ERROR $name (exit $?)"; fail=1; fi
done
exit $fail
