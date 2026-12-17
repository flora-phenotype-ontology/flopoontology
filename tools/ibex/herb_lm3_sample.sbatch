#!/bin/bash
# CPU: sample of sheets for the LeafMachine3 comparison (flopo2/herbvision/lm3_sample.py).   sbatch src/herb_lm3_sample.sbatch [options]
#SBATCH --job-name=herb-lm3-sample
#SBATCH --account=pi-hohndor
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=04:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-herb/logs/%x-%j.out
set -euo pipefail
B=/ibex/project/c2014/hohndor/flopo-herb
/ibex/project/c2014/hohndor/flopo-inat/env/bin/python -u $B/src/lm3_sample.py $B/gbif/pilot.tsv $B/images/done.tsv $B/labels/measure-labels-v4.tsv $B/images/shards $B/lm3/sample "$@"
