#!/bin/bash
# CPU: species tables (benchmark format) of the finished arms of herb_train.sbatch.   sbatch herb_write.sbatch [NAME ...]
#SBATCH --job-name=herb-write
#SBATCH --account=pi-hohndor
#SBATCH --partition=cpu-only
#SBATCH --qos=cpu-only
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=/mnt/data/u/hohndor/flopo-vision/herb-v1/logs/%x-%j.out
#SBATCH --error=/mnt/data/u/hohndor/flopo-vision/herb-v1/logs/%x-%j.err
set -euo pipefail
ROOT=/mnt/data/u/hohndor/flopo-vision
$ROOT/vision-pixi/envs/default/bin/python -u $ROOT/herb-v1/src/sheet_train.py write $ROOT/herb-v1/runs "$@"
