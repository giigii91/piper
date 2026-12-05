#!/bin/bash
# run.sh <root> <out> classic|joint
S=/tmp/claude-0/-home-user-piper/46348c8d-e663-5d11-81ad-9e7b208bb946/scratchpad
root=$1; out=$2; mode=$3
rm -rf "$out"
if [ "$mode" = joint ]; then
  args=(--training-mode joint --windows 64 --flows fast --properties complex --histories 2 --full-spectra-only --operators abs,abslog,mean --depth 1 --experiments 6 --batch-size 6 --joint '{"steps":10,"gradient_check":false}')
elif [ "$mode" = dense ]; then
  args=(--windows 128 --properties amplitude,phase --flows fast --depth 1 --experiments 6 --batch-size 6 --analysis-hop 1)
else
  args=(--windows 64,128 --properties amplitude,phase --flows fast --depth 1 --experiments 12 --batch-size 6)
fi
s=$(date +%s.%N)
cd $root && PYTHONPATH=$root OMP_NUM_THREADS=2 $S/venv/bin/python -c "import phonolab, sys; sys.stderr.write(phonolab.__file__ + chr(10)); from phonolab.cli import main; sys.exit(main(sys.argv[1:]))" discover --dataset $S/p4/long --results "$out" --device cpu --sample-rate 16000 "${args[@]}" --quiet > "$out.log" 2>&1
echo "$(echo "$(date +%s.%N) - $s" | bc)"
