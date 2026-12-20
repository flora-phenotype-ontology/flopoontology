"""Year-to-year unit table and weighted fixed-effects fit (same code as in 07_h345.py)."""
import numpy as np, pandas as pd, statsmodels.api as sm
rng = np.random.default_rng(11)
G = pd.read_parquet('data/ym.parquet'); S = pd.read_parquet('data/species.parquet')[['sp', 'family', 'woody', 'ph_woody']]; G = G.merge(S, on='sp', how='left')
se = pd.read_parquet('data/season.parquet')[['sp', 'cy', 'cx', 'excess']]; G = G.merge(se, on=['sp', 'cy', 'cx'], how='left')
G['alat'] = G.lat.abs(); G['yr'] = G.year - 2020.0
G['TxS'] = G.aT * G.slope; G['PxS'] = G.lP * G.slope; G['TmnxS'] = G.aTmn * G.slope
def demean(z, cols, fes, w, iters=30):
    x = z[cols].astype('float64').copy(); ww = z[w].values.astype('float64')
    for it in range(iters if len(fes) > 1 else 1):
        for fe in fes:
            k = z[fe].values; sw = np.bincount(k, ww)
            for c in cols: v = x[c].values; x[c] = v - (np.bincount(k, ww * v) / sw)[k]
    return x
def fit(z, y, xs, fes=('gid', 'ry'), cl='by', w='A'):
    z = z.dropna(subset=[y] + xs).copy()
    for fe in fes: z[fe] = pd.factorize(z[fe])[0]
    z = z[z.groupby('gid')[y].transform('size') >= 2]
    for fe in fes: z[fe] = pd.factorize(z[fe])[0]
    if z.sp.nunique() < 20 or len(z) < 300: return None
    x = demean(z, [y] + xs, list(fes), w); keep = [c for c in xs if x[c].std() > 1e-10]; grp = pd.factorize(z[cl])[0]
    if grp.max() < 8: return None
    m = sm.WLS(x[y], x[keep], weights=z[w]).fit(cov_type='cluster', cov_kwds={'groups': grp}); ci = m.conf_int()
    r = dict(n=len(z), species=z.sp.nunique(), clusters=int(grp.max() + 1), blocks=z.block.nunique(), obs=int(z.A.sum()))
    for t in keep: r[t] = m.params[t]; r[t + '_lo'] = ci.loc[t, 0]; r[t + '_hi'] = ci.loc[t, 1]; r[t + '_p'] = m.pvalues[t]
    return r
def rows(out, tag, r, terms, scale=None, **kw):
    if r is None: out.append(dict(test=tag, term='(too few)', **kw)); return
    for t in terms:
        if t not in r: continue
        s = (scale or {}).get(t, 1.0); a, b, c = r[t] * s, r[t + '_lo'] * s, r[t + '_hi'] * s
        out.append(dict(test=tag, term=t, est=a, lo=min(b, c), hi=max(b, c), p=r[t + '_p'], units=r['n'], species=r['species'], clusters=r['clusters'], blocks=r['blocks'], obs=r['obs'], **kw))
def shuffle(z, cols):
    z = z.copy(); o = np.lexsort((rng.random(len(z)), z.gid.values)); s = np.argsort(z.gid.values, kind='stable'); z.iloc[s, [z.columns.get_loc(c) for c in cols]] = z.iloc[o][cols].values; return z
