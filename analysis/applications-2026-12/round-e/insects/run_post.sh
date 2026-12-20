#!/bin/sh
cd /mnt/data1/leechuck/paper-e/insects; export TMPDIR=$PWD/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1; PY=$HOME/tmp/paper-d/flowering/venv/bin/python
t=$1; $PY j_own.py $t > j_own_$t.log 2>&1; $PY g_species.py $t > g_species_$t.log 2>&1
