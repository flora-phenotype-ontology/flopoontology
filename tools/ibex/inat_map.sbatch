#!/bin/bash
# iNaturalist bulk run (CPU): grid-cell maps of the traits for the website (bulk_map.py).
#   sbatch --array=0-25 inat_map.sbatch          every trait (array index = position in the sorted trait list)
#   sbatch inat_map.sbatch flower_colour [--limit 2 --out DIR]
#   finer layer: sbatch --array=0-25 --export=ALL,MAP_OUT=$BASE/map/fine,MAP_ARGS="--cell 0.25 --skip-index" inat_map.sbatch
#SBATCH --job-name=inat-map
#SBATCH --cpus-per-task=4
#SBATCH --mem=128G
#SBATCH --time=08:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-inat/logs/%x-%A_%a.out
set -euo pipefail
BASE=/ibex/project/c2014/hohndor/flopo-inat
TRAIT=${1:-${SLURM_ARRAY_TASK_ID:-flower_colour}}; shift || true
OUT=${MAP_OUT:-$BASE/map}
if [[ ${1:-} == --out ]]; then OUT=$2; shift 2; fi
$BASE/env/bin/python -u $BASE/src/bulk_map.py $BASE $BASE/meta/taxa.csv.gz $OUT --trait $TRAIT ${MAP_ARGS:-} "$@"
