#!/usr/bin/env python
"""Prediction error against flora values (and curated values) on species that have both: shrinkage toward the mean and
leakage of latitude and climate at fixed truth. -> out/shrinkage.tsv
For sizes: pred = a + b*truth (b < 1 = shrinkage); SD ratio; pred = a + b*truth + c*lat10 (c = leak per 10 degrees).
For binary traits: prevalence, sensitivity, specificity, and the latitude coefficient of pred at fixed truth (linear probability)."""
from lib import *
M = load(); U = M[M.abslat.notna() & M.mat.notna()].copy(); U['lat10'] = U.abslat / 10; U['mat10'] = U.mat / 10
allg = pd.Index(sorted(U.genus.unique())); rng = np.random.default_rng(2)
WS = [np.bincount(rng.integers(0, len(allg), len(allg)), minlength=len(allg)).astype(float) for _ in range(300)]
rows = []
def ci(r, j): return (*np.nanpercentile(r['boots'][:, j], [2.5, 97.5]),)
for t in SIZES + CATS:
    for truth, tn in (('fl', 'flora'), ('cu', 'curated')):
        for pred, pn in (('ph', 'photo BioCLIP 2'), ('d3', 'photo DINOv3')):
            if truth + '_' + t not in U: continue
            d = U[U[truth + '_' + t].notna() & U[pred + '_' + t].notna()].copy()
            if len(d) < 200: continue
            d['truth'] = d[truth + '_' + t]; d['pred'] = d[pred + '_' + t]
            r1 = fitsets({'a': (d, 'pred', False, None)}, ['truth'], allg, WS)['a']
            r2 = fitsets({'a': (d, 'pred', False, None)}, ['truth', 'lat10'], allg, WS)['a']
            r3 = fitsets({'a': (d, 'pred', False, None)}, ['truth', 'mat10', 'logmap'], allg, WS)['a']
            row = dict(trait=t, truth=tn, prediction=pn, n=len(d), slope_on_truth=r1['est'][0], slope_lo=ci(r1, 0)[0], slope_hi=ci(r1, 0)[1],
                       leak_lat10=r2['est'][1], leak_lo=ci(r2, 1)[0], leak_hi=ci(r2, 1)[1], leak_mat10=r3['est'][1], leak_mat_lo=ci(r3, 1)[0], leak_mat_hi=ci(r3, 1)[1],
                       leak_logmap=r3['est'][2], leak_map_lo=ci(r3, 2)[0], leak_map_hi=ci(r3, 2)[1], mean_truth=d.truth.mean(), mean_pred=d.pred.mean())
            if t in SIZES:
                row.update(sd_truth=d.truth.std(), sd_pred=d.pred.std(), sd_ratio=d.pred.std() / d.truth.std(), pearson=np.corrcoef(d.truth, d.pred)[0, 1])
            else:
                row.update(sensitivity=d.pred[d.truth == 1].mean(), specificity=1 - d.pred[d.truth == 0].mean())
            rows.append(row)
R = pd.DataFrame(rows); R.to_csv('out/shrinkage.tsv', sep='\t', index=False, float_format='%.4f')
print(R[['trait', 'truth', 'prediction', 'n', 'slope_on_truth', 'sd_ratio', 'leak_lat10', 'leak_lo', 'leak_hi', 'leak_mat10', 'leak_logmap', 'mean_truth', 'mean_pred', 'sensitivity', 'specificity']].round(3).to_string())
