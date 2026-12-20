"""Helpers: unit tables with climate and growth form; fixed-effects OLS with clustered errors; circular tools."""
import numpy as np, pandas as pd, statsmodels.api as sm
def wrap(d, period=12.0): return ((np.asarray(d) + period / 2) % period) - period / 2
def units(kind):
    """kind 'share' (pre-registered) or 'rate' (post hoc). Returns species x cell units with common column names ex (excess seasonality), ph (phase, months)."""
    S = pd.read_parquet('data/species.parquet')[['sp', 'taxon', 'family', 'genus', 'woody', 'woody_src', 'ph_woody', 'annual', 'tree']]; C = pd.read_parquet('data/clim_cells.parquet')
    U = pd.read_parquet('data/season.parquet' if kind == 'share' else 'data/rate.parquet')
    U = U.rename(columns={'excess': 'ex', 'phase': 'ph', 'pperm': 'pp'} if kind == 'share' else {'rexcess': 'ex', 'rphase': 'ph', 'rp': 'pp'})
    U = U.merge(S, on='sp', how='left').merge(C, on=['cy', 'cx'], how='left').dropna(subset=['annP'])
    U['lat'] = U.cy * 2 + 1.0; U['lon'] = U.cx * 2 + 1.0; U['alat'] = U.lat.abs(); U['block'] = (np.floor(U.lat / 6) * 1000 + np.floor(U.lon / 6)).astype(int)
    U['reg'] = np.where(U.lon < -30, 'Americas', np.where(U.lon < 60, 'Africa', 'AsiaAus')); U['logn'] = np.log(U.nA); U['hemi'] = np.where(U.lat > 0, 1, -1)
    return U
def fe_ols(z, y, xs, fe, cl, w=None):
    """OLS of y on xs within groups fe (demeaned), errors clustered by cl. Returns dict."""
    z = z.dropna(subset=[y] + xs + ([fe] if fe else [])).copy()
    if fe:
        z = z[z.groupby(fe)[y].transform('size') >= 2]
        if w is None: x = z[[y] + xs] - z.groupby(fe)[[y] + xs].transform('mean')
        else:
            ww = z[w]; sw = ww.groupby(z[fe]).transform('sum'); x = z[[y] + xs].copy()
            for c in [y] + xs: x[c] = z[c] - (z[c] * ww).groupby(z[fe]).transform('sum') / sw
        X = x[xs]
    else: x = z; X = sm.add_constant(z[xs])
    grp = pd.factorize(z[cl])[0]
    m = (sm.WLS(x[y], X, weights=z[w]) if w else sm.OLS(x[y], X)).fit(cov_type='cluster', cov_kwds={'groups': grp}); ci = m.conf_int()
    r = dict(n=len(z), species=z.sp.nunique(), clusters=int(grp.max() + 1), groups=z[fe].nunique() if fe else 0)
    for t in xs: r[t] = m.params[t]; r[t + '_lo'] = ci.loc[t, 0]; r[t + '_hi'] = ci.loc[t, 1]; r[t + '_p'] = m.pvalues[t]
    return r
def rows(tag, r, terms, **kw):
    return [dict(test=tag, term=t, est=r[t], lo=r[t + '_lo'], hi=r[t + '_hi'], p=r[t + '_p'], n=r['n'], species=r['species'], clusters=r['clusters'], **kw) for t in terms]
def cmean(d, w=None, period=12.0):
    a = np.asarray(d) * 2 * np.pi / period; w = np.ones(len(a)) if w is None else np.asarray(w)
    s = (w * np.sin(a)).sum(); c = (w * np.cos(a)).sum(); return (np.arctan2(s, c) * period / (2 * np.pi)), np.hypot(s, c) / w.sum()
