D=$(mktemp -d); W=$D/wi; rm -rf $W; mkdir -p $W/pc
printf '# Candidates\n\n## Pending\n\n(empty - populated by expand)\n\n## Promoted\n\nnone\n' > $W/CANDIDATES.md
mk() { python - "$1" "$2" "$3" > $W/idea.json <<'P'
import json,sys
print(json.dumps({"date": sys.argv[1], "title": "Hold it", "strategy_name": sys.argv[2], "rule": "Hold.", "evidence": "9 of 12 days.", "source": None, "test": "Backtest.", "test_window_end": "2024-12-02", "symbols": [sys.argv[3]]}))
P
}
f() { PYTHONPATH=/home/user/fin-tech-experiment python /home/user/fin-tech-experiment/scripts/loop_idea.py --idea $W/idea.json --log $W/pc/log/ideas.jsonl --candidates $W/CANDIDATES.md --date $1; echo "exit $?"; }
mk 2026-12-01 lookalike $'АNТ'; f 2026-12-01
mk 2026-12-07 other QQQ; f 2026-12-07
mk 2026-12-08 other QQQ; f 2026-12-08
mk 2026-12-09 other2 QQQ; f 2026-12-09
cat $W/CANDIDATES.md; cat $W/pc/log/ideas.jsonl
