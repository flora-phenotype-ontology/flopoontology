"""Effort-weighted onset estimators (median weighted by 1/all-observation count of the same cell-year and week; bounded version floors the
effort curve at a tenth of its peak). Compares with unweighted median, same groups. Writes results/effort.json"""
import json, numpy as np, pandas as pd, flowlib as F
df = pd.read_parquet('data/obs.parquet', columns=['sp', 'year', 'doy', 'lat', 'lon', 'flower']); d8 = df[(df.year >= 2008) & (df.year <= 2025)]; del df
G = F.groups(d8, 0.5); Tm = F.load_cru(); out = {}
for on in ['med', 'wmed10', 'wmed']:
    g = G[G.n >= 10]; g = F.add_temperature(g, Tm, onset=on); lat = F.cell_center(g.cell.values)[0]; g = g[(lat >= 30) & (lat < 65)]
    g = g[g.groupby(['sp', 'cell']).year.transform('count') >= 5]
    for name, X in [('anom_only', [g.anom.values]), ('controls', [g.anom.values, g.year.values - 2016.5, np.log(g.n.values), g.logeff.values])]:
        b, se = F.fe_fit(g[on].values, np.column_stack(X), g.sp.astype(np.int64) * 16200 + g.cell, g.sp)
        out[f'{on}_{name}'] = dict(slope=float(b[0]), lo=float(b[0] - 1.96 * se[0]), hi=float(b[0] + 1.96 * se[0]), n_groups=int(len(g)))
    # how much does the estimator move with the seasonal effort curve itself? within-group SD of the estimator across years
    out[f'{on}_within_group_sd'] = float(g.groupby(['sp', 'cell'])[on].std().mean())
    print(on, out[f'{on}_controls'], out[f'{on}_within_group_sd'], flush=True)
json.dump(out, open('results/effort.json', 'w'), indent=1)
