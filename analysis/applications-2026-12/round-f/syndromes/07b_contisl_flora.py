#!/usr/bin/env python
"""Continental-island endemics against mainland congeners, flora values, with range climate and latitude held fixed
(linear probability within genus, bootstrap over genera). Output out/island_contisl_flora.tsv"""
import numpy as np, pandas as pd
rng = np.random.default_rng(7)
M = pd.read_parquet('data/species2.parquet')
def lpm(d, y, ctl, nboot=500):
    d = d.dropna(subset=[y, 'isl'] + ctl); g = d.groupby('genus').isl.agg(['sum', 'count']); d = d[d.genus.isin(g.index[(g['sum'] > 0) & (g['sum'] < g['count'])])]
    Z = d[[y, 'isl'] + ctl].astype(float); Z = Z - Z.groupby(d.genus).transform('mean'); codes = pd.factorize(d.genus)[0]; k = codes.max() + 1
    X = Z[['isl'] + ctl].values; yy = Z[y].values
    G1 = np.zeros((k, X.shape[1], X.shape[1])); np.add.at(G1, codes, np.einsum('ni,nj->nij', X, X)); G2 = np.zeros((k, X.shape[1])); np.add.at(G2, codes, X * yy[:, None])
    b = np.linalg.solve(G1.sum(0), G2.sum(0)); bs = []
    for _ in range(nboot):
        w = np.bincount(rng.integers(0, k, k), minlength=k).astype(float); bs.append(np.linalg.lstsq(np.tensordot(w, G1, 1), w @ G2, rcond=None)[0][0])
    return dict(genera=int(k), n_island=int(d.isl.sum()), n_mainland=int((1 - d.isl).sum()), coef_island=b[0], lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5))
rows = []
for cls in ('contisl', 'oceanic', 'fragment'):
    D = M[M.island.isin([cls, 'mainland'])].copy(); D['isl'] = (D.island == cls).astype(float)
    for y in ('fl_bluepurple', 'fl_redorange', 'fl_whitegreen', 'fl_yellow', 'fl_woody', 'cw_spiny', 'fl_seed_length', 'fl_flower_size', 'fl_fleshy', 'fl_opposite'):
        for name, ctl in (('none', []), ('rainfall, temperature, latitude', ['logmap', 'mat', 'abslat'])):
            try: r = lpm(D, y, ctl)
            except Exception as e: continue
            r.update(island_class=cls, trait=y, controls=name); rows.append(r)
R = pd.DataFrame(rows); R.to_csv('out/island_contisl_flora.tsv', sep='\t', index=False, float_format='%.4f'); print(R.round(3).to_string(index=False))
