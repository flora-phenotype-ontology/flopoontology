#!/bin/bash
# Trait-vision step 7-9: frozen spatial features (BioCLIP 2 grid + tiles, DINOv3 grid), resumable chunks, preemptible.
#   qsub.sh --job-name=NAME [--dependency=afterok:ID] ../src-embed/traitvision_embgrid.sbatch ARGS-for-embed_grid.py
# Uses the sources in pilot-v1/src-embed (a copy of flopo2/traitvision/embed_grid.py); finished chunks are skipped on requeue.
#SBATCH --job-name=tv-embgrid
#SBATCH --account=pi-hohndor
#SBATCH --partition=freecycle-h200,freecycle-h100
#SBATCH --qos=freecycle
#SBATCH --requeue
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=32
#SBATCH --mem=160G
#SBATCH --time=12:00:00
#SBATCH --signal=B:TERM@30
#SBATCH --output=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.out
#SBATCH --error=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.err
set -euo pipefail
export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1
ROOT=/mnt/data/u/hohndor/flopo-vision
PY=$ROOT/vision-pixi/envs/default/bin/python
cd "$ROOT/pilot-v1/src-embed"
stdbuf -oL nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits -l 30 > "$ROOT/logs/gpu-$SLURM_JOB_ID.txt" &
SMI=$!
trap 'kill $SMI 2>/dev/null || true' EXIT
"$PY" -u embed_grid.py "$@" &
WORK=$!
trap 'kill $WORK 2>/dev/null || true; wait $WORK 2>/dev/null || true; exit 143' TERM
wait $WORK
