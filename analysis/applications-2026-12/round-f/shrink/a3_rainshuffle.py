"""POST HOC: permutation test of the rainfall and temperature coefficients (units with >= 2 sheets): the climate of the sheets is permuted within unit."""
import json, numpy as np, pandas as pd
from shlib import *
rng = np.random.default_rng(3)
z = np.load('data/pred.npz', allow_pickle=True); cols = [str(c) for c in z['cols']]
PR = pd.DataFrame(z['P'], columns=cols); PR['gbifID'] = z['ids']
D = pd.read_parquet('data/sheets.parquet').merge(PR, on='gbifID'); D = D[D.dated & (D.taxon != '') & D.lat.notna() & D.aT6.notna()].copy(); D['species'] = D.taxon
D['yr'] = (D.year - 1960) / 10.0; D['logh'] = np.log10(D.h); D['gbifsrc'] = (D.src == 'gbif-cache') * 1.0; D['inst2'] = D.inst.where(D.inst != '', 'unknown')
D['blk'] = np.floor(D.cy / 3) * 1000 + np.floor(D.cx / 3); D['unit'] = D.species + '|' + D.cy.astype(str) + '|' + D.cx.astype(str)
D = D[D.groupby('unit').yr.transform('size') >= 2]
X = ['aT6', 'aP6', 'yr', 'det_fl', 'gbifsrc', 'logh']; out = {}
for nm, c in (('B len', 'B_ridge_len'), ('A len', 'A_mlp_leaf_length')):
    Z = D.dropna(subset=[c] + X).copy(); gid = pd.factorize(Z.unit)[0]; srt = np.argsort(gid, kind='stable'); Zs = Z.iloc[srt].copy(); gs = gid[srt]
    obs = fe_fit(Zs, c, X, ['unit', 'inst2'], ['blk', 'year']); dT, dP = [], []
    for b in range(40):
        o = np.lexsort((rng.random(len(Zs)), gs)); Zp = Zs.copy(); Zp[['aT6', 'aP6']] = Zs.iloc[o][['aT6', 'aP6']].values
        r = fe_fit(Zp, c, X, ['unit', 'inst2'], ['blk', 'year']); dT.append(r['aT6']); dP.append(r['aP6'])
    out[nm] = dict(sheets=int(len(Zs)), obs_aT6=obs['aT6'], obs_aP6=obs['aP6'], perm_aT6_sd=float(np.std(dT)), perm_aT6_max_abs=float(np.abs(dT).max()), perm_aP6_sd=float(np.std(dP)), perm_aP6_max_abs=float(np.abs(dP).max()), draws=40)
    print(nm, out[nm], flush=True)
json.dump(out, open('rain_shuffle.json', 'w'), indent=1)
