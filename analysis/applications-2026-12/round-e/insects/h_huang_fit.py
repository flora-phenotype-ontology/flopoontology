"""Errors clustered by 6-degree block x year.
Trend per year of flowering and Lepidoptera timing and of their overlap in the design of Huang et al. 2026, on our data (Europe, 1-degree cells, 2008-2024),
and the same after fixing the species composition (species x cell fixed effects) and adding record numbers. Also the trend per year of the pair interval.
-> huang_results.tsv"""
import numpy as np, pandas as pd, statsmodels.api as sm
rows = []
def demean(X, groups, it=30):
    X = X.copy()
    for _ in range(it if len(groups) > 1 else 1):
        for g in groups: X = X - X.groupby(g).transform('mean')
    return X
def fit(z, y, xs, groups, cl, what, model, grp):
    z = z.dropna(subset=[y] + xs); X = demean(z[[y] + xs].astype(float), [pd.factorize(z[g])[0] if isinstance(g, str) else g.loc[z.index].values for g in groups]); m = sm.OLS(X[y], X[xs]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(z[cl])[0]}); ci = m.conf_int().loc[xs[0]]
    rows.append(dict(group=grp, quantity=what, model=model, est=m.params[xs[0]], lo=ci[0], hi=ci[1], species=z.sp.nunique() if 'sp' in z else np.nan, units=len(z))); print(f'{grp:12s} {what:28s} {model:60s} {m.params[xs[0]]:7.3f} ({ci[0]:.3f}, {ci[1]:.3f}) n={len(z)}', flush=True)
G = {}
for grp in ('plant', 'lep'):
    g = pd.read_parquet(f'hu_{grp}.parquet'); g = g[g.conc >= 0.5]; g = g[g.groupby('cell').year.transform('nunique') >= 5].copy(); g['t'] = g.year - 2016; g['logn'] = np.log(g.n); g['logeff'] = np.log(g.eff); g['sc'] = g.sp.astype(np.int64) * 64800 + g.cell; g['by'] = (np.floor(g.lat / 6) * 1000 + np.floor(g.lon / 6)).astype(int).astype(str) + '_' + g.year.astype(str); G[grp] = g
    print(grp, len(g), g.sp.nunique(), g.cell.nunique())
    for y, nm in [('q10', '10th percentile (d/yr)'), ('q50', 'median (d/yr)'), ('q90', '90th percentile (d/yr)'), ('w', 'window width (d/yr)')]:
        fit(g, y, ['t'], ['sp', 'cell'], 'by', nm, 'as Huang: species and cell effects', grp)
        fit(g, y, ['t'], ['sc'], 'by', nm, 'species x cell fixed effects', grp)
        fit(g, y, ['t', 'logn', 'logeff'], ['sc'], 'by', nm, 'species x cell fixed effects + log records + log effort', grp)
        g5 = g[g.groupby('sc').year.transform('count') >= 5]; fit(g5, y, ['t', 'logn', 'logeff'], ['sc'], 'by', nm, 'same, species x cells with >= 5 years', grp)
        g20 = g5[g5.n >= 20]; fit(g20, y, ['t', 'logn', 'logeff'], ['sc'], 'by', nm, 'same, >= 20 records per unit', grp)
# overlap per cell and year
def overlap(P, L, tag):
    a = P.groupby(['cell', 'year']).agg(p10=('q10', 'median'), p90=('q90', 'median'), pn=('q10', 'size')); b = L.groupby(['cell', 'year']).agg(l10=('q10', 'median'), l90=('q90', 'median'), ln=('q10', 'size')); d = a.join(b, how='inner').reset_index(); d = d[(d.pn >= 5) & (d.ln >= 5)]
    d['D'] = (np.minimum(d.p90, d.l90) - np.maximum(d.p10, d.l10)).clip(lower=0); d['onset_gap'] = d.l10 - d.p10; d = d[d.groupby('cell').year.transform('count') >= 5].copy(); d['t'] = d.year - 2016; d['lat'] = d.cell // 360 - 90 + 0.5; d['lon'] = d.cell % 360 - 180 + 0.5
    d['latc'] = d.lat - d.lat.mean(); d['lonc'] = d.lon - d.lon.mean(); d['tlat'] = d.t * d.latc; d['tlon'] = d.t * d.lonc; d['one'] = 0; d['by'] = (np.floor(d.lat / 6) * 1000 + np.floor(d.lon / 6)).astype(int).astype(str) + '_' + d.year.astype(str)
    for y, nm in [('D', 'overlap days (d/yr)'), ('onset_gap', 'Lepidoptera minus plant 10th percentile (d/yr)'), ('p10', 'cell median plant 10th percentile (d/yr)'), ('l10', 'cell median Lepidoptera 10th percentile (d/yr)')]:
        fit(d, y, ['t', 'latc', 'lonc', 'tlat', 'tlon'], ['one'], 'by', nm, tag + '; as Huang: year, latitude, longitude, interactions', 'overlap'); fit(d, y, ['t'], ['cell'], 'by', nm, tag + '; cell fixed effects', 'overlap')
    print(tag, len(d), 'cell-years', d.cell.nunique(), 'cells', 'mean overlap', d.D.mean())
overlap(G['plant'], G['lep'], 'raw medians')
def fixcomp(g):
    g = g[g.groupby('sc').year.transform('count') >= 5].copy()
    for y in ('q10', 'q90'):
        r = sm.OLS(g[y], sm.add_constant(g[['logn', 'logeff']])).fit(); scm = g.groupby('sc')[y].transform('mean'); cm = g.groupby('cell')[y].transform('mean'); g[y] = g[y] - scm + cm     # each species x cell contributes its anomaly around the cell mean
    return g
overlap(fixcomp(G['plant']), fixcomp(G['lep']), 'fixed composition (species x cell anomalies, >= 5 years)')
# pair interval trend per year, our design
try:
    p = pd.read_parquet('pairs_lep.parquet', columns=['species', 'plant', 'edge', 'pair', 'cy', 'cx', 'py', 'gap', 'i_rel', 'p_rel', 'p_anom', 'yr', 'logn', 'logpn', 'logeff', 'p_logeff', 'sp']); p['lon'] = p.cx * 2 + 1; p['lat'] = p.cy * 2 + 1; p['by'] = (np.floor(p.cy / 3) * 1000 + np.floor(p.cx / 3)).astype(int).astype(str) + '_' + p.py.astype(str)
    for reg, sub in [('Europe', (p.lon >= -15) & (p.lon < 36) & (p.lat >= 32)), ('North America', p.lon < -50)]:
        for e in ('host plant', 'flower visit'):
            z = p[sub & (p.edge == e) & (p.py <= 2024)]
            for y, nm in [('gap', 'pair interval (d/yr)'), ('i_rel', 'insect onset in pairs (d/yr)'), ('p_rel', 'plant onset in pairs (d/yr)')]:
                fit(z, y, ['yr'], ['pair'], 'by', nm, f'{reg}, {e}; pair fixed effects', 'pairs'); fit(z, y, ['yr', 'logn', 'logpn', 'logeff', 'p_logeff'], ['pair'], 'by', nm, f'{reg}, {e}; pair fixed effects + records and effort', 'pairs')
            fit(z, 'gap', ['yr', 'p_anom', 'logn', 'logpn', 'logeff', 'p_logeff'], ['pair'], 'by', 'pair interval (d/yr)', f'{reg}, {e}; + temperature', 'pairs')
except FileNotFoundError: print('pairs_lep.parquet missing')
pd.DataFrame(rows).to_csv('huang_results.tsv', sep='\t', index=False)
