#!/bin/bash
# Flowering / fruiting with the image model trained too, against PhenoVision (phenology_ft.py).
#   sbatch traitvision_phenoft.sbatch NAME [phenology_ft.py options]        -> pilot-v2/pheno-ft/NAME
#SBATCH --job-name=tv-phenoft
#SBATCH --account=pi-hohndor
#SBATCH --partition=pi-hohndor
#SBATCH --qos=pi-hohndor
#SBATCH --gres=gpu:nvidia_h200:1
#SBATCH --cpus-per-task=48
#SBATCH --mem=160G
#SBATCH --time=01:30:00
#SBATCH --output=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.out
#SBATCH --error=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.err
set -euo pipefail
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1
NAME=$1
shift
ROOT=/mnt/data/u/hohndor/flopo-vision
DATA=$ROOT/pilot-v2
cd "$ROOT/pilot-v1/src"
stdbuf -oL nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits -l 30 > "$ROOT/logs/gpu-$SLURM_JOB_ID.txt" &
"$ROOT/vision-pixi/envs/default/bin/python" -u phenology_ft.py --data "$DATA" --model "$ROOT/staged-models-v1/bioclip2" \
  --pv "$ROOT/pilot-v1/sota-out/phenovision/scores.npz" --out "$DATA/pheno-ft/$NAME" "$@"
kill %1 2>/dev/null || true
