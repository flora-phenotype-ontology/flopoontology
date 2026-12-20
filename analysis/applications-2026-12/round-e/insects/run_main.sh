#!/bin/sh
cd /mnt/data1/leechuck/paper-e/insects; export TMPDIR=$PWD/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1; PY=$HOME/tmp/paper-d/flowering/venv/bin/python
for t in "$@"; do for try in 1 2 3 4 5 6 7 8; do [ -f results_$t.tsv ] && break; $PY e_main.py $t >> e_main_$t.log 2>&1; done; done
