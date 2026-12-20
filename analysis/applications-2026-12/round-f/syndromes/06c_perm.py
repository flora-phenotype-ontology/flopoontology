#!/usr/bin/env python
"""H6 permutations: bird richness (log10 species + 1) and latitude shuffled among botanical countries within continents
(1,000 times); statistic = linear-probability coefficient within family (x source), rainfall and temperature partialled out
(rainfall only for latitude). Output out/colour_perm.tsv"""
import numpy as np, pandas as pd, scipy.sparse as sp
rng = np.random.default_rng(6)
M = pd.read_parquet('data/species2.parquet'); A = pd.read_parquet('data/areas.parquet').dropna(subset=['area'])
B = pd.read_csv('out/birds_by_country.tsv', sep='\t').replace(-1, np.nan).set_index('area'); B['lbirds'] = np.log10(B[['Trochilidae', 'Nectariniidae', 'Meliphagidae']].sum(axis=1, min_count=3) + 1)
CC = pd.read_csv('/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/applications/colour-countries.tsv', sep='\t', usecols=['country', 'abslat']).set_index('country'); B['lat10'] = CC.abslat.reindex(B.index) / 10
A = A[A.area.isin(B.index[B.lbirds.notna() & B.lat10.notna()]) & A.taxon.isin(M.index)]
areas = sorted(A.area.unique()); ai = {a: i for i, a in enumerate(areas)}; ti = pd.Series(np.arange(len(M)), index=M.index)
W = sp.csr_matrix((np.ones(len(A)), (ti[A.taxon].values, A.area.map(ai).values)), shape=(len(M), len(areas))); rs = np.asarray(W.sum(1)).ravel(); W = sp.diags(1 / np.maximum(rs, 1)) @ W; has = rs > 0
cont = A.drop_duplicates('area').set_index('area').continent.reindex(areas).values
M['src'] = M.fl_colour_src.fillna('').str.split(r'[|,;]').str[0]
M['fl_redor'] = ((M.fl_red + M.fl_orange) > 0).astype(float).where(M.fl_colour.notna()); M['fl_bluepurple'] = ((M.fl_blue + M.fl_purple) > 0).astype(float).where(M.fl_colour.notna())
M['ph_redor'] = M.ph_colour.isin(['red', 'orange']).astype(float).where(M.ph_colour.notna()); M['ph_bluepurple'] = M.ph_colour.isin(['blue', 'purple']).astype(float).where(M.ph_colour.notna())
M['ph_red1'] = (M.ph_colour == 'red').astype(float).where(M.ph_colour.notna()); M['ph_white1'] = (M.ph_colour == 'white').astype(float).where(M.ph_colour.notna())
out = []
for y, fes, term, ctl in (('fl_redor', ['family', 'src'], 'lbirds', ['logmap', 'mat']), ('ph_redor', ['family'], 'lbirds', ['logmap', 'mat']), ('fl_red', ['family', 'src'], 'lbirds', ['logmap', 'mat']), ('ph_red1', ['family'], 'lbirds', ['logmap', 'mat']),
                          ('fl_tubular', ['family'], 'lbirds', ['logmap', 'mat']), ('fl_white', ['family', 'src'], 'lbirds', ['logmap', 'mat']),
                          ('fl_bluepurple', ['family', 'src'], 'lat10', ['logmap']), ('ph_bluepurple', ['family'], 'lat10', ['logmap']), ('fl_white', ['family', 'src'], 'lat10', ['logmap']), ('fl_yellow', ['family', 'src'], 'lat10', ['logmap']),
                          ('ph_white1', ['family'], 'lat10', ['logmap'])):
    ok = (M[[y] + ctl].notna().all(axis=1) & has).values; d = M[ok]; g = d[fes].astype(str).agg('|'.join, axis=1).values; Wd = W[ok]
    resid = lambda v: v - pd.Series(v).groupby(g).transform('mean').values
    Xc = np.column_stack([resid(d[c].values.astype(float)) for c in ctl]); yy = resid(d[y].values.astype(float)); yy = yy - Xc @ np.linalg.lstsq(Xc, yy, rcond=None)[0]
    def coef(vec):
        x = resid(Wd @ vec); x = x - Xc @ np.linalg.lstsq(Xc, x, rcond=None)[0]; return float(x @ yy / (x @ x))
    v = B[term].reindex(areas).values.astype(float); obs = coef(v); null = []
    for _ in range(1000):
        p = v.copy()
        for c in np.unique(cont):
            ix = np.flatnonzero(cont == c); p[ix] = v[rng.permutation(ix)]
        null.append(coef(p))
    null = np.array(null)
    out.append(dict(outcome=y, term=term, n=int(ok.sum()), mean_share=float(d[y].mean()), change_in_share_per_unit=obs, null_mean=null.mean(), null_lo=np.percentile(null, 2.5), null_hi=np.percentile(null, 97.5),
                    p=(np.sum(np.abs(null - null.mean()) >= abs(obs - null.mean())) + 1) / 1001)); print({k: (round(x, 4) if isinstance(x, float) else x) for k, x in out[-1].items()}, flush=True)
pd.DataFrame(out).to_csv('out/colour_perm.tsv', sep='\t', index=False, float_format='%.5f')
