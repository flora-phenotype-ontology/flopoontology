#!/bin/bash
# Phase 2: calibrated presence/absence of organs (flopo2/traitvision/absence.py). CPU only (numpy).
#   copy flopo2/traitvision/absence.py to pilot-v1/src-absence/, refs to pilot-v1/src-absence/refs/, then
#   sbatch traitvision_absence.sbatch      -> pilot-v1/absence-v1/{absence-calls.tsv.gz,absence-report.md,absence-results.json}
#SBATCH --job-name=tv-absence
#SBATCH --account=pi-hohndor
#SBATCH --partition=cpu-only
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=03:00:00
#SBATCH --output=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.out
#SBATCH --error=/mnt/data/u/hohndor/flopo-vision/logs/%x-%j.err
set -euo pipefail
ROOT=/mnt/data/u/hohndor/flopo-vision
DATA=$ROOT/pilot-v1
cd "$DATA/src-absence"
$ROOT/vision-pixi/envs/default/bin/python -u absence.py "$DATA" "$DATA/absence-v1" "$@"
