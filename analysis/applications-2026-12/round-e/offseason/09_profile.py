"""Step 9. Flowering share of photographs by 10-day steps around the start and around the end of the main season, in the warmest and the
coldest third of years of each species x cell (thirds of the spring anomaly for the start, of the late-period anomaly for the end). N 30-65.
Writes results/profile.tsv."""
import numpy as np, pandas as pd, lib
U = pd.read_parquet('data/U_v50q90.parquet'); U = U[(U.latc >= 30)]
o = pd.read_parquet('data/obs_pairs.parquet', columns=['pair', 'year', 'doy', 'flower']); W = U[['pair', 's', 'L']].drop_duplicates('pair'); o = o.merge(W, on='pair')
d = np.minimum(o.doy.values, 365) - 1; t = (d - o.s.values) % 365; L = o.L.values; fl = o.flower.values >= 50; sy = o.year.values - (d < o.s.values)
out = []
def side(rel, py, tcol, lab, ok):
    x = pd.DataFrame({'pair': o.pair.values[ok], 'py': py[ok], 'bin': np.floor(rel[ok] / 10).astype(int) * 10 + 5, 'f': fl[ok]})
    u = U[['pair', 'py', tcol, 'complete']].dropna(); u = u[u.complete & (u.groupby('pair').py.transform('count') >= 6)]; r = u.groupby('pair')[tcol].rank(pct=True); u['third'] = np.where(r <= 1 / 3, 'coldest third', np.where(r > 2 / 3, 'warmest third', 'middle'))
    x = x.merge(u[['pair', 'py', 'third', tcol]], on=['pair', 'py']); g = x.groupby(['third', 'bin']).agg(n=('f', 'size'), k=('f', 'sum'), T=(tcol, 'mean')).reset_index(); g['share'] = g.k / g.n; g['se'] = np.sqrt(g.share * (1 - g.share) / g.n); g['side'] = lab; out.append(g)
# around the end: days after the end (negative = still in season); late half only on the positive side
M = 365 - L; rel_end = t - L; ok = (rel_end >= -40) & (rel_end < np.minimum(M / 2, 150)); side(rel_end.astype(float), sy, 'T', 'end', ok)
# around the start: days relative to the start (negative = before); early half only on the negative side; season year of the season that follows
rel_start = np.where(t < L, t, t - 365).astype(float); ok = (rel_start >= -np.minimum(M / 2, 150)) & (rel_start < 40); side(rel_start, np.where(t < L, sy, sy + 1), 'Tspr', 'start', ok)
P = pd.concat(out); P.to_csv(lib.OUT + 'profile.tsv', sep='\t', index=False, float_format='%.5f'); print(P[P.third != 'middle'].pivot_table(index=['side', 'bin'], columns='third', values=['share', 'n']).round(3).to_string())
