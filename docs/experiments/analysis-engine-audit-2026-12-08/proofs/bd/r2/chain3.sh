#!/bin/bash
# waits for run1.py (pid $1) to end, then runs items 3, 5, 6 one after another (keeps at most 2 processes)
while [ -d /proc/$1 ]; do sleep 5; done
cd "$(dirname "$0")"
export PYTHONPATH=/home/user/fin-tech-experiment
for i in 3 5 6; do python3 run3.py $i > run3_$i.log 2>&1; done
