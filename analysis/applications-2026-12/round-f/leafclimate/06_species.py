#!/usr/bin/env python
"""Species-level tests: H3 (within lineages), H2 species part, H4 interaction, replication layers, positive control.
Family-cluster bootstrap (1,000 resamples of families, shared across models so that ratios have intervals)."""
import numpy as np, pandas as pd
from lib import *
M = load(); X = pd.read_parquet('data/extra_margin.parquet'); M['au_untoothed'] = X.au_untoothed; M['d3_hard'] = X.d3_hard
oc = pd.read_parquet('data/occ_climate.parquet'); 
for c in oc: M[c] = oc[c].reindex(M.index)
M = M[M.mat.notna() & M.family.notna()].copy()
M['south'] = ((M.south_share >= 0.5) & (M.abslat > 23.5)).astype(float)
M['herb'] = (M.woody == 0).astype(float)
FAMS = pd.Index(sorted(M.family.unique())); rng = np.random.default_rng(7); B = 1000
WS = rng.multinomial(len(FAMS), np.ones(len(FAMS)) / len(FAMS), size=B).astype(float)
def fit(d, y, xcols, fe=None, minfe=2):
    d = d[[y, 'family', 'genus'] + xcols].dropna()
    if fe:
        d = d[d.groupby(fe)[y].transform('size') >= minfe]; g = d.groupby(fe)
        Xm = (d[xcols] - g[xcols].transform('mean')).values.astype(float); ym = (d[y] - g[y].transform('mean')).values.astype(float)
    else: Xm = np.column_stack([np.ones(len(d)), d[xcols].values.astype(float)]); ym = d[y].values.astype(float)
    k = Xm.shape[1]; gid = FAMS.get_indexer(d.family); nf = len(FAMS); XX = np.zeros((nf, k, k)); Xy = np.zeros((nf, k))
    for j in range(k):
        Xy[:, j] = np.bincount(gid, weights=Xm[:, j] * ym, minlength=nf)
        for l in range(j, k): XX[:, j, l] = XX[:, l, j] = np.bincount(gid, weights=Xm[:, j] * Xm[:, l], minlength=nf)
    j0 = 0 if fe else 1; sol = lambda w: (np.linalg.pinv(np.tensordot(w, XX, 1), hermitian=True) @ np.tensordot(w, Xy, 1))[j0:]
    return dict(est=sol(np.ones(nf)), boots=np.array([sol(w) for w in WS]), n=len(d), ngen=d.genus.nunique(), nfam=d.family.nunique())
def ci(b): return np.nanpercentile(b, 2.5), np.nanpercentile(b, 97.5)
rows = []
def three(d, y, x, label, extra=[]):
    f0 = fit(d, y, [x] + extra); f1 = fit(d, y, [x] + extra, 'family'); f2 = fit(d, y, [x] + extra, 'genus')
    for nm, f in (('none', f0), ('family', f1), ('genus', f2)):
        lo, hi = ci(f['boots'][:, 0]); rows.append(dict(test=label, outcome=y, predictor=x, effects=nm, n=f['n'], genera=f['ngen'], families=f['nfam'], slope=f['est'][0], lo=lo, hi=hi))
    for nm, f in (('family/none', f1), ('genus/none', f2)):
        r = f['boots'][:, 0] / f0['boots'][:, 0]; lo, hi = ci(r); rows.append(dict(test=label, outcome=y, predictor=x, effects='ratio ' + nm, n=f['n'], slope=f['est'][0] / f0['est'][0], lo=lo, hi=hi))
    # ratio on the same species (those in genera with >= 2 species)
    dd = d[[y, 'family', 'genus', x] + extra].dropna(); dd = dd[dd.groupby('genus')[y].transform('size') >= 2]; g0 = fit(dd, y, [x] + extra)
    r = f2['boots'][:, 0] / g0['boots'][:, 0]; lo, hi = ci(r); rows.append(dict(test=label, outcome=y, predictor=x, effects='ratio genus/none, same species', n=len(dd), slope=f2['est'][0] / g0['est'][0], lo=lo, hi=hi))
wd = M[M.dicot & (M.woody == 1)]; hd = M[M.dicot & (M.woody == 0)]
# H3 main and variants
three(wd, 'fl_untoothed', 'mat', 'H3 woody dicots, flora values')
three(wd[wd.tree == 1], 'fl_untoothed', 'mat', 'H3 trees, flora values')
three(wd, 'fl_untoothed', 'tmin', 'H3 woody dicots, flora values, cold-month minimum')
three(wd, 'fl_entire_strict', 'mat', 'H3 woody dicots, strict entire (lobed not counted)')
three(wd[wd.fl_untoothed.isin([0, 1])], 'fl_untoothed', 'mat', 'H3 woody dicots, flora values, single-state species only')
span = wd[wd.fl_untoothed.notna()].groupby('genus').mat.agg(lambda v: v.max() - v.min()); three(wd[wd.genus.isin(span.index[span >= 5])], 'fl_untoothed', 'mat', 'H3 woody dicots, genera spanning >= 5 C')
three(wd[(wd.ncountry == 1) & (wd.mat_sd_max < 3)], 'fl_untoothed', 'mat', 'H3 woody dicots, one country with MAT SD < 3 C')
three(wd[wd.ncountry <= 3], 'fl_untoothed', 'mat', 'H3 woody dicots, range <= 3 countries')
three(wd[wd.occ_n >= 10], 'fl_untoothed', 'occ_mat', 'H3 woody dicots, flora values, occurrence MAT (>= 10 obs)')
three(wd[wd.occ_n >= 10], 'fl_untoothed', 'mat', 'H3 woody dicots, flora values, range MAT on the occurrence subset')
# replication layers
three(wd[wd.fl_untoothed.isna()], 'ph_hard', 'mat', 'H3 replication: photograph head, woody dicots without flora value')
three(wd[wd.fl_untoothed.isna()], 'd3_hard', 'mat', 'H3 replication: DINOv3 head, woody dicots without flora value')
three(wd[wd.fl_untoothed.notna()], 'ph_hard', 'mat', 'H3 check: photograph head on species with flora value')
three(wd, 'au_untoothed', 'mat', 'H3 replication: AusTraits, woody dicots')
for grp, m in (('north of 23.5', wd.lat > 23.5), ('tropics', wd.lat.abs() <= 23.5), ('south of -23.5', wd.lat < -23.5)): three(wd[m], 'fl_untoothed', 'mat', 'H3 woody dicots, flora values, ' + grp)
# positive controls: traits known to respond within genera
allsp = M[M.dicot]
three(allsp, 'fl_leaf_area', 'logmap', 'control: leaf area on log rainfall, dicots, flora values', ['woody'])
three(allsp, 'fl_height', 'mat', 'control: height on MAT, dicots, flora values', ['woody'])
three(wd, 'fl_leaf_area', 'mat', 'control: leaf area on MAT, woody dicots, flora values')
# H4 species level
three(hd, 'fl_untoothed', 'mat', 'H4 herb dicots, flora values')
three(hd[hd.fl_untoothed.isna()], 'ph_hard', 'mat', 'H4 replication: photograph head, herb dicots without flora value')
three(hd, 'au_untoothed', 'mat', 'H4 replication: AusTraits, herb dicots')
R = pd.DataFrame(rows); R.to_csv('out/species_H3_H4.tsv', sep='\t', index=False, float_format='%.5f')
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500); print(R.to_string())
# H2 species part: southern extratropical offset with and without lineage effects
rows = []
for lab, d, y in (('flora values', wd, 'fl_untoothed'), ('photograph head, no flora value', wd[wd.fl_untoothed.isna()], 'ph_hard'), ('trees, flora values', wd[wd.tree == 1], 'fl_untoothed')):
    fs = {fe: fit(d, y, ['mat', 'south'], fe) for fe in (None, 'family', 'genus')}
    fc = {fe: fit(d, y, ['mat', 'south', 'logmap', 'tmin', 'tseas'], fe) for fe in (None, 'family')}
    for nm, f in [('none', fs[None]), ('family', fs['family']), ('genus', fs['genus']), ('none + rain, cold-month min, seasonality', fc[None]), ('family + rain, cold-month min, seasonality', fc['family'])]:
        lo, hi = ci(f['boots'][:, 1]); rows.append(dict(layer=lab, effects=nm, n=f['n'], south_n=int(d[[y, 'mat', 'south']].dropna().south.sum()), south_offset=f['est'][1], lo=lo, hi=hi, mat_slope=f['est'][0]))
    for nm, f in (('family', fs['family']), ('genus', fs['genus']), ('climate', fc[None])):
        r = f['boots'][:, 1] / fs[None]['boots'][:, 1]; lo, hi = ci(r); rows.append(dict(layer=lab, effects='share of offset left with ' + nm, south_offset=f['est'][1] / fs[None]['est'][1], lo=lo, hi=hi))
S = pd.DataFrame(rows); S.to_csv('out/species_H2_south.tsv', sep='\t', index=False, float_format='%.4f'); print(S.to_string())
