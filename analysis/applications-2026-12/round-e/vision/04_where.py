"""Task 2: balanced accuracy by region, climate, clade, growth form, range size, photographs, flora coverage."""
import pandas as pd, numpy as np, sys
from lib import *
B = 200
c = load_cat(['taxon', 'trait', 'set', 'ref', 'photo_top', 'photo_hit', 'photo_n', 'sheet_top', 'sheet_hit', 'sheet_n'])
sp = species()
sp['range'] = pd.cut(sp.n_areas, [0, 1, 3, 9, 1000], labels=['1 area', '2-3', '4-9', '10+']).astype(object)
sp['photos'] = pd.cut(sp.photographs, [0, 2, 9, 29, 99, 999, 1e9], labels=['1-2', '3-9', '10-29', '30-99', '100-999', '1000+']).astype(object)
sp['coverage'] = pd.cut(sp.cov_regional, [-1, 0.15, 0.5, 1.01], labels=['flora coverage <15%', '15-50%', '>50%']).astype(object)
sp['trop'] = np.where(sp.climate == 'unknown', None, np.where(sp.tropical, 'tropical', 'not tropical'))
sp['described'] = np.where(sp.training_species == 1, 'in training', np.where(sp.has_flora, 'flora, not in training', 'no flora'))
sp['trop_described'] = sp.trop + ', ' + sp.described
big = sp.order.value_counts(); sp['order_big'] = sp.order.where(sp.order.isin(big.index[:40]))
VARS = ['continent', 'trop', 'climate', 'clade', 'order_big', 'growth', 'range', 'photos', 'coverage', 'described', 'trop_described']
c = c.merge(sp[['taxon'] + VARS], on='taxon', how='left')
rows = []
for s in ['flora', 'indep', 'austraits', 'gift', 'try']:
    for m in ['photo', 'sheet']:
        S = Scorer(c[c.set == s], m); d = S.d
        allb = S.ba()
        for v in VARS:
            if v == 'photos' and m == 'sheet': continue
            lv = [x for x, k in d[v].value_counts().items() if k >= 200 and x not in ('unknown', None)]
            if len(lv) < 2: continue
            masks = {x: (d[v] == x).values for x in lv}
            per = {x: S.ba(masks[x]) for x in lv}
            common = set.intersection(*[set(p) for p in per.values()]) if v not in ('order_big', 'trop_described', 'climate', 'growth') else None
            for x in lv:
                mk = masks[x]
                tr = sorted(common) if common else sorted(per[x])
                if not tr: continue
                f = lambda w: np.mean([S.ba(mk, w, traits=tr).get(t, np.nan) for t in tr])
                est = np.mean([per[x][t] for t in tr])
                # difference to the same traits on all species of the set (paired)
                ref = np.mean([allb.get(t, np.nan) for t in tr])
                bs = S.boot(lambda w: (np.nanmean(list(S.ba(mk, w, traits=tr).values())), np.nanmean(list(S.ba(None, w, traits=tr).values()))), B)
                lo, hi = np.nanpercentile(bs[:, 0], [2.5, 97.5]); dlo, dhi = np.nanpercentile(bs[:, 0] - bs[:, 1], [2.5, 97.5])
                rows.append(dict(set=s, model=m, variable=v, level=x, species=d.taxon[mk].nunique(), pairs=int(mk.sum()), traits=len(tr),
                                 ba=est, lo=lo, hi=hi, ba_all_same_traits=ref, diff=est - ref, dlo=dlo, dhi=dhi,
                                 hit=d.inset[mk].mean(), median_photos=d[m + '_n'][mk].median(), trait_list=','.join(tr)))
            print(s, m, v, flush=True)
            pd.DataFrame(rows).to_csv('results/where.tsv', sep='\t', index=False, float_format='%.4f')
