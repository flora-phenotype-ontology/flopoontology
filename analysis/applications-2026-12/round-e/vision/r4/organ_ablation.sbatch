#!/bin/bash
#SBATCH --job-name=organ-abl
#SBATCH --partition=cpu-only
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --time=03:00:00
#SBATCH --output=/mnt/data/u/hohndor/flopo-vision/organ-ablation/%j.out
cd /mnt/data/u/hohndor/flopo-vision/organ-ablation
PY=/mnt/data/u/hohndor/vision-pixi/envs/default/bin/python
echo python $PY
$PY organ_ablation.py /mnt/data/u/hohndor/flopo-vision/pilot-v2 /mnt/data/u/hohndor/flopo-vision/pilot-v1/heads-final1-bc2 organ-ablation.tsv
