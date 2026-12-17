#!/bin/bash
# Arms of baseline_v2.py of step 3 (--feat: token-set photo encoder on BioCLIP 2 / DINOv3 grid and tile features) from pilot-v1/src-step3,
# several runs (usually the 3 seeds of one arm) side by side on one GPU. Same run list format as traitvision_bench_arms.sbatch
# (NAME=OPTIONS,NAME=OPTIONS; "_" in the options becomes a space; never a bare "wait").
# Resumable after a preemption: a run whose species-pred.tsv.gz is finished is skipped, one with baseline-v2.json continues with --reuse (finished traits).
#   sbatch traitvision_bench_step3.sbatch feat-grid-s0=--seed_0_--learn_--weights_none_--calib_--calib-level_species_--feat_bc2grid,...
#SBATCH --job-name=tv-feat
#SBATCH --account=pi-hohndor
#SBATCH --partition=freecycle-h200
#SBATCH --qos=freecycle
#SBATCH --requeue
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=24
#SBATCH --mem=400G
#SBATCH --time=1-00:00:00
#SBATCH --output=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.out
#SBATCH --error=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.err
set -euo pipefail
export OMP_NUM_THREADS=6
ROOT=/mnt/data/u/hohndor/flopo-vision
DATA=$ROOT/pilot-v1
PY=$ROOT/vision-pixi/envs/default/bin/python
SRC=${SRC:-src-step3}
cd "$DATA/$SRC"
stdbuf -oL nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader,nounits -l 30 > "$ROOT/logs/gpu-$SLURM_JOB_ID.txt" &
SMI=$!
trap 'kill $SMI 2>/dev/null || true' EXIT
PIDS=""
for RUN in ${1//,/ }; do
  NAME=${RUN%%=*}; OPTS=${RUN#*=}
  OUT=$DATA/bench-v1/runs/$NAME
  mkdir -p "$OUT"
  SP=species_pred.py; case "$OPTS" in *--pool_vis*) SP=species_pred_vis.py;; esac
  if [ -s "$OUT/species-pred.tsv.gz" ] && gzip -t "$OUT/species-pred.tsv.gz" 2>/dev/null; then echo "$NAME finished"; continue; fi
  RE=""; if [ -s "$OUT/baseline-v2.json" ]; then RE="--reuse $OUT"; fi
  ( "$PY" -u baseline_v2.py fit --data "$DATA" --out "$OUT" ${OPTS//_/ } $RE >> "$OUT/run.log" 2>&1 \
    && "$PY" -u $SP "$DATA/inat-photos-v3-all.tsv" "$OUT" >> "$OUT/run.log" 2>&1 ) &
  PIDS="$PIDS $!"
done
wait $PIDS || true
tail -n 2 "$DATA"/bench-v1/runs/*/run.log 2>/dev/null | tail -n 40
