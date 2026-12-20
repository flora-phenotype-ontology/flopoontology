# source this before every script: writes go to this folder, one thread per library
export A=/mnt/data1/leechuck/paper-e/atlas
export TMPDIR=$A/tmp PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 ARROW_IO_THREADS=1 OMP_THREAD_LIMIT=1
export MPLCONFIGDIR=$A/tmp/mpl
export PY=$HOME/tmp/paper-d/flowering/venv/bin/python
