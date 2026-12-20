#!/usr/bin/env python
"""Post hoc benchmark for the composition share. Under pure adaptation (margin depends only on the species' own temperature,
the same in every family) family means still track temperature, because families differ in where they live; the composition
share then equals lambda = the share of the regional temperature gradient that family membership predicts. Under pure lineage
sorting the share is 1. Computed here: (1) lambda: the same pipeline with the species' own range MAT in place of the margin;
(2) simulation 'pure adaptation': margin ~ Bernoulli(a + b x species MAT) with a, b fitted on all species (linear probability,
clipped); (3) simulation 'pure lineage': margin ~ Bernoulli(family mean); (4) simulation 'mixed': Bernoulli(family mean + b_w x
(MAT - family mean MAT)) with b_w the observed within-family slope. 100 simulations each. Leave-one-species-out family means."""
import numpy as np, pandas as pd
from lib import *
M = load(); X = pd.read_parquet('data/extra_margin.parquet'); M['au_untoothed'] = X.au_untoothed; C = countries(); M['fa'] = M.fl_untoothed.fillna(M.au_untoothed)
SCall = pd.read_parquet('data/species_country.parquet'); SCall = SCall[SCall.country.isin(C.index)]
rng = np.random.default_rng(9); rows = []
def share(W, S, col, rank):
    g = W.groupby(rank)[col].agg(['sum', 'size']); ks = W[rank]; n = g['size'].reindex(ks).values
    loo = pd.Series(np.where(n >= 2, (g['sum'].reindex(ks).values - W[col].values) / np.maximum(n - 1, 1), np.nan), index=W.index)
    T = S.assign(y=W[col].reindex(S.taxon).values, e=loo.reindex(S.taxon).values).dropna(subset=['e'])
    a = T.groupby('country').agg(obs=('y', 'mean'), exp=('e', 'mean'), n=('y', 'size')).join(C); a = a[(a.n >= 30) & (a.group != 'Antarctic')]; w = np.minimum(a.n.values, 300.)
    bo = wls(a.mat.values, a.obs.values, w)[1]; be = wls(a.mat.values, a.exp.values, w)[1]
    x = a[a.lat.abs() > 23.5]; D = x[['mat', 'south_extra']].values; ww = np.minimum(x.n.values, 300.); so = wls(D, x.obs.values, ww)[2]; se = wls(D, x.exp.values, ww)[2]
    return be / bo, bo, se / so, so
for growth, sel in (('woody', M.dicot & (M.woody == 1)), ('tree', M.dicot & (M.woody == 1) & (M.tree == 1))):
    for meas in ('fl_untoothed', 'fa'):
        W = M[sel & M[meas].notna() & M.mat.notna()].copy(); S = SCall[SCall.taxon.isin(W.index)]
        for rank in ('family', 'genus'):
            ob = share(W, S, meas, rank); lam = share(W, S, 'mat', rank)
            # fitted pieces
            b = np.polyfit(W.mat, W[meas], 1); fm = W.groupby(rank)[meas].transform('mean'); tm = W.groupby(rank).mat.transform('mean')
            d = W[W.groupby(rank)[meas].transform('size') >= 2]; bw = np.sum((d[meas] - d.groupby(rank)[meas].transform('mean')) * (d.mat - d.groupby(rank).mat.transform('mean'))) / np.sum((d.mat - d.groupby(rank).mat.transform('mean')) ** 2)
            sims = {'pure adaptation': np.clip(b[1] + b[0] * W.mat.values, 0, 1), 'pure lineage': fm.values, 'mixed (observed within-lineage slope)': np.clip(fm.values + bw * (W.mat.values - tm.values), 0, 1)}
            r = dict(growth=growth, measure=meas, rank=rank, species=len(W), share_observed=ob[0], lambda_temperature=lam[0], south_share_observed=ob[2], slope_all_species=b[0], slope_within=bw)
            for name, p in sims.items():
                sh = []; ss = []
                for _ in range(100):
                    W['sim'] = (rng.random(len(W)) < p).astype(float); o = share(W, S, 'sim', rank); sh.append(o[0]); ss.append(o[2])
                r['sim ' + name] = f'{np.mean(sh):.2f} ({np.percentile(sh, 2.5):.2f}, {np.percentile(sh, 97.5):.2f})'; r['south sim ' + name] = f'{np.mean(ss):.2f} ({np.percentile(ss, 2.5):.2f}, {np.percentile(ss, 97.5):.2f})'
            rows.append(r); print(r, flush=True)
pd.DataFrame(rows).to_csv('out/composition_benchmark.tsv', sep='\t', index=False, float_format='%.4f')
