#!/bin/bash
# Herbarium sheets: linear heads on whole-sheet embeddings and the family guess, genera held out.
#SBATCH --job-name=herb-base
#SBATCH --account=pi-hohndor
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=02:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-herb/logs/%x-%j.out
set -euo pipefail
B=/ibex/project/c2014/hohndor/flopo-herb; I=/ibex/project/c2014/hohndor/flopo-inat
$I/env/bin/python -u $B/src/sheet_baseline.py ${EMB:-$B/emb-bc2-whole/images} $B/gbif/pilot.tsv $B/labels/labels-v6.tsv $B/labels/measure-labels-v4.tsv ${OUT:-$B/runs/whole224} "$@"
