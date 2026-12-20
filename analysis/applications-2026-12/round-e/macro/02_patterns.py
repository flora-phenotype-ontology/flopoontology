#!/usr/bin/env python
"""Canonical patterns re-estimated per layer, with reweighting to the WCVP species pool and a genus cluster bootstrap.
usage: 02_patterns.py [B]   -> out/patterns.tsv, out/pattern_diffs.tsv"""
import sys
from lib import *
B = int(sys.argv[1]) if len(sys.argv) > 1 else 300
M = load(); U = M[M.abslat.notna() & M.mat.notna() & M.region.notna()].copy()
print('universe (WCVP accepted species with a native range and climate):', len(U), flush=True)
allg = pd.Index(sorted(U.genus.unique())); rng = np.random.default_rng(1)
WS = [np.bincount(rng.integers(0, len(allg), len(allg)), minlength=len(allg)).astype(float) for _ in range(B)]
U['lat10'] = U.abslat / 10; U['mat10'] = U.mat / 10
U['high'] = np.where(U.abslat < 15, 0.0, np.where((U.abslat >= 45), 1.0, np.nan))
MODELS = {'latitude': (['lat10'], ['per 10 deg latitude']), 'climate': (['mat10', 'logmap'], ['per 10 C MAT', 'per log10 MAP']),
          'bands': (['high'], ['>=45 deg minus <15 deg'])}
TRAITS = SIZES + CATS + ['seed_mass']
rows = []; drows = []; wrows = []
for t in TRAITS:
    if t == 'seed_mass':
        for l in ('fl', 'pl', 'ph', 'd3'): U[l + '_' + t] = np.nan
    S = {}
    for k in ['A', 'B', 'C', 'F', 'Fx', 'P', 'FP', 'Cd3']: U['y_' + k] = layers(U, t, k)
    # weights
    for k in ['A', 'B', 'C', 'F']:
        for tag, lev in (('w', LEVELS), ('wl', LEVELS_LF)):
            smp = U['y_' + k].notna().values
            if smp.sum() < 50: U[f'{tag}_{k}'] = 0.0; continue
            w, share = weights(U, smp, lev); U[f'{tag}_{k}'] = w
            wrows.append(dict(trait=t, set=k, scheme=tag, n=int(smp.sum()), ess=w[smp].sum() ** 2 / (w[smp] ** 2).sum(), max_w=w.max(), **{'lev%d' % i: round(s, 4) for i, s in enumerate(share)}))
    names = {'A': 'curated', 'B': 'curated+flora', 'C': 'all layers', 'F': 'flora only', 'Fx': 'flora, species without curated value', 'P': 'predicted only',
             'FP': 'flora+predicted (no curated values)', 'Cd3': 'curated+flora+DINOv3 photo'}
    specs = {names[k]: (U, 'y_' + k, False, None) for k in names}
    for k in ['A', 'B', 'C', 'F']:
        specs[names[k] + ', reweighted'] = (U, 'y_' + k, False, 'w_' + k)
        specs[names[k] + ', reweighted with life form'] = (U, 'y_' + k, False, 'wl_' + k)
        specs[names[k] + ', within genus'] = (U, 'y_' + k, True, None)
    # same species, two sources
    for a, b, na_, nb in (('cu', 'fl', 'curated', 'flora'), ('fl', 'ph', 'flora', 'photo'), ('cu', 'ph', 'curated', 'photo'), ('fl', 'd3', 'flora', 'DINOv3 photo')):
        if 'cu_' + t not in U and 'cu' in (a, b): continue
        both = U[U[a + '_' + t].notna() & U[b + '_' + t].notna()]
        specs[f'same species {na_}&{nb}: {na_}'] = (both, a + '_' + t, False, None); specs[f'same species {na_}&{nb}: {nb}'] = (both, b + '_' + t, False, None)
    if t in ('woody', 'annual'): specs['WCVP life form (reference)'] = (U, 'wc_' + t, False, None)
    for mname, (xc, labs) in MODELS.items():
        res = fitsets(specs, xc, allg, WS)
        for name, r in res.items():
            for j, lab in enumerate(labs):
                lo, hi = np.nanpercentile(r['boots'][:, j], [2.5, 97.5]) if np.isfinite(r['est'][j]) else (np.nan, np.nan)
                rows.append(dict(trait=t, model=mname, coef=lab, set=name, est=r['est'][j], lo=lo, hi=hi, n=r['n'], n_genera=r['ng'], ess=round(r['ess'])))
        pairs = [('all layers', 'curated'), ('curated+flora', 'curated'), ('flora only', 'curated'), ('flora+predicted (no curated values)', 'curated'),
                 ('curated, reweighted', 'curated'), ('curated, reweighted with life form', 'curated'), ('all layers, reweighted', 'curated'), ('all layers, reweighted', 'curated, reweighted'),
                 ('all layers, reweighted with life form', 'curated, reweighted with life form'), ('flora only, reweighted', 'curated, reweighted'),
                 ('all layers, within genus', 'curated, within genus'), ('flora only, within genus', 'curated, within genus'),
                 ('same species curated&flora: flora', 'same species curated&flora: curated'), ('same species flora&photo: photo', 'same species flora&photo: flora'),
                 ('same species curated&photo: photo', 'same species curated&photo: curated'), ('curated', 'WCVP life form (reference)'), ('all layers', 'WCVP life form (reference)'),
                 ('curated, reweighted', 'WCVP life form (reference)'), ('all layers, reweighted', 'WCVP life form (reference)')]
        for a, b in pairs:
            if a not in res or b not in res: continue
            for j, lab in enumerate(labs):
                d = res[a]['boots'][:, j] - res[b]['boots'][:, j]; e = res[a]['est'][j] - res[b]['est'][j]
                if not np.isfinite(e): continue
                lo, hi = np.nanpercentile(d, [2.5, 97.5]); p = 2 * min(np.mean(d <= 0), np.mean(d >= 0))
                drows.append(dict(trait=t, model=mname, coef=lab, a=a, b=b, diff=e, lo=lo, hi=hi, p_boot=p, ratio=res[a]['est'][j] / res[b]['est'][j], n_a=res[a]['n'], n_b=res[b]['n']))
    # global means (levels): mean of y per set, unweighted and reweighted
    for name, (d, ycol, fe, wcol) in specs.items():
        if fe: continue
        y = d[ycol]; ok = y.notna().values; w = d[wcol].values[ok] if wcol else np.ones(ok.sum())
        if ok.sum() < 50: continue
        gid = allg.get_indexer(d.genus[ok]); sy = np.bincount(gid, weights=w * y.values[ok], minlength=len(allg)); sw = np.bincount(gid, weights=w, minlength=len(allg))
        bs = np.array([(ww @ sy) / (ww @ sw) for ww in WS]); lo, hi = np.percentile(bs, [2.5, 97.5])
        rows.append(dict(trait=t, model='mean', coef='mean (log10 or share)', set=name, est=sy.sum() / sw.sum(), lo=lo, hi=hi, n=int(ok.sum()), n_genera=len(set(gid)), ess=round(w.sum() ** 2 / (w ** 2).sum())))
    print(t, 'done', flush=True)
    pd.DataFrame(rows).to_csv('out/patterns.tsv', sep='\t', index=False, float_format='%.4f'); pd.DataFrame(drows).to_csv('out/pattern_diffs.tsv', sep='\t', index=False, float_format='%.4f')
pd.DataFrame(rows).to_csv('out/patterns.tsv', sep='\t', index=False, float_format='%.4f')
pd.DataFrame(drows).to_csv('out/pattern_diffs.tsv', sep='\t', index=False, float_format='%.4f')
pd.DataFrame(wrows).to_csv('out/weights.tsv', sep='\t', index=False, float_format='%.4f')
