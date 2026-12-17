#!/bin/bash
# Herbarium sheets: label, stamp, barcode, scale and colour-chart boxes (Hespi detector).  Workers share the tars.
#   sbatch --array=1-8 src/herb_detect.sbatch [images|images-gbif]
#SBATCH --job-name=herb-det
#SBATCH --account=pi-hohndor
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-herb/logs/%x-%A_%a.out
set -euo pipefail
B=/ibex/project/c2014/hohndor/flopo-herb; S=${1:-images}; shift || true
$B/env-det/bin/python -u $B/src/detect_components.py $B/$S/shards $B/boxes/$S --weights $B/det/sheet-component.pt "$@"
