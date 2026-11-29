#!/bin/bash
# iNaturalist bulk run, step 3 (GPU workers): any number of these run at once on any IBEX GPU type and share the shards
# of every downloaded batch (bulk_embed.py claims shards with lock directories).   sbatch --array=1-40 inat_embed.sbatch
#SBATCH --job-name=inat-emb
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=40G
#SBATCH --time=07:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-inat/logs/%x-%A_%a.out
set -euo pipefail
BASE=/ibex/project/c2014/hohndor/flopo-inat
$BASE/env/bin/python -u $BASE/src/bulk_embed.py $BASE/images $BASE/emb --model $BASE/model --workers 7 --batch 256 --hours 6.5
