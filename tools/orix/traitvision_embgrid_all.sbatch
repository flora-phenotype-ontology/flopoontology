#!/bin/bash
# Trait-vision step 7-9 in one preemptible job (one GPU, about 2.5 h): PCA fit (skipped when pca.npz exists), BioCLIP 2
# grid + tiles and DINOv3 grid for the observer and training photographs, then the merge into single arrays.
# Resumable: finished chunks are skipped after a requeue.
#SBATCH --job-name=tv-embgrid-all
#SBATCH --account=pi-hohndor
#SBATCH --partition=freecycle-h200,freecycle-h100
#SBATCH --qos=freecycle
#SBATCH --requeue
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=32
#SBATCH --mem=160G
#SBATCH --time=08:00:00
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
"$PY" -u embed_grid.py --model bioclip2,dinov3 --mode grid --fit-pca
"$PY" -u embed_grid.py --model bioclip2,dinov3 --mode grid,tiles --splits field,train
"$PY" -u embed_grid.py --merge
