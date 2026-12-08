#!/usr/bin/env bash
# paper-run.yml steps "Fetch the existing ledger ..." and "Use the daily loop's rules ...", run as written
# (bash -e -o pipefail) against a throwaway remote that has both branches, with a `git` whose
# `ls-remote` fails (exit 128: network or auth). The steps read that as "no branch".
# Run from the repo root. Writes only under /tmp/engine-audit-proofs/p4-opus/git.
set -u
ROOT="$PWD"
W=/tmp/engine-audit-proofs/p4-opus/git
rm -rf "$W"; mkdir -p "$W"
python3 - "$ROOT/.github/workflows/paper-run.yml" > "$W/steps.sh" <<'PY'
import sys, yaml
wf = yaml.safe_load(open(sys.argv[1]))
for st in wf["jobs"]["run"]["steps"]:
    n = st.get("name", "")
    if n.startswith("Fetch the existing ledger") or n.startswith("Use the daily loop's rules"):
        print(st["run"])
PY
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
git init -q --bare -b main "$W/origin.git"
git init -q -b main "$W/seed"; cd "$W/seed"
mkdir -p config; printf 'symbol: SPY\nstrategy: buyhold\n' > config/paper_rules.yaml
git add -A; git commit -qm main; git push -q "$W/origin.git" main 2>/dev/null
git checkout -q --orphan paper-ledger; git rm -rqf .
printf '{"seq": 1, "kind": "order"}\n{"seq": 2, "kind": "fill"}\n' > ledger.jsonl
git add -A; git commit -qm ledger; git push -q "$W/origin.git" paper-ledger 2>/dev/null
git checkout -q --orphan paper-config; git rm -rqf .
printf 'symbol: QQQ\nstrategy: trend\nmonths: 10\n' > paper_rules.yaml
git add -A; git commit -qm rules; git push -q "$W/origin.git" paper-config 2>/dev/null
git clone -q "$W/origin.git" "$W/run"; cd "$W/run"
echo "== real git"
bash -e -o pipefail "$W/steps.sh"; echo "exit $?; ledger lines: $(wc -l < results/paper/ledger.jsonl 2>/dev/null || echo none)"
git checkout -q -- config; rm -rf results
mkdir -p "$W/fakebin"
cat > "$W/fakebin/git" <<'G'
#!/usr/bin/env bash
if [ "$1" = ls-remote ]; then echo "fatal: unable to access remote" >&2; exit 128; fi
exec /usr/bin/git "$@"
G
chmod +x "$W/fakebin/git"
echo "== ls-remote fails with exit 128"
PATH="$W/fakebin:$PATH" bash -e -o pipefail "$W/steps.sh"; echo "exit $?; ledger file: $(ls results/paper/ledger.jsonl 2>/dev/null || echo none)"
