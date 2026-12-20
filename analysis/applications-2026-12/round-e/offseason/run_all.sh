#!/bin/bash
# Reruns the models with both kinds of standard errors: CL=by (6-degree block x season-year; main, results/) and CL=sp (species; results_sp/).
cd "$(dirname "$0")"; export TMPDIR=$PWD/tmp OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MPLCONFIGDIR=$PWD/tmp; PY=~/tmp/paper-d/flowering/venv/bin/python
for CL in by sp; do export CL; for s in 04_models 06_annot_models 07_calendar 07b_calendar_extra 08_cost_levels 09_profile; do $PY $s.py > logs/$s.$CL.log 2>&1 || echo "FAILED $s $CL"; done; done
$PY 10_figure.py; echo done
