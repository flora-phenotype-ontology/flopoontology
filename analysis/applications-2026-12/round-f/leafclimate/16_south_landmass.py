#!/usr/bin/env python
"""Round 3: the southern tree offset with every species counted once per landmass. For each landmass of the southern extratropical
units (flora values, 30 or more scored trees): unit-species rows, unique tree species, their untoothed share, the mean MAT of the units
(weighted by scored species), and the excess over the line fitted to the northern extratropical units. -> out/south_landmass.tsv"""
import numpy as np, pandas as pd
from lib import wls
c = pd.read_csv('out/country_P.tsv', sep='\t'); t = c[c.growth == 'tree']
S = t[(t.south_extra == 1) & (t.n_fl >= 30)]; N = t[(t.north_extra == 1) & (t.n_fl >= 30)]
b = wls(N.mat.values, N.P_F.values, np.minimum(N.n_fl.values, 300.)); print('northern line', b, len(N))
sp = pd.read_parquet('data/species.parquet'); sc = pd.read_parquet('data/species_country.parquet')
tr = sp[(sp.tree == 1) & (sp.dicot == 1) & sp.fl_untoothed.notna()]; x = sc[sc.taxon.isin(tr.index)]; rows = []
for g, U in list(S.groupby('group')) + [('all southern units', S)]:
    xx = x[x.country.isin(set(U.country))]; u = sorted(set(xx.taxon)); P = tr.loc[u].fl_untoothed.mean(); mat = np.average(U.mat, weights=U.n_fl)
    rows.append(dict(landmass=g, units=len(U), unit_species_rows=len(xx), unique_species=len(u), rows_per_species=len(xx) / len(u), untoothed_share=P, mat=mat, northern_line=b[0] + b[1] * mat, excess=P - b[0] - b[1] * mat))
R = pd.DataFrame(rows); R.to_csv('out/south_landmass.tsv', sep='\t', index=False, float_format='%.3f'); print(R.round(3).to_string())
