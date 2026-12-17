"""Q6: plant form among small-ranged species of the regions whose climate moved furthest from its past variability."""
import numpy as np, pandas as pd, statsmodels.api as sm
t = pd.read_csv('REPO/local-corpora/trait-vision/applications/species-traits.tsv', sep='\t')
e = pd.read_csv('species_exposure.tsv.gz', sep='\t', usecols=['taxon', 'n_regions', 'dT', 'zT', 'dHot', 'dP', 'baseT'])
d = t.merge(e, on='taxon').dropna(subset=['zT']); print(len(d), 'species with flora traits and exposure; trait coverage:', d[['growth', 'annual', 'hairy', 'spiny', 'fleshy_fruit', 'climber', 'succulent', 'height', 'leaf_area', 'seed_length', 'flower_diameter']].notna().mean().round(2).to_dict())
d['small'] = d.n_regions <= 2; q = d.zT.quantile(.75); d['exposed'] = d.small & (d.zT >= q)
print(f'small-ranged (1-2 regions): {d.small.mean():.1%}; exposed (small and top quartile of warming / SD, >= {q:.2f}): {d.exposed.mean():.1%}, {int(d.exposed.sum())} species')
d['woody'] = d.growth.isin(['woody']) * 1.0; d.loc[d.growth.isna(), 'woody'] = np.nan
rows = []
for x in ['woody', 'annual', 'hairy', 'spiny', 'fleshy_fruit', 'climber', 'succulent', 'height', 'leaf_area', 'seed_length', 'flower_diameter']:
    z = d.dropna(subset=[x, 'baseT']).copy(); z = z[z.groupby('family').taxon.transform('size') >= 5]
    if z[x].nunique() > 2: z[x] = (z[x] - z[x].mean()) / z[x].std()
    for tag, sub, y in [('exposed vs all others', z, 'exposed'), ('among small-ranged: high vs lower warming', z[z.small], 'exposed'), ('small-ranged vs widespread', z, 'small')]:
        f = sub.copy(); f['yy'] = f[y] * 1.0; cols = ['yy', x, 'baseT']; f[cols] = f[cols] - f.groupby('family')[cols].transform('mean')
        m = sm.OLS(f.yy, f[[x, 'baseT']]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(sub.family)[0]}); ci = m.conf_int().loc[x]
        rows.append(dict(trait=x, contrast=tag, n=len(sub), base_rate=sub[y].mean(), pp=100 * m.params[x], lo=100 * ci[0], hi=100 * ci[1], p=m.pvalues[x]))
o = pd.DataFrame(rows); o.to_csv('b4_traits.tsv', sep='\t', index=False); pd.set_option('display.width', 200); print(o.round(3).to_string(index=False))
# trait combinations held only by exposed species, against random sets of the same size
c = d.dropna(subset=['growth', 'height']).copy(); c['hc'] = pd.qcut(c.height, 4, labels=False)
for v in ['annual', 'climber', 'succulent', 'spiny', 'fleshy_fruit', 'hairy']: c[v] = c[v].fillna(-1)
c['combo'] = c.growth.astype(str) + '|' + c.hc.astype(str) + '|' + c[['annual', 'climber', 'succulent', 'spiny', 'fleshy_fruit', 'hairy']].astype(int).astype(str).agg('|'.join, axis=1)
def only(mask): return c.combo.nunique() - c.combo[~mask].nunique()
obs = only(c.exposed.values); rng = np.random.default_rng(0); k = int(c.exposed.sum())
nul_all = [only(np.isin(np.arange(len(c)), rng.choice(len(c), k, False))) for _ in range(300)]
sm_idx = np.where(c.small.values)[0]; nul_small = [only(np.isin(np.arange(len(c)), rng.choice(sm_idx, k, False))) for _ in range(300)]
print(f'\n{len(c)} species, {c.combo.nunique()} trait combinations; {k} exposed species hold {obs} combinations found in no other species; random sets of {k}: {np.mean(nul_all):.0f} ({np.percentile(nul_all,2.5):.0f}-{np.percentile(nul_all,97.5):.0f}); random small-ranged sets: {np.mean(nul_small):.0f} ({np.percentile(nul_small,2.5):.0f}-{np.percentile(nul_small,97.5):.0f})')
