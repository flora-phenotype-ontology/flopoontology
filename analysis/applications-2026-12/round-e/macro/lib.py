import numpy as np, pandas as pd
SIZES = ['height', 'leaf_area', 'leaf_length', 'seed_length', 'fruit_length', 'flower_diameter']
CATS = ['woody', 'annual', 'spiny', 'fleshy', 'compound']
LFCLASS = [('annual', 'annual'), ('epiph', 'epiphyte'), ('tree', 'tree'), ('liana|climb|scrambl', 'climber'), ('subshrub', 'subshrub'), ('shrub|bamboo', 'shrub'),
           ('geophyte', 'geophyte'), ('perennial|biennial|helophyte|hydro', 'perennial herb')]
def load():
    M = pd.read_parquet('data/master.parquet')
    lf = M.lifeform_description.fillna('').str.lower(); cl = pd.Series('unknown', index=M.index)
    done = lf == ''
    for pat, name in LFCLASS:
        m = ~done & lf.str.contains(pat); cl[m] = name; done |= m
    cl[~done] = 'other'; M['lfclass'] = cl
    M['band'] = pd.cut(M.abslat, [0, 10, 20, 30, 40, 50, 90], labels=['0-10', '10-20', '20-30', '30-40', '40-50', '50+'], include_lowest=True).astype(str)
    M['all'] = 'all'
    for p in ('ph', 'd3'): M[p + '_leaf_area'] = M[p + '_leaf_length'] + M[p + '_leaf_width'] - 0.1549   # photo table has no leaf area: 0.7 x length x width
    return M
def layers(M, t, which):
    """value per species for trait t in a named set"""
    cu = M['cu_' + t] if 'cu_' + t in M else pd.Series(np.nan, index=M.index)
    fl = M['fl_' + t]; pl = M['pl_' + t]; ph = M['ph_' + t]; d3 = M['d3_' + t]
    if which == 'A': return cu
    if which == 'F': return fl
    if which == 'B': return cu.fillna(fl)
    if which == 'C': return cu.fillna(fl).fillna(pl).fillna(ph)
    if which == 'Cd3': return cu.fillna(fl).fillna(d3)
    if which == 'Fx': return fl.where(cu.isna())
    if which == 'P': return pl.fillna(ph).where(cu.isna() & fl.isna())
    if which == 'FP': return fl.fillna(pl).fillna(ph)          # no curated values at all
    raise KeyError(which)
LEVELS = [['region', 'family', 'rangeclass'], ['continent', 'family', 'rangeclass'], ['continent', 'family'], ['continent', 'rangeclass'], ['continent'], ['all']]
LEVELS_LF = [['region', 'lfclass', 'family', 'rangeclass'], ['region', 'lfclass', 'rangeclass'], ['continent', 'lfclass', 'rangeclass'], ['continent', 'lfclass'], ['continent'], ['all']]
_codes = {}
def cellcodes(U, lev):
    k = (id(U), tuple(lev))
    if k not in _codes:
        s = U[lev[0]].astype(str)
        for c in lev[1:]: s = s + '|' + U[c].astype(str)
        _codes[k] = pd.factorize(s)[0]
    return _codes[k]
def weights(U, sample, levels=LEVELS, minn=2, cap=None):
    """Post-stratification weights that make the sampled species (boolean array over U) represent all species of U.
    Each species of U is assigned to the finest cell (levels in order) that holds >= minn sampled species; a sampled species
    gets, summed over levels, (species of U assigned to its cell at that level) / (sampled species in the cell)."""
    sample = np.asarray(sample); w = np.zeros(len(U)); assigned = np.zeros(len(U), bool); share = []
    for lev in levels:
        c = cellcodes(U, lev); ns = np.bincount(c[sample], minlength=c.max() + 1)
        ok = ~assigned & (ns[c] >= minn)
        if cap is not None and lev != levels[-1]:
            N = np.bincount(c[~assigned], minlength=c.max() + 1); ok &= (N[c] / np.maximum(ns[c], 1) <= cap)
        Na = np.bincount(c[ok], minlength=c.max() + 1)
        w[sample] += Na[c[sample]] / np.maximum(ns[c[sample]], 1)
        assigned |= ok; share.append(ok.mean())
    return w, share
def suff(d, xcols, ycol, group, allg, fe=False, wcol=None):
    d = d[list(dict.fromkeys(xcols + [ycol, group, 'genus'] + ([wcol] if wcol else [])))].dropna(subset=xcols + [ycol])
    if fe: d = d[d.groupby('genus')[ycol].transform('size') >= 2]
    X = d[xcols].astype(float).values; y = d[ycol].astype(float).values
    w = d[wcol].values if wcol else np.ones(len(d))
    if fe:
        gm = d.groupby('genus'); X = X - gm[xcols].transform('mean').values; y = y - gm[ycol].transform('mean').values
    else: X = np.column_stack([np.ones(len(d)), X])
    k = X.shape[1]; gid = allg.get_indexer(d[group]); ng = len(allg)
    XX = np.zeros((ng, k, k)); Xy = np.zeros((ng, k))
    for j in range(k):
        Xy[:, j] = np.bincount(gid, weights=w * X[:, j] * y, minlength=ng)
        for l in range(j, k): XX[:, j, l] = XX[:, l, j] = np.bincount(gid, weights=w * X[:, j] * X[:, l], minlength=ng)
    ess = w.sum() ** 2 / (w ** 2).sum() if len(d) else 0
    return XX, Xy, (0 if fe else 1), len(d), len(set(gid)), ess
def fitsets(specs, xcols, allg, WS, group='genus'):
    """specs: name -> (df, ycol, fe, wcol). returns name -> dict(est (k coefs), boots (B,k), n, ng, ess)"""
    out = {}
    for name, (d, ycol, fe, wcol) in specs.items():
        XX, Xy, j0, n, ng, ess = suff(d, xcols, ycol, group, allg, fe, wcol)
        sol = lambda w: (np.linalg.pinv(np.tensordot(w, XX, 1), hermitian=True) @ np.tensordot(w, Xy, 1))[j0:]
        if n < 50: out[name] = dict(est=np.full(len(xcols), np.nan), boots=np.full((len(WS), len(xcols)), np.nan), n=n, ng=ng, ess=ess); continue
        out[name] = dict(est=sol(np.ones(len(allg))), boots=np.array([sol(w) for w in WS]), n=n, ng=ng, ess=ess)
    return out
