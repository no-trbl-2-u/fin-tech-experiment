# Run from the repo root. Builds a throwaway git repo under /tmp/engine-audit-proofs/p1-sonnet.
ROOT="$PWD"; mkdir -p /tmp/engine-audit-proofs/p1-sonnet

R=$(mktemp -d -p /tmp/engine-audit-proofs/p1-sonnet)
cd $R; git init -q -b main; git config user.email a@b; git config user.name n
mkdir -p config docs/adr; echo a > config/limits.yaml; echo b > CHARTER.md; echo c> docs/adr/0001.md; git add -A; git commit -qm 1
F="python3 $ROOT/scripts/loop_fence.py"
t(){ echo "--- $1"; shift; $F main "$@" ; echo "rc=$?"; }
git checkout -qb nexus/1; echo x > f.txt; git add -A; git commit -qm p; t "plain" nexus/1
git checkout -qb nexus/2 main; git mv config/limits.yaml config/limits.txt; git commit -qam mv; t "rename away" nexus/2
git checkout -qb nexus/3 main; chmod +x CHARTER.md; git commit -qam mode; t "mode only" nexus/3
git checkout -qb nexus/4 main; rm -rf docs/adr; ln -s ../x docs/adr; git add -A; git commit -qm link; t "dir->symlink" nexus/4
git checkout -qb nexus/5 main; echo y >> CHARTER.md; git commit -qam c; echo b > CHARTER.md; git commit -qam undo; t "change then undo" nexus/5
git checkout -qb nexus/6 main; mkdir -p tmp; git mv CHARTER.md tmp/c.md; echo new > CHARTER.md; git add -A; git commit -qm swap; t "move away+replace" nexus/6
git checkout -qb nexus/7 main; cp config/limits.yaml notlimits.yaml; git add -A; git commit -qm cp; t "copy of fenced (new file)" nexus/7
git checkout -q main; git checkout -qb paper-config; t "head is protected" paper-config
git checkout -qb nexus/8 main; git checkout -q main; git commit -q --allow-empty -m m; git checkout -q nexus/8; git merge -q main -m merge; t "empty merge" nexus/8
t "sha head" $(git rev-parse nexus/2)
