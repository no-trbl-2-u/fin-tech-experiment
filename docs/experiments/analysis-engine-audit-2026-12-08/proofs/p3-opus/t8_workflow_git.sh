#!/usr/bin/env bash
# daily-sim.yml step "Use the loop's current rules if the paper-config branch has them", run as written
# (GitHub's default shell: bash -e -o pipefail) against a throwaway git remote under /tmp.
# A: the paper-config branch has paper_rules.yaml but no candidates.yaml.
# B: `git ls-remote` fails (exit 128: network or auth), which the step reads as "no branch".
# Run from the repo root. Writes only under /tmp/engine-audit-proofs/p3-opus/git.
set -u
ROOT="$PWD"
W=/tmp/engine-audit-proofs/p3-opus/git
rm -rf "$W"; mkdir -p "$W"
python3 - "$ROOT/.github/workflows/daily-sim.yml" > "$W/step.sh" <<'PY'
import sys, yaml
wf = yaml.safe_load(open(sys.argv[1]))
for job in wf["jobs"].values():
    for st in job.get("steps", []):
        if st.get("name", "").startswith("Use the loop's current rules"):
            print(st["run"])
PY
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
git init -q --bare -b main "$W/origin.git"
git init -q -b main "$W/seed"; cd "$W/seed"
mkdir -p config
printf -- '- {symbol: QQQ, strategy: trend}\n- {symbol: SPY, strategy: trend_weekly}\n' > config/candidates.yaml
printf 'symbol: SPY\nstrategy: buyhold\n' > config/paper_rules.yaml
git add -A; git commit -qm main; git push -q "$W/origin.git" main 2>/dev/null
git checkout -q --orphan paper-config; git rm -rqf .
printf 'symbol: QQQ\nstrategy: trend\nmonths: 10\n' > paper_rules.yaml
git add -A; git commit -qm loop; git push -q "$W/origin.git" paper-config 2>/dev/null
git clone -q "$W/origin.git" "$W/run"; cd "$W/run"; git checkout -q main
count() { python3 -c "import yaml;print(len(yaml.safe_load(open('config/candidates.yaml')) or []))"; }
echo "A before step: candidates on main = $(count)"
bash -e -o pipefail "$W/step.sh" > "$W/a.out" 2>&1; echo "A step exit $?"
echo "A after step: config/candidates.yaml bytes = $(wc -c < config/candidates.yaml), candidates read = $(count)"
echo "A rules in force: $(tr '\n' ' ' < config/paper_rules.yaml)"
git checkout -q -- config
mkdir -p "$W/fakebin"
cat > "$W/fakebin/git" <<'G'
#!/usr/bin/env bash
if [ "$1" = ls-remote ]; then echo "fatal: unable to access remote" >&2; exit 128; fi
exec /usr/bin/git "$@"
G
chmod +x "$W/fakebin/git"
PATH="$W/fakebin:$PATH" bash -e -o pipefail "$W/step.sh" > "$W/b.out" 2>&1; echo "B step exit $?"
echo "B rules in force (paper-config holds QQQ trend 10): $(tr '\n' ' ' < config/paper_rules.yaml)"
