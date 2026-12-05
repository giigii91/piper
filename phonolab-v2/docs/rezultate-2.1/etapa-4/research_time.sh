#!/bin/bash
# research_time.sh <package root> <results> <mode classic|joint> [extra...]
S=${SCRATCH}
root=$1; out=$2; mode=$3; shift 3
rm -rf "$out"
if [ "$mode" = joint ]; then
  args=(--training-mode joint --windows 64 --flows fast --properties complex --histories 2 --full-spectra-only --operators abs,abslog,mean --depth 1 --experiments 6 --batch-size 6 --joint '{"steps":10,"gradient_check":false}')
else
  args=(--windows 64,128 --properties amplitude,phase --flows fast --depth 1 --experiments 12 --batch-size 6)
fi
s=$(date +%s.%N)
cd "$root" && OMP_NUM_THREADS=2 $S/venv/bin/python -m phonolab discover --dataset $S/p4/long --results "$out" --device cpu --sample-rate 16000 "${args[@]}" "$@" --quiet > "$out.log" 2>&1
echo "$(echo "$(date +%s.%N) - $s" | bc)"
