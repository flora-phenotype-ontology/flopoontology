#!/usr/bin/env python
"""Composition of the southern extratropical units behind the tree offset (flora values, units with 30 or more scored trees):
the units, and the share of their scored tree species that also occur in a tropical botanical country, against the northern
extratropical units. Output out/south_units.tsv, out/south_tropical_reach.tsv"""
import pandas as pd
c = pd.read_csv('out/country_P.tsv', sep='\t'); t = c[c.growth == 'tree']
S = t[(t.south_extra == 1) & (t.n_fl >= 30)]; N = t[(t.north_extra == 1) & (t.n_fl >= 30)]
S[['country', 'group', 'lat', 'mat', 'N', 'n_fl', 'P_F', 'P_C']].to_csv('out/south_units.tsv', sep='\t', index=False, float_format='%.3f')
trop = set(c[(c.south_extra == 0) & (c.north_extra == 0)].country)
sp = pd.read_parquet('data/species.parquet'); sc = pd.read_parquet('data/species_country.parquet')
tr = sp[(sp.tree == 1) & (sp.dicot == 1) & sp.fl_untoothed.notna()]; x = sc[sc.taxon.isin(tr.index)]; intr = set(x[x.country.isin(trop)].taxon); rows = []
for nm, U in (('southern extratropical', set(S.country)), ('northern extratropical', set(N.country))):
    u = sorted(set(x[x.country.isin(U)].taxon)); uu = tr.loc[u]; r = uu.index.isin(intr)
    rows.append(dict(units=nm, n_units=len(U), species=len(u), reach_tropics=int(r.sum()), share_reach=r.mean(), untoothed_reach=uu[r].fl_untoothed.mean(), untoothed_extratropical_only=uu[~r].fl_untoothed.mean(), n_extratropical_only=int((~r).sum())))
pd.DataFrame(rows).to_csv('out/south_tropical_reach.tsv', sep='\t', index=False, float_format='%.3f'); print(pd.DataFrame(rows).T.to_string()); print(S[['country', 'group', 'mat', 'n_fl', 'P_F']].to_string())
