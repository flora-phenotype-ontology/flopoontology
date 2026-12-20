#!/usr/bin/env python
"""Post hoc (added after 07 showed that family composition reproduces the regional slope). Like-for-like version:
observed and expected P on the SAME scored species of each country; family (genus) means estimated (a) from all scored species
except the species itself, (b) only from species that do not occur on the country's continent group (cross-continent prediction),
(c) placebo: family means permuted among families (200 permutations). Reports the MAT slope of observed P, of expected P, their
ratio, the slope of the within-family remainder, the correlation of expected with observed P, and the same for the Southern
extratropical offset among extratropical units."""
import numpy as np, pandas as pd
from lib import *
M = load(); X = pd.read_parquet('data/extra_margin.parquet'); M['au_untoothed'] = X.au_untoothed; C = countries()
M['fa'] = M.fl_untoothed.fillna(M.au_untoothed)
SCall = pd.read_parquet('data/species_country.parquet'); SCall = SCall[SCall.country.isin(C.index)]; SCall['group'] = C.group.reindex(SCall.country).values
GR = [g for g in sorted(C.group.dropna().unique()) if g != 'Antarctic']
rows = []; rng = np.random.default_rng(3)
def analyse(a, tag, **kw):
    a = a[(a.n >= 30) & (a.group != 'Antarctic')].reset_index(drop=True); w = np.minimum(a.n.values, 300.)
    def f(ix):
        bo = wls(a.mat.values[ix], a.obs.values[ix], w[ix])[1]; be = wls(a.mat.values[ix], a.exp.values[ix], w[ix])[1]
        return np.array([bo, be, be / bo, bo - be, wcorr(a.obs.values[ix], a.exp.values[ix], w[ix])])
    e, lo, hi = boot(f, len(a), B=1000)
    r = dict(kw, test=tag, units=len(a), species_pairs=int(a.n.sum()), slope_observed=fmt(e[0], lo[0], hi[0], 4), slope_expected=fmt(e[1], lo[1], hi[1], 4), share_from_composition=fmt(e[2], lo[2], hi[2], 2),
             slope_within_lineage=fmt(e[3], lo[3], hi[3], 4), r_expected_observed=fmt(e[4], lo[4], hi[4], 2))
    x = a[a.lat.abs() > 23.5].reset_index(drop=True)
    if x.south_extra.sum() >= 5:
        D = x[['mat', 'south_extra']].values; ww = np.minimum(x.n.values, 300.)
        def g(ix):
            bo = wls(D[ix], x.obs.values[ix], ww[ix])[2]; be = wls(D[ix], x.exp.values[ix], ww[ix])[2]; return np.array([bo, be, be / bo])
        e, lo, hi = boot(g, len(x), B=1000)
        r.update(extratropical_units=len(x), south_units=int(x.south_extra.sum()), south_offset_observed=fmt(e[0], lo[0], hi[0]), south_offset_expected=fmt(e[1], lo[1], hi[1]), south_share=fmt(e[2], lo[2], hi[2], 2))
    rows.append(r); return e
for growth, sel in (('woody', M.dicot & (M.woody == 1)), ('tree', M.dicot & (M.woody == 1) & (M.tree == 1)), ('herb', M.dicot & (M.woody == 0))):
    for meas in ('fl_untoothed', 'fa', 'ph_hard'):
        W = M[sel & M[meas].notna()]; S = SCall[SCall.taxon.isin(W.index)].copy(); S['y'] = W[meas].reindex(S.taxon).values
        for rank in ('family', 'genus'):
            S['k'] = W[rank].reindex(S.taxon).values
            # (a) leave-one-species-out means
            g = W.groupby(rank)[meas].agg(['sum', 'size']); ks = W[rank]; loo = (g['sum'].reindex(ks).values - W[meas].values) / np.maximum(g['size'].reindex(ks).values - 1, 1)
            loo = pd.Series(np.where(g['size'].reindex(ks).values >= 2, loo, np.nan), index=W.index); S['e'] = loo.reindex(S.taxon).values
            T = S.dropna(subset=['e']); a = T.groupby('country').agg(obs=('y', 'mean'), exp=('e', 'mean'), n=('y', 'size')).join(C)
            analyse(a, 'all other species', growth=growth, measure=meas, rank=rank)
            if growth == 'tree' and meas == 'fa' and rank == 'family': a.to_csv('out/composition_units_tree_fa_family.tsv', sep='\t', float_format='%.4f')
            if growth == 'woody' and meas == 'fa' and rank == 'family': a.to_csv('out/composition_units_woody_fa_family.tsv', sep='\t', float_format='%.4f')
            # (b) cross-continent: means from species absent from the country's group
            parts = []
            for G in GR:
                inG = set(SCall.taxon[SCall.group == G]); src = W[~W.index.isin(inG)]; gm = src.groupby(rank)[meas].agg(['mean', 'size']); fm = gm['mean'][gm['size'] >= (5 if rank == 'family' else 2)]
                t = S[S.group == G].copy(); t['e'] = fm.reindex(t.k).values; parts.append(t)
            T = pd.concat(parts); cov = T.e.notna().mean(); T = T.dropna(subset=['e']); a = T.groupby('country').agg(obs=('y', 'mean'), exp=('e', 'mean'), n=('y', 'size')).join(C)
            analyse(a, 'species of other continents only', growth=growth, measure=meas, rank=rank, coverage=cov)
            if growth == 'tree' and meas == 'fa' and rank == 'family': a.to_csv('out/composition_units_tree_fa_family_cross.tsv', sep='\t', float_format='%.4f')
            # (c) placebo: permute the family means among families
            if rank == 'family':
                gm = W.groupby(rank)[meas].mean(); sh = []
                for _ in range(200):
                    pm = pd.Series(rng.permutation(gm.values), index=gm.index); S['e'] = pm.reindex(S.k).values; a = S.groupby('country').agg(obs=('y', 'mean'), exp=('e', 'mean'), n=('y', 'size')).join(C); a = a[(a.n >= 30) & (a.group != 'Antarctic')]
                    w = np.minimum(a.n.values, 300.); sh.append(wls(a.mat.values, a.exp.values, w)[1] / wls(a.mat.values, a.obs.values, w)[1])
                rows.append(dict(growth=growth, measure=meas, rank=rank, test='placebo: family means permuted among families', share_from_composition=f'{np.mean(sh):.2f} ({np.percentile(sh, 2.5):.2f}, {np.percentile(sh, 97.5):.2f})'))
R = pd.DataFrame(rows); R.to_csv('out/H2_H3_composition_same_species.tsv', sep='\t', index=False)
pd.set_option('display.width', 330); pd.set_option('display.max_rows', 500); pd.set_option('display.max_colwidth', 60); print(R.drop(columns=['species_pairs']).to_string())
