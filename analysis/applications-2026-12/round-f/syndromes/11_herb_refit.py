#!/usr/bin/env python
"""Round 2: the other spinescence models of 04_herbivores.py (current richness; current and lost richness; Old World; New World and
Australasia; woody species) fitted to convergence as in 10_herb_checks.py (lbfgs, then Newton steps; errors clustered by WCVP region).
Output out/herb_refit.tsv"""
import warnings, numpy as np, pandas as pd, statsmodels.api as sm
warnings.filterwarnings('ignore')
M = pd.read_parquet('data/species2.parquet'); A = pd.read_parquet('data/areas.parquet'); Hc = pd.read_csv('out/herbivores_by_country.tsv', sep='\t')
HV = [c for c in Hc.columns if c not in ('area', 'cells')]
M = M.join(A.merge(Hc, on='area', how='left').groupby('taxon')[HV].mean())
M['lognveg'] = np.log10(M.cw_nveg.clip(lower=1)); ref = M.pn10_union.std(); M['lost10_union'] = M.pn10_union - M.cur10_union
for c in ('pn10_union', 'cur10_union', 'lost10_union'): M['z_' + c] = M[c] / ref
M['woody'] = M.fl_woody.fillna(M.cu_woody).fillna(M.wc_woody); OLD = ['AFRICA', 'ASIA-TEMPERATE', 'ASIA-TROPICAL', 'EUROPE']
def design(d, xs, fes):
    X = d[xs].astype(float).copy()
    for fe in fes:
        v = d[fe].astype(str); keep = v.map(v.value_counts()) >= 20
        X = pd.concat([X, pd.get_dummies(v.where(keep, '_other'), prefix=fe, drop_first=True, dtype=float)], axis=1)
    return sm.add_constant(X)
rows = []
def fit(tag, d, xs, fes=('family', 'cw_source')):
    y = 'cw_spiny'; d = d.dropna(subset=[y] + xs + ['region']).copy()
    fam = d.groupby('family')[y].agg(['mean', 'size']); d = d[d.family.isin(fam.index[(fam['mean'] > 0) & (fam['mean'] < 1)])]
    X = design(d, xs, list(fes)); X = X.loc[:, X.std() > 0].assign(const=1.0)
    m0 = sm.Logit(d[y].values, X).fit(disp=0, maxiter=5000, method='lbfgs')
    m = sm.Logit(d[y].values, X).fit(disp=0, maxiter=100, method='newton', start_params=m0.params)
    Xv = X.values; ph = np.asarray(m.predict(X)); sc = Xv * (d[y].values - ph)[:, None]; bread = np.linalg.pinv(Xv.T @ (Xv * (ph * (1 - ph))[:, None]))
    g = pd.factorize(d.region)[0]; S = np.zeros((g.max() + 1, Xv.shape[1])); np.add.at(S, g, sc); se = pd.Series(np.sqrt(np.diag(bread @ (S.T @ S) @ bread)), index=X.columns)
    grad = float(np.abs(sc.sum(0)).max())
    for x in xs:
        b = m.params[x]; rows.append(dict(model=tag, term=x, n=len(d), n_pos=int(d[y].sum()), max_abs_score=grad, max_abs_coef=float(np.abs(m.params).max()), coef=b, se_region=se[x], OR=np.exp(b), OR_lo=np.exp(b - 1.96 * se[x]), OR_hi=np.exp(b + 1.96 * se[x])))
    print(tag, len(d), grad, {x: (round(float(np.exp(m.params[x])), 3), round(float(np.exp(m.params[x] - 1.96 * se[x])), 3), round(float(np.exp(m.params[x] + 1.96 * se[x])), 3)) for x in xs[:2]}, flush=True)
    pd.DataFrame(rows).to_csv('out/herb_refit.tsv', sep='\t', index=False, float_format='%.4g')
C = ['logmap', 'mat', 'lognveg']
fit('C current richness', M, ['z_cur10_union'] + C)
fit('D current and lost richness', M, ['z_cur10_union', 'z_lost10_union'] + C)
fit('B Old World', M[M.continent.isin(OLD)], ['z_pn10_union'] + C)
fit('B New World and Australasia', M[~M.continent.isin(OLD)], ['z_pn10_union'] + C)
fit('B woody', M[M.woody == 1], ['z_pn10_union'] + C)
print('DONE')
