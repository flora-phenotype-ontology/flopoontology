#!/bin/bash
# Training tests for the herbarium-sheet trait model on ORIX: heads on frozen sheet embeddings (flopo2/herbvision/sheet_train.py).
#   sbatch [--time=..] herb_train.sbatch ARMS_FILE [PROCESSES] [extra options of "sheet_train.py fit"]
# EMB=DIR in the environment selects the whole-sheet embeddings (default: labels not blanked; emb-bc2-tiles/images: blanked).
# The arms of ARMS_FILE (under herb-v1/src/) are split over PROCESSES processes that share the one GPU (default 3), so the
# GPU stays busy; data are loaded once per process.  Results: herb-v1/runs/NAME/{pred.npz,quick.json}.  The species tables
# for the benchmark are written afterwards on CPU (herb_write.sbatch).  GPU use is logged every 30 s to logs/gpu-JOB.txt.
#SBATCH --job-name=herb-train
#SBATCH --account=pi-hohndor
#SBATCH --partition=pi-hohndor
#SBATCH --qos=pi-hohndor
#SBATCH --gres=gpu:nvidia_h200:1
#SBATCH --cpus-per-task=12
#SBATCH --mem=160G
#SBATCH --time=02:00:00
#SBATCH --output=/mnt/data/u/hohndor/flopo-vision/herb-v1/logs/%x-%j.out
#SBATCH --error=/mnt/data/u/hohndor/flopo-vision/herb-v1/logs/%x-%j.err
set -euo pipefail
export OMP_NUM_THREADS=4
ROOT=/mnt/data/u/hohndor/flopo-vision
H=$ROOT/herb-v1
PY=$ROOT/vision-pixi/envs/default/bin/python
ARMS=$H/src/$1; N=${2:-3}; shift; shift || true
stdbuf -oL nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader,nounits -l 30 > "$H/logs/gpu-$SLURM_JOB_ID.txt" &
SMI=$!
trap 'kill $SMI 2>/dev/null || true' EXIT
PIDS=""
for i in $(seq 0 $((N - 1))); do
  "$PY" -u $H/src/sheet_train.py fit --emb ${EMB:-$H/emb-bc2-whole/images} --tiles ${TILES:-$H/emb-bc2-tiles/images} --pilot $H/gbif/pilot.tsv \
    --labels $H/labels/labels-v6.tsv --measures $H/labels/measure-labels-v4.tsv \
    --photos $ROOT/pilot-v2/emb --photo-table $ROOT/pilot-v2/inat-photos-v4-all.tsv \
    --out $H/runs --arms $ARMS --part $i/$N "$@" > $H/logs/herb-train-$SLURM_JOB_ID-$i.log 2>&1 &
  PIDS="$PIDS $!"
done
wait $PIDS || true
grep -h "^ARM" $H/logs/herb-train-$SLURM_JOB_ID-*.log || true
