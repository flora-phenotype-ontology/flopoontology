#!/bin/bash
# iNaturalist bulk run: DINOv3 ViT-L/16 embeddings of all photographs (bulk_embed_dino.py). Any number of these run at once on the
# small GPUs (GTX 1080 Ti, P100, RTX 2080 Ti, P6000) and share the shards.   sbatch --array=1-170%24 inat_embed_dino.sbatch
#SBATCH --job-name=inat-d3
#SBATCH --gres=gpu:1
#SBATCH --constraint=small_gpu
#SBATCH --cpus-per-task=8
#SBATCH --mem=40G
#SBATCH --time=07:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-inat/logs/%x-%A_%a.out
set -euo pipefail
BASE=/ibex/project/c2014/hohndor/flopo-inat
$BASE/env/bin/python -u $BASE/src/bulk_embed_dino.py $BASE/images $BASE/emb-d3 --weights $BASE/model-dinov3-vitl16/model.safetensors \
  --pca $BASE/model-dinov3-vitl16/pca-l256.npz --workers 7 --batch 128 --hours 6.5 "$@"
