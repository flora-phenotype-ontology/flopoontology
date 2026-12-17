import numpy as np, pandas as pd, statsmodels.api as sm
R = 'REPO/'; P = 'PAPER_D/'
t = pd.read_csv(P + 'threat/model_table.tsv.gz', sep='\t', usecols=['taxon_name', 'y', 'n_regions']).rename(columns={'taxon_name': 'taxon'}).dropna(subset=['y'])
n = pd.read_csv(R + 'local-corpora/wcvp/raw/wcvp_names.csv', sep='|', usecols=['plant_name_id', 'taxon_rank', 'taxon_status', 'taxon_name'], dtype=str); n = n[(n.taxon_rank == 'Species') & (n.taxon_status == 'Accepted')]
w = pd.read_csv(R + 'local-corpora/wcvp/raw/wcvp_distribution.csv', sep='|', usecols=['plant_name_id', 'area_code_l3', 'continent', 'introduced', 'extinct', 'location_doubtful'], dtype={'plant_name_id': str})
w = w[(w.introduced == 0) & (w.extinct == 0) & (w.location_doubtful == 0)].merge(n, on='plant_name_id').rename(columns={'taxon_name': 'taxon'})
k = w.groupby('taxon').area_code_l3.transform('size'); e = w[k == 1].merge(t, on='taxon')  # single-region endemics with an assessment
r = pd.read_csv('region_exposure.tsv', sep='\t'); r['island'] = r.cells <= 4
g = e.groupby(['area_code_l3', 'continent']).agg(assessed=('y', 'size'), threatened=('y', 'mean')).reset_index().merge(r, left_on='area_code_l3', right_on='code').dropna(subset=['dT'])
tot = w[k == 1].groupby('area_code_l3').size().rename('endemics'); g = g.merge(tot, left_on='code', right_index=True); g['share_assessed'] = g.assessed / g.endemics
g = g[g.assessed >= 20]; g['abslat'] = np.nan
print(len(g), 'regions with 20+ assessed single-region endemics;', int(g.assessed.sum()), 'species')
for x in ['dT', 'dHot', 'zT', 'dP']:
    z = (g[x] - g[x].mean()) / g[x].std()
    for tag, C in [('alone', []), ('+ baseline temperature, island, share assessed', ['baseT', 'island', 'share_assessed']), ('+ continent', ['baseT', 'island', 'share_assessed', 'cont'])]:
        X = pd.DataFrame({'x': z}); 
        for c in C:
            if c == 'cont': X = X.join(pd.get_dummies(g.continent, drop_first=True, dtype=float))
            else: X[c] = g[c].astype(float)
        m = sm.WLS(g.threatened, sm.add_constant(X), weights=np.sqrt(g.assessed)).fit(cov_type='HC3'); ci = m.conf_int().loc['x']
        print(f'{x:5s} {tag:48s} {100*m.params["x"]:6.1f} points per SD ({100*ci[0]:.1f}, {100*ci[1]:.1f}) p={m.pvalues["x"]:.3g}')
print(g.sort_values('dT')[['name', 'continent', 'assessed', 'threatened', 'dT']].round(2).iloc[[0,1,2,3,-4,-3,-2,-1]].to_string(index=False))
g.to_csv('b3_regions.tsv', sep='\t', index=False)
