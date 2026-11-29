#!/bin/bash
# iNaturalist bulk run, step 5 (CPU): per-species trait summary of the rare-species batches (0-8).
#SBATCH --job-name=inat-summary
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=02:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-inat/logs/%x-%j.out
set -euo pipefail
BASE=/ibex/project/c2014/hohndor/flopo-inat
$BASE/env/bin/python -u $BASE/src/bulk_species_summary.py $BASE $BASE/heads/labels-v5.tsv $BASE/rare-species-traits.tsv
