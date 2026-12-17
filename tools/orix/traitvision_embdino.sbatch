#!/bin/bash
# DINOv3 embeddings of all trait photographs for one model size and resolution (embed_dino.py): PCA fit, embedding, merge.
#   qsub.sh --job-name=d3-TAG src-embed/traitvision_embdino.sbatch TAG ARCH WEIGHTS SIZE BATCH [extra options]
# Preemptible and resumable: the PCA and finished chunks are kept after a requeue.
#SBATCH --job-name=tv-embdino
#SBATCH --account=pi-hohndor
#SBATCH --partition=freecycle-h200,freecycle-h100
#SBATCH --qos=freecycle
#SBATCH --requeue
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=32
#SBATCH --mem=160G
#SBATCH --time=24:00:00
#SBATCH --signal=B:TERM@30
#SBATCH --output=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.out
#SBATCH --error=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.err
set -euo pipefail
export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1
ROOT=/mnt/data/u/hohndor/flopo-vision
PY=$ROOT/vision-pixi/envs/default/bin/python
cd "$ROOT/pilot-v1/src-embed"
TAG=$1; ARCH=$2; W=$3; SIZE=$4; BATCH=$5; shift 5
stdbuf -oL nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits -l 30 > "$ROOT/logs/gpu-$SLURM_JOB_ID.txt" &
SMI=$!
trap 'kill $SMI 2>/dev/null || true' EXIT
( "$PY" -u embed_dino.py --tag "$TAG" --arch "$ARCH" --weights "$W" --size "$SIZE" --batch "$BATCH" --fit-pca "$@" \
  && "$PY" -u embed_dino.py --tag "$TAG" --arch "$ARCH" --weights "$W" --size "$SIZE" --batch "$BATCH" "$@" \
  && "$PY" -u embed_dino.py --tag "$TAG" --merge ) &
WORK=$!
trap 'kill $WORK 2>/dev/null || true; wait $WORK 2>/dev/null || true; exit 143' TERM
wait $WORK
