set -u
D=${D:-$(mktemp -d)}
[ -d "$D/data" ] || { mkdir -p "$D/data"; python3 "$(dirname "$0")/mk.py" "$D/data"; }
W=$D/w1; rm -rf $W; mkdir -p $W/log
printf 'symbol: QQQ\nstrategy: trend\nmonths: 10\nset_on: 2026-12-01\nset_by: claude\nreason: x\n' > $W/paper_rules.yaml
printf -- '- {symbol: SPY, strategy: buyhold}\n' > $W/candidates.yaml
g() { PYTHONPATH=/home/user/fin-tech-experiment python /home/user/fin-tech-experiment/scripts/loop_generate.py --rules $W/paper_rules.yaml --candidates $W/candidates.yaml --generated $W/generated.yaml --archive $W/generated-archive.yaml --log $W/log/generated.jsonl --trials $W/log/trials.jsonl --csv SPY=$D/data/SPY.csv --csv QQQ=$D/data/QQQ.csv --cash-rate none --date $1; echo "exit $?"; }
time g 2026-12-07
g 2026-12-07
g 2026-12-08
wc -l $W/log/*.jsonl; cat $W/generated.yaml; cat $W/log/generated.jsonl | cut -c1-200
