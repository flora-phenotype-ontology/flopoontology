#!/usr/bin/env python
"""H6 (which leaf trait carries most climate information within family x growth form) and H7 (sign reversals between regions)."""
import numpy as np, pandas as pd
from lib import *
M = load(); M = M[M.mat.notna() & M.family.notna() & M.dicot & M.woody.notna()].copy()
SC = pd.read_parquet('data/species_country.parquet'); C = countries(); SC['group'] = C.group.reindex(SC.country).values
M['group'] = SC.dropna().groupby('taxon').group.agg(lambda v: v.value_counts().index[0]).reindex(M.index)
M['cell'] = M.family + '|' + M.woody.astype(int).astype(str)
M['dry'] = -M.logmap
TR = {'untoothed margin': 'fl_untoothed', 'log leaf area': 'fl_leaf_area', 'compound (flora)': 'fl_compound2', 'compound (curated)': 'cu_compound', 'acuminate apex': 'fl_acuminate', 'hairy': 'fl_hairy', 'leathery': 'fl_coriaceous', 'cordate base': 'fl_cordate'}
FAMS = pd.Index(sorted(M.family.unique())); rng = np.random.default_rng(11); B = 1000
WS = rng.multinomial(len(FAMS), np.ones(len(FAMS)) / len(FAMS), size=B).astype(float)
def within(d, cols, fe='cell'):
    d = d[d.groupby(fe)[cols[0]].transform('size') >= 2]; return d, (d[cols] - d.groupby(fe)[cols].transform('mean')).values.astype(float)
def r2s(d, y, xsets):
    """within-cell R2 of y on each x set, with family-bootstrap; returns est (len xsets), boots"""
    cols = [y] + sorted({c for xs in xsets for c in xs}); d = d[cols + ['family', 'cell']].dropna(); d, Z = within(d, cols); gid = FAMS.get_indexer(d.family); nf = len(FAMS); k = Z.shape[1]
    S = np.zeros((nf, k, k))
    for i in range(k):
        for j in range(i, k): S[:, i, j] = S[:, j, i] = np.bincount(gid, weights=Z[:, i] * Z[:, j], minlength=nf)
    idx = [[cols.index(c) for c in xs] for xs in xsets]
    def r2(w):
        T = np.tensordot(w, S, 1); out = []
        for ix in idx:
            A = T[np.ix_(ix, ix)]; b = T[ix, 0]; out.append(float(b @ np.linalg.pinv(A, hermitian=True) @ b / T[0, 0]))
        return np.array(out)
    return r2(np.ones(nf)), np.array([r2(w) for w in WS]), len(d)
rows = []
# (a) each trait alone, on its own species
for y in ('mat', 'logmap', 'tmin'):
    for grp, sel in (('woody', M.woody == 1), ('herb', M.woody == 0)):
        for name, col in TR.items():
            e, b, n = r2s(M[sel], y, [[col]]); rows.append(dict(climate=y, growth=grp, set='own species', trait=name, n=n, r2=e[0], lo=np.percentile(b[:, 0], 2.5), hi=np.percentile(b[:, 0], 97.5)))
        # (b) margin against leaf area on the same species; (c) all five flora traits on the same species
        for label, names in (('margin and area, same species', ['untoothed margin', 'log leaf area']), ('five traits, same species', ['untoothed margin', 'log leaf area', 'acuminate apex', 'hairy', 'leathery'])):
            cols = [TR[x] for x in names]; e, b, n = r2s(M[sel], y, [[c] for c in cols] + [cols] + [[c for c in cols if c != x] for x in cols])
            for j, x in enumerate(names):
                rows.append(dict(climate=y, growth=grp, set=label, trait=x, n=n, r2=e[j], lo=np.percentile(b[:, j], 2.5), hi=np.percentile(b[:, j], 97.5)))
                u = e[len(cols)] - e[len(cols) + 1 + j]; ub = b[:, len(cols)] - b[:, len(cols) + 1 + j]
                rows.append(dict(climate=y, growth=grp, set=label, trait=x + ' (unique, given the others)', n=n, r2=u, lo=np.percentile(ub, 2.5), hi=np.percentile(ub, 97.5)))
            rows.append(dict(climate=y, growth=grp, set=label, trait='all jointly', n=n, r2=e[len(cols)], lo=np.percentile(b[:, len(cols)], 2.5), hi=np.percentile(b[:, len(cols)], 97.5)))
            dd = b[:, 1] - b[:, 0]; rows.append(dict(climate=y, growth=grp, set=label, trait='log leaf area minus untoothed margin', n=n, r2=e[1] - e[0], lo=np.percentile(dd, 2.5), hi=np.percentile(dd, 97.5)))
H6 = pd.DataFrame(rows); H6.to_csv('out/H6_trait_information.tsv', sep='\t', index=False, float_format='%.5f')
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 600); print(H6[(H6.climate != 'tmin')].to_string())
# H7: rules per region group, trait ~ mat + logmap with family effects; coefficient of the named variable
RULES = [('untoothed with MAT (+)', 'fl_untoothed', 'mat', 1, 'woody'), ('leaf area with rainfall (+)', 'fl_leaf_area', 'logmap', 1, 'all'), ('leaf area with MAT (+ wet, - dry)', 'fl_leaf_area', 'mat', 1, 'all'),
         ('acuminate apex with rainfall (+)', 'fl_acuminate', 'logmap', 1, 'woody'), ('compound with MAT (+), curated', 'cu_compound', 'mat', 1, 'woody'), ('compound with dryness (+), curated', 'cu_compound', 'dry', 1, 'woody'),
         ('compound with MAT (+), flora', 'fl_compound2', 'mat', 1, 'woody'), ('hairy with dryness (+)', 'fl_hairy', 'dry', 1, 'all'), ('leathery with dryness (+)', 'fl_coriaceous', 'dry', 1, 'woody'),
         ('untoothed with MAT, photograph head, no flora value', 'ph_hard', 'mat', 1, 'woody')]
def coef(d, y, x, fe):
    other = 'logmap' if x == 'mat' else 'mat'; cols = [y, x, other]; d = d[cols + ['family', 'cell']].dropna()
    if len(d) < 200: return None
    d, Z = within(d, cols, fe); gid = FAMS.get_indexer(d.family); nf = len(FAMS); S = np.zeros((nf, 3, 3))
    for i in range(3):
        for j in range(i, 3): S[:, i, j] = S[:, j, i] = np.bincount(gid, weights=Z[:, i] * Z[:, j], minlength=nf)
    sol = lambda w: (lambda T: (np.linalg.pinv(T[1:, 1:], hermitian=True) @ T[1:, 0])[0])(np.tensordot(w, S, 1))
    b = np.array([sol(w) for w in WS]); e = sol(np.ones(nf)); se = np.nanstd(b)
    return e, np.nanpercentile(b, 2.5), np.nanpercentile(b, 97.5), e / se, len(d), d.family.nunique()
rows = []
from scipy.stats import norm
for name, y, x, sign, who in RULES:
    base = M if who == 'all' else M[M.woody == 1]
    if y == 'ph_hard': base = base[base.fl_untoothed.isna()]
    subs = [('world', base)] + [(g, base[base.group == g]) for g in ('Africa', 'Asia-Temperate', 'Asia-Tropical', 'Australasia', 'Europe', 'Northern America', 'Southern America')]
    if 'leaf area with MAT' in name: subs += [('wet ranges (> 1,500 mm)', base[base.logmap > np.log10(1500)]), ('dry ranges (< 600 mm)', base[base.logmap < np.log10(600)])]
    for g, d in subs:
        r = coef(d, y, x, 'cell')
        if r is None: rows.append(dict(rule=name, region=g, n=len(d[[y, x]].dropna()), note='fewer than 200 species')); continue
        rows.append(dict(rule=name, region=g, n=r[4], families=r[5], coef=r[0], lo=r[1], hi=r[2], z=r[3], p=2 * norm.sf(abs(r[3]))))
H7 = pd.DataFrame(rows); m = H7.p.notna() & (H7.region != 'world') & ~H7.region.str.contains('ranges') & ~H7.rule.str.contains('photograph')
p = H7.p[m].sort_values(); holm = (p * (len(p) - np.arange(len(p)))).cummax().clip(upper=1); H7.loc[holm.index, 'p_holm'] = holm
H7.to_csv('out/H7_rules_by_region.tsv', sep='\t', index=False, float_format='%.5g'); print(H7.round(4).to_string())
