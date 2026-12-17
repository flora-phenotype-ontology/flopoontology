#!/bin/bash
# Arms of baseline_v2.py of step 2 (--pool vis, --sizes hetero, --counts ordinal) from pilot-v1/src-step2 (a flat copy of src/ plus the step-2 files), several runs side by side on one GPU.
#   sbatch traitvision_bench_arms.sbatch NAME=OPTIONS,NAME=OPTIONS,...     options with "_" for spaces, e.g. base-s0=--seed_0_--learn
# -> pilot-v1/bench-v1/runs/NAME (baseline-v2.json, pred-*.npz, species-pred.tsv.gz, split.txt, run.log)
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
DATA=$ROOT/pilot-v1
PY=$ROOT/vision-pixi/envs/default/bin/python
cd "$DATA/src-step2"
stdbuf -oL nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits -l 30 > "$ROOT/logs/gpu-$SLURM_JOB_ID.txt" &
PIDS=""
for RUN in ${1//,/ }; do
  NAME=${RUN%%=*}; OPTS=${RUN#*=}
  OUT=$DATA/bench-v1/runs/$NAME
  mkdir -p "$OUT"
  ( "$PY" -u baseline_v2.py fit --data "$DATA" --out "$OUT" ${OPTS//_/ } > "$OUT/run.log" 2>&1 \
    && "$PY" -u species_pred_vis.py "$DATA/inat-photos-v3-all.tsv" "$OUT" >> "$OUT/run.log" 2>&1 ) &
  PIDS="$PIDS $!"
done
wait $PIDS || true
tail -n 2 "$DATA"/bench-v1/runs/*/run.log 2>/dev/null | tail -n 40
