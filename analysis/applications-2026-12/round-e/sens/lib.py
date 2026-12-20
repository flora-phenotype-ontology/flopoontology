"""Shared helpers: load units, fixed-effects fit with species-clustered errors, region masks, placebo."""
import numpy as np, pandas as pd, statsmodels.api as sm
import os
BASE = ['anomP', 'yr', 'logn', 'logeff']
CL = os.environ.get('CL', 'sp')            # 'sp': errors clustered by species (as in the paper); 'by': by 6-degree block x season year (shared weather)
OUT = 'results/' if CL == 'sp' else 'results_by/'; os.makedirs(OUT, exist_ok=True)
def load(ref=False):
    g = pd.read_parquet('data/units.parquet'); s = 'ref' if ref else 'fix'
    g['anomT'] = g[f'anomT_{s}']; g['anomP'] = g[f'anomP_{s}']; g = g.dropna(subset=['anomT', 'anomP']).copy(); g = g[g.eff > 0]
    g['gid'] = pd.factorize(g.sp.astype(str) + '_' + g.cy.astype(str) + '_' + g.cx.astype(str))[0]
    g['by'] = pd.factorize((np.floor(g.lat / 6) * 1000 + np.floor(g.lon / 6)).astype(int).astype(str) + '_' + g.py.astype(str))[0]
    g['sdT'] = g.groupby('gid').anomT.transform('std'); g['dur'] = g.q90 - g.q10; g['s10_dur'] = g.s10_q90 - g.s10_q10; g['oday'] = np.where(g.lat < 0, (g.onset_day + 182.5) % 365, g.onset_day)   # season day: southern dates shifted by half a year
    return g
def regions(g):
    return {'N 30-65': (g.lat >= 30) & (g.lat < 65), 'S 23-60': g.lat <= -23, 'N 23-30': (g.lat >= 23) & (g.lat < 30), 'tropics': g.lat.abs() < 23}
def fit(z, y, xs, min_years=0, want=None):
    """Within species x cell (group-demeaned) OLS of y on xs, errors clustered by species. Returns dict of estimates for `want` terms."""
    cols = [y] + xs; z = z.dropna(subset=cols)
    if min_years: z = z[z.groupby('gid')[y].transform('count') >= min_years]
    if z.sp.nunique() < 30 or len(z) < 200: return None
    x = z[cols] - z[cols].groupby(z.gid).transform('mean'); keep = [c for c in xs if x[c].std() > 1e-9]
    grp = pd.factorize(z[CL])[0]
    if grp.max() < 5: return None                                      # too few clusters for a clustered error
    m = sm.OLS(x[y], x[keep]).fit(cov_type='cluster', cov_kwds={'groups': grp}); ci = m.conf_int(); r = dict(units=len(z), species=z.sp.nunique(), groups=z.gid.nunique())
    for t in (want or keep):
        if t in keep: r[t] = m.params[t]; r[t + '_lo'] = ci.loc[t, 0]; r[t + '_hi'] = ci.loc[t, 1]; r[t + '_se'] = m.bse[t]
    r['_model'] = m; return r
def shuffle_years(z, cols, rng):
    """Permute the climate columns jointly among the years of each species x cell."""
    z = z.copy(); o = np.lexsort((rng.random(len(z)), z.gid.values)); s = np.argsort(z.gid.values, kind='stable'); z.iloc[s, [z.columns.get_loc(c) for c in cols]] = z.iloc[o][cols].values; return z
def row(tag, r, term, **kw):
    if r is None: return dict(test=tag, term=term, est=np.nan, **kw)
    return dict(test=tag, term=term, est=r.get(term, np.nan), lo=r.get(term + '_lo', np.nan), hi=r.get(term + '_hi', np.nan), species=r['species'], units=r['units'], **kw)
