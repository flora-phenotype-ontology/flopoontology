#!/bin/bash
# Phase 4 (scale): pilot-v2 on ORIX (CPU only). scale_v2.py in pilot-v1/src-scale/ (with train.py and vis_pool.py copied there for "check").
#   sbatch traitvision_scale_v2.sbatch sample|merge|check|all [extra arguments]   (all = sample, merge, check)
#     sample: pilot-v1 embeddings of src-scale/pilot-sample-ids.txt -> pilot-v2/new4-src/pilot-sample.npz (equivalence check on IBEX)
#     merge:  builds pilot-v2 from pilot-v1 and pilot-v2/new4-src (received from IBEX)
#     check:  the loaders of baseline_v2.py on pilot-v2 and the genus buckets against pilot-v1
#SBATCH --job-name=tv-scale-v2
#SBATCH --account=pi-hohndor
#SBATCH --partition=cpu-only
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=02:00:00
#SBATCH --output=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.out
#SBATCH --error=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.err
set -euo pipefail
ROOT=/mnt/data/u/hohndor/flopo-vision
V1=$ROOT/pilot-v1; V2=$ROOT/pilot-v2; S=$V1/src-scale
cmd=$1; shift
PY=$ROOT/vision-pixi/envs/default/bin/python
case $cmd in
  sample) mkdir -p $V2/new4-src; $PY -u $S/scale_v2.py sample $V1 $S/pilot-sample-ids.txt $V2/new4-src/pilot-sample.npz ;;
  merge)  $PY -u $S/scale_v2.py merge $V1 $V2/new4-src $V2 "$@" ;;
  check)  $PY -u $S/scale_v2.py check $V1 $V2 --src $S ;;
  all)    mkdir -p $V2/new4-src; $PY -u $S/scale_v2.py sample $V1 $S/pilot-sample-ids.txt $V2/new4-src/pilot-sample.npz
          $PY -u $S/scale_v2.py merge $V1 $V2/new4-src $V2 "$@"
          $PY -u $S/scale_v2.py check $V1 $V2 --src $S ;;
esac
