"""Step 7b. Extra checks of the autumn result (N 30-65): summer temperature as covariate, next and previous autumn (lead, lag),
the second-flowering class at the strict threshold, months separately. Reads data/cal_units.parquet. Writes results/calendar_extra.tsv."""
import numpy as np, pandas as pd, lib
g = pd.read_parquet('data/cal_units.parquet'); g = g[(g.period == 'autumn') & (g.zone == 'N 30-65')].copy(); T, ct = lib.grid('tmp'); i = (g.cy.values + 45); j = (g.cx.values + 90)
def an(months, dy=0):
    a = np.zeros(len(g)); ok = np.ones(len(g), bool)
    for m in months:
        t = (g.py.values + dy - 1990) * 12 + m; ok &= t < T.shape[0]; a += (T[t.clip(0, T.shape[0] - 1), i, j] - ct[m, i, j]) / len(months)
    return np.where(ok, a, np.nan)
g['Tsum'] = an([5, 6, 7]); g['Tlead'] = an([8, 9, 10], 1); g['Tlag'] = an([8, 9, 10], -1); g['Tspr'] = an([2, 3, 4]); rows = []
def fit(z, tag, kcol='k50', xs=('T', 'yr'), minn=5, minyears=5):
    z = z[z.n >= minn].dropna(subset=list(xs)); z = z[z.groupby('pair').py.transform('count') >= minyears]
    if z.sp.nunique() < 20: return
    b, se, nu, ng = lib.cpois(z[kcol].values, z.n.values, z[list(xs)].values.astype(float), z.pair.values, lib.clus(z))
    r = dict(test=tag, outcome=kcol, units=len(z), species=z.sp.nunique(), photos=int(z.n.sum()), share=z[kcol].sum() / z.n.sum())
    for q, x in enumerate(xs):
        if x != 'yr': r[f'ratio_{x}'] = np.exp(b[q]); r[f'lo_{x}'] = np.exp(b[q] - 1.96 * se[q]); r[f'hi_{x}'] = np.exp(b[q] + 1.96 * se[q])
    rows.append(r)
fit(g, 'autumn share on autumn and summer temperature', xs=('T', 'Tsum', 'yr')); fit(g, 'autumn share on autumn, summer and spring temperature', xs=('T', 'Tsum', 'Tspr', 'yr'))
fit(g, 'autumn share on this, next (lead) and previous (lag) autumn', xs=('T', 'Tlead', 'Tlag', 'yr'))
far = g[g.gap >= 60]; near = g[g.gap < 60]
for kc in ['k30', 'k50', 'k70', 'k90']: fit(far, 'season ended 60 days or more before September', kc); fit(near, 'season ended less than 60 days before September', kc)
fit(far, 'season ended 60 days or more before September, at least 20 photographs', 'k50', minn=20); fit(far, 'season ended 60 days or more before September, with summer temperature', 'k50', xs=('T', 'Tsum', 'yr'))
fit(far, 'season ended 60 days or more before September: lead and lag', 'k50', xs=('T', 'Tlead', 'Tlag', 'yr'))
R = pd.DataFrame(rows); R.to_csv(lib.OUT + 'calendar_extra.tsv', sep='\t', index=False, float_format='%.4f'); pd.set_option('display.width', 280); pd.set_option('display.max_colwidth', 75); print(R.round(3).to_string(index=False))
# lead and lag with year effects (dummies) instead of a linear trend; and for the late-half definition of step 4
def fit_fe(z, tag, kcol, ncol, xs, ycol='py', minn=5):
    z = z[z[ncol] >= minn].dropna(subset=list(xs)); z = z[z.groupby('pair')[ycol].transform('count') >= 5]
    D = pd.get_dummies(z[ycol].astype(str), drop_first=True).values.astype(float); D = D[:, D.sum(0) >= 20]; X = np.column_stack([z[list(xs)].values.astype(float), D])
    b, se, nu, ng = lib.cpois(z[kcol].values, z[ncol].values, X, z.pair.values, lib.clus(z)); r = dict(test=tag + ' (year effects)', outcome=kcol, units=len(z), species=z.sp.nunique(), photos=int(z[ncol].sum()), share=z[kcol].sum() / z[ncol].sum())
    for q, x in enumerate(xs): r[f'ratio_{x}'] = np.exp(b[q]); r[f'lo_{x}'] = np.exp(b[q] - 1.96 * se[q]); r[f'hi_{x}'] = np.exp(b[q] + 1.96 * se[q])
    rows.append(r)
fit_fe(g, 'autumn share on this, next and previous autumn', 'k50', 'n', ('T', 'Tlead', 'Tlag')); fit_fe(g, 'autumn share on autumn and summer temperature', 'k50', 'n', ('T', 'Tsum'))
fit_fe(g, 'autumn share on autumn, summer, next autumn', 'k50', 'n', ('T', 'Tsum', 'Tlead'))
U = pd.read_parquet('data/U_v50q90.parquet'); U = U[U.complete & (U.zone == 'N 30-65')]
fit_fe(U, 'late half of the off-season on its temperature', 'k_late', 'n_late', ('T',)); fit_fe(U, 'late half on this, next and previous year', 'k_late', 'n_late', ('T', 'Tlead', 'Tlag')); fit_fe(U, 'late half on late-period, main-season and spring temperature', 'k_late', 'n_late', ('T', 'Tin', 'Tspr'))
R = pd.DataFrame(rows); R.to_csv(lib.OUT + 'calendar_extra.tsv', sep='\t', index=False, float_format='%.4f'); print(R.tail(6).round(3).dropna(axis=1, how='all').to_string(index=False))
