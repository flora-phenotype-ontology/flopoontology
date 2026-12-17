#!/bin/bash
# Herbarium sheets: BioCLIP 2 embeddings of the whole sheet and 12 tiles, labels blanked (needs the boxes of herb_detect.sbatch).
#   sbatch --array=1-8 src/herb_tiles.sbatch [images|images-gbif] [OUT_NAME] [options, e.g. --keep-labels]
#SBATCH --job-name=herb-tiles
#SBATCH --account=pi-hohndor
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=6
#SBATCH --mem=48G
#SBATCH --time=02:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-herb/logs/%x-%A_%a.out
set -euo pipefail
B=/ibex/project/c2014/hohndor/flopo-herb; I=/ibex/project/c2014/hohndor/flopo-inat; S=${1:-images}; O=${2:-emb-bc2-tiles}; shift || true; shift || true
$I/env/bin/python -u $B/src/embed_tiles.py $B/$S/shards $B/boxes/$S $B/$O/$S --model $I/model --workers 6 --batch 24 --hours 1.8 "$@"
