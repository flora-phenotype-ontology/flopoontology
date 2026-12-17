import numpy as np, pandas as pd, statsmodels.api as sm
P = 'PAPER_D/'
pl = pd.read_csv('plants.tsv', sep='\t'); st = pd.read_csv('REPO/local-corpora/trait-vision/applications/species-traits.tsv', sep='\t')
t = pd.read_csv(P + 'threat/model_table.tsv.gz', sep='\t', usecols=['taxon_name', 'log_countries', 'n_photo']).rename(columns={'taxon_name': 'taxon'})
d = st.merge(t, on='taxon').merge(pl, on='taxon', how='inner'); d['woody'] = (d.growth == 'woody') * 1.0; d.loc[d.growth.isna(), 'woody'] = np.nan
d['insects'] = d.lepidoptera + d['other insect']; d['logph'] = np.log10(d.n_photo.fillna(0) + 1); d['logst'] = np.log10(d.studies)
print(len(d), 'plant species with consumers and flora traits'); rows = []
def fit(y, x, tag, ctl=('log_countries', 'logph', 'abslat', 'logst')):
    z = d.dropna(subset=[x] + list(ctl)).copy(); z = z[z.groupby('family').taxon.transform('size') >= 5]; z['yy'] = np.log2(z[y] + 1)
    if z[x].nunique() > 2: z[x] = (z[x] - z[x].mean()) / z[x].std()
    cols = ['yy', x] + list(ctl); f = z[cols] - z.groupby('family')[cols].transform('mean')
    m = sm.OLS(f.yy, f[[x] + list(ctl)]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(z.family)[0]}); ci = m.conf_int().loc[x]
    rows.append(dict(consumers=y, trait=x, controls=tag, n=len(z), pct=100 * (2 ** m.params[x] - 1), lo=100 * (2 ** ci[0] - 1), hi=100 * (2 ** ci[1] - 1), p=m.pvalues[x]))
for y in ['lepidoptera', 'insects', 'bird', 'mammal']:
    for x in ['woody', 'height', 'leaf_area', 'hairy', 'spiny', 'succulent', 'annual', 'fleshy_fruit', 'seed_length', 'fruit_length']:
        fit(y, x, 'range, photographs, latitude, studies'); 
        if x in ('hairy', 'spiny', 'fleshy_fruit', 'leaf_area'): fit(y, x, 'same without studies', ('log_countries', 'logph', 'abslat'))
o = pd.DataFrame(rows); o.to_csv('trait_consumers.tsv', sep='\t', index=False); pd.set_option('display.width', 200); print(o.round(3).to_string(index=False))
# fruiting response of plants that birds eat
g = pd.read_parquet('fruit_groups.parquet'); tx = pd.read_csv('../flowering/data/obs-taxa.tsv', sep='\t').rename(columns={'species_taxon_id': 'sp'}); g = g.merge(tx, on='sp').merge(pl[['taxon', 'bird', 'lepidoptera']], on='taxon', how='left')
g['birdfood'] = (g.bird.fillna(0) >= 3) * 1.0; N = g[(g.lat >= 30) & (g.lat < 65)]
for tag, z in [('eaten by 3+ bird species', N[N.birdfood == 1]), ('fleshy and eaten by 3+ bird species', N[(N.birdfood == 1) & (N.fleshy == 1)]), ('no bird records', N[N.bird.fillna(0) == 0])]:
    gid = pd.factorize(z.sp.astype(str) + '_' + z.cy.astype(str) + '_' + z.cx.astype(str))[0]; cols = ['q10', 'anomT', 'anomP', 'yr', 'logn', 'logeff']; x = z[cols] - z[cols].groupby(gid).transform('mean')
    m = sm.OLS(x.q10, x[cols[1:]]).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(z.sp)[0]}); ci = m.conf_int().loc['anomT']
    print(f'fruiting onset, N 30-65, {tag}: {m.params["anomT"]:.2f} d/C ({ci[0]:.2f}, {ci[1]:.2f}); {z.sp.nunique()} species, {len(z)} units')
