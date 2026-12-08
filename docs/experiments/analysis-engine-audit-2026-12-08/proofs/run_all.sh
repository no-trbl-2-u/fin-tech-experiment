#!/usr/bin/env bash
# Reruns every proof script of the 2026-12-08 engine audit. Run from the repo root:
#   bash docs/experiments/analysis-engine-audit-2026-12-08/proofs/run_all.sh
# Hand-built data only: no network, no broker, no real bars. Output goes to /tmp/engine-audit-proofs/logs/.
set -u
here="docs/experiments/analysis-engine-audit-2026-12-08/proofs"
work="/tmp/engine-audit-proofs"
mkdir -p "$work/logs"
for d in "$here"/*/; do mkdir -p "$work/$(basename "$d")"/{out,work,s1}; done
export PYTHONPATH="$PWD"
fail=0
for f in "$here"/*.py "$here"/*/*.py; do
  name="$(basename "$(dirname "$f")")-$(basename "$f" .py)"
  case "$(basename "$f")" in common.py) continue;; esac
  if timeout 300 python "$f" > "$work/logs/$name.log" 2>&1; then echo "ran   $name"; else echo "ERROR $name (exit $?)"; fail=1; fi
done
exit $fail
