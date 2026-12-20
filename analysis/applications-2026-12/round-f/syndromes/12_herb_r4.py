#!/usr/bin/env python
"""Every spinescence model of the table and text, fitted three ways: (a) maximum likelihood continued to convergence; (b) after
removing family and flora-source levels without both outcomes (no separation left); (c) with a ridge penalty of 1 on the family and
source effects (herbivore and climate terms unpenalised). Errors clustered by WCVP region (sandwich). Then: how often a species
without a flora statement of spines is spinescent in curated data, by herbivore richness. Output out/herb_r4.tsv, out/spiny_audit.tsv"""
import warnings, numpy as np, pandas as pd
warnings.filterwarnings('ignore')
M = pd.read_parquet('data/species2.parquet'); A = pd.read_parquet('data/areas.parquet'); Hc = pd.read_csv('out/herbivores_by_country.tsv', sep='\t')
HV = [c for c in Hc.columns if c not in ('area', 'cells')]
M = M.join(A.merge(Hc, on='area', how='left').groupby('taxon')[HV].mean())
M['lognveg'] = np.log10(M.cw_nveg.clip(lower=1)); M['woody'] = M.fl_woody.fillna(M.cu_woody).fillna(M.wc_woody)
for t in ('10', '1000'):
    ref = M[f'pn{t}_union'].std(); M[f'lost{t}_union'] = M[f'pn{t}_union'] - M[f'cur{t}_union']
    for c in ('pn', 'cur', 'lost'): M[f'z_{c}{t}'] = M[f'{c}{t}_union'] / ref
OLD = ['AFRICA', 'ASIA-TEMPERATE', 'ASIA-TROPICAL', 'EUROPE']; C = ['logmap', 'mat', 'lognveg']; rows = []
def irls(X, y, pen):
    b = np.zeros(X.shape[1]); b[-1] = np.log(y.mean() / (1 - y.mean()))
    for it in range(200):
        p = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30))); g = X.T @ (y - p) - pen * b; H = X.T @ (X * (p * (1 - p))[:, None]) + np.diag(pen)
        step = np.linalg.lstsq(H, g, rcond=None)[0]; s = 1.0
        if np.abs(step).max() > 5: s = 5 / np.abs(step).max()
        b = b + s * step
        if np.abs(g).max() < 1e-8: break
    p = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30))); H = X.T @ (X * (p * (1 - p))[:, None]) + np.diag(pen)
    return b, p, np.linalg.pinv(H), float(np.abs(X.T @ (y - p) - pen * b).max()), it
def fit(tag, d, xs, fes=('family', 'cw_source'), y='cw_spiny'):
    d = d.dropna(subset=[y] + xs + ['region']).copy()
    if 'family' in fes:
        fam = d.groupby('family')[y].agg(['mean', 'size']); d = d[d.family.isin(fam.index[(fam['mean'] > 0) & (fam['mean'] < 1)])]
    for how in ('ml', 'levels with both outcomes', 'ridge'):
        e = d
        if how == 'levels with both outcomes':
            for fe in fes:
                for _ in range(3):
                    v = e[fe].astype(str); lev = v.where(v.map(v.value_counts()) >= 20, '_other'); mm = e.groupby(lev)[y].mean(); e = e[lev.map(mm).between(1e-9, 1 - 1e-9)]
        X = e[xs].astype(float).copy(); dum = []
        for fe in fes:
            v = e[fe].astype(str); keep = v.map(v.value_counts()) >= 20
            G = pd.get_dummies(v.where(keep, '_other'), prefix=fe, drop_first=True, dtype=float); dum += list(G.columns); X = pd.concat([X, G], axis=1)
        X = X.loc[:, X.std() > 0]; X['const'] = 1.0; cols = list(X.columns); Xv = X.values; yv = e[y].values.astype(float)
        pen = np.array([1.0 if (how == 'ridge' and c in dum) else 0.0 for c in cols])
        b, p, bread, grad, it = irls(Xv, yv, pen)
        sc = Xv * (yv - p)[:, None]; g = pd.factorize(e.region)[0]; S = np.zeros((g.max() + 1, Xv.shape[1])); np.add.at(S, g, sc); se = np.sqrt(np.diag(bread @ (S.T @ S) @ bread))
        dmax = max([abs(b[cols.index(c)]) for c in dum if c in cols] or [0])
        for x in xs:
            k = cols.index(x); rows.append(dict(model=tag, fit=how, term=x, n=len(e), n_pos=int(yv.sum()), iterations=it, max_abs_score=grad, max_abs_effect=dmax,
                                              coef=b[k], se=se[k], OR=np.exp(b[k]), OR_lo=np.exp(b[k] - 1.96 * se[k]), OR_hi=np.exp(b[k] + 1.96 * se[k])))
        k = cols.index(xs[0]); print(f'{tag} | {how}: n={len(e)} {xs[0]} OR {np.exp(b[k]):.3f} ({np.exp(b[k]-1.96*se[k]):.3f}, {np.exp(b[k]+1.96*se[k]):.3f}) max effect {dmax:.1f} score {grad:.1e}', flush=True)
    pd.DataFrame(rows).to_csv('out/herb_r4.tsv', sep='\t', index=False, float_format='%.5g')
fit('present-natural richness', M, ['z_pn10'] + C)
fit('current richness', M, ['z_cur10'] + C)
fit('current and lost richness', M, ['z_cur10', 'z_lost10'] + C)
fit('Old World', M[M.continent.isin(OLD)], ['z_pn10'] + C)
fit('New World and Australasia', M[~M.continent.isin(OLD)], ['z_pn10'] + C)
fit('woody species', M[M.woody == 1], ['z_pn10'] + C)
fit('herbivores of at least 1,000 kg', M, ['z_pn1000'] + C)
fit('no family effects', M, ['z_pn10'] + C, fes=('cw_source',))
fit('family effects, no source effects', M, ['z_pn10'] + C, fes=('family',))
fit('one global source (WFO)', M[M.cw_source == 'wfo'], ['z_pn10'] + C, fes=('family',))
Af = M[(M.continent == 'AFRICA') & (M.n_continents == 1)]
fit('Africa, woody species, current richness', Af[Af.woody == 1], ['z_cur10'] + C)
fit('Africa, current richness', Af, ['z_cur10'] + C)
# ---- species without a flora statement of spines against curated data ----
d = M.dropna(subset=['cw_spiny', 'cu_spiny']).copy(); out = []
def audit(tag, e):
    a = e[e.cu_spiny == 1]; b_ = e[e.cu_spiny == 0]; n0 = e[e.cw_spiny == 0]
    out.append(dict(set=tag, species=len(e), curated_spiny=len(a), flora_states_spines_of_curated_spiny=a.cw_spiny.mean() if len(a) else np.nan,
                    flora_states_spines_of_curated_unarmed=b_.cw_spiny.mean() if len(b_) else np.nan, curated_spiny_among_flora_without=n0.cu_spiny.mean() if len(n0) else np.nan, flora_without=len(n0)))
audit('all', d)
q = d.z_pn10.quantile([1 / 3, 2 / 3]).values
audit('lowest third of herbivore richness', d[d.z_pn10 <= q[0]]); audit('middle third', d[(d.z_pn10 > q[0]) & (d.z_pn10 <= q[1])]); audit('highest third', d[d.z_pn10 > q[1]])
for c in sorted(d.continent.dropna().unique()): audit(c, d[d.continent == c])
pd.DataFrame(out).to_csv('out/spiny_audit.tsv', sep='\t', index=False, float_format='%.4g'); print(pd.DataFrame(out).round(3).to_string())
# does the miss rate follow herbivore richness, within family? logistic of flora statement on richness among curated-spiny species
a = d[d.cu_spiny == 1].dropna(subset=['z_pn10', 'logmap', 'mat']); import statsmodels.api as sm
m = sm.Logit(a.cw_spiny.values, sm.add_constant(a[['z_pn10', 'logmap', 'mat']].astype(float))).fit(disp=0)
print('flora states spines among curated-spiny species, per SD of herbivore richness: OR', np.exp(m.params['z_pn10']).round(3), np.exp(m.conf_int().loc['z_pn10']).round(3).tolist(), 'n', len(a))
open('out/spiny_audit_slope.txt', 'w').write(f"OR {np.exp(m.params['z_pn10']):.3f} lo {np.exp(m.conf_int().loc['z_pn10'][0]):.3f} hi {np.exp(m.conf_int().loc['z_pn10'][1]):.3f} n {len(a)}\n")
print('DONE')
