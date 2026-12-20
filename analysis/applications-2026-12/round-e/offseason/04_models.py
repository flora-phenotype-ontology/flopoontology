"""Step 4. Does the flowering share of photographs taken after the main season rise with the temperature of that period?
Unit: species x 2-degree cell x season-year; k = photographs with flower score >= threshold, n = all photographs of the species, both in the
late half of the off-season. Conditional Poisson (k with exposure n, species x cell fixed effects; exp(b) = ratio of the share per degree C)
and weighted linear probability model (share points per degree C); standard errors clustered by species. Writes results/models.tsv and data/U_<v>.parquet."""
import os, sys, numpy as np, pandas as pd, pyarrow.parquet as pq, lib
rng = np.random.default_rng(7); rows = []
if not os.path.exists('data/effort.parquet'):
    pf = pq.ParquetFile(os.path.expanduser('~/tmp/paper-d/flowering/data/obs.parquet')); e = []
    for k in range(pf.metadata.num_row_groups):
        d = pf.read_row_group(k, columns=['year', 'doy', 'lat', 'lon']).to_pandas(); d['cy'] = np.floor(d.lat / 2).astype('int16'); d['cx'] = np.floor(d.lon / 2).astype('int16'); d['mo'] = np.minimum((d.doy - 1) // 30.4375, 11).astype('int8')
        e.append(d.groupby(['cy', 'cx', 'year', 'mo']).size().rename('eff').reset_index())
    pd.concat(e).groupby(['cy', 'cx', 'year', 'mo']).eff.sum().reset_index().to_parquet('data/effort.parquet', index=False)
E = pd.read_parquet('data/effort.parquet'); Ey = E.groupby(['cy', 'cx', 'year']).eff.sum().reset_index()
M = pd.read_parquet('data/pairmeta.parquet')[['pair', 'taxon', 'family', 'growth', 'annual', 'status', 'lat']]

def prep(v, minn=5, minyears=5):
    u = pd.read_parquet(f'data/units_{v}.parquet'); u = u[u.L <= 180].copy(); u['M'] = 365 - u.L; u['e0'] = u.s + u.L                # e0: first day after the season (0-based, counted from 1 Jan of py)
    u['half'] = u.M / 2
    u['T'], u['Tclim'] = lib.anomaly(u.cy, u.cx, u.py, u.e0, u.half)                                                               # late half of the off-season
    u['T3'], _ = lib.anomaly(u.cy, u.cx, u.py, u.e0, 91)                                                                           # first 3 months after the season end
    u['Tlead'], _ = lib.anomaly(u.cy, u.cx, u.py + 1, u.e0, u.half); u['Tlag'], _ = lib.anomaly(u.cy, u.cx, u.py - 1, u.e0, u.half)
    u['Tin'], _ = lib.anomaly(u.cy, u.cx, u.py, u.s, u.L)                                                                         # the main season itself
    u['Tspr'], _ = lib.anomaly(u.cy, u.cx, u.py, u.s - 91, 91)                                                                    # 3 months before the season start
    u['Tspr_next'], _ = lib.anomaly(u.cy, u.cx, u.py + 1, u.s - 91, 91)
    u['R'], _ = lib.anomaly(u.cy, u.cx, u.py, u.e0, u.half, var='pre', log=True)
    u['complete'] = (u.py >= 2008) & ((u.py + (u.e0 + u.half > 365)) <= 2025)
    u = u.merge(Ey.rename(columns={'year': 'py'}), on=['cy', 'cx', 'py'], how='left'); u['logeff'] = np.log(u.eff.fillna(1)); u['yr'] = u.py - 2016.5
    u = u.merge(M, on='pair', how='left'); u['latc'] = u.cy * 2 + 1
    u['zone'] = np.where(u.latc >= 30, 'N 30-65', np.where(u.latc > 0, 'N 23-30', 'S 23-60'))
    cen = (u.s + u.L / 2 + np.where(u.latc < 0, 182, 0)) % 365; u['cen_n'] = cen                                                   # season centre as a northern day of year
    u['seas'] = np.where((cen >= 32) & (cen < 152), 'spring (centre Feb-May)', np.where((cen >= 152) & (cen < 244), 'summer (Jun-Aug)', np.where((cen >= 244) & (cen < 335), 'autumn (Sep-Nov)', 'winter (Dec-Jan)')))
    return u

def sel(u, ncol='n_late', minn=5, minyears=5, extra=None):
    z = u[u.complete & (u[ncol] >= minn) & u['T'].notna()]
    if extra is not None: z = z[extra(z)]
    return z[z.groupby('pair').py.transform('count') >= minyears]

def fit(z, tag, kcol='k_late', ncol='n_late', xs=('T',), variant='', store=True):
    if z.sp.nunique() < 20 or len(z) < 200: return None
    X = z[list(xs)].values.astype(float); out = dict(variant=variant, test=tag, outcome=kcol, covariates='+'.join(xs), units=len(z), pairs=z.pair.nunique(), species=z.sp.nunique(), photos=int(z[ncol].sum()), share=z[kcol].sum() / z[ncol].sum())
    try:
        b, se, nu, ng = lib.cpois(z[kcol].values, z[ncol].values, X, z.pair.values, lib.clus(z))
        out.update(ratio_per_C=np.exp(b[0]), ratio_lo=np.exp(b[0] - 1.96 * se[0]), ratio_hi=np.exp(b[0] + 1.96 * se[0]), z=b[0] / se[0])
        for j, x in enumerate(xs[1:], 1): out[f'b_{x}'] = b[j]; out[f'se_{x}'] = se[j]
    except Exception as ex: out['err'] = str(ex)[:60]
    b2, se2 = lib.lpm(z[kcol].values, z[ncol].values, X, z.pair.values, lib.clus(z))
    out.update(points_per_C=100 * b2[0], points_lo=100 * (b2[0] - 1.96 * se2[0]), points_hi=100 * (b2[0] + 1.96 * se2[0]))
    for j, x in enumerate(xs[1:], 1): out[f'lpm_{x}'] = 100 * b2[j]; out[f'lpmse_{x}'] = 100 * se2[j]
    if store: rows.append(out)
    return out

FULL = ('T', 'yr', 'logeff', 'R', 'Tspr')
for v in ['v50q90', 'v50q80', 'v90q90']:
    u = prep(v); u.to_parquet(f'data/U_{v}.parquet', index=False); z = sel(u)
    print(v, 'units', len(z), 'pairs', z.pair.nunique(), 'species', z.sp.nunique(), 'sd of T within pair', (z['T'] - z.groupby('pair')['T'].transform('mean')).std().round(2), flush=True)
    for xs in [('T',), ('T', 'yr'), FULL]: fit(z, 'all zones', xs=xs, variant=v)
    for zn in ['N 30-65', 'N 23-30', 'S 23-60']:
        for xs in [('T',), ('T', 'yr'), FULL]: fit(z[z.zone == zn], zn, xs=xs, variant=v)
    if v != 'v50q90': continue
    N = z[z.zone == 'N 30-65']; S = z[z.zone == 'S 23-60']
    # --- trend with and without temperature
    for zn, zz in [('all zones', z), ('N 30-65', N), ('S 23-60', S)]:
        fit(zz, 'trend per year, no temperature: ' + zn, xs=('yr',), variant=v); fit(zz, 'trend per year, with temperature: ' + zn, xs=('yr', 'T'), variant=v); fit(zz, 'trend per year, with temperature and effort: ' + zn, xs=('yr', 'T', 'logeff'), variant=v)
    # --- thresholds with the same season and units
    for kc in ['k30_late', 'k50_late', 'k70_late', 'k90_late']: fit(z, 'threshold, same units', kcol=kc, xs=('T', 'yr'), variant=v)
    # --- alternative temperature windows, lead and lag
    fit(z, 'first 3 months after season end', xs=('T3', 'yr'), variant=v)
    zl = z.dropna(subset=['Tlead', 'Tlag']); fit(zl, 'same period: this year, next year (lead), previous year (lag)', xs=('T', 'Tlead', 'Tlag', 'yr'), variant=v)
    fit(z.dropna(subset=['Tin']), 'late-period and main-season temperature', xs=('T', 'Tin', 'Tspr', 'yr'), variant=v)
    # --- sample size rules
    for mn in [10, 20, 50]: fit(sel(u, minn=mn), f'at least {mn} late photographs per unit', xs=('T', 'yr'), variant=v)
    # --- equal numbers: exactly 5 late photographs per unit, drawn without replacement (20 draws)
    eq = []
    for _ in range(20):
        zz = z.copy(); zz['k5'] = rng.hypergeometric(zz.k_late.values, zz.n_late.values - zz.k_late.values, 5); zz['n5'] = 5; r = fit(zz, '', kcol='k5', ncol='n5', xs=('T', 'yr'), store=False); eq.append((r['ratio_per_C'], r['ratio_lo'], r['ratio_hi'], r['points_per_C'], r['points_lo'], r['points_hi']))
    eq = np.array(eq).mean(0); rows.append(dict(variant=v, test='equal numbers: 5 late photographs per unit (mean of 20 draws)', outcome='k5', covariates='T+yr', units=len(z), pairs=z.pair.nunique(), species=z.sp.nunique(), ratio_per_C=eq[0], ratio_lo=eq[1], ratio_hi=eq[2], points_per_C=eq[3], points_lo=eq[4], points_hi=eq[5]))
    # --- shuffled years (temperature permuted among the years of a species x cell), 200 draws
    null = []; o = np.argsort(z.pair.values, kind='stable'); zs = z.iloc[o].reset_index(drop=True); gidx = pd.factorize(zs.pair)[0]
    for _ in range(200):
        zz = zs.copy(); perm = np.lexsort((rng.random(len(zz)), gidx)); zz['T'] = zs['T'].values[perm]; r = fit(zz, '', xs=('T', 'yr'), store=False); null.append((r['ratio_per_C'], r['points_per_C']))
    null = np.array(null); rows.append(dict(variant=v, test='shuffled years (200 draws): mean, 2.5 and 97.5 percentile', outcome='k_late', covariates='T+yr', units=len(z), pairs=z.pair.nunique(), species=z.sp.nunique(),
        ratio_per_C=null[:, 0].mean(), ratio_lo=np.quantile(null[:, 0], .025), ratio_hi=np.quantile(null[:, 0], .975), points_per_C=null[:, 1].mean(), points_lo=np.quantile(null[:, 1], .025), points_hi=np.quantile(null[:, 1], .975)))
    # --- positive control: early half of the off-season (before the next season) against the temperature of the 3 months before the season start
    ue = u.copy(); ue['T'] = ue.Tspr; ue['complete'] = (ue.py >= 2009) & (ue.py <= 2025); ze = sel(ue, ncol='n_early')
    fit(ze, 'positive control: share before the season against temperature of the 3 months before the season start', kcol='k_early', ncol='n_early', xs=('T', 'yr'), variant=v)
    for zn in ['N 30-65', 'S 23-60']: fit(ze[ze.zone == zn], 'positive control, ' + zn, kcol='k_early', ncol='n_early', xs=('T', 'yr'), variant=v)
    # --- in-season share against main-season temperature (should be near 1.0 if temperature does not change what observers photograph or what the detector sees)
    ui = u.copy(); ui['T'] = ui.Tin; zi = sel(ui, ncol='n_in', minn=10); fit(zi, 'in-season share against main-season temperature', kcol='k_in', ncol='n_in', xs=('T', 'yr'), variant=v)
    # --- extension or second flowering: days after the season end
    for j, lab in enumerate(['1-30 days after the season end', '31-60 days', '61-90 days', '91 or more days']):
        uu = u.copy(); zz = sel(uu, ncol=f'n_s{j}', minn=3); fit(zz, 'by distance: ' + lab, kcol=f'k_s{j}', ncol=f'n_s{j}', xs=('T', 'yr'), variant=v)
        for zn in ['N 30-65', 'S 23-60']: fit(zz[zz.zone == zn], f'by distance, {zn}: ' + lab, kcol=f'k_s{j}', ncol=f'n_s{j}', xs=('T', 'yr'), variant=v)
    # --- strata
    for zn, zz in [('N 30-65', N), ('S 23-60', S)]:
        for col in ['seas', 'growth', 'status']:
            for val, g in zz.groupby(col): fit(g, f'{zn} | {col}: {val}', xs=('T', 'yr'), variant=v)
        for val, lab in [(1.0, 'annual'), (0.0, 'perennial')]: fit(zz[zz.annual == val], f'{zn} | life cycle: {lab}', xs=('T', 'yr'), variant=v)
        for lo, hi in [(-40, -5), (-5, 0), (0, 5), (5, 10), (10, 15), (15, 40)]: fit(zz[(zz.Tclim >= lo) & (zz.Tclim < hi)], f'{zn} | normal temperature of the late period {lo} to {hi} C', xs=('T', 'yr'), variant=v)
        for lo, hi in [(0, 60), (60, 120), (120, 181)]: fit(zz[(zz.L >= lo) & (zz.L < hi)], f'{zn} | season length {lo}-{hi} days', xs=('T', 'yr'), variant=v)
    top = N.groupby('family').size().sort_values(ascending=False).head(25).index
    for fam in top: fit(N[N.family == fam], f'N 30-65 | family: {fam}', xs=('T', 'yr'), variant=v)
pd.DataFrame(rows).to_csv(lib.OUT + 'models.tsv', sep='\t', index=False, float_format='%.4f')
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500); pd.set_option('display.max_colwidth', 80)
print(pd.DataFrame(rows)[['variant', 'test', 'outcome', 'covariates', 'units', 'species', 'share', 'ratio_per_C', 'ratio_lo', 'ratio_hi', 'points_per_C', 'points_lo', 'points_hi']].round(3).to_string(index=False))
