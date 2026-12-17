import sys, numpy as np, pandas as pd, statsmodels.api as sm
r = pd.read_csv(sys.argv[1], sep='\t'); r = r[(r.n >= 30)]
r['logn'] = np.log10(r.n); r['early_excess'] = r.before - r['after']; r['eff_excess'] = r.before_all - r.after_all; r['foc'] = (r.source == 'eflora-foc') * 1.0
X = ['dT', 'baseT', 'lat', 'L', 'logn', 'eff_excess', 'foc']
r = r.dropna(subset=X + ['q10', 'end_off']); rows = []
for src in ['eflora-fna', 'eflora-foc', 'both']:
    for kind in ['month', 'any']:
        x = r if src == 'both' else r[r.source == src]
        if kind == 'month': x = x[x.kind == 'month']
        if len(x) < 150: continue
        for y in ['q10', 'before', 'early_excess', 'end_off', 'after']:
            for fe in [False, True]:
                xx = x.copy(); cols = [c for c in X if xx[c].std() > 0]
                if fe:
                    xx = xx[xx.groupby('genus').taxon.transform('size') >= 2]
                    xx[cols + [y]] = xx[cols + [y]] - xx.groupby('genus')[cols + [y]].transform('mean')
                m = sm.OLS(xx[y], sm.add_constant(xx[cols])).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(xx.genus)[0]})
                ci = m.conf_int().loc['dT']
                rows.append(dict(source=src, kind=kind, y=y, genusFE=fe, n=len(xx), b_dT=m.params['dT'], lo=ci[0], hi=ci[1], p=m.pvalues['dT'], sd_dT=x.dT.std()))
o = pd.DataFrame(rows); o.to_csv('dose.tsv', sep='\t', index=False)
pd.set_option('display.width', 200); print(o.round(4).to_string(index=False))
