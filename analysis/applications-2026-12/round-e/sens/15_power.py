"""Power for 'no decline' and the cross-sectional contrast. -> results_by/power.tsv, results_by/cross.tsv  (run with CL=by)"""
import numpy as np, pandas as pd, statsmodels.api as sm, lib
g = lib.load(); g = g[g.conc >= .5].copy(); R = lib.regions(g); P = []; X = []
tax = pd.read_csv('/home/leechuck/tmp/paper-d/flowering/data/obs-taxa.tsv', sep='\t'); st = pd.read_csv('/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/applications/species-traits.tsv', sep='\t', usecols=['taxon', 'growth'], quotechar='\x07')
g = g.merge(tax.merge(st, on='taxon', how='left').drop_duplicates('species_taxon_id').rename(columns={'species_taxon_id': 'sp'})[['sp', 'growth']], on='sp', how='left'); R = lib.regions(g)
MDE = 1.96 + 0.8416                                                              # two-sided 5%, 80% power
def mde(tag, r, t, unit): se = (r[t + '_hi'] - r[t + '_lo']) / 3.92; P.append(dict(test=tag, est=r[t], lo=r[t + '_lo'], hi=r[t + '_hi'], se=se, detectable_80=MDE * se, unit=unit, species=r['species'], units=r['units']))
N = g[R['N 30-65']].copy(); N['d'] = N.anomT - N.groupby('gid').anomT.transform('mean'); k1, k2 = N.d.quantile([1 / 3, 2 / 3]); N['d_sq'] = N.d ** 2; N['d_k1'] = (N.d - k1).clip(lower=0); N['d_k2'] = (N.d - k2).clip(lower=0)
N['late'] = (N.py >= 2018) * 1.0; N['T_late'] = N.anomT * N.late; N['T_yr'] = N.anomT * N.yr
r = lib.fit(N, 'q10', ['d', 'd_k1', 'd_k2'] + lib.BASE); m = r['_model']; ix = list(m.params.index); L = np.zeros(len(ix)); L[ix.index('d_k1')] = 1; L[ix.index('d_k2')] = 1; t = m.t_test(L)
se = float(t.sd[0][0]); P.append(dict(test='(a) slope in the warmest minus the coolest third of years', est=float(t.effect[0]), lo=float(t.conf_int()[0, 0]), hi=float(t.conf_int()[0, 1]), se=se, detectable_80=MDE * se, unit='days per degree', species=r['species'], units=r['units']))
tm = N.groupby(pd.cut(N.d, [-9, k1, k2, 9])).d.mean(); print('mean anomaly by third', tm.round(2).tolist())
mde('(b) slope 2018-2025 minus 2008-2017', lib.fit(N, 'q10', ['anomT', 'T_late', 'late'] + lib.BASE), 'T_late', 'days per degree')
mde('(c) quadratic term', lib.fit(N, 'q10', ['d', 'd_sq'] + lib.BASE), 'd_sq', 'days per degree squared')
mde('(d) change of slope per year (anomaly x year)', lib.fit(N, 'q10', ['anomT', 'T_yr'] + lib.BASE), 'T_yr', 'days per degree per year')
yrs = N.groupby('late').py.mean(); gap = yrs[1] - yrs[0]; fu = (4.0 - 2.3) / (2006 - 1987)                       # Fu et al. 2015: 4.0 (1980-1994) to 2.3 (1999-2013); midpoints 1987 and 2006
P.append(dict(test=f'Fu et al. pace: {fu:.4f} days per degree per year; mean season year of our periods {yrs[0]:.1f} and {yrs[1]:.1f}; expected decline over the gap', est=fu * gap, unit='days per degree'))
P.append(dict(test='Fu et al. proportional pace (2.6% of the slope per year at 3.36) over the same gap', est=3.36 * (1 - (2.3 / 4.0) ** (gap / 19)), unit='days per degree'))
pd.DataFrame(P).to_csv(lib.OUT + 'power.tsv', sep='\t', index=False); pd.set_option('display.width', 250, 'display.max_colwidth', 130); print(pd.DataFrame(P).round(3).to_string(index=False))
# ---- cross-sectional contrast: slope as a function of the long-term mean preseason and cold-season temperature of the cell
def cross(z, tag, mods, y='q10', add=[], within_species=False):
    z = z.dropna(subset=[y, 'anomT'] + lib.BASE + add).copy(); z = z[z.groupby('sp').gid.transform('nunique') >= (2 if within_species else 1)]
    if z.sp.nunique() < 30: return
    for v in mods: z['x_' + v] = z.anomT * (z[v] - z[v].mean())
    cols = [y, 'anomT'] + ['x_' + v for v in mods] + lib.BASE + add; x = z[cols] - z[cols].groupby(z.gid).transform('mean')
    if within_species:                                                             # one slope per species absorbed: project the within-unit anomaly out of every variable, species by species
        a = x.anomT.values; sxx = pd.Series(a * a).groupby(z.sp.values).transform('sum').values
        for c in cols:
            if c != 'anomT': b = pd.Series(a * x[c].values).groupby(z.sp.values).transform('sum').values / np.where(sxx > 0, sxx, 1); x[c] = x[c].values - b * a
        xs = ['x_' + v for v in mods] + lib.BASE + add
    else: xs = cols[1:]
    m = sm.OLS(x[y], x[xs]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(z[lib.CL])[0]}); ci = m.conf_int()
    for v in mods: X.append(dict(test=tag, moderator=v, est=m.params['x_' + v], lo=ci.loc['x_' + v, 0], hi=ci.loc['x_' + v, 1], species=z.sp.nunique(), units=len(z), sd_moderator=z[v].std(), range_5_95=z[v].quantile(.95) - z[v].quantile(.05), slope_at_mean=m.params.get('anomT', np.nan), mean_moderator=z[v].mean()))
for nm, Z in [('N 30-65', g[R['N 30-65']]), ('N 23-65', g[(g.lat >= 23) & (g.lat < 65)]), ('S 23-60', g[R['S 23-60']])]:
    for sub, zz in [('all species', Z), ('woody (flora value)', Z[Z.growth == 'woody']), ('herb (flora value)', Z[Z.growth == 'herb'])]:
        for ws in (False, True):
            w = ' | within species (species-specific slopes)' if ws else ' | across species and cells'
            cross(zz, f'{nm} | {sub}{w} | preseason normal alone', ['Tpre'], within_species=ws); cross(zz, f'{nm} | {sub}{w} | cold-season mean alone', ['Twin'], within_species=ws); cross(zz, f'{nm} | {sub}{w} | both', ['Tpre', 'Twin'], within_species=ws)
            if sub == 'all species':
                cross(zz, f'{nm} | {sub}{w} | preseason normal alone | + effort onset', ['Tpre'], add=['eff_q10'], within_species=ws); cross(zz, f'{nm} | {sub}{w} | preseason normal alone | equal numbers', ['Tpre'], y='s10_q10', within_species=ws)
                cross(zz, f'{nm} | {sub}{w} | preseason normal and year-to-year SD', ['Tpre', 'sdT'] if 'sdT' in zz else ['Tpre'], within_species=ws)
# Fu's mechanism within units: does a warm cold season weaken the preseason response (interaction), woody and herbaceous
W = g[(g.wgap >= 0) & (g.wgap <= 5) & (g.lat >= 30) & (g.lat < 65)].dropna(subset=['aTwin']).copy(); W['TxW'] = W.anomT * W.aTwin
for sub, zz in [('all species', W), ('woody (flora value)', W[W.growth == 'woody']), ('herb (flora value)', W[W.growth == 'herb'])]:
    for lab, y, add in [('', 'q10', []), (' | + effort onset', 'q10', ['eff_q10']), (' | equal numbers', 's10_q10', [])]:
        r = lib.fit(zz, y, ['anomT', 'aTwin', 'TxW'] + lib.BASE + add)
        if r: X.append(dict(test=f'N 30-65 | {sub} | preseason anomaly x cold-season anomaly (positive = warm winter weakens the preseason response){lab}', moderator='aTwin anomaly', est=r['TxW'], lo=r['TxW_lo'], hi=r['TxW_hi'], species=r['species'], units=r['units']))
o = pd.DataFrame(X); o.to_csv(lib.OUT + 'cross.tsv', sep='\t', index=False); pd.set_option('display.max_colwidth', 125, 'display.max_rows', 500); print(o.round(3).to_string(index=False))
