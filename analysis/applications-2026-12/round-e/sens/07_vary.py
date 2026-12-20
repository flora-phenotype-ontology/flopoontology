"""Question 3: how the sensitivity varies with climate of the cell and with the flowering date of the species; day against night warming; cells for the map.
-> results/vary.tsv, results/cells.tsv, results/byday.tsv"""
import numpy as np, pandas as pd, lib
g = lib.load(); g = g[(g.conc >= .5) & (g.lat.abs() >= 23) & (g.lat.abs() < 65)].copy(); rows = []
g['abslat'] = g.lat.abs(); g['logP'] = np.log(g.annP.clip(lower=20)); g['sdT'] = g.groupby(['cy', 'cx', 't0']).anomT.transform('first').groupby(g.gid).transform('std')
N = g[g.lat >= 30]; S = g[g.lat <= -23]
MOD = ['abslat', 'mat', 'trange', 'Twin', 'logP', 'Tpre', 'sdT', 'oday']
LAB = dict(abslat='latitude (degrees from equator)', mat='mean annual temperature (C)', trange='warmest minus coldest month (C)', Twin='cold-season mean (C)', logP='log annual rain', Tpre='normal temperature of the preseason (C)', sdT='year-to-year SD of preseason temperature (C)', oday='mean onset day of the species in the cell (season day)')
for nm, z in [('N 30-65', N), ('S 23-60', S)]:
    z = z.copy(); zs = {}
    for v in MOD: zs[v] = (z[v] - z[v].mean()) / z[v].std(); z['x_' + v] = z.anomT * zs[v]; print(nm, v, 'mean', round(z[v].mean(), 2), 'sd', round(z[v].std(), 2))
    for v in MOD:
        for lab, y, add in [('', 'q10', []), (' | + effort onset', 'q10', ['eff_q10']), (' | equal numbers', 's10_q10', [])]:
            rows.append(lib.row(f'{nm} | change of slope per SD of {LAB[v]}{lab}', lib.fit(z, y, ['anomT', 'x_' + v] + lib.BASE + add), 'x_' + v))
        qs = pd.qcut(z[v], 5, duplicates='drop')
        for iv in qs.cat.categories: rows.append(lib.row(f'{nm} | slope where {LAB[v]} is {iv.left:.1f} to {iv.right:.1f}', lib.fit(z[qs == iv], 'q10', ['anomT'] + lib.BASE), 'anomT'))
    for sel in [['abslat', 'mat', 'trange', 'logP', 'sdT', 'oday'], ['Tpre', 'trange', 'logP', 'sdT', 'oday'], ['Tpre', 'sdT', 'oday']]:
        r = lib.fit(z, 'q10', ['anomT'] + ['x_' + v for v in sel] + lib.BASE)
        for v in sel: rows.append(lib.row(f'{nm} | joint model ({", ".join(sel)}): per SD of {LAB[v]}', r, 'x_' + v))
    # standardised response: days per SD of preseason temperature (Wang et al.-type comparison)
    z['Tz'] = (z.anomT - z.groupby('gid').anomT.transform('mean')) / z.sdT
    rows.append(lib.row(f'{nm} | days per SD of year-to-year preseason temperature', lib.fit(z[z.sdT > 0], 'q10', ['Tz'] + lib.BASE), 'Tz'))
    # day against night
    for lab, y, add in [('', 'q10', []), (' | + effort onset', 'q10', ['eff_q10']), (' | equal numbers', 's10_q10', [])]:
        r = lib.fit(z, y, ['anomTmx', 'anomTmn'] + lib.BASE + add); rows.append(lib.row(f'{nm} | daily maximum (joint model with minimum){lab}', r, 'anomTmx')); rows.append(lib.row(f'{nm} | daily minimum (joint model with maximum){lab}', r, 'anomTmn'))
    rows.append(lib.row(f'{nm} | daily maximum alone', lib.fit(z, 'q10', ['anomTmx'] + lib.BASE), 'anomTmx')); rows.append(lib.row(f'{nm} | daily minimum alone', lib.fit(z, 'q10', ['anomTmn'] + lib.BASE), 'anomTmn'))
    x = z[['anomTmx', 'anomTmn']] - z[['anomTmx', 'anomTmn']].groupby(z.gid).transform('mean'); print(nm, 'within-unit correlation tmx-tmn', x.corr().iloc[0, 1])
o = pd.DataFrame(rows); o.to_csv(lib.OUT + 'vary.tsv', sep='\t', index=False); pd.set_option('display.width', 250, 'display.max_colwidth', 130, 'display.max_rows', 2000); print(o.round(3).to_string(index=False))
# ---- cells (map): one fit per 2-degree cell and per 6-degree block
C = []
for size in (2, 6):
    g['by'] = np.floor(g.lat / size) * size + size / 2; g['bx'] = np.floor(g.lon / size) * size + size / 2
    for (by, bx), z in g.groupby(['by', 'bx']):
        if len(z) < 300 or z.sp.nunique() < 30: continue
        for lab, y, add in [('main', 'q10', []), ('effort onset', 'q10', ['eff_q10']), ('equal numbers', 's10_q10', [])]:
            r = lib.fit(z, y, ['anomT'] + lib.BASE + add)
            if r: C.append(dict(size=size, lat=by, lon=bx, control=lab, est=r['anomT'], lo=r['anomT_lo'], hi=r['anomT_hi'], se=r['anomT_se'], species=r['species'], units=r['units'], Twin=z.Twin.mean(), mat=z.mat.mean(), sdT=z.sdT.mean()))
pd.DataFrame(C).to_csv(lib.OUT + 'cells.tsv', sep='\t', index=False); print(len(C))
# ---- sensitivity against the flowering date, three classifications
D = []; edges = np.arange(30, 331, 30)
for w in (1, 2, 4): g[f'T_w{w}'] = g[[f'aT{k}' for k in range(w)]].mean(1)
g['T_w3'] = g.anomT; g['cday'] = np.where(g.lat < 0, (g.cen + 182.5) % 365, g.cen); half = g.py % 2
for h in (0, 1):                                                                  # onset day from the other half of the years
    oth = g[half != h].groupby('gid').q10.agg(['mean', 'count']); oth = oth[oth['count'] >= 3]['mean']; m = (half == h)
    od = (g.cen + g.gid.map(oth)); g.loc[m, 'oday_cv'] = np.where(g.lat < 0, (od + 182.5) % 365, od % 365)[m]
def bybin(z, cls, tag, y='q10', T='anomT', add=[]):
    b = pd.cut(z[cls], np.concatenate([[0], edges, [366]]), right=False)
    for iv in b.cat.categories:
        r = lib.fit(z[b == iv], y, [T] + lib.BASE + add)
        if r: D.append(dict(region=tag[0], classification=tag[1], control=tag[2], lo_day=iv.left, hi_day=iv.right, mid=z.loc[b == iv, cls].mean(), est=r[T], lo=r[T + '_lo'], hi=r[T + '_hi'], se=r[T + '_se'], species=r['species'], units=r['units'], sdT=(z.loc[b == iv, T] - z[b == iv].groupby('gid')[T].transform('mean')).std()))
for nm, m in [('N 30-65', g.lat >= 30), ('S 23-60', g.lat <= -23)]:
    z = g[m]
    bybin(z, 'oday', (nm, 'mean onset day, same years (biased)', 'main')); bybin(z, 'cday', (nm, 'centre of the flowering season', 'main'))
    bybin(z, 'cday', (nm, 'centre of the flowering season', 'effort onset'), add=['eff_q10']); bybin(z, 'cday', (nm, 'centre of the flowering season', 'equal numbers'), y='s10_q10'); bybin(z, 'cday', (nm, 'centre of the flowering season', 'share-based onset'), y='share50')
    for w in (1, 2, 4): bybin(z, 'cday', (nm, 'centre of the flowering season', f'{w}-month window'), T=f'T_w{w}')
    for h in (0, 1):
        zz = z[(z.py % 2 == h) & z.oday_cv.notna()]; zz = zz.assign(gid=pd.factorize(zz.gid)[0]); zz = zz[zz.groupby('gid').q10.transform('count') >= 3]
        bybin(zz, 'oday_cv', (nm, f'mean onset day from the other half of the years (half {h})', 'main'))
d = pd.DataFrame(D); cv = d[d.classification.str.contains('other half')]
if len(cv):
    cv = cv.assign(w=1 / cv.se ** 2); cc = cv.groupby(['region', 'lo_day', 'hi_day']).apply(lambda x: pd.Series(dict(mid=x.mid.mean(), est=(x.est * x.w).sum() / x.w.sum(), se=x.w.sum() ** -.5, species=x.species.max(), units=x.units.sum(), sdT=x.sdT.mean()))).reset_index()
    cc['lo'] = cc.est - 1.96 * cc.se; cc['hi'] = cc.est + 1.96 * cc.se; cc['classification'] = 'mean onset day from the other half of the years (two halves combined)'; cc['control'] = 'main'; d = pd.concat([d, cc])
d.to_csv(lib.OUT + 'byday.tsv', sep='\t', index=False); print(d.round(2).to_string(index=False))
