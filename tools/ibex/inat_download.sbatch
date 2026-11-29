#!/bin/bash
# iNaturalist bulk run, step 2 (CPU, array over batches): download one batch into tar shards.
#   sbatch --array=0-9%4 inat_download.sbatch
#SBATCH --job-name=inat-dl
#SBATCH --partition=batch
#SBATCH --cpus-per-task=16
#SBATCH --mem=24G
#SBATCH --time=24:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-inat/logs/%x-%A_%a.out
set -euo pipefail
BASE=/ibex/project/c2014/hohndor/flopo-inat
B=$(printf %04d $SLURM_ARRAY_TASK_ID)
$BASE/env/bin/python -u $BASE/src/bulk_download.py $BASE/manifests/batch-$B.tsv $BASE/images/batch-$B --threads ${THREADS:-96}
touch $BASE/images/batch-$B/DONE
