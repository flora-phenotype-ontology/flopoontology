#!/usr/bin/env python
"""Sensitivity of the reweighted curated estimates (latitude slope) to the weighting scheme. -> out/weight_sensitivity.tsv
schemes: main (region x family x range, backoff at <2); cap50 (cells with more than 50 species per sampled species back off);
min5; coarse (continent x family x range first); trim99 (main weights cut at their 99th percentile);
bandlf (10-degree band x WCVP life-form class only, universe = species with a WCVP life form);
contlf (continent x life-form class x range class, same universe)."""
from lib import *
import lib
M = load(); U = M[M.abslat.notna() & M.mat.notna() & M.region.notna()].copy(); U['lat10'] = U.abslat / 10
allg = pd.Index(sorted(U.genus.unique())); rng = np.random.default_rng(1)
WS = [np.bincount(rng.integers(0, len(allg), len(allg)), minlength=len(allg)).astype(float) for _ in range(200)]
Uk = U[U.lfclass != 'unknown'].copy()
rows = []
for t in ['height', 'seed_length', 'seed_mass', 'fruit_length', 'leaf_area', 'fleshy']:
    for k, nm in (('A', 'curated'), ('F', 'flora only')):
        if t == 'seed_mass' and k == 'F': continue
        y = M['cu_' + t] if k == 'A' else M['fl_' + t]
        U['y'] = y.reindex(U.index); Uk['y'] = y.reindex(Uk.index); s = U.y.notna().values; sk = Uk.y.notna().values
        sch = {'main': weights(U, s)[0], 'cap50': weights(U, s, cap=50)[0], 'min5': weights(U, s, minn=5)[0], 'coarse': weights(U, s, LEVELS[1:])[0]}
        w = sch['main'].copy(); w[s] = np.minimum(w[s], np.quantile(w[s], 0.99)); sch['trim99'] = w
        specs = {'unweighted': (U, 'y', False, None)}
        for n, w in sch.items(): U['w_' + n] = w; specs[n] = (U, 'y', False, 'w_' + n)
        Uk['w_bandlf'] = weights(Uk, sk, [['band', 'lfclass'], ['lfclass'], ['all']])[0]; Uk['w_contlf'] = weights(Uk, sk, [['continent', 'lfclass', 'rangeclass'], ['continent', 'lfclass'], ['lfclass'], ['all']])[0]
        specs.update({'unweighted, life form known': (Uk, 'y', False, None), 'bandlf': (Uk, 'y', False, 'w_bandlf'), 'contlf': (Uk, 'y', False, 'w_contlf')})
        res = fitsets(specs, ['lat10'], allg, WS)
        for n, r in res.items():
            lo, hi = np.nanpercentile(r['boots'][:, 0], [2.5, 97.5]); base = res['unweighted, life form known' if n in ('bandlf', 'contlf') else 'unweighted']
            d = r['boots'][:, 0] - base['boots'][:, 0]
            rows.append(dict(trait=t, sample=nm, scheme=n, slope=r['est'][0], lo=lo, hi=hi, n=r['n'], ess=round(r['ess']), change=r['est'][0] - base['est'][0], change_lo=np.percentile(d, 2.5), change_hi=np.percentile(d, 97.5)))
    print(t, flush=True)
R = pd.DataFrame(rows); R.to_csv('out/weight_sensitivity.tsv', sep='\t', index=False, float_format='%.4f'); print(R.round(3).to_string())
