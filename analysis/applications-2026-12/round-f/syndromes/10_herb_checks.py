#!/usr/bin/env python
"""Checks of the spinescence model of 04_herbivores.py (model B, all species, present-natural richness of herbivores >= 10 kg):
the same model fitted to convergence (lbfgs up to 5,000 iterations, then Newton steps), without the flora-source effects, and
without source and family effects. Errors clustered by WCVP region. Output out/herb_checks.tsv"""
import warnings, numpy as np, pandas as pd, statsmodels.api as sm
warnings.filterwarnings('ignore')
M = pd.read_parquet('data/species2.parquet'); A = pd.read_parquet('data/areas.parquet'); Hc = pd.read_csv('out/herbivores_by_country.tsv', sep='\t')
HV = [c for c in Hc.columns if c not in ('area', 'cells')]
M = M.join(A.merge(Hc, on='area', how='left').groupby('taxon')[HV].mean())
M['lognveg'] = np.log10(M.cw_nveg.clip(lower=1)); M['z_pn'] = M.pn10_union / M.pn10_union.std()
def design(d, xs, fes):
    X = d[xs].astype(float).copy()
    for fe in fes:
        v = d[fe].astype(str); keep = v.map(v.value_counts()) >= 20
        X = pd.concat([X, pd.get_dummies(v.where(keep, '_other'), prefix=fe, drop_first=True, dtype=float)], axis=1)
    return sm.add_constant(X)
rows = []
def fit(tag, fes, xs, famfilter=True):
    y = 'cw_spiny'; d = M.dropna(subset=[y] + xs + ['region']).copy()
    if famfilter:
        fam = d.groupby('family')[y].agg(['mean', 'size']); d = d[d.family.isin(fam.index[(fam['mean'] > 0) & (fam['mean'] < 1)])]
    X = design(d, xs, fes); X = X.loc[:, X.std() > 0].assign(const=1.0)
    m0 = sm.Logit(d[y].values, X).fit(disp=0, maxiter=5000, method='lbfgs')
    m = sm.Logit(d[y].values, X).fit(disp=0, maxiter=100, method='newton', start_params=m0.params)
    Xv = X.values; ph = np.asarray(m.predict(X)); sc = Xv * (d[y].values - ph)[:, None]; bread = np.linalg.pinv(Xv.T @ (Xv * (ph * (1 - ph))[:, None]))
    g = pd.factorize(d.region)[0]; S = np.zeros((g.max() + 1, Xv.shape[1])); np.add.at(S, g, sc); se = pd.Series(np.sqrt(np.diag(bread @ (S.T @ S) @ bread)), index=X.columns)
    grad = float(np.abs(sc.sum(0)).max())
    for x in xs:
        b = m.params[x]; rows.append(dict(model=tag, term=x, n=len(d), n_pos=int(d[y].sum()), converged=bool(m.mle_retvals['converged']), max_abs_score=grad, lbfgs_300_coef=np.nan,
                                          coef=b, se_region=se[x], OR=np.exp(b), OR_lo=np.exp(b - 1.96 * se[x]), OR_hi=np.exp(b + 1.96 * se[x])))
    print(tag, len(d), m.mle_retvals['converged'], grad, {x: (round(float(np.exp(m.params[x])), 3), round(float(np.exp(m.params[x] - 1.96 * se[x])), 3), round(float(np.exp(m.params[x] + 1.96 * se[x])), 3)) for x in xs}, flush=True)
    pd.DataFrame(rows).to_csv('out/herb_checks.tsv', sep='\t', index=False, float_format='%.4f')
C = ['z_pn', 'logmap', 'mat', 'lognveg']
fit('family and flora-source effects, converged', ['family', 'cw_source'], C)
fit('family effects, no flora-source effects', ['family'], C)
fit('no family or source effects', [], C, famfilter=False)
fit('family and flora-source effects, no climate', ['family', 'cw_source'], ['z_pn'])
fit('family effects, no source effects, no climate', ['family'], ['z_pn'])
