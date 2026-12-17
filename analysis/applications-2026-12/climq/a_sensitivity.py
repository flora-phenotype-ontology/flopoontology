"""Q1, Q3 (space vs time), Q7 (plant side): flowering-time sensitivity per species against threat, naturalisation, pollinator profile."""
import numpy as np, pandas as pd, statsmodels.api as sm
P = 'PAPER_D/'
s = pd.read_csv(P + 'flowering/data/species_traits_slopes.tsv', sep='\t')
mu = np.average(s.slope, weights=1 / s.se**2); tau2 = max(np.var(s.slope) - np.mean(s.se**2), 1e-6)
s['shr'] = mu + (s.slope - mu) * tau2 / (tau2 + s.se**2); s['adv'] = -(s.shr - s.shr.mean()) / s.shr.std()  # advance per C, SD units, shrunk
print(f'{len(s)} species; mean slope {mu:.2f} d/C; between-species SD {tau2**.5:.2f}; mean se {s.se.mean():.2f}; reliability {tau2/(tau2+np.mean(s.se**2)):.2f}')
t = pd.read_csv(P + 'threat/model_table.tsv.gz', sep='\t', usecols=['taxon_name', 'y', 'bachman_pred', 'log_countries', 'island_only']).rename(columns={'taxon_name': 'taxon'})
i = pd.read_csv(P + 'invasion/response.tsv', sep='\t', usecols=['taxon', 'n_native', 'naturalised']); g = pd.read_csv(P + 'invasion/glonaf_response.tsv', sep='\t')
p = pd.read_csv(P + 'polrisk/table.tsv', sep='\t', usecols=['taxon', 'ngroups', 'log_taxa', 'log_records', 'log_studies', 'vert', 'bee_only'])
d = s.merge(t, on='taxon', how='left').merge(i, on='taxon', how='left').merge(g, on='taxon', how='left').merge(p, on='taxon', how='left')
d['log_native'] = np.log10(d.n_native.clip(lower=1)); d['glonaf'] = (d.glonaf_regions > 0) * 1.0; d['logn'] = np.log10(d.n_obs); d['genus'] = d.taxon.str.split().str[0]
d['logit_bach'] = np.log(d.bachman_pred.clip(.01, .99) / (1 - d.bachman_pred.clip(.01, .99)))
d['woody'] = (d.growth == 'woody') * 1.0; d['early'] = -(d.mean_onset - d.mean_onset.mean()) / d.mean_onset.std()
rows = []
def fit(y, x, ctl, logit, tag, fe=None, sub=None):
    z = d if sub is None else d[sub]; z = z.dropna(subset=[y, x] + ctl)
    if fe:
        z = z[z.groupby(fe).taxon.transform('size') >= 2].copy(); cols = [y, x] + ctl
        if logit: return
        z[cols] = z[cols] - z.groupby(fe)[cols].transform('mean')
    X = sm.add_constant(z[[x] + ctl])
    m = (sm.Logit(z[y], X).fit(disp=0) if logit else sm.OLS(z[y], X).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(z.genus)[0]}))
    b, (lo, hi) = m.params[x], m.conf_int().loc[x]
    if logit: b, lo, hi = np.exp([b, lo, hi])
    rows.append(dict(test=tag, outcome=y, predictor=x, model=('logit OR' if logit else 'OLS b') + (f' within {fe}' if fe else ''), n=len(z), events=int(z[y].sum()) if logit else '', est=b, lo=lo, hi=hi, p=m.pvalues[x]))
C = ['logn', 'abslat', 'woody']
fit('y', 'adv', C + ['log_countries'], True, 'Q1 threat'); fit('logit_bach', 'adv', C + ['log_countries'], False, 'Q1 predicted threat'); fit('logit_bach', 'adv', C + ['log_countries'], False, 'Q1 predicted threat', 'genus')
fit('log_countries', 'adv', C, False, 'Q1 range size'); fit('log_countries', 'adv', C, False, 'Q1 range size', 'genus')
for y in ('naturalised', 'glonaf'): fit(y, 'adv', C + ['log_native'], True, 'Q1 naturalisation')
fit('naturalised', 'early', C + ['log_native'], True, 'Q1 early flowering'); fit('y', 'early', C + ['log_countries'], True, 'Q1 early flowering')
fit('adv', 'early', C, False, 'Q3 early flowerers respond more'); fit('adv', 'early', C, False, 'Q3 early flowerers respond more', 'genus')
d['gen'] = np.nan; k = d.ngroups.notna(); d.loc[k, 'gen'] = sm.OLS(d.ngroups[k], sm.add_constant(d.loc[k, ['log_records', 'log_studies']])).fit().resid; d['gen'] /= d.gen.std()
for x in ('gen', 'bee_only', 'vert'): fit('adv', x, C + ['log_studies', 'early'], False, 'Q7 pollinator profile'); 
fit('adv', 'gen', C + ['log_studies', 'early'], False, 'Q7 pollinator profile', 'genus')
o = pd.DataFrame(rows); o.to_csv('a_results.tsv', sep='\t', index=False); pd.set_option('display.width', 220); print(o.round(3).to_string(index=False))
# Q3: across-space slope against across-year slope
sp = pd.read_csv(P + 'flowering/results/species_slopes_space_for_time.tsv', sep='\t').rename(columns={'slope': 'space', 'se': 'se_space'})
q = s.merge(sp, on='sp'); w = 1 / (q.se**2 + q.se_space**2)
r = np.corrcoef(q.slope, q.space)[0, 1]; good = q[(q.se < 2) & (q.se_space < 2)]
m = sm.WLS(q.slope, sm.add_constant(q.space), weights=w).fit()
print(f'\nQ3 space vs time: {len(q)} species; mean temporal {np.average(q.slope, weights=1/q.se**2):.2f}, mean spatial {np.average(q.space, weights=1/q.se_space**2):.2f} d/C; r {r:.2f}; precise species (both se<2, n={len(good)}) r {np.corrcoef(good.slope, good.space)[0,1]:.2f}; WLS slope {m.params.iloc[1]:.2f} ({m.conf_int().iloc[1,0]:.2f},{m.conf_int().iloc[1,1]:.2f})')
