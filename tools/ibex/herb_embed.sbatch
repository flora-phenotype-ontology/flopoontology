#!/bin/bash
# Herbarium sheets, baseline embeddings: whole sheet, BioCLIP 2, 224 px.  Workers share the tar files.
#   sbatch --array=1-8 src/herb_embed.sbatch [images|images-gbif]
#SBATCH --job-name=herb-emb
#SBATCH --account=pi-hohndor
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-herb/logs/%x-%A_%a.out
set -euo pipefail
B=/ibex/project/c2014/hohndor/flopo-herb; I=/ibex/project/c2014/hohndor/flopo-inat; S=${1:-images}
$I/env/bin/python -u $B/src/embed_sheets.py $B/$S/shards $B/emb-bc2-whole/$S --model $I/model --workers 4 --batch 256 --hours 1.8
