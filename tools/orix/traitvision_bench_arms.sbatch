#!/bin/bash
# Arms of baseline_v2.py for traitbench-v1, several runs side by side on one GPU (usually the seeds of one arm).
#   sbatch traitvision_bench_arms.sbatch NAME=OPTIONS,NAME=OPTIONS,...     options with "_" for spaces, e.g. base-s0=--seed_0_--learn
# -> pilot-v1/bench-v1/runs/NAME (baseline-v2.json, pred-*.npz, species-pred.tsv.gz, split.txt, run.log)
#   --export=ALL,SEQ=1 runs them one after the other.
# Pitfalls: the run list is split on commas and "_" in the options becomes a space; never a bare "wait" (the nvidia-smi logger).
#SBATCH --job-name=tv-bench
#SBATCH --account=pi-hohndor
#SBATCH --partition=pi-hohndor
#SBATCH --qos=pi-hohndor
#SBATCH --gres=gpu:nvidia_h200:1
#SBATCH --cpus-per-task=24
#SBATCH --mem=400G
#SBATCH --time=04:00:00
#SBATCH --output=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.out
#SBATCH --error=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.err
set -euo pipefail
export OMP_NUM_THREADS=6
ROOT=/mnt/data/u/hohndor/flopo-vision
DATA=${DATA:-$ROOT/pilot-v1}   # data folder (pilot-v2 for the scaled set)
PY=$ROOT/vision-pixi/envs/default/bin/python
SRC=${SRC:-src}   # code folder under pilot-v1 (e.g. SRC=src-step1b via --export=ALL,SRC=src-step1b)
cd "$ROOT/pilot-v1/$SRC"
stdbuf -oL nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits -l 30 > "$ROOT/logs/gpu-$SLURM_JOB_ID.txt" &
PIDS=""
for RUN in ${1//,/ }; do
  NAME=${RUN%%=*}; OPTS=${RUN#*=}
  OUT=$ROOT/pilot-v1/bench-v1/runs/$NAME
  mkdir -p "$OUT"
  ( "$PY" -u baseline_v2.py fit --data "$DATA" --out "$OUT" ${OPTS//_/ } > "$OUT/run.log" 2>&1 \
    && "$PY" -u species_pred.py "$DATA/inat-photos-v3-all.tsv" "$OUT" >> "$OUT/run.log" 2>&1 ) &
  PIDS="$PIDS $!"
  if [ -n "${SEQ:-}" ]; then wait $! || true; fi   # SEQ=1: one run after the other (long candidate lists need the whole GPU memory)
done
wait $PIDS || true
tail -n 2 "$ROOT"/pilot-v1/bench-v1/runs/*/run.log 2>/dev/null | tail -n 40
