#!/bin/bash
# Flowering / fruiting against PhenoVision on observations made after its training snapshot (phenology_fair.py).
#   sbatch traitvision_phenofair.sbatch OUTNAME [phenology_fair.py options]      (about 20 min; heads on stored embeddings)
#SBATCH --job-name=tv-phenofair
#SBATCH --account=pi-hohndor
#SBATCH --partition=pi-hohndor
#SBATCH --qos=pi-hohndor
#SBATCH --gres=gpu:nvidia_h200:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --time=00:59:00
#SBATCH --output=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.out
#SBATCH --error=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.err
set -euo pipefail
export OMP_NUM_THREADS=8
ROOT=/mnt/data/u/hohndor/flopo-vision
DATA=$ROOT/pilot-v2
PY=$ROOT/vision-pixi/envs/default/bin/python
NAME=$1; shift
cd "$ROOT/pilot-v1/src"
stdbuf -oL nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits -l 30 > "$ROOT/logs/gpu-$SLURM_JOB_ID.txt" &
"$PY" -u phenology_fair.py --data "$DATA" --pv "$ROOT/pilot-v1/sota-out/phenovision/scores.npz" \
  --flora "$DATA/bench-v1/runs/scale6-s0" --out "$DATA/pheno-fair/$NAME" "$@"
kill %1 2>/dev/null || true
