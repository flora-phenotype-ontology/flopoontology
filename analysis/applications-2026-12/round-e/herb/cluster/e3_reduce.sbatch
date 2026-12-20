#!/bin/bash
#SBATCH --job-name=herbE-reduce
#SBATCH --partition=batch
#SBATCH --cpus-per-task=4
#SBATCH --mem=24G
#SBATCH --time=06:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-herb/phen-e/logs/%x-%j.out
set -euo pipefail
O=/ibex/project/c2014/hohndor/flopo-herb/phen-e; export TMPDIR=$O/tmp; mkdir -p $TMPDIR
/ibex/project/c2014/hohndor/flopo-inat/env/bin/python -u $O/src/e3_reduce.py $O $O/src
gzip -f $O/labelled.tsv $O/unlabelled.tsv; ls -la $O
