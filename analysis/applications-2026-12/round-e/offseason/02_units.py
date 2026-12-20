"""Step 2. Main flowering season per species x cell (shortest circular window with 90% of flowering observations 2008-2025) and
per species x cell x season-year counts of photographs and flowering photographs in season, in the late half of the off-season
(after the season end) and in the early half (before the next start). Variants: v50q90 (main), v50q80, v90q90 (score >= 0.9 everywhere).
Writes data/windows_<v>.parquet and data/units_<v>.parquet."""
import numpy as np, pandas as pd, lib
o = pd.read_parquet('data/obs_pairs.parquet'); P = pd.read_parquet('data/pairs.parquet'); NP_ = len(P)
pair = o.pair.values; doy = o.doy.values; year = o.year.values; fl = o.flower.values
for name, thr, q in [('v50q90', 50, 0.9), ('v50q80', 50, 0.8), ('v90q90', 90, 0.9)]:
    f = fl >= thr; s, L, n = lib.windows(pair[f], doy[f], NP_, q)
    W = P.copy(); W['s'] = s; W['L'] = L; W['nfl_thr'] = n; W.to_parquet(f'data/windows_{name}.parquet', index=False)
    py, ph, after, before = lib.position(doy, year, s[pair], L[pair])
    d = pd.DataFrame({'pair': pair, 'py': py, 'ph': ph})
    d['f'] = f; d['f30'] = fl >= 30; d['f50'] = fl >= 50; d['f70'] = fl >= 70; d['f90'] = fl >= 90; d['fr'] = o.fruit.values >= 55; d['bu'] = o.bud.values >= 50
    sub = np.where(ph == 1, np.minimum((after - 1) // 30, 3), np.where(ph == 2, 4 + np.minimum((before - 1) // 30, 3), -1))   # 0-3: 1-30, 31-60, 61-90, 91+ days after the end; 4-7 the same before the start
    g = d.groupby(['pair', 'py', 'ph']).agg(n=('f', 'size'), k=('f', 'sum'), k30=('f30', 'sum'), k50=('f50', 'sum'), k70=('f70', 'sum'), k90=('f90', 'sum'), kfr=('fr', 'sum'), kbu=('bu', 'sum')).reset_index()
    u = None
    for p_, tag in [(0, 'in'), (1, 'late'), (2, 'early')]:
        x = g[g.ph == p_].drop(columns='ph').rename(columns={c: f'{c}_{tag}' for c in ['n', 'k', 'k30', 'k50', 'k70', 'k90', 'kfr', 'kbu']})
        u = x if u is None else u.merge(x, on=['pair', 'py'], how='outer')
    d['sub'] = sub; h = d[d['sub'] >= 0].groupby(['pair', 'py', 'sub']).agg(n=('f', 'size'), k=('f', 'sum')).unstack('sub', fill_value=0); h.columns = [f'{a}_s{b}' for a, b in h.columns]
    u = u.merge(h.reset_index(), on=['pair', 'py'], how='left').fillna(0)
    u = u.merge(W[['pair', 'sp', 'cy', 'cx', 's', 'L']], on='pair')
    for c in u.columns:
        if c[0] in 'nk' and c not in ('nfl_thr',): u[c] = u[c].astype('int32')
    u.to_parquet(f'data/units_{name}.parquet', index=False)
    print(name, 'pairs', NP_, 'median window', np.median(L), 'pairs with window <= 180 d', int((L <= 180).sum()), 'units', len(u),
          'late photos', int(u.n_late.sum()), 'late flowering', int(u.k_late.sum()), 'in-season share', round(u.k_in.sum() / u.n_in.sum(), 3), 'late share', round(u.k_late.sum() / u.n_late.sum(), 3), 'early share', round(u.k_early.sum() / u.n_early.sum(), 3), flush=True)
