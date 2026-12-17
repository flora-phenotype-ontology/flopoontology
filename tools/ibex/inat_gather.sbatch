#!/bin/bash
# Rows of a bulk embedding run for a list of photo ids (gather_ids.py).   sbatch inat_gather.sbatch EMB_DIR IDS OUT_PREFIX
#SBATCH --job-name=inat-gather
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=06:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-inat/logs/%x-%j.out
set -euo pipefail
BASE=/ibex/project/c2014/hohndor/flopo-inat
$BASE/env/bin/python -u $BASE/src/gather_ids.py "$@"
