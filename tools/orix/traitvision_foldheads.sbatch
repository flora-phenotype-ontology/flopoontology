#!/bin/bash
# Heads for the IBEX bulk run: genus-fold heads of every categorical trait and the flowering head (fold_heads.py).
# sbatch [--export=ALL,TRAITS=flower_colour,OUT=fold-heads-test] traitvision_foldheads.sbatch
#SBATCH --job-name=tv-foldheads
#SBATCH --account=pi-hohndor
#SBATCH --partition=pi-hohndor
#SBATCH --qos=pi-hohndor
#SBATCH --gres=gpu:nvidia_h200:1
#SBATCH --cpus-per-task=16
#SBATCH --mem=200G
#SBATCH --time=04:00:00
#SBATCH --output=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.out
#SBATCH --error=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.err
set -euo pipefail
export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=8
ROOT=/mnt/data/u/hohndor/flopo-vision
DATA=$ROOT/pilot-v1
cd "$DATA/src"
stdbuf -oL nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits -l 15 > "$ROOT/logs/gpu-$SLURM_JOB_ID.txt" &
"$ROOT/vision-pixi/envs/default/bin/python" -u fold_heads.py "$DATA" "$DATA/${OUT:-fold-heads-v1}" ${TRAITS:+--traits $TRAITS}
