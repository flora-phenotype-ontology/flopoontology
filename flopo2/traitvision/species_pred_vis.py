"""``species_pred.py`` that also reads ``pred-sizes.npz`` written with ``--sizes hetero`` / ``--counts ordinal``: when the file has ``logw`` (log pooling weight of
every photograph and size), a species' value is the inverse-variance weighted mean over its photographs instead of the plain mean. The categorical
predictions need no change: ``chosen`` of ``--pool vis`` already holds the attention weights (mean 1 per species), which ``species_pred.py`` uses.
Output format identical to ``species_pred.py``.

    python species_pred_vis.py DIR/inat-photos-v3-all.tsv DIR/run
"""
import csv
import gzip
import sys
from pathlib import Path

import numpy as np


def main(photos, folder):
    folder = Path(folder)
    taxon = {int(r['photo_id']): r['taxon'] for r in csv.DictReader(open(photos), delimiter='\t')}
    with gzip.open(folder / 'species-pred.tsv.gz', 'wt') as out:
        out.write('taxon\ttrait\tphotographs\tvalues\n')
        for f in sorted(folder.glob('pred-*.npz')):
            z = np.load(f)
            names, inv = np.unique(np.array([taxon[int(i)] for i in z['photo_ids']]), return_inverse=True)
            n = np.bincount(inv, minlength=len(names))
            if f.name == 'pred-sizes.npz':
                p = z['pred'].astype(np.float64)
                lw = z['logw'].astype(np.float64) if 'logw' in z.files else np.zeros_like(p)
                for k, size in enumerate(z['sizes']):
                    w = np.exp(lw[:, k])
                    v = np.bincount(inv, weights=w * p[:, k], minlength=len(names)) / np.maximum(np.bincount(inv, weights=w, minlength=len(names)), 1e-12)
                    for t, x, c in zip(names, v, n):
                        out.write(f'{t}\t{size}\t{c}\t{x:.4f}\n')
                continue
            w = z['chosen'].astype(np.float32)
            p = z['prob'].astype(np.float32) * w[:, None]
            s = np.zeros((len(names), p.shape[1]), np.float32); np.add.at(s, inv, p)
            c_ = np.bincount(inv, weights=w, minlength=len(names))
            trait = f.stem[5:]
            for t, v, c in zip(names, s, c_):
                if c > 0:
                    out.write(f'{t}\t{trait}\t{int(round(c))}\t' + ';'.join(f'{k}={x / c:.3f}' for k, x in zip(z['classes'], v)) + '\n')
            print(trait, len(names), flush=True)


if __name__ == '__main__':
    main(*sys.argv[1:])
