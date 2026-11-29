#!/bin/bash
# iNaturalist bulk run (CPU): per-species trait values from the genus-fold heads, flower and fruit traits from the
# photographs that show them (bulk_heldout.py).   sbatch inat_heldout.sbatch [BATCH ...]   (default: rare batches 0-8)
#SBATCH --job-name=inat-heldout
#SBATCH --cpus-per-task=32
#SBATCH --mem=64G
#SBATCH --time=12:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-inat/logs/%x-%j.out
set -euo pipefail
BASE=/ibex/project/c2014/hohndor/flopo-inat
OMP_NUM_THREADS=32 $BASE/env/bin/python -u $BASE/src/bulk_heldout.py $BASE $BASE/fold-heads $BASE/heads/labels-v5.tsv \
  $BASE/meta/taxa.csv.gz $BASE/rare-species-heldout.tsv "$@"
