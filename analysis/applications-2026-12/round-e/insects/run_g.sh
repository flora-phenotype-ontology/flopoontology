#!/bin/sh
cd /mnt/data1/leechuck/paper-e/insects; export TMPDIR=$PWD/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NPIT=150 NPB=20
$HOME/tmp/paper-d/flowering/venv/bin/python g_species.py $1 > g_species_$1.log 2>&1
