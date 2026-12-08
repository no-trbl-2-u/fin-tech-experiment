D=${D:-$(mktemp -d)}
[ -d "$D/data" ] || { mkdir -p "$D/data"; python3 "$(dirname "$0")/mk.py" "$D/data"; }
for n in w2 w3; do W=$D/$n; rm -rf $W; mkdir -p $W/log
printf 'symbol: QQQ\nstrategy: trend\nmonths: 10\nset_on: 2026-12-01\nset_by: claude\nreason: x\n' > $W/paper_rules.yaml
printf -- '- {symbol: SPY, strategy: buyhold}\n' > $W/candidates.yaml; done
TR="--trials $D/w2/log/trials.jsonl"
(W=$D/w2; PYTHONPATH=/home/user/fin-tech-experiment python /home/user/fin-tech-experiment/scripts/loop_generate.py --rules $W/paper_rules.yaml --candidates $W/candidates.yaml --generated $W/generated.yaml --archive $W/generated-archive.yaml --log $W/log/generated.jsonl $TR --csv SPY=$D/data/SPY.csv --csv QQQ=$D/data/QQQ.csv --cash-rate none --date 2026-12-07 > $W/out.txt; echo "w2 exit $?") &
(W=$D/w3; PYTHONPATH=/home/user/fin-tech-experiment python /home/user/fin-tech-experiment/scripts/loop_generate.py --rules $W/paper_rules.yaml --candidates $W/candidates.yaml --generated $W/generated.yaml --archive $W/generated-archive.yaml --log $W/log/generated.jsonl --csv SPY=$D/data/SPY.csv --csv QQQ=$D/data/QQQ.csv --cash-rate none --date 2026-12-07 > $W/out.txt; echo "w3 exit $?") &
wait
cmp $D/w2/log/trials.jsonl $D/w1/log/trials.jsonl && echo "trials identical to w1"
head -6 $D/w1/generated.yaml | cmp - $D/w2/generated.yaml && echo "generated identical"
head -3 $D/w1/log/generated.jsonl | cmp - $D/w2/log/generated.jsonl && echo "log identical"
cmp $D/w2/generated.yaml $D/w3/generated.yaml && echo "w3 generated same without trials"
ls $D/w3/log; tail -1 $D/w3/out.txt
