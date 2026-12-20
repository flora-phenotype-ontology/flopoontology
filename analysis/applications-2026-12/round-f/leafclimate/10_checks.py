#!/usr/bin/env python
"""Replication, permutation and placebo checks for the positive results.
(1) Slope of P on MAT per region group and growth form (replication of H1/H4 on each continent).
(2) Hemisphere offset among extratropical units only, with a permutation test of the south label and leave-one-landmass-out.
(3) Australia: AusTraits margin against range MAT and occurrence MAT (species level), woody dicots, trees, by lineage effects.
(4) Placebo for H4: is the herb/woody difference a property of data layers? same test with AusTraits values and per flora source."""
import numpy as np, pandas as pd
from lib import *
O = pd.read_csv('out/country_P.tsv', sep='\t'); O['n_C'] = O.n_fl + O.n_un_C; O['n_F'] = O.n_fl; O['n_PH'] = O.n_ph; O['n_A'] = O.n_au
O = O[O.group != 'Antarctic']
rows = []
for g in ('woody', 'tree', 'herb'):
    for est in ('F', 'C', 'PH'):
        for grp in ['north extratropics', 'tropics', 'south extratropics'] + sorted(O.group.dropna().unique()):
            d = O[(O.growth == g) & O['P_' + est].notna() & (O['n_' + est] >= 30)]
            d = d[d.lat > 23.5] if grp == 'north extratropics' else d[d.lat < -23.5] if grp == 'south extratropics' else d[d.lat.abs() <= 23.5] if grp == 'tropics' else d[d.group == grp]
            d = d.reset_index(drop=True)
            if len(d) < 8: continue
            x, y, w = d.mat.values, d['P_' + est].values, np.minimum(d['n_' + est].values, 300.)
            e, lo, hi = boot(lambda ix: np.r_[wls(x[ix], y[ix], w[ix])[1], wcorr(x[ix], y[ix], w[ix])], len(d), B=1000)
            rows.append(dict(growth=g, estimator=est, region=grp, units=len(d), mat_range=f'{x.min():.1f} to {x.max():.1f}', slope=e[0], lo=lo[0], hi=hi[0], r=e[1]))
A = pd.DataFrame(rows); A.to_csv('out/check_slopes_by_region.tsv', sep='\t', index=False, float_format='%.4f'); pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500); print(A.to_string())
# (2) extratropical units only
rows = []; rng = np.random.default_rng(5)
for g in ('woody', 'tree'):
    for est in ('F', 'C', 'PH'):
        d = O[(O.growth == g) & O['P_' + est].notna() & (O['n_' + est] >= 30) & (O.lat.abs() > 23.5)].reset_index(drop=True)
        y, w = d['P_' + est].values, np.minimum(d['n_' + est].values, 300.)
        for label, cov in (('MAT', ['mat']), ('MAT + log rain', ['mat', 'logmap']), ('MAT + log rain + cold-month min + seasonality', ['mat', 'logmap', 'tmin', 'tseas']), ('cold-month min only', ['tmin'])):
            X = d[cov + ['south_extra']].values; k = len(cov) + 1
            e, lo, hi = boot(lambda ix: wls(X[ix], y[ix], w[ix]), len(d), B=1000)
            obs = e[k]; perm = []
            for _ in range(5000):
                Xp = X.copy(); Xp[:, -1] = rng.permutation(X[:, -1]); perm.append(wls(Xp, y, w)[k])
            rows.append(dict(growth=g, estimator=est, covariates=label, units=len(d), south_units=int(d.south_extra.sum()), offset=obs, lo=lo[k], hi=hi[k], perm_p=(np.abs(perm) >= abs(obs)).mean(), first_slope=e[1], degC=obs / e[1] if cov[0] == 'mat' else np.nan))
        for drop in ('Australasia', 'Africa', 'Southern America'):
            dd = d[~((d.group == drop) & (d.south_extra == 1))].reset_index(drop=True); X = dd[['mat', 'south_extra']].values; yy, ww = dd['P_' + est].values, np.minimum(dd['n_' + est].values, 300.)
            e, lo, hi = boot(lambda ix: wls(X[ix], yy[ix], ww[ix]), len(dd), B=1000)
            rows.append(dict(growth=g, estimator=est, covariates='MAT, without southern ' + drop, units=len(dd), south_units=int(dd.south_extra.sum()), offset=e[2], lo=lo[2], hi=hi[2], first_slope=e[1], degC=e[2] / e[1]))
        for only in ('Australasia', 'Africa', 'Southern America'):
            dd = d[(d.south_extra == 0) | (d.group == only)].reset_index(drop=True); X = dd[['mat', 'south_extra']].values; yy, ww = dd['P_' + est].values, np.minimum(dd['n_' + est].values, 300.)
            if dd.south_extra.sum() < 3: continue
            e, lo, hi = boot(lambda ix: wls(X[ix], yy[ix], ww[ix]), len(dd), B=1000)
            rows.append(dict(growth=g, estimator=est, covariates='MAT, southern ' + only + ' alone', units=len(dd), south_units=int(dd.south_extra.sum()), offset=e[2], lo=lo[2], hi=hi[2], first_slope=e[1], degC=e[2] / e[1]))
Hm = pd.DataFrame(rows); Hm.to_csv('out/check_hemisphere_extratropics.tsv', sep='\t', index=False, float_format='%.4f'); print(Hm.to_string())
# AusTraits units against the northern extratropical line of each estimator, and AusTraits own slope
AUS = ['NSW', 'VIC', 'QLD', 'SOA', 'TAS', 'WAU', 'NTA']; rows = []
for g in ('woody', 'tree', 'herb'):
    a = O[(O.growth == g) & O.country.isin(AUS)]; b = wls(a.mat.values, a.P_A.values, np.minimum(a.n_au.values, 300.))
    rows.append(dict(growth=g, units=len(a), species=int(a.n_au.sum()), coverage=a.n_au.sum() / a.N.sum(), P_min=a.P_A.min(), P_max=a.P_A.max(), mat_min=a.mat.min(), mat_max=a.mat.max(), slope_per_C=b[1]))
print(pd.DataFrame(rows).to_string()); pd.DataFrame(rows).to_csv('out/check_australia_units.tsv', sep='\t', index=False, float_format='%.4f')
