#!/usr/bin/env python
"""H1, H2 (regional part), H4, H5 on botanical countries. Output out/regional_*.tsv"""
import numpy as np, pandas as pd
from lib import *
O = pd.read_csv('out/country_P.tsv', sep='\t')
AUS = ['NSW', 'VIC', 'QLD', 'SOA', 'TAS', 'WAU', 'NTA']
O.loc[~O.country.isin(AUS), 'P_A'] = np.nan
O['n_C'] = O.n_fl + O.n_un_C; O['n_Cd3'] = O.n_fl + O.n_un_Cd3; O['n_F'] = O.n_fl; O['n_PH'] = O.n_ph; O['n_A'] = O.n_au; O['n_F_strict'] = O.n_fl
res = []
def unitset(g, est, minn=30, sdmax=None, extra=None):
    d = O[(O.growth == g) & O['P_' + est].notna() & (O['n_' + est] >= minn) & (O.group != 'Antarctic')]
    if sdmax: d = d[d.mat_sd < sdmax]
    if extra is not None: d = d[extra(d)]
    return d.reset_index(drop=True)
def fit1(d, est, xcols=('mat',), cap=300):
    y = d['P_' + est].values; w = np.minimum(d['n_' + est].values, cap).astype(float); X = d[list(xcols)].values
    def f(ix):
        b = wls(X[ix], y[ix], w[ix]); return np.r_[b, wcorr(X[ix, 0], y[ix], w[ix])]
    return boot(f, len(d))
# ---- H1 and H4: slope of P on MAT, by growth form, estimator, unit rule
rows = []
for g in ('woody', 'tree', 'herb'):
    for est in ('F', 'F_strict', 'C', 'Cd3', 'PH'):
        for minn, sd in ((30, None), (50, None), (100, None), (30, 3.0), (30, 2.0)):
            d = unitset(g, est, minn, sd)
            if len(d) < 15: continue
            e, lo, hi = fit1(d, est)
            rows.append(dict(growth=g, estimator=est, min_species=minn, max_mat_sd=sd, units=len(d), species_scored=int(d['n_' + est].sum()), intercept=e[0], slope=e[1], slope_lo=lo[1], slope_hi=hi[1], r=e[2], r_lo=lo[2], r_hi=hi[2]))
        d = unitset(g, est, 30)
        e, lo, hi = fit1(d, est, ('mat', 'logmap'))
        rows.append(dict(growth=g, estimator=est, min_species=30, max_mat_sd='with log rainfall', units=len(d), intercept=e[0], slope=e[1], slope_lo=lo[1], slope_hi=hi[1], r=e[2], r_lo=lo[2], r_hi=hi[2]))
H1 = pd.DataFrame(rows); H1.to_csv('out/regional_H1_H4_slopes.tsv', sep='\t', index=False, float_format='%.4f')
print(H1[(H1.min_species == 30)].to_string())
# herb / woody slope ratio on common units
rows = []
for est in ('F', 'C', 'Cd3', 'PH'):
    a = unitset('woody', est, 30).set_index('country'); b = unitset('herb', est, 30).set_index('country'); k = a.index.intersection(b.index); a, b = a.loc[k], b.loc[k]
    def f(ix):
        sa = wls(a.mat.values[ix], a['P_' + est].values[ix], np.minimum(a['n_' + est].values[ix], 300.))[1]; sb = wls(b.mat.values[ix], b['P_' + est].values[ix], np.minimum(b['n_' + est].values[ix], 300.))[1]
        return np.array([sa, sb, sb / sa, sb - sa])
    e, lo, hi = boot(f, len(k)); rows.append(dict(estimator=est, units=len(k), woody=fmt(e[0], lo[0], hi[0], 4), herb=fmt(e[1], lo[1], hi[1], 4), ratio=fmt(e[2], lo[2], hi[2], 2), diff=fmt(e[3], lo[3], hi[3], 4)))
H4 = pd.DataFrame(rows); H4.to_csv('out/regional_H4_ratio.tsv', sep='\t', index=False); print(H4.to_string())
# ---- H2: offsets. P ~ MAT + group dummies (reference Asia-Temperate, home of the Wolfe calibration); P ~ MAT + south_extra (+ climate)
rows = []
for g in ('woody', 'tree'):
    for est in ('F', 'C', 'Cd3', 'PH'):
        d = unitset(g, est, 30); groups = [x for x in sorted(d.group.unique()) if x != 'Asia-Temperate']
        D = np.column_stack([d.mat.values] + [(d.group == x).values.astype(float) for x in groups]); y = d['P_' + est].values; w = np.minimum(d['n_' + est].values, 300.)
        e, lo, hi = boot(lambda ix: wls(D[ix], y[ix], w[ix]), len(d))
        for j, x in enumerate(groups): rows.append(dict(growth=g, estimator=est, model='MAT + region group (ref Asia-Temperate)', term=x, units=int((d.group == x).sum()), coef=e[2 + j], lo=lo[2 + j], hi=hi[2 + j], mat_slope=e[1], degC_equiv=e[2 + j] / e[1]))
        for label, cov in (('MAT + south', []), ('MAT + south + log rain', ['logmap']), ('MAT + south + log rain + cold-month min + seasonality', ['logmap', 'tmin', 'tseas']), ('MAT + south + north-extratropical', ['north_extra'])):
            D = d[['mat', 'south_extra'] + cov].values
            e, lo, hi = boot(lambda ix: wls(D[ix], y[ix], w[ix]), len(d))
            rows.append(dict(growth=g, estimator=est, model=label, term='south_extra', units=int(d.south_extra.sum()), coef=e[2], lo=lo[2], hi=hi[2], mat_slope=e[1], degC_equiv=e[2] / e[1]))
        # leave-one-southern-region-out
        for drop in ('Australasia', 'Africa', 'Southern America'):
            dd = d[~((d.group == drop) & (d.south_extra == 1))]; D = dd[['mat', 'south_extra']].values; yy = dd['P_' + est].values; ww = np.minimum(dd['n_' + est].values, 300.)
            e, lo, hi = boot(lambda ix: wls(D[ix], yy[ix], ww[ix]), len(dd), B=1000)
            rows.append(dict(growth=g, estimator=est, model='MAT + south, without southern ' + drop, term='south_extra', units=int(dd.south_extra.sum()), coef=e[2], lo=lo[2], hi=hi[2], mat_slope=e[1], degC_equiv=e[2] / e[1]))
H2 = pd.DataFrame(rows); H2.to_csv('out/regional_H2_offsets.tsv', sep='\t', index=False, float_format='%.4f')
print(H2[H2.growth == 'woody'].to_string())
# AusTraits anchor: Australian countries, P_A against the line fitted on northern extratropical + tropical units (estimator C and F)
rows = []
for est in ('F', 'C'):
    d = unitset('woody', est, 30); ref = d[d.south_extra == 0]; b = wls(ref.mat.values, ref['P_' + est].values, np.minimum(ref['n_' + est].values, 300.))
    a = O[(O.growth == 'woody') & O.country.isin(AUS)]
    for _, r in a.iterrows(): rows.append(dict(reference=est, country=r.country, mat=r.mat, N=r.N, n_au=r.n_au, P_A=r.P_A, P_F=r.P_F, P_C=r.P_C, line=b[0] + b[1] * r.mat, offset_A=r.P_A - (b[0] + b[1] * r.mat)))
AA = pd.DataFrame(rows); AA.to_csv('out/regional_H2_austraits.tsv', sep='\t', index=False, float_format='%.3f'); print(AA.to_string())
# ---- H5: inverse calibration MAT = a + b P
WOLFE = lambda p: 30.6 * p + 1.141; PEPPE = lambda p: 20.4 * p + 4.6; GREENW = lambda p: 27.0 * p - 2.12
pp = np.array([0.2, 0.5, 0.8]); rows = []
def calib(d, est, how):
    x = d['P_' + est].values; y = d.mat.values; w = np.minimum(d['n_' + est].values, 300.)
    def f(ix):
        if how == 'ols': b = wls(x[ix], y[ix], w[ix])
        else:
            r = wcorr(x[ix], y[ix], w[ix]); sx = np.sqrt(np.cov(x[ix], aweights=w[ix])); sy = np.sqrt(np.cov(y[ix], aweights=w[ix])); s = np.sign(r) * sy / sx
            b = np.array([np.average(y[ix], weights=w[ix]) - s * np.average(x[ix], weights=w[ix]), s])
        pred = b[0] + b[1] * pp; res = y[ix] - (b[0] + b[1] * x[ix]); return np.r_[b, pred, pred - WOLFE(pp), pred - PEPPE(pp), np.sqrt(np.average(res ** 2, weights=w[ix]))]
    return boot(f, len(d))
for g in ('woody', 'tree'):
    for est in ('F', 'C', 'Cd3', 'PH'):
        for sd in (None, 3.0, 2.0):
            for sub in ('all', 'north', 'south', 'tropics') + tuple(['grp:' + x for x in ('Asia-Temperate', 'Northern America', 'Europe', 'Africa', 'Southern America', 'Asia-Tropical', 'Australasia')]):
                d = unitset(g, est, 30, sd)
                if sub == 'north': d = d[d.lat > 23.5]
                elif sub == 'south': d = d[d.lat < -23.5]
                elif sub == 'tropics': d = d[d.lat.abs() <= 23.5]
                elif sub.startswith('grp:'): d = d[d.group == sub[4:]]
                d = d.reset_index(drop=True)
                if len(d) < 12 or (sub != 'all' and sd == 2.0): continue
                for how in ('ols', 'rma'):
                    e, lo, hi = calib(d, est, how)
                    r = dict(growth=g, estimator=est, max_mat_sd=sd, subset=sub, fit=how, units=len(d), intercept=e[0], slope=e[1], slope_lo=lo[1], slope_hi=hi[1], rmse=e[11])
                    for j, p in enumerate(pp):
                        r[f'MAT_at_{p}'] = fmt(e[2 + j], lo[2 + j], hi[2 + j], 1); r[f'vsWolfe_{p}'] = fmt(e[5 + j], lo[5 + j], hi[5 + j], 1); r[f'vsPeppe_{p}'] = fmt(e[8 + j], lo[8 + j], hi[8 + j], 1)
                    rows.append(r)
H5 = pd.DataFrame(rows); H5.to_csv('out/regional_H5_calibration.tsv', sep='\t', index=False, float_format='%.3f')
pd.set_option('display.width', 250)
print(H5[(H5.growth == 'woody') & (H5.max_mat_sd == 3.0)][['estimator', 'subset', 'fit', 'units', 'intercept', 'slope', 'rmse', 'MAT_at_0.2', 'MAT_at_0.5', 'MAT_at_0.8', 'vsWolfe_0.5', 'vsPeppe_0.5']].to_string())
