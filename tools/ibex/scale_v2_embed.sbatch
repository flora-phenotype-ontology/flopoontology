#!/bin/bash
# Phase 4 (scale): emb-new4.npy/.ids, the phenology-head visibility rows (vis-new4.npy) of the picked photographs (scale_v2.py embed);
# with "equiv": the embedding equivalence check against pilot-v1 (needs scale-v2/pilot-sample.npz).   sbatch scale_v2_embed.sbatch [embed|equiv]
#SBATCH --job-name=scale-embed
#SBATCH --cpus-per-task=2
#SBATCH --mem=64G
#SBATCH --time=06:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-inat/logs/%x-%j.out
set -euo pipefail
BASE=/ibex/project/c2014/hohndor/flopo-inat
$BASE/env/bin/python -u $BASE/src/scale_v2.py ${1:-embed} $BASE $BASE/scale-v2
