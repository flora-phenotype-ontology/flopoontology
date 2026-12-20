#!/bin/bash
cd /mnt/data1/leechuck/paper-e/birds; export TMPDIR=$PWD/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
PY=$HOME/tmp/paper-d/flowering/venv/bin/python
one() { for t in 1 2 3 4; do [ -f bird_buckets/u$1.parquet ] && return; $PY b2_units.py $1 > bird_buckets/u$1.log 2>&1; done; }
for s in 0 3 6 9 12 15; do for k in $s $((s+1)) $((s+2)); do [ $k -le 15 ] && one $k & done; wait; done
echo finished > b2.done
