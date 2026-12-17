#!/bin/bash
#SBATCH --job-name=herb-fetch
#SBATCH --account=pi-hohndor
#SBATCH --partition=batch
#SBATCH --cpus-per-task=24
#SBATCH --mem=48G
#SBATCH --time=4-00:00:00
#SBATCH --signal=TERM@120
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-herb/logs/herb-fetch-%j.out
# Download the pilot herbarium sheets (list from herb_manifest.sbatch), reduced to 2,000 pixels, into tar shards.
# Restartable: sheets listed in images/done.tsv are skipped.   sbatch src/herb_fetch.sbatch [extra options]
B=/ibex/project/c2014/hohndor/flopo-herb
exec /ibex/project/c2014/hohndor/flopo-inat/env/bin/python -u $B/src/fetch_sheets.py $B/gbif/pilot.tsv ${OUT:-$B/images} "$@"
