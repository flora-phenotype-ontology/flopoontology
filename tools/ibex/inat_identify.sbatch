#!/bin/bash
# iNaturalist bulk run (CPU): species identification from the predicted traits, binned by the species' number of
# observations (bulk_identify.py).   sbatch inat_identify.sbatch [OUT.json] [extra arguments, e.g. --limit 2]
#SBATCH --job-name=inat-identify
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --time=12:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-inat/logs/%x-%j.out
set -euo pipefail
BASE=/ibex/project/c2014/hohndor/flopo-inat
OUT=${1:-$BASE/identify/identify.json}; shift || true
mkdir -p "$(dirname "$OUT")"
OMP_NUM_THREADS=16 $BASE/env/bin/python -u $BASE/src/bulk_identify.py $BASE $BASE/heads/labels-v5.tsv \
  $BASE/meta/wcvp-species-regions.tsv $BASE/meta/level3.geojson "$OUT" "$@"
