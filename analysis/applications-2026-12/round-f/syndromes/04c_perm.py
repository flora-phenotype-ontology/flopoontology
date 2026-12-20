#!/usr/bin/env python
"""H5 permutation and country-level view (replaces the slow last two blocks of 04_herbivores.py, same definitions).
Permutation: herbivore values shuffled among botanical countries within continents (1,000 times); statistic = coefficient
of the linear probability model within family (x source), rainfall and temperature partialled out.
Country level: log(observed / expected spinescent species), expected from family (x source) rates; Spearman correlations and a
regression on herbivore richness and rainfall with a bootstrap over continents-by-region blocks.
Output out/herb_perm.tsv, out/herb_country_<layer>.tsv, out/herb_country_summary.tsv"""
import numpy as np, pandas as pd, scipy.sparse as sp
from scipy.stats import spearmanr
rng = np.random.default_rng(2)
M = pd.read_parquet('data/species2.parquet'); A = pd.read_parquet('data/areas.parquet').dropna(subset=['area'])
Hc = pd.read_csv('out/herbivores_by_country.tsv', sep='\t').set_index('area'); Hc['lost10_union'] = Hc.pn10_union - Hc.cur10_union
A = A[A.area.isin(Hc.index[Hc.pn10_union.notna()]) & A.taxon.isin(M.index)]
areas = sorted(A.area.unique()); ai = {a: i for i, a in enumerate(areas)}; taxa = M.index; ti = pd.Series(np.arange(len(taxa)), index=taxa)
W = sp.csr_matrix((np.ones(len(A)), (ti[A.taxon].values, A.area.map(ai).values)), shape=(len(taxa), len(areas)))
rs = np.asarray(W.sum(1)).ravel(); W = sp.diags(1 / np.maximum(rs, 1)) @ W; has = rs > 0
cont = A.drop_duplicates('area').set_index('area').continent.reindex(areas).values
M['lognveg'] = np.log10(M.cw_nveg.clip(lower=1))
perm = []
for y, fes, ctl in (('cw_spiny', ['family', 'cw_source'], ['logmap', 'mat', 'lognveg']), ('ph_spiny', ['family'], ['logmap', 'mat']), ('cu_spiny', ['family'], ['logmap', 'mat'])):
    ok = (M[[y] + ctl].notna().all(axis=1) & has).values; d = M[ok]; g = d[fes].astype(str).agg('|'.join, axis=1); Wd = W[ok]
    def resid(v):
        v = v - pd.Series(v).groupby(g.values).transform('mean').values; return v
    Xc = np.column_stack([resid(d[c].values.astype(float)) for c in ctl]); yy = resid(d[y].values.astype(float)); yy = yy - Xc @ np.linalg.lstsq(Xc, yy, rcond=None)[0]
    def coef(vec):
        x = resid(Wd @ vec); x = x - Xc @ np.linalg.lstsq(Xc, x, rcond=None)[0]; return float(x @ yy / (x @ x))
    for term in ('pn10_union', 'cur10_union', 'lost10_union'):
        v = Hc[term].reindex(areas).values.astype(float); obs = coef(v); null = []
        for _ in range(1000):
            p = v.copy()
            for c in np.unique(cont):
                ix = np.flatnonzero(cont == c); p[ix] = v[rng.permutation(ix)]
            null.append(coef(p))
        null = np.array(null)
        perm.append(dict(outcome=y, term=term, n=int(ok.sum()), change_in_share_per_14_species=obs * 14.35, null_mean=null.mean() * 14.35, null_lo=np.percentile(null, 2.5) * 14.35, null_hi=np.percentile(null, 97.5) * 14.35,
                         p=(np.sum(np.abs(null - null.mean()) >= abs(obs - null.mean())) + 1) / 1001)); print(perm[-1], flush=True)
pd.DataFrame(perm).to_csv('out/herb_perm.tsv', sep='\t', index=False, float_format='%.5f')
CC = pd.read_csv('/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/applications/colour-countries.tsv', sep='\t', usecols=['country', 'mat', 'logmap', 'abslat']).rename(columns={'country': 'area'})
A2 = pd.read_parquet('data/areas.parquet').dropna(subset=['area']); summ = []
for y, strata in (('cw_spiny', ['family', 'cw_source']), ('ph_spiny', ['family']), ('cu_spiny', ['family'])):
    d = M.dropna(subset=[y]).copy(); d['exp'] = d.groupby(strata)[y].transform('mean')
    a = A2[['taxon', 'area', 'continent']].merge(d[[y, 'exp']], left_on='taxon', right_index=True)
    c = a.groupby(['area', 'continent']).agg(n=(y, 'size'), obs=(y, 'sum'), exp=('exp', 'sum')).reset_index().merge(Hc.reset_index(), on='area', how='left').merge(CC, on='area', how='left')
    c['log_ratio'] = np.log((c.obs + 0.5) / (c.exp + 0.5)); c.to_csv(f'out/herb_country_{y}.tsv', sep='\t', index=False, float_format='%.4f')
    c = c[(c.n >= 100) & (c.exp > 3)].dropna(subset=['pn10_union', 'logmap'])
    for x in ('pn10_union', 'cur10_union', 'lost10_union', 'pn1000_union', 'pn10_mean', 'logmap', 'mat'):
        r, p = spearmanr(c[x], c.log_ratio); summ.append(dict(layer=y, countries=len(c), predictor=x, spearman=r, p_naive=p))
    # regression log_ratio ~ herbivores (per 14 species) + log rainfall, bootstrap over continents x 20-degree latitude blocks
    c['blk'] = c.continent + (c.abslat // 20).astype(int).astype(str); X = np.column_stack([np.ones(len(c)), c.pn10_union / 14.35, c.logmap]); b = np.linalg.lstsq(X, c.log_ratio, rcond=None)[0]
    blks = c.blk.unique(); bs = []
    for _ in range(1000):
        pick = rng.choice(blks, len(blks)); cc = pd.concat([c[c.blk == q] for q in pick]); Xb = np.column_stack([np.ones(len(cc)), cc.pn10_union / 14.35, cc.logmap]); bs.append(np.linalg.lstsq(Xb, cc.log_ratio, rcond=None)[0])
    bs = np.array(bs)
    for j, nm in ((1, 'regression: herbivores per 14 species (with rainfall)'), (2, 'regression: log10 rainfall (with herbivores)')):
        summ.append(dict(layer=y, countries=len(c), predictor=nm, coef=b[j], lo=np.percentile(bs[:, j], 2.5), hi=np.percentile(bs[:, j], 97.5)))
S = pd.DataFrame(summ); S.to_csv('out/herb_country_summary.tsv', sep='\t', index=False, float_format='%.4f'); print(S.round(3).to_string(index=False))
