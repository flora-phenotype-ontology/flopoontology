"""Helpers: units with traits, fixed-effects fit with two-way clustered errors (6-degree block x season year, and species), optional group-specific temperature slopes absorbed."""
import numpy as np, pandas as pd
S = '/mnt/data1/leechuck/paper-e/sens/'
BASE = ['anomP', 'yr', 'logn', 'logeff']
def load():
    g = pd.read_parquet(S + 'data/units.parquet'); g['anomT'] = g['anomT_fix']; g['anomP'] = g['anomP_fix']; g = g.dropna(subset=['anomT', 'anomP']).copy(); g = g[g.eff > 0]
    g['gid'] = pd.factorize(g.sp.astype(str) + '_' + g.cy.astype(str) + '_' + g.cx.astype(str))[0]
    g['by'] = pd.factorize((np.floor(g.lat / 6) * 1000 + np.floor(g.lon / 6)).astype(int).astype(str) + '_' + g.py.astype(str))[0]
    g = g[g.conc >= .5].copy(); g['cday'] = np.where(g.lat < 0, (g.cen + 182.5) % 365, g.cen)
    g['sdT'] = g.groupby(['cy', 'cx', 't0']).anomT.transform('first').groupby(g.gid).transform('std')
    t = pd.read_csv('/mnt/data1/leechuck/paper-f/traitsens/data/traits.tsv', sep='\t', low_memory=False)
    g = g.merge(t, on='sp', how='left')
    g['region'] = np.where((g.lat >= 30) & (g.lat < 65), np.where(g.lon < -30, 'NAm', np.where(g.lon < 60, 'Eur', 'EAs')), np.where(g.lat <= -23, 'S', np.where(g.lat >= 23, 'N23-30', 'tropics')))
    return g
def controls(z, level=2):
    """Adds the T x control columns of the ladder; returns their names. level 1: flowering date, woody, annual. level 2: + cell climate."""
    z = z; cols = []
    b = pd.cut(z.cday, [0, 120, 150, 180, 210, 366], right=False, labels=False)
    for k in (0, 1, 3, 4): z[f'Tx_d{k}'] = z.anomT * (b == k); cols.append(f'Tx_d{k}')
    for v in ('woody', 'annual'):
        z[f'Tx_{v}'] = z.anomT * (z[v] == 1); z[f'Tx_{v}_na'] = z.anomT * z[v].isna(); cols += [f'Tx_{v}', f'Tx_{v}_na']
    if level >= 2:
        for v in ('Tpre', 'sdT'): z[f'Tx_{v}'] = z.anomT * ((z[v] - z[v].mean()) / z[v].std()).fillna(0); cols.append(f'Tx_{v}')
    return cols
def _meat(X, u, grp):
    s = pd.DataFrame(X * u[:, None]).groupby(grp).sum().values; return s.T @ s, len(s)
def fit(z, y, xs, absorb=None, T='anomT', want=None):
    """Within species x cell OLS. absorb: column name; a separate slope of T for every level of it is projected out (T itself then drops out).
    Returns dict term -> (est, se two-way, lo, hi, se_by, se_sp) plus counts."""
    cols = [y] + xs; z = z.dropna(subset=cols + ([absorb] if absorb else []))
    if z.sp.nunique() < 30 or len(z) < 200: return None
    x = z[cols].astype(float) - z[cols].astype(float).groupby(z.gid).transform('mean')
    if absorb:
        a = x[T].values; k = z[absorb].values; sxx = pd.Series(a * a).groupby(k).transform('sum').values
        for c in cols:
            if c != T: b = pd.Series(a * x[c].values).groupby(k).transform('sum').values / np.where(sxx > 0, sxx, 1); x[c] = x[c].values - b * a
        xs = [c for c in xs if c != T]
    keep = [c for c in xs if x[c].std() > 1e-9]; X = x[keep].values; Y = x[y].values
    XtXi = np.linalg.pinv(X.T @ X); beta = XtXi @ (X.T @ Y); u = Y - X @ beta
    by = z.by.values; sp = z.sp.values; both = pd.factorize(pd.Series(by).astype(str) + '_' + pd.Series(sp).astype(str))[0]
    Mb, nb = _meat(X, u, by); Ms, ns = _meat(X, u, sp); Mi, ni = _meat(X, u, both)
    Vb = XtXi @ Mb @ XtXi * nb / (nb - 1); Vs = XtXi @ Ms @ XtXi * ns / (ns - 1); Vi = XtXi @ Mi @ XtXi * ni / (ni - 1); V = Vb + Vs - Vi
    d = np.diag(V).copy(); d = np.where(d > 0, d, np.maximum(np.diag(Vb), np.diag(Vs)))            # guard: two-way variance can be non-positive in small samples
    r = dict(units=len(z), species=z.sp.nunique(), blocks=nb, _beta=dict(zip(keep, beta)))
    for i, c in enumerate(keep):
        if want is None or c in want: se = d[i] ** .5; r[c] = dict(est=beta[i], se=se, lo=beta[i] - 1.96 * se, hi=beta[i] + 1.96 * se, se_by=Vb[i, i] ** .5, se_sp=Vs[i, i] ** .5)
    return r
def shuffle_years(z, cols, rng):
    z = z.copy(); o = np.lexsort((rng.random(len(z)), z.gid.values)); s = np.argsort(z.gid.values, kind='stable'); z.iloc[s, [z.columns.get_loc(c) for c in cols]] = z.iloc[o][cols].values; return z
def out(tag, r, term, **kw):
    if r is None or term not in r: return dict(test=tag, term=term, est=np.nan, **kw)
    e = r[term]; return dict(test=tag, term=term, est=e['est'], lo=e['lo'], hi=e['hi'], se=e['se'], se_by=e['se_by'], se_sp=e['se_sp'], p=2 * (1 - __import__('scipy.stats').stats.norm.cdf(abs(e['est'] / e['se']))), species=r['species'], units=r['units'], **kw)
