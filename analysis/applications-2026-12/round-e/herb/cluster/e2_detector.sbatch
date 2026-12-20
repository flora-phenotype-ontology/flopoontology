#!/bin/bash
#SBATCH --job-name=herbE-detector
#SBATCH --account=pi-hohndor
#SBATCH --partition=cpu-only
#SBATCH --cpus-per-task=16
#SBATCH --mem=60G
#SBATCH --time=02:55:00
#SBATCH --output=/mnt/data/u/hohndor/flopo-vision/herb-phen-e/logs/%x-%j.out
set -euo pipefail
R=/mnt/data/u/hohndor/flopo-vision; E=$R/herb-phen-e
export TMPDIR=$E/tmp; mkdir -p $TMPDIR
$R/sota-env/bin/python -u $E/src/e2_detector.py $R/herb-v1/emb-bc2-tiles $R/herb-v1/gbif/pilot.tsv $E/pilot_labels.tsv $E/detector
