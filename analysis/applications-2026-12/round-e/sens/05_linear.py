"""Question 1: is the response linear? Quadratic, hinge and three-segment fits on the within-unit temperature anomaly; early against late years.
-> results/linear.tsv, results/linear_bins.tsv"""
import numpy as np, pandas as pd, lib
rng = np.random.default_rng(2); g = lib.load(); g = g[g.conc >= .5].copy(); R = lib.regions(g); rows = []; bins = []
g['d'] = g.anomT - g.groupby('gid').anomT.transform('mean')                    # anomaly relative to the species x cell mean
k1, k2 = g.loc[R['N 30-65'], 'd'].quantile([1 / 3, 2 / 3]); print('tercile knots', k1, k2)
g['d_sq'] = g.d ** 2; g['d_pos'] = g.d.clip(lower=0); g['d_k1'] = (g.d - k1).clip(lower=0); g['d_k2'] = (g.d - k2).clip(lower=0); g['a_sq'] = g.anomT ** 2
g['late'] = (g.py >= 2018) * 1.0; g['T_late'] = g.anomT * g.late; g['gid2'] = g.gid * 2 + g.late.astype(int)
def lin(z, a, b):   # linear combination with CI
    return None
def block(z, tag, y='q10', add=[]):
    out = []; base = lib.BASE + add
    r = lib.fit(z, y, ['d'] + base); out.append(lib.row(tag + ' | linear slope', r, 'd'))
    r = lib.fit(z, y, ['d', 'd_sq'] + base); out.append(lib.row(tag + ' | quadratic: linear term', r, 'd')); out.append(lib.row(tag + ' | quadratic: curvature (days per C^2; positive = advance shrinks in warm years)', r, 'd_sq'))
    if r:
        m = r['_model']
        for dv in (-1.0, 1.0):
            L = np.zeros(len(m.params)); L[list(m.params.index).index('d')] = 1; L[list(m.params.index).index('d_sq')] = 2 * dv; t = m.t_test(L)
            out.append(dict(test=tag + f' | quadratic: slope at {dv:+.0f} C from the unit mean', term='slope', est=float(t.effect[0]), lo=float(t.conf_int()[0, 0]), hi=float(t.conf_int()[0, 1]), species=r['species'], units=r['units']))
    r = lib.fit(z, y, ['d', 'd_pos'] + base); out.append(lib.row(tag + ' | hinge: slope in cooler-than-average years', r, 'd')); out.append(lib.row(tag + ' | hinge: change of slope in warmer-than-average years', r, 'd_pos'))
    r = lib.fit(z, y, ['d', 'd_k1', 'd_k2'] + base)
    if r:
        m = r['_model']; ix = list(m.params.index)
        for nm, terms in [('coolest third of years', ['d']), ('middle third', ['d', 'd_k1']), ('warmest third', ['d', 'd_k1', 'd_k2'])]:
            L = np.zeros(len(ix)); L[[ix.index(t) for t in terms]] = 1; t = m.t_test(L); out.append(dict(test=tag + f' | three segments: slope in the {nm}', term='slope', est=float(t.effect[0]), lo=float(t.conf_int()[0, 0]), hi=float(t.conf_int()[0, 1]), species=r['species'], units=r['units']))
        L = np.zeros(len(ix)); L[ix.index('d_k1')] = 1; L[ix.index('d_k2')] = 1; t = m.t_test(L); out.append(dict(test=tag + ' | three segments: warmest minus coolest third', term='diff', est=float(t.effect[0]), lo=float(t.conf_int()[0, 0]), hi=float(t.conf_int()[0, 1]), species=r['species'], units=r['units']))
    return out
for nm in ['N 30-65', 'S 23-60', 'N 23-30']:
    z = g[R[nm]]
    rows += block(z, nm); rows += block(z, nm + ' | + effort onset', add=['eff_q10']); rows += block(z, nm + ' | equal numbers', y='s10_q10')
    rows += [r for r in block(z, nm + ' | share-based onset', y='share50') if 'quadratic' in r['test'] or 'warmest minus' in r['test']]
    rows += block(z[z.groupby('gid').d.transform('std') >= z.groupby('gid').d.transform('std').median()], nm + ' | units with above-median spread of temperature')
    pl = [lib.fit(lib.shuffle_years(z, ['d', 'd_sq', 'anomP'], rng), 'q10', ['d', 'd_sq'] + lib.BASE)['d_sq'] for _ in range(20)]
    rows.append(dict(test=nm + ' | placebo curvature, climate shuffled among years (20 draws; mean, min, max)', term='d_sq', est=np.mean(pl), lo=np.min(pl), hi=np.max(pl), species=z.sp.nunique(), units=len(z)))
    r = lib.fit(z, 'q10', ['anomT', 'a_sq'] + lib.BASE); rows.append(lib.row(nm + ' | curvature on the anomaly against 1991-2020', r, 'a_sq'))
    # binned residuals for the figure: onset and anomaly residualised on covariates within unit
    c = ['q10', 'd'] + lib.BASE; x = z[c] - z[c].groupby(z.gid).transform('mean'); import statsmodels.api as sm
    ry = sm.OLS(x.q10, x[lib.BASE]).fit().resid; rd = sm.OLS(x.d, x[lib.BASE]).fit().resid; q = pd.qcut(rd, 20, labels=False)
    b = pd.DataFrame(dict(ry=ry, rd=rd, q=q)).groupby('q').agg(d=('rd', 'mean'), onset=('ry', 'mean'), se=('ry', 'sem'), n=('ry', 'size')).reset_index(); b['region'] = nm; bins.append(b)
    # early against late years
    r = lib.fit(z, 'q10', ['anomT', 'T_late', 'late'] + lib.BASE); rows.append(lib.row(nm + ' | 2008-2017 slope (one model, unit fixed effects)', r, 'anomT')); rows.append(lib.row(nm + ' | change of slope in 2018-2025', r, 'T_late'))
    z2 = z.assign(gid=z.gid2); z2 = z2[z2.groupby('gid').q10.transform('count') >= 3]; both = z2.groupby(z.gid.loc[z2.index]).late.transform('nunique') == 2; z2 = z2[both]
    for lab, zz in [('2008-2017', z2[z2.late == 0]), ('2018-2025', z2[z2.late == 1])]:
        for ylab, y, add in [('', 'q10', []), (' + effort onset', 'q10', ['eff_q10']), (' equal numbers', 's10_q10', [])]:
            rows.append(lib.row(nm + f' | {lab}, units with 3 or more years in both periods, fixed effects per period{ylab}', lib.fit(zz, y, ['anomT'] + lib.BASE + add), 'anomT'))
    r = lib.fit(z2, 'q10', ['anomT', 'T_late'] + lib.BASE); rows.append(lib.row(nm + ' | change of slope 2018-2025, fixed effects per period, same units', r, 'T_late'))
    r = lib.fit(z2, 's10_q10', ['anomT', 'T_late'] + lib.BASE); rows.append(lib.row(nm + ' | change of slope 2018-2025, fixed effects per period, equal numbers', r, 'T_late'))
    for lo, hi in [(2008, 2015), (2016, 2019), (2020, 2022), (2023, 2025)]:
        zz = z[(z.py >= lo) & (z.py <= hi)]; zz = zz.assign(gid=pd.factorize(zz.gid)[0]); zz = zz[zz.groupby('gid').q10.transform('count') >= 3]
        rows.append(lib.row(nm + f' | {lo}-{hi} only (3 or more years per unit)', lib.fit(zz, 'q10', ['anomT'] + lib.BASE), 'anomT'))
o = pd.DataFrame(rows); o.to_csv(lib.OUT + 'linear.tsv', sep='\t', index=False); pd.concat(bins).to_csv(lib.OUT + 'linear_bins.tsv', sep='\t', index=False)
pd.set_option('display.width', 250, 'display.max_colwidth', 120); print(o.round(3).to_string(index=False))
