#!/bin/bash
# Merge the finished chunks of the grid / tile features into single arrays (CPU only).
#SBATCH --job-name=tv-embgrid-merge
#SBATCH --account=pi-hohndor
#SBATCH --partition=cpu-only
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=02:00:00
#SBATCH --output=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.out
#SBATCH --error=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.err
set -euo pipefail
ROOT=/mnt/data/u/hohndor/flopo-vision
cd "$ROOT/pilot-v1/src-embed"
"$ROOT/vision-pixi/envs/default/bin/python" -u embed_grid.py --merge "$@"
