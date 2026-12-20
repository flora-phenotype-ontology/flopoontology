"""How fragile are the regional estimates? Errors clustered by 6-degree block x year (shared weather), leave one season year out, by landmass. -> results/robust.tsv"""
import numpy as np, pandas as pd, statsmodels.api as sm, lib
g = lib.load(); g = g[g.conc >= .5].copy(); R = lib.regions(g); rows = []
g['d'] = g.anomT - g.groupby('gid').anomT.transform('mean'); g['d_sq'] = g.d ** 2
g['blk'] = (np.floor(g.lat / 6) * 1000 + np.floor(g.lon / 6)).astype(int); g['by'] = pd.factorize(g.blk.astype(str) + '_' + g.py.astype(str))[0]
def fitc(z, xs, cl, y='q10'):
    cols = [y] + xs; z = z.dropna(subset=cols); x = z[cols] - z[cols].groupby(z.gid).transform('mean'); m = sm.OLS(x[y], x[xs]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(z[cl])[0]}); return m, z
def add(tag, m, z, t): ci = m.conf_int().loc[t]; rows.append(dict(test=tag, term=t, est=m.params[t], lo=ci[0], hi=ci[1], species=z.sp.nunique(), units=len(z), clusters=None))
land = {'Australia': (g.lon > 110) & (g.lon < 160) & (g.lat < -23), 'New Zealand': (g.lon >= 160) & (g.lat < -23), 'southern Africa': (g.lon > 0) & (g.lon < 60) & (g.lat < -23), 'South America': (g.lon < -30) & (g.lat < -23),
        'North America': (g.lon < -30) & (g.lat >= 30) & (g.lat < 65), 'Europe and western Asia': (g.lon >= -30) & (g.lon < 60) & (g.lat >= 30) & (g.lat < 65), 'eastern Asia': (g.lon >= 60) & (g.lat >= 30) & (g.lat < 65)}
for nm in ['N 30-65', 'S 23-60', 'N 23-30']:
    z = g[R[nm]]
    for cl, lab in [('sp', 'species'), ('by', '6-degree block x year'), ('blk', '6-degree block'), ('py', 'season year')]:
        m, zz = fitc(z, ['anomT'] + lib.BASE, cl); add(f'{nm} | slope, errors clustered by {lab} ({zz[cl].nunique()} clusters)', m, zz, 'anomT')
        m, zz = fitc(z, ['d', 'd_sq'] + lib.BASE, cl); add(f'{nm} | curvature, errors clustered by {lab}', m, zz, 'd_sq')
    for y in sorted(z.py.unique()):
        if (z.py == y).sum() < 300: continue
        zz = z[z.py != y]; zz = zz.assign(d=zz.anomT - zz.groupby('gid').anomT.transform('mean')); zz['d_sq'] = zz.d ** 2
        m, z2 = fitc(zz, ['anomT'] + lib.BASE, 'by'); add(f'{nm} | slope without season year {y} (errors by block x year)', m, z2, 'anomT'); m, z2 = fitc(zz, ['d', 'd_sq'] + lib.BASE, 'by'); add(f'{nm} | curvature without season year {y}', m, z2, 'd_sq')
    yc = z.groupby('py').size(); print(nm, yc.to_dict())
for nm, msk in land.items():
    z = g[msk]
    if len(z) < 500: continue
    for y_, lab in [('q10', ''), ('s10_q10', ' | equal numbers')]:
        m, zz = fitc(z, ['anomT'] + lib.BASE, 'by', y=y_); add(f'{nm} | slope (errors by block x year){lab}', m, zz, 'anomT')
    m, zz = fitc(z, ['anomT'] + lib.BASE + ['eff_q10'], 'by'); add(f'{nm} | slope + effort onset', m, zz, 'anomT')
    m, zz = fitc(z, ['d', 'd_sq'] + lib.BASE, 'by'); add(f'{nm} | curvature (errors by block x year)', m, zz, 'd_sq')
    sd = (z.anomT - z.groupby('gid').anomT.transform('mean')).std(); rows.append(dict(test=f'{nm} | within-unit SD of preseason temperature (C)', term='sd', est=sd, species=z.sp.nunique(), units=len(z)))
o = pd.DataFrame(rows); o.to_csv('results/robust.tsv', sep='\t', index=False); pd.set_option('display.width', 250, 'display.max_colwidth', 120, 'display.max_rows', 2000); print(o.drop(columns='clusters').round(2).to_string(index=False, header=False))
