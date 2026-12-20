"""Shared functions: phase units (species x 2-degree cell x season year), CRU anomalies, fixed-effect fits."""
import numpy as np, pandas as pd, netCDF4 as nc, statsmodels.api as sm, os
K = ['sp', 'cy', 'cx']; CL = os.path.expanduser('~/tmp/paper-d/florawindow/climate/cru_ts4.10.1901.2025.%s.dat.nc')
def gq(gid, v, qs):
    """quantiles of v per group id (linear interpolation, as numpy.quantile); returns group ids, n, array [groups, len(qs)]"""
    o = np.lexsort((v, gid)); g = gid[o]; x = v[o].astype('float64'); st = np.flatnonzero(np.r_[True, g[1:] != g[:-1]]); n = np.diff(np.r_[st, len(g)]); out = np.empty((len(st), len(qs)))
    for j, q in enumerate(qs):
        p = q * (n - 1); lo = np.floor(p).astype(np.int64); hi = np.minimum(lo + 1, n - 1); out[:, j] = x[st + lo] + (p - lo) * (x[st + hi] - x[st + lo])
    return g[st], n, out
def centres(d, minc=50):
    ang = d.doy.values * 2 * np.pi / 365; t = d[K].assign(s=np.sin(ang), c=np.cos(ang)); m = t.groupby(K).agg(s=('s', 'mean'), c=('c', 'mean'), nn=('s', 'size')).reset_index(); m = m[m.nn >= minc]
    m['cen'] = (np.arctan2(m.s, m.c) * 365 / (2 * np.pi)) % 365; m['conc'] = np.hypot(m.s, m.c); return m[K + ['cen', 'conc', 'nn']]
def units(d, qs=(.1, .5, .9), names=('q10', 'med', 'q90'), minc=50, minn=10, miny=5, cen=None):
    """d: positive observations (sp, year, doy, cy, cx). Season centred on the circular mean day of the species in the cell."""
    m = centres(d, minc) if cen is None else cen; d = d[K + ['year', 'doy']].merge(m[K + ['cen', 'conc']], on=K); diff = d.doy.values - d.cen.values
    rel = ((diff + 182) % 365) - 182; py = d.year.values + (diff > 182) * 1 - (diff < -182) * 1
    key = (d.sp.values.astype(np.int64) << 22) | ((d.cy.values.astype(np.int64) + 64) << 15) | ((d.cx.values.astype(np.int64) + 128) << 6) | (py.astype(np.int64) - 2000)
    gi, n, q = gq(key, rel, qs); g = pd.DataFrame({'sp': (gi >> 22).astype('int32'), 'cy': (((gi >> 15) & 127) - 64).astype('int16'), 'cx': (((gi >> 6) & 511) - 128).astype('int16'), 'py': ((gi & 63) + 2000).astype('int16'), 'n': n})
    for j, nm in enumerate(names): g[nm] = q[:, j]
    g = g.merge(m[K + ['cen', 'conc']], on=K); g = g[g.n >= minn]; return g[g.groupby(K).py.transform('count') >= miny].reset_index(drop=True)
class Clim:
    def __init__(s, y0=1990, pre=True):
        """CRU TS 4.10 monthly grids averaged to 2-degree cells, months counted from January of y0; anomalies against 1991-2020"""
        s.y0 = y0
        def grid(var):                                             # read year by year: memory stays small
            ds = nc.Dataset(CL % var); v = ds[var]; out = []
            for y in range(y0, 2026):
                a = np.ma.filled(v[(y - 1901) * 12:(y - 1900) * 12].astype('float32'), np.nan); out.append(np.nanmean(a.reshape(12, 90, 4, 180, 4), axis=(2, 4)))
            return np.concatenate(out).astype('float32')
        import warnings; warnings.simplefilter('ignore'); here = os.path.dirname(os.path.abspath(__file__)); tag = '' if y0 == 1990 else f'_{y0}'
        for var in ('tmp', 'pre') if pre else ('tmp',):            # cache of the 2-degree grids
            if not os.path.exists(f'{here}/cru2_{var}{tag}.npy'): np.save(f'{here}/cru2_{var}{tag}.npy', grid(var))
        s.T = np.load(f'{here}/cru2_tmp{tag}.npy'); s.P = np.load(f'{here}/cru2_pre{tag}.npy') if pre else np.zeros_like(s.T); c0 = (1991 - y0) * 12
        s.ct = np.nanmean(s.T[c0:c0 + 360].reshape(30, 12, 90, 180), 0); s.cp = np.nanmean(s.P[c0:c0 + 360].reshape(30, 12, 90, 180), 0)
    def win(s, g, day, nm=3, lag=0, mod=False):
        """mean temperature anomaly and log rain ratio over nm months ending lag months before the month of 'day' (day of year counted from 1 Jan of the season year; may be < 0 or > 365).
        mod=True reproduces the earlier scripts (day taken modulo 365 within the season year)."""
        i = (g.cy.values + 45).clip(0, 89); j = (g.cx.values + 90).clip(0, 179); day = np.asarray(day, float)
        end = np.floor((day % 365 if mod else day) / 30.4375).astype(int); end = end.clip(0, 11) if mod else end
        at = np.zeros(len(g)); pw = np.zeros(len(g)); pc = np.zeros(len(g)); ok = np.ones(len(g), bool)
        for k in range(nm):
            mo = end - lag - k; yy = g.py.values + np.floor_divide(mo, 12); mm = np.mod(mo, 12); t = (yy - s.y0) * 12 + mm; good = (t >= 0) & (t < s.T.shape[0]); ok &= good; t = t.clip(0, s.T.shape[0] - 1)
            at += (s.T[t, i, j] - s.ct[mm, i, j]) / nm; pw += s.P[t, i, j]; pc += s.cp[mm, i, j]
        at[~ok] = np.nan; return at, np.where(ok, np.log((pw + 5) / (pc + 5)), np.nan)
    def span(s, g, day0, day1, maxm=12):
        """mean temperature anomaly over the months from the month of day0 to the month of day1 (inclusive)"""
        i = (g.cy.values + 45).clip(0, 89); j = (g.cx.values + 90).clip(0, 179); m0 = np.floor(np.asarray(day0, float) / 30.4375).astype(int); m1 = np.floor(np.asarray(day1, float) / 30.4375).astype(int)
        m1 = np.maximum(m1, m0); nm = np.minimum(m1 - m0 + 1, maxm); at = np.zeros(len(g)); ok = np.ones(len(g), bool)
        for k in range(maxm):
            use = k < nm; mo = m0 + k; yy = g.py.values + np.floor_divide(mo, 12); mm = np.mod(mo, 12); t = (yy - s.y0) * 12 + mm; good = (t >= 0) & (t < s.T.shape[0]); ok &= good | ~use; t = t.clip(0, s.T.shape[0] - 1)
            at += np.where(use, s.T[t, i, j] - s.ct[mm, i, j], 0)
        at = at / nm; at[~ok] = np.nan; return at, nm
    def annP(s, g): return s.cp.sum(0)[(g.cy.values + 45).clip(0, 89), (g.cx.values + 90).clip(0, 179)]
def effort(d):
    return d.groupby(['cy', 'cx', 'year']).size().rename('eff').reset_index()
def fit(z, y, xs, tag='', minsp=30, extra=None, fe=None):
    """OLS of y on xs with species x cell fixed effects (within transformation). Main interval (_lo, _hi): errors clustered by 6-degree block x season year
    (units of one region and year share weather and observers); for comparison (_splo, _sphi): clustered by species, as in the earlier scripts."""
    z = z.dropna(subset=[y] + xs)
    if z.sp.nunique() < minsp: return None
    gid = pd.factorize(z.sp.astype(str) + '_' + z.cy.astype(str) + '_' + z.cx.astype(str) if fe is None else z[fe])[0]; cols = [y] + xs; x = z[cols] - z[cols].groupby(gid).transform('mean')
    by = pd.factorize((np.floor(z.cy.values / 3).astype(np.int64) + 100) * 1000000 + (np.floor(z.cx.values / 3).astype(np.int64) + 100) * 10000 + z.py.values.astype(np.int64))[0]
    m0 = sm.OLS(x[y], x[xs]); m = m0.fit(cov_type='cluster', cov_kwds={'groups': by}); ci = m.conf_int(); cs = m0.fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(z.sp)[0]}).conf_int()
    r = dict(test=tag, y=y, units=len(z), species=z.sp.nunique(), clusters=int(by.max() + 1))
    for c in xs: r[c] = m.params[c]; r[c + '_lo'] = ci.loc[c, 0]; r[c + '_hi'] = ci.loc[c, 1]; r[c + '_splo'] = cs.loc[c, 0]; r[c + '_sphi'] = cs.loc[c, 1]
    if 'T_fl' in xs and 'T_after' in xs:      # one degree in every month (before flowering and after): sum of the two coefficients, with its interval
        w = np.array([1.0 * (c in ('T_fl', 'T_after')) for c in xs]); est = float(w @ m.params.values); se = float(np.sqrt(w @ m.cov_params().values @ w)); r['both'] = est; r['both_lo'] = est - 1.96 * se; r['both_hi'] = est + 1.96 * se
    if extra: r.update(extra)
    return r
def show(rows, cols=None):
    o = pd.DataFrame([r for r in rows if r]); pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40); pd.set_option('display.max_colwidth', 70); print(o[[c for c in o.columns if not c.endswith(('_splo', '_sphi'))]].round(2).to_string(index=False)); return o

def load(cols, where=None, path=None):
    """read obs_small.parquet row group by row group, keeping rows where where(frame) is true and only the columns asked for"""
    import pyarrow.parquet as pq
    pf = pq.ParquetFile(path or os.path.dirname(os.path.abspath(__file__)) + '/obs_small.parquet'); out = []; need = sorted(set(cols) | set(getattr(where, 'cols', [])))
    for k in range(pf.metadata.num_row_groups):
        d = pf.read_row_group(k, columns=need).to_pandas(); out.append((d[where(d)] if where else d)[cols])
    return pd.concat(out, ignore_index=True)
def W(cols, f):
    f.cols = cols; return f
def ground_block(u, C, rows, t, yc=2017, strata=True):
    """ground observations, units = species x site x year with first flower (fl) and first fruit (fr), fixed effect 'fe' = species x site"""
    u = u.copy(); u['py'] = u.py.astype(int); g = u.groupby('fe'); mfl = g.fl.transform('mean'); mfr = g.fr.transform('mean'); u['T_fl'], _ = C.win(u, mfl); u['T_fr'], _ = C.win(u, mfr); u['T_int'], _ = C.span(u, mfl, mfr); u['T_after'], _ = C.span(u, mfl + 30.4375, np.maximum(mfr, mfl + 30.4375))
    u['gap'] = u.fr - u.fl; u['yr'] = u.py - yc; u['dec'] = (u.py - yc) / 10; u['mgap'] = g.gap.transform('mean'); u['mfl'] = mfl; ex = dict(mean_gap=u.gap.mean(), median_gap=u.gap.median()); R = lambda *a, **k: rows.append(fit(*a, fe='fe', **k))
    R(u, 'fl', ['T_fl', 'yr'], t + 'first flower ~ T before flowering', extra=ex); R(u, 'fr', ['T_fl', 'yr'], t + 'first fruit ~ T before flowering'); R(u, 'fr', ['T_fr', 'yr'], t + 'first fruit ~ T before fruiting')
    R(u, 'fr', ['T_fl', 'T_after', 'yr'], t + 'first fruit ~ T before flowering + T after flowering month'); R(u, 'fl', ['T_fl', 'T_after', 'yr'], t + 'first flower ~ T before flowering + T after flowering month (placebo for T after)'); R(u, 'gap', ['T_fl', 'yr'], t + 'interval ~ T before flowering'); R(u, 'gap', ['T_fl', 'T_after', 'yr'], t + 'interval ~ T before flowering + T after flowering month')
    R(u, 'gap', ['T_int', 'yr'], t + 'interval ~ T during interval'); R(u, 'gap', ['fl', 'T_after', 'yr'], t + 'interval ~ flowering date + T after flowering month'); R(u, 'fr', ['fl', 'yr'], t + 'first fruit ~ first flower (days per day)')
    R(u, 'fl', ['dec'], t + 'first flower ~ year (days per decade)'); R(u, 'fr', ['dec'], t + 'first fruit ~ year (days per decade)'); R(u, 'gap', ['dec'], t + 'interval ~ year (days per decade)')
    if strata:
        for lab, b in [('interval under 45 d', u.mgap < 45), ('interval 45 d or more', u.mgap >= 45), ('flowering before 1 June', u.mfl < 152), ('flowering from 1 June', u.mfl >= 152)]:
            R(u[b], 'fl', ['T_fl', 'yr'], t + lab + ': first flower ~ T before flowering'); R(u[b], 'fr', ['T_fl', 'yr'], t + lab + ': first fruit ~ T before flowering'); R(u[b], 'gap', ['T_fl', 'yr'], t + lab + ': interval ~ T before flowering')
    return u
