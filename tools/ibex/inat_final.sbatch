#!/bin/bash
# iNaturalist bulk run: the final trait heads on every stored embedding, summed per species (bulk_final.py batch). CPU only.
#   sbatch --array=0-7 inat_final.sbatch HEADS_DIR OUT_DIR [EMB]      (EMB: emb = BioCLIP 2, emb-d3 = DINOv3)
# then:  sbatch --array=0 inat_final.sbatch HEADS_DIR OUT_DIR EMB table TABLE.tsv.gz
#SBATCH --job-name=inat-final
#SBATCH --partition=batch
#SBATCH --cpus-per-task=32
#SBATCH --mem=96G
#SBATCH --time=12:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-inat/logs/%x-%A_%a.out
set -euo pipefail
BASE=/ibex/project/c2014/hohndor/flopo-inat
HEADS=$1; OUT=$2; EMB=${3:-emb}
if [ "${4:-}" = table ]; then
  OMP_NUM_THREADS=8 $BASE/env/bin/python -u $BASE/src/bulk_final.py table $BASE $HEADS $OUT $5 --emb $EMB
else
  OMP_NUM_THREADS=32 $BASE/env/bin/python -u $BASE/src/bulk_final.py batch $BASE $HEADS $OUT --emb $EMB --threads 32 \
    --array-index ${SLURM_ARRAY_TASK_ID:-0} --array-size ${SLURM_ARRAY_TASK_COUNT:-1}
fi
