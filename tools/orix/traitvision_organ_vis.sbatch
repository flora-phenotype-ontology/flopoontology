#!/bin/bash
# Aligned organ-visibility features (PhenoVision, Pl@ntNet organ head, Grounding DINO boxes) for baseline_v2.py --pool vis. CPU only.
#   sbatch traitvision_organ_vis.sbatch      -> pilot-v1/organ-vis-v1{,-field}.npy, *.ids.npy, organ-vis-v1.cols.json
#SBATCH --job-name=tv-organvis
#SBATCH --account=pi-hohndor
#SBATCH --partition=cpu-only
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=02:00:00
#SBATCH --output=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.out
#SBATCH --error=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.err
set -euo pipefail
ROOT=/mnt/data/u/hohndor/flopo-vision
DATA=$ROOT/pilot-v1
cd "$DATA/src-step2"
$ROOT/vision-pixi/envs/default/bin/python -u vis_pool_test.py
$ROOT/vision-pixi/envs/default/bin/python -u organ_vis.py "$DATA"
