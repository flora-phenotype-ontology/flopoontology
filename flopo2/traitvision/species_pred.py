"""Per species: the mean of the photographs' predictions of ``baseline_v2.py`` (each made by a model that saw no
species of the genus). Writes ``species-pred.tsv.gz``: taxon, trait, photographs, values (class=prob;... or the size).
A trait fitted with ``--calib --calib-level species`` may pool a species by the mean of the log-probabilities (``geo`` in
the npz); species-pred then does the same. For runs with ``--calib`` it also writes ``species-pred-dec.tsv.gz``, same format,
values softmax(log p - tau log pi_train) with the tau and training prior of the fold that held the species out (the decision
scores of the logit adjustment; sizes copied).

    python species_pred.py DIR/inat-photos-v3-all.tsv DIR/baseline-v5
"""
import csv
import gzip
import sys
from pathlib import Path

import numpy as np


def main(photos, folder):
    folder = Path(folder)
    taxon = {int(r['photo_id']): r['taxon'] for r in csv.DictReader(open(photos), delimiter='\t')}
    files = sorted(folder.glob('pred-*.npz'))
    dec_on = any('calib_tau' in np.load(f).files and np.load(f)['calib_tau'].any() for f in files if f.name != 'pred-sizes.npz')
    import contextlib
    with contextlib.ExitStack() as stack:
        out = stack.enter_context(gzip.open(folder / 'species-pred.tsv.gz', 'wt'))
        dec = stack.enter_context(gzip.open(folder / 'species-pred-dec.tsv.gz', 'wt')) if dec_on else None
        for fh in (out, dec):
            if fh:
                fh.write('taxon\ttrait\tphotographs\tvalues\n')
        for f in files:
            z = np.load(f)
            names, inv = np.unique(np.array([taxon[int(i)] for i in z['photo_ids']]), return_inverse=True)
            if f.name == 'pred-sizes.npz':
                p = z['pred'].astype(np.float32)
                s = np.zeros((len(names), p.shape[1]), np.float32); np.add.at(s, inv, p)
                n = np.bincount(inv, minlength=len(names))
                for k, size in enumerate(z['sizes']):
                    for t, v, c in zip(names, s[:, k] / n, n):
                        for fh in (out, dec):
                            if fh:
                                fh.write(f'{t}\t{size}\t{c}\t{v:.4f}\n')
                continue
            w = z['chosen'].astype(np.float32)
            p = z['prob'].astype(np.float32) * w[:, None]
            s = np.zeros((len(names), p.shape[1]), np.float32); np.add.at(s, inv, p)
            n = np.bincount(inv, weights=w, minlength=len(names))
            trait = f.stem[5:]
            mean = s / np.maximum(n, 1e-6)[:, None]
            if 'geo' in z.files and z['geo'].any():            # species pooled by the mean of the log-probabilities
                sl = np.zeros_like(s); np.add.at(sl, inv, np.log(np.maximum(z['prob'].astype(np.float32), 1e-8)) * w[:, None])
                g = sl / np.maximum(n, 1e-6)[:, None]
                g = np.exp(g - g.max(1, keepdims=True)); g /= g.sum(1, keepdims=True)
                isgeo = np.zeros(len(names), bool); isgeo[inv] = z['geo']
                mean = np.where(isgeo[:, None], g, mean)
            if dec:
                fold = np.zeros(len(names), int); fold[inv] = z['fold_id']
                lpi = np.log(z['train_prior'])[fold]
                sc = np.log(np.maximum(mean, 1e-9)) - z['calib_tau'][fold][:, None] * lpi
                dm = np.exp(sc - sc.max(1, keepdims=True)); dm /= dm.sum(1, keepdims=True)
            for i, (t, c) in enumerate(zip(names, n)):
                if c > 0:
                    head = f'{t}\t{trait}\t{int(c)}\t'
                    out.write(head + ';'.join(f'{k}={x:.3f}' for k, x in zip(z['classes'], mean[i])) + '\n')
                    if dec:
                        dec.write(head + ';'.join(f'{k}={x:.3f}' for k, x in zip(z['classes'], dm[i])) + '\n')
            print(trait, len(names), flush=True)


if __name__ == '__main__':
    main(*sys.argv[1:])
