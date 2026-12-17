#!/bin/bash
# Herbarium pilot: sheet list from the registered GBIF download (dwca_manifest.py).   sbatch herb_manifest.sbatch
#SBATCH --job-name=herb-manifest
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=12:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-herb/logs/%x-%j.out
set -euo pipefail
B=/ibex/project/c2014/hohndor/flopo-herb
/ibex/project/c2014/hohndor/flopo-inat/env/bin/python -u $B/src/dwca_manifest.py $B/gbif/0011697-261203113834103.zip $B/gbif/flora-species-keys.tsv $B/gbif
