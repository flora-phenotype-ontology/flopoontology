#!/bin/bash
# Low-rank adapters for DINOv3 trained on flora traits, genera of one fold held out (dino_adapter.py), then the embeddings of
# all photographs with the adapted model (embed_dino.py --lora).
#   qsub.sh --job-name=d3-lora src-embed/traitvision_dinoadapter.sbatch NAME TAG [options of dino_adapter.py]
# -> pilot-v1/adapters/NAME (state.pt, lora.pt, log.tsv), pilot-v1/emb-d3-TAG[-field]
# Preemptible and resumable: training resumes from state.pt, the embedding from its finished chunks.
#SBATCH --job-name=tv-dinoadapter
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
NAME=$1; TAG=$2; shift 2
OUT=$ROOT/pilot-v1/adapters/$NAME
stdbuf -oL nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits -l 30 > "$ROOT/logs/gpu-$SLURM_JOB_ID.txt" &
SMI=$!
trap 'kill $SMI 2>/dev/null || true' EXIT
( { [ -f "$OUT/lora.pt" ] || "$PY" -u dino_adapter.py --out "$OUT" "$@"; } \
  && { [ "$TAG" = none ] || { "$PY" -u embed_dino.py --tag "$TAG" --lora "$OUT/lora.pt" --fit-pca \
  && "$PY" -u embed_dino.py --tag "$TAG" --lora "$OUT/lora.pt" \
  && "$PY" -u embed_dino.py --tag "$TAG" --merge; }; } ) &
WORK=$!
trap 'kill $WORK 2>/dev/null || true; wait $WORK 2>/dev/null || true; exit 143' TERM
wait $WORK
