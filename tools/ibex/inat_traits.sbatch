#!/bin/bash
# iNaturalist bulk run, step 4 (CPU): FLOPOVision trait probabilities for every batch whose fingerprints are complete.
# Rerun at any time; finished batches are skipped.   sbatch inat_traits.sbatch
#SBATCH --job-name=inat-traits
#SBATCH --cpus-per-task=32
#SBATCH --mem=96G
#SBATCH --time=08:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-inat/logs/%x-%j.out
set -euo pipefail
BASE=/ibex/project/c2014/hohndor/flopo-inat
OMP_NUM_THREADS=32 $BASE/env/bin/python -u $BASE/src/bulk_traits.py $BASE/emb $BASE/traits --heads $BASE/heads --threads 32
