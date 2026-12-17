"""Environment strata of the observations within their species, for ``baseline_v2.py --invariance`` (step 6 of docs/flopo-trait-vision-plan-2026-12.md).

    python env_strata.py local-corpora/trait-vision        # -> local-corpora/trait-vision/env-strata-v1.npz (copy it to the data folder on ORIX)

Reads ``applications/obs-pred.npz`` (observation uuid and species) and ``applications/obs-context.npz`` (``within.py context``: WorldClim temperature and
precipitation, land cover of the 1-km cell). Within each species, an observation gets a stratum from three contrasts, so that photographs of one species
in a cold and a warm, a dry and a wet, a wooded and an open or built place fall into different strata:
temperature above or below the species' median (2) x precipitation above or below the species' median (2) x cover (tree cover >= 50%: 0;
urban + cultivated >= 50%: 1; else 2). Stratum = 6 * t + 3 * p + cover, -1 where the climate or cover is missing. Only observations of ``obs-pred.npz``
(at most 30 per species) have a stratum; the other photographs are left out of the penalty.
"""
import sys
from pathlib import Path
import numpy as np


def strata(taxon, mat, logmap, cover, cover_names):
    cn = [str(c) for c in cover_names]
    tree = sum(cover[:, cn.index(k)] for k in ('needleleaf trees', 'evergreen broadleaf trees', 'deciduous broadleaf trees', 'mixed trees'))
    built = cover[:, cn.index('urban')] + cover[:, cn.index('cultivated')]
    cov = np.where(tree >= 50, 0, np.where(built >= 50, 1, 2))
    ok = ~np.isnan(mat) & ~np.isnan(logmap) & ~np.isnan(tree) & ~np.isnan(built)
    names, inv = np.unique(taxon, return_inverse=True)
    out = np.full(len(taxon), -1, np.int8)
    order = np.argsort(inv, kind='stable')
    cut = np.r_[0, np.cumsum(np.bincount(inv, minlength=len(names)))]
    for s in range(len(names)):
        ix = order[cut[s]:cut[s + 1]]
        ix = ix[ok[ix]]
        if len(ix) < 2:
            continue
        t = (mat[ix] > np.median(mat[ix])).astype(int)
        p = (logmap[ix] > np.median(logmap[ix])).astype(int)
        out[ix] = 6 * t + 3 * p + cov[ix]
    return out


def main(folder):
    A = Path(folder) / 'applications'
    z = np.load(A / 'obs-pred.npz')
    cx = np.load(A / 'obs-context.npz')
    st = strata(z['taxon'], cx['mat'], cx['logmap'], cx['cover'], cx['cover_names'])
    np.savez(Path(folder) / 'env-strata-v1.npz', observation=z['observation'], stratum=st)
    names, inv = np.unique(z['taxon'], return_inverse=True)
    n2 = 0
    for s in range(len(names)):
        v = st[inv == s]
        n2 += len(set(v[v >= 0].tolist())) >= 2
    print('observations', len(st), 'with a stratum', int((st >= 0).sum()), 'species', len(names), 'with two strata or more', n2)
    print('strata sizes', np.bincount(st[st >= 0]).tolist())


if __name__ == '__main__':
    main(sys.argv[1])
