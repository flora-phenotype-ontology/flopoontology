"""Independent check of lib2.fit: the same M1 model (species x cell and cell x year effects) by explicit dummy variables in
statsmodels on one 6-degree block, and the two-way clustered error against statsmodels' two-way cluster option."""
import numpy as np, pandas as pd, statsmodels.api as sm, lib2
g = lib2.north(lib2.load()); z = g[g.intro_cell.notna()].copy(); blk = z.groupby(z.by.map(lambda b: 0)).size()
z['b6'] = (np.floor(z.lat / 6) * 1000 + np.floor(z.lon / 6)).astype(int); vc = z[z.intro_cell == 1].b6.value_counts(); vc = vc[(z.b6.value_counts()[vc.index] < 7000)]; top = vc.index[0]; z = z[z.b6 == top].copy(); z['T_intro'] = z.anomT * z.intro_cell
print('block', top, 'units', len(z), 'species', z.sp.nunique(), 'introduced units', int(z.intro_cell.sum()))
r = lib2.fit(z, 'q10', ['anomT', 'T_intro', 'logn']); print('lib2     ', {k: round(v, 4) for k, v in r['b'].items()}, {k: round(v, 4) for k, v in r['se'].items()})
D = pd.concat([z[['anomT', 'T_intro', 'logn']].reset_index(drop=True), pd.get_dummies(z.gid.values, prefix='g', dtype=float), pd.get_dummies(z.cyid.values, prefix='c', dtype=float).iloc[:, 1:]], axis=1)
m = sm.OLS(z.q10.values, D).fit(cov_type='cluster', cov_kwds={'groups': [pd.factorize(z.sp)[0], pd.factorize(z.by)[0]], 'use_correction': False, 'df_correction': False})
print('dummies  ', m.params[:3].round(4).to_dict(), m.bse[:3].round(4).to_dict())
