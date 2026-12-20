#!/usr/bin/env python
"""H2: how much of the Southern-extratropical offset is family (or genus) composition? For every botanical country the share of
untoothed species expected from its list of woody dicot species (all WCVP species, no selection) if each species had the mean
of its family (genus). Family means from (a) all scored species, (b) scored species outside the Southern extratropics.
Margin measure: flora values (F), photograph head hard class (PH, uncorrected; same measure for observed and expected), AusTraits+flora (FA)."""
import numpy as np, pandas as pd
from lib import *
M = load(); X = pd.read_parquet('data/extra_margin.parquet'); M['au_untoothed'] = X.au_untoothed; C = countries()
M['fa'] = M.fl_untoothed.fillna(M.au_untoothed)
M['south'] = ((M.south_share >= 0.5) & (M.abslat > 23.5))
SC = pd.read_parquet('data/species_country.parquet'); SC = SC[SC.country.isin(C.index)]
rows = []
for growth, sel in (('woody', M.dicot & (M.woody == 1)), ('tree', M.dicot & (M.woody == 1) & (M.tree == 1))):
    W = M[sel]; S = SC[SC.taxon.isin(W.index)].copy()
    for meas in ('fl_untoothed', 'ph_hard', 'fa'):
        S['y'] = W[meas].reindex(S.taxon).values
        for rank in ('family', 'genus'):
            for ref in ('all species', 'non-southern species'):
                src = W[W[meas].notna()] if ref == 'all species' else W[W[meas].notna() & ~W.south]
                g = src.groupby(rank)[meas].agg(['mean', 'size']); fm = g['mean'][g['size'] >= (5 if rank == 'family' else 2)]
                S['e'] = fm.reindex(W[rank].reindex(S.taxon).values).values
                a = S.groupby('country').agg(obs=('y', 'mean'), n=('y', 'count'), exp=('e', 'mean'), cover=('e', lambda v: v.notna().mean()), N=('taxon', 'size')).join(C)
                # observed restricted to the same species for which an expectation exists
                a = a[(a.n >= 30) & (a.group != 'Antarctic')].reset_index()
                D = a[['mat', 'south_extra']].values; w = np.minimum(a.n.values, 300.)
                def f(ix):
                    bo = wls(D[ix], a.obs.values[ix], w[ix]); be = wls(D[ix], a.exp.values[ix], w[ix]); return np.array([bo[2], be[2], be[2] / bo[2], bo[1], be[1], be[1] / bo[1]])
                e, lo, hi = boot(f, len(a), B=1000)
                rows.append(dict(growth=growth, measure=meas, rank=rank, means_from=ref, units=len(a), south_units=int(a.south_extra.sum()), cover_south=a.cover[a.south_extra == 1].mean(), cover_other=a.cover[a.south_extra == 0].mean(),
                                 offset_observed=fmt(e[0], lo[0], hi[0]), offset_from_composition=fmt(e[1], lo[1], hi[1]), share=fmt(e[2], lo[2], hi[2], 2),
                                 mat_slope_observed=fmt(e[3], lo[3], hi[3], 4), mat_slope_from_composition=fmt(e[4], lo[4], hi[4], 4), slope_share=fmt(e[5], lo[5], hi[5], 2)))
R = pd.DataFrame(rows); R.to_csv('out/H2_composition.tsv', sep='\t', index=False, float_format='%.3f'); pd.set_option('display.width', 280); print(R.to_string())
