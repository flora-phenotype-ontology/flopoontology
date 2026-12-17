#!/bin/bash
# Baseline: the heads of the photograph model applied unchanged to whole-sheet embeddings.
#SBATCH --job-name=herb-photohead
#SBATCH --account=pi-hohndor
#SBATCH --partition=batch
#SBATCH --cpus-per-task=32
#SBATCH --mem=96G
#SBATCH --time=04:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-herb/logs/%x-%j.out
set -euo pipefail
B=/ibex/project/c2014/hohndor/flopo-herb; I=/ibex/project/c2014/hohndor/flopo-inat; V=$B/as-photos
mkdir -p $V/emb/batch-0000 $V/manifests $V/pfold
for f in $B/emb-bc2-whole/images/sheets-*.npy; do n=$(basename $f .npy); n=${n#sheets-}
  ln -sf $f $V/emb/batch-0000/shard-$n.npy; ln -sf ${f%.npy}.ids $V/emb/batch-0000/shard-$n.ids; done
touch $V/emb/batch-0000/DONE
awk -F'\t' 'BEGIN{OFS="\t"; print "photo_id","species_taxon_id","taxon"} NR>1{if(!($1 in k)) k[$1]=++n; print $2,k[$1],$1}' $B/gbif/pilot.tsv > $V/manifests/batch-0000.tsv
$I/env/bin/python -c "import numpy as np; np.savez('$V/pfold/batch-0000.npz', photo_ids=np.array([-1]), pheno=np.zeros((1,2),np.float32))"
OMP_NUM_THREADS=32 $I/env/bin/python -u $I/src/bulk_final.py batch $V $I/heads-final1-bc2 $V/out --threads 32
OMP_NUM_THREADS=8 $I/env/bin/python -u $I/src/bulk_final.py table $V $I/heads-final1-bc2 $V/out $V/table.tsv.gz
mkdir -p $B/runs/whole224/photohead
(printf 'taxon\ttrait\tphotographs\tvalues\n'; zcat $V/table.tsv.gz | awk -F'\t' 'NR>1 && $8==1 {print $3"\t"$6"\t"$9"\t"($14!=""?$14:$11)}') | gzip -1 > $B/runs/whole224/photohead/species-pred.tsv.gz
echo genus > $B/runs/whole224/photohead/split.txt
