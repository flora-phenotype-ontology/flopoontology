#!/bin/bash
# iNaturalist bulk run (CPU): per-photograph trait values from the genus-fold heads (bulk_photo_fold.py). Rerun at any
# time; batches already scored are skipped.
#SBATCH --job-name=inat-pfold
#SBATCH --cpus-per-task=32
#SBATCH --mem=96G
#SBATCH --time=12:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-inat/logs/%x-%j.out
set -euo pipefail
BASE=/ibex/project/c2014/hohndor/flopo-inat
OMP_NUM_THREADS=32 $BASE/env/bin/python -u $BASE/src/bulk_photo_fold.py $BASE $BASE/fold-heads --threads 32
