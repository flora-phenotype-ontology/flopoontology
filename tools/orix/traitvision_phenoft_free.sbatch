#!/bin/bash
# Flowering / fruiting with the image model trained too (phenology_ft.py), preemptible on freecycle: the program writes a
# checkpoint at every scored point and on SIGTERM, and this script requeues itself until done.marker exists.
#   sbatch traitvision_phenoft_free.sbatch NAME [phenology_ft.py options]        -> pilot-v2/pheno-ft/NAME
#SBATCH --job-name=tv-phenoft
#SBATCH --account=pi-hohndor
#SBATCH --partition=freecycle
#SBATCH --qos=freecycle
#SBATCH --gres=gpu:nvidia_h200:1
#SBATCH --cpus-per-task=48
#SBATCH --mem=160G
#SBATCH --time=02:00:00
#SBATCH --requeue
#SBATCH --signal=TERM@300
#SBATCH --output=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.%r.out
#SBATCH --error=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.%r.err
set -uo pipefail
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1
echo "job $SLURM_JOB_ID restart ${SLURM_RESTART_COUNT:-0}"
trap '' TERM
NAME=$1
shift
ROOT=/mnt/data/u/hohndor/flopo-vision
DATA=$ROOT/pilot-v2
OUT=$DATA/pheno-ft/$NAME
cd "$ROOT/pilot-v1/src"
stdbuf -oL nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits -l 30 >> "$ROOT/logs/gpu-$SLURM_JOB_ID.txt" &
srun "$ROOT/vision-pixi/envs/default/bin/python" -u phenology_ft.py --data "$DATA" --model "$ROOT/staged-models-v1/bioclip2" \
  --pv "$ROOT/pilot-v1/sota-out/phenovision/scores.npz" --out "$OUT" "$@" &
wait $!; rc=$?
kill %1 2>/dev/null
(( rc != 0 )) && exit $rc
[[ -f $OUT/done.marker ]] && exit 0
scontrol requeue "$SLURM_JOB_ID"
