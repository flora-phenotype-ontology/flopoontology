#!/usr/bin/env python
"""Round-2 checks: (i) regional fits with weights n instead of min(n, 300); (ii) how many countries a southern tree species is scored in.
-> out/weights_uncapped.tsv, out/south_sharing.tsv"""
import numpy as np, pandas as pd
from lib import *
O = pd.read_csv('out/country_P.tsv', sep='\t'); O['n_F'] = O.n_fl; O['n_C'] = O.n_fl + O.n_un_C
rows = []
for g in ('tree', 'woody', 'herb'):
    for est in ('F', 'C'):
        d = O[(O.growth == g) & O['P_' + est].notna() & (O['n_' + est] >= 30) & (O.group != 'Antarctic')].reset_index(drop=True)
        if not len(d): continue
        for lab, w in (('min(n, 300)', np.minimum(d['n_' + est].values, 300.)), ('n', d['n_' + est].values.astype(float))):
            e, lo, hi = boot(lambda ix: wls(d.mat.values[ix], d['P_' + est].values[ix], w[ix]), len(d), B=1000)
            r = dict(growth=g, estimator=est, weights=lab, units=len(d), mat_slope=e[1], slope_lo=lo[1], slope_hi=hi[1])
            x = d[(d.south_extra == 1) | (d.north_extra == 1)].reset_index(drop=True); wx = np.minimum(x['n_' + est].values, 300.) if lab != 'n' else x['n_' + est].values.astype(float)
            if x.south_extra.sum() >= 3:
                D = x[['mat', 'south_extra']].values; e2, lo2, hi2 = boot(lambda ix: wls(D[ix], x['P_' + est].values[ix], wx[ix]), len(x), B=1000); r.update(south_units=int(x.south_extra.sum()), south_offset=e2[2], off_lo=lo2[2], off_hi=hi2[2])
            rows.append(r); print(r, flush=True)
pd.DataFrame(rows).to_csv('out/weights_uncapped.tsv', sep='\t', index=False, float_format='%.5f')
U = pd.read_csv('out/south_units.tsv', sep='\t'); print(U.columns.tolist()); S = pd.read_parquet('data/species_country.parquet'); print(S.columns.tolist(), len(S))
