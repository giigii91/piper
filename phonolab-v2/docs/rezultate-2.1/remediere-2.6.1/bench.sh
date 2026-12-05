#!/bin/bash
# bench.sh <root> <out.json> <seed> [objective-json]
S=/tmp/claude-0/-home-user-piper/46348c8d-e663-5d11-81ad-9e7b208bb946/scratchpad
cd $S/audit && OMP_NUM_THREADS=1 $S/venv/bin/python -I $1/bench/joint_benchmark.py --package-root $1 --seed $3 --steps 80 --threads 1 --together --objective "${4:-{\}}" --options "${5:-{\}}" --output $2 > $2.log 2>&1
