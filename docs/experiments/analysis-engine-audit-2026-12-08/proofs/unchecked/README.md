# Scripts of the reviewers of code not checked before (U)

What this is: the scripts of the ten reviewers who read five pieces of code that no
earlier pass had read (section "U" of `../../../analysis-engine-audit-2026-12-08.md`).
One folder per reviewer: `U<slice>-s` (Sonnet) and `U<slice>-o` (Opus). Slices: U1
`run_multi`, whole shares, cash rate, baselines, gap report, cross-check; U2 options;
U3 regime, safety, stop, reconcile, doubled-cost and crypto forward paths; U4 generator
and idea; U5 archive, post-mortem, ledger branch, provenance, pull-request hold and
review input, curve export.

All data is hand-made inside the scripts (synthetic bars, fake clients, fake `gh`,
temporary folders and temporary git repos). No real bar, no network and no broker call
is used. Nothing here is in `run_all.sh`: run the scripts one at a time, from the repo
root:

    PYTHONPATH=. python3 docs/experiments/analysis-engine-audit-2026-12-08/proofs/unchecked/U3-o/t4_fwd_crypto.py

Shell scripts in `U4-o` run with bash. `run1.sh` and `run2.sh` build their bars with
`mk.py` in the folder named by `D` (a new temporary folder if `D` is not set); run
`run1.sh` first and then `run2.sh` with the same `D`, because `run2.sh` compares its
files with `run1.sh`'s. `run2.sh` takes a few minutes.

Changes made when the scripts were copied here: the reviewers' temporary folders, which
were under a scratch folder of the session that ran them, are now the system temp
folder (`tempfile.mkdtemp()` or `mktemp -d`), and scripts that read a sibling script by
its scratch path now read it from their own folder. Nothing else was changed. Several
scripts still put the checkout's absolute path (`/home/user/fin-tech-experiment`) on
`sys.path` or read `config/` through it; on another machine, change that path to your
checkout.
