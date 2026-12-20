"""Extra checks (post hoc): H3 in wet cells by continent; hemisphere difference of the share-based timing response; H5 leave-one-block-out in the tropics.
Writes results/extra.tsv."""
import numpy as np, pandas as pd
from hlib import *
out = []; T = G[G.alat < 22]
for nm, z in [('wet > 2000 mm, Americas', T[(T.annP >= 2000) & (T.reg == 'Americas')]), ('wet > 2000 mm, Asia-Australia', T[(T.annP >= 2000) & (T.reg == 'AsiaAus')]), ('wet > 2000 mm, 2008-2022', T[(T.annP >= 2000) & (T.year <= 2022)]), ('wet > 2000 mm, 2023-2025', T[(T.annP >= 2000) & (T.year >= 2023)]),
              ('wet > 2000 mm, |lat| < 10', T[(T.annP >= 2000) & (T.alat < 10)]), ('wet > 2000 mm, |lat| >= 10', T[(T.annP >= 2000) & (T.alat >= 10)])]:
    rows(out, 'H3 rain + temperature', fit(z, 'share', ['lP', 'aT']), ['lP'], None, subset=nm); rows(out, 'H3 rain + temperature, no region-year effects', fit(z, 'share', ['lP', 'aT'], fes=('gid',)), ['lP'], None, subset=nm)
    rows(out, 'H3 rain of the preceding month', fit(z, 'share', ['lP1', 'aT']), ['lP1'], None, subset=nm)
Z = G[G.slope.notna() & (((G.lat > 30) & (G.lat < 66)) | (G.lat < -30))].copy(); s = (Z.lat < 0).astype(float); Z['TxSxsouth'] = Z.TxS * s; Z['aTxsouth'] = Z.aT * s
rows(out, 'H5 hemisphere difference (south 30-60 minus north 30-65), days per C', fit(Z, 'share', ['TxS', 'TxSxsouth', 'aT', 'aTxsouth', 'PxS', 'lP']), ['TxS', 'TxSxsouth'], {'TxS': -1.0, 'TxSxsouth': -1.0}, subset='')
Tt = T[T.slope.notna()]; est = []
for b in Tt.block.unique():
    r = fit(Tt[Tt.block != b], 'share', ['TxS', 'aT', 'PxS', 'lP'])
    if r: est.append(-r['TxS'])
out.append(dict(test='H5 tropics, leave one 6-degree block out: range of the estimate', term='TxS', est=np.median(est), lo=min(est), hi=max(est), subset=f'{len(est)} blocks'))
R = pd.DataFrame(out); R.to_csv('results/extra.tsv', sep='\t', index=False); pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 70); print(R[['test', 'subset', 'term', 'est', 'lo', 'hi', 'p', 'units', 'species', 'clusters', 'blocks']].round(4).to_string())
