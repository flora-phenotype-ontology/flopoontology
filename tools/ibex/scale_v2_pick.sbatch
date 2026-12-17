#!/bin/bash
# Phase 4 (scale): the photographs of the additional flora-described species (scale_v2.py pick), and a sample of pilot-v1 photographs
# that the bulk manifests hold too (for the embedding equivalence check).   sbatch scale_v2_pick.sbatch [CAP]
#SBATCH --job-name=scale-pick
#SBATCH --cpus-per-task=2
#SBATCH --mem=48G
#SBATCH --time=06:00:00
#SBATCH --output=/ibex/project/c2014/hohndor/flopo-inat/logs/%x-%j.out
set -euo pipefail
BASE=/ibex/project/c2014/hohndor/flopo-inat
S=$BASE/scale-v2
$BASE/env/bin/python -u $BASE/src/scale_v2.py pick $BASE $S/map.tsv $S --cap ${1:-60}
# pilot photographs present in batches 0-8 (the rare tier), first 400 by id hash
$BASE/env/bin/python - <<PY
import csv, hashlib
from pathlib import Path
pilot = {int(x) for x in open('$S/pilot-ids.txt').read().split()}
hit = []
for b in range(9):
    with open('$BASE/manifests/batch-%04d.tsv' % b) as f:
        f.readline()
        for line in f:
            i = int(line.split('\t', 1)[0])
            if i in pilot: hit.append(i)
print('pilot photographs in batches 0-8:', len(hit))
hit.sort(key=lambda i: hashlib.md5(str(i).encode()).hexdigest())
Path('$S/pilot-sample-ids.txt').write_text('\n'.join(map(str, hit[:400])) + '\n')
PY
