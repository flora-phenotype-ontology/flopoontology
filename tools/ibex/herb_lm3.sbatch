#!/bin/bash
# LeafMachine3 (github.com/Gene-Weaver/LeafMachine3, installed in flopo-herb/lm3) on a folder of sheets: comparison method for leaf sizes.
#   sbatch [--time=..] [--array=1-8] src/herb_lm3.sbatch IMAGE_DIR RUN_NAME   -> lm3/runs/RUN_NAME[-i]/reports/Data/leaf_measurements.csv
# Shape and colour-index modules and most overlays are switched off (not needed for sizes).
#SBATCH --job-name=herb-lm3
#SBATCH --account=pi-hohndor
#SBATCH --gres=gpu:1
#SBATCH --constraint=v100|a100
#SBATCH --cpus-per-task=6
#SBATCH --mem=64G
#SBATCH --time=04:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-herb/logs/%x-%j.out
set -euo pipefail
B=/ibex/project/c2014/hohndor/flopo-herb/lm3
export UV_CACHE_DIR=$B/cache UV_PYTHON_INSTALL_DIR=$B/python HF_HOME=$B/hf LM3_MODELS_DIR=$B/models TMPDIR=$B/tmp
mkdir -p $B/tmp $B/runs $B/cfg
IN=$1
if [ -n "${SLURM_ARRAY_TASK_ID:-}" ]; then      # array task i of N (N = LM3_PARTS or the array size): every N-th image, as links
  IN=$B/parts/$2-$SLURM_ARRAY_TASK_ID; mkdir -p $IN
  ls $1 | awk -v i=$SLURM_ARRAY_TASK_ID -v n=${LM3_PARTS:-$SLURM_ARRAY_TASK_COUNT} 'NR % n == i % n' | while read f; do ln -sf $1/$f $IN/$f; done
  set -- $IN $2-$SLURM_ARRAY_TASK_ID
fi
export LM3_DEPLOYMENT_ID=$(echo "$2" | tr -c "A-Za-z0-9\n" "-")      # one pipeline per deployment: parallel tasks need their own
cd $B/LeafMachine3
sed -e 's/^  \(ect\|green_index\|momocs\|bilateral_symmetry\|overlay_landmarks\|overlay_petiole\|overlay_ruler_lattice\|overlay_fieldprism\): {enabled: true/  \1: {enabled: false/' -e "s|dirs: \[examples/images\]|dirs: [$1]|" -e "s|output: {dir: runs, tmp_dir: auto}|output: {dir: $B/runs, tmp_dir: $B/tmp}|" LM3_settings.yaml > $B/cfg/$2.yaml
nvidia-smi --query-gpu=name,driver_version --format=csv,noheader
$B/uvbin/uv run --frozen --no-sync lm3 doctor | tail -n 5
/usr/bin/time -v $B/uvbin/uv run --frozen --no-sync machine3 --config $B/cfg/$2.yaml --run-name $2
