#!/bin/bash
# iNaturalist bulk run, step 1 (CPU): Python environment, BioCLIP 2 weights, the metadata tables, the batch manifests.
#SBATCH --job-name=inat-setup
#SBATCH --partition=batch
#SBATCH --cpus-per-task=8
#SBATCH --mem=160G
#SBATCH --time=12:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-inat/logs/%x-%j.out
set -euo pipefail
BASE=/ibex/project/c2014/hohndor/flopo-inat
mkdir -p $BASE/meta $BASE/manifests $BASE/model
cd $BASE
if [ ! -x env/bin/python ]; then
  uv venv --python 3.11 env
  uv pip install -p env/bin/python torch torchvision open_clip_torch pillow numpy safetensors huggingface_hub
fi
[ -s model/open_clip_model.safetensors ] || env/bin/hf download imageomics/bioclip-2 open_clip_model.safetensors open_clip_config.json --local-dir model
for t in taxa observers observations photos; do
  [ -s meta/$t.csv.gz ] || curl -sS -A research-client/1.0 -o meta/$t.csv.gz https://inaturalist-open-data.s3.amazonaws.com/$t.csv.gz
done
ls -la meta
[ -s manifests/batches.tsv ] || env/bin/python -u src/bulk_manifest.py $BASE
cat manifests/batches.tsv | head -n 5; wc -l manifests/batches.tsv
