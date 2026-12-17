"""Q8: does climate change in the native range relate to threat status beyond range size? Bachman et al. 2024 labels."""
import numpy as np, pandas as pd, statsmodels.api as sm
P = 'PAPER_D/'
t = pd.read_csv(P + 'threat/model_table.tsv.gz', sep='\t', usecols=['taxon_name', 'family', 'genus', 'y', 'log_countries', 'n_regions', 'n_continents', 'island_only', 'mat', 'logmap', 'abslat', 'lat_span', 'elev', 'genus_size', 'C_woody']).rename(columns={'taxon_name': 'taxon'})
e = pd.read_csv('species_exposure.tsv.gz', sep='\t', usecols=['taxon', 'dT', 'dHot', 'zT', 'dP', 'vel'])
d = t.merge(e, on='taxon').dropna(subset=['y', 'dT', 'dHot', 'zT', 'dP', 'log_countries', 'mat', 'logmap', 'abslat']); d['drier'] = -d.dP; d['logvel'] = np.log10(d.vel.clip(lower=.1))
d['lr'] = np.log10(d.n_regions.clip(lower=1)); print(len(d), 'assessed species,', int(d.y.sum()), 'threatened')
C = ['log_countries', 'lr', 'island_only', 'mat', 'logmap', 'abslat']; rows = []
for x in ['dT', 'dHot', 'zT', 'drier', 'logvel']:
    z = d.dropna(subset=[x]).copy(); z['x'] = (z[x] - z[x].mean()) / z[x].std()
    for tag, sub in [('all', z), ('single region', z[z.n_regions == 1]), ('tropical |lat|<23.5', z[z.abslat < 23.5]), ('extratropical', z[z.abslat >= 23.5])]:
        Cs = [c for c in C if sub[c].std() > 1e-9]
        m = sm.Logit(sub.y, sm.add_constant(sub[['x'] + Cs])).fit(disp=0); ci = np.exp(m.conf_int().loc['x'])
        f = sub[sub.groupby('family').taxon.transform('size') >= 5].copy(); cols = ['y', 'x'] + Cs; f[cols] = f[cols] - f.groupby('family')[cols].transform('mean')
        l = sm.OLS(f.y, f[['x'] + Cs]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(f.family)[0]}); lc = l.conf_int().loc['x']
        rows.append(dict(exposure=x, subset=tag, n=len(sub), threatened=int(sub.y.sum()), OR_per_SD=np.exp(m.params['x']), lo=ci[0], hi=ci[1], within_family_pp=100 * l.params['x'], pp_lo=100 * lc[0], pp_hi=100 * lc[1], p_within=l.pvalues['x']))
o = pd.DataFrame(rows); o.to_csv('b2_assoc.tsv', sep='\t', index=False); pd.set_option('display.width', 220); print(o.round(3).to_string(index=False))
try:
    from sklearn.ensemble import HistGradientBoostingClassifier as H; from sklearn.model_selection import GroupKFold; from sklearn.metrics import roc_auc_score
    base = ['log_countries', 'lr', 'n_continents', 'island_only', 'mat', 'logmap', 'abslat', 'lat_span', 'elev', 'genus_size']; ex = ['dT', 'dHot', 'zT', 'dP', 'logvel']
    fam = pd.factorize(d.family)[0]; res = {}
    for name, cols in [('range', base), ('range + exposure', base + ex)]:
        pr = np.zeros(len(d))
        for seed in range(3):
            for tr, te in GroupKFold(5, shuffle=True, random_state=seed).split(d, d.y, fam):
                pr[te] += H(max_iter=300, learning_rate=0.06, random_state=seed).fit(d.iloc[tr][cols], d.y.iloc[tr]).predict_proba(d.iloc[te][cols])[:, 1] / 3
        res[name] = pr; print(name, 'AUC', round(roc_auc_score(d.y, pr), 4))
    rng = np.random.default_rng(0); fams = np.unique(fam); idx = {f: np.where(fam == f)[0] for f in fams}; g = []
    for _ in range(300):
        k = np.concatenate([idx[f] for f in rng.choice(fams, len(fams))]); g.append(roc_auc_score(d.y.values[k], res['range + exposure'][k]) - roc_auc_score(d.y.values[k], res['range'][k]))
    print('gain', round(np.mean(g), 4), np.percentile(g, [2.5, 97.5]).round(4))
except Exception as x: print('prediction skipped:', x)
