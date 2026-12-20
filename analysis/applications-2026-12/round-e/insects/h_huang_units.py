"""Units in the design of Huang et al. 2026 (doi:10.1098/rspb.2026.1381): Europe (lon -15..36, lat 32..72), 1-degree cells, calendar year, species x cell x year
with >= 5 records on >= 3 dates; 10th, 50th, 90th percentile of the day of year. Lepidoptera: all GBIF human observations (our download); plants: photographs
scored as flowering (>= 0.5). Our data start in 2008 (their period: 2000-2024), so 2008-2024 is used. Usage: h_huang_units.py lep|plant"""
import sys, numpy as np, pandas as pd, pyarrow.parquet as pq
from lib import PD
which = sys.argv[1]; src = PD + ('foodchain/lep_obs.parquet' if which == 'lep' else 'flowering/data/obs.parquet'); pf = pq.ParquetFile(src); NBK = 16; cols = ['sp', 'year', 'doy', 'lat', 'lon'] + (['flower'] if which == 'plant' else []); out = []; eff = []; S = {}
for bk in range(NBK):
    K = []; D = []
    for k in range(pf.metadata.num_row_groups):
        d = pf.read_row_group(k, columns=cols).to_pandas(); d = d[(d.year >= 2008) & (d.year <= 2024) & (d.lon >= -15) & (d.lon < 36) & (d.lat >= 32) & (d.lat < 72)]
        cell = (np.floor(d.lat.values).astype(np.int64) + 90) * 360 + np.floor(d.lon.values).astype(np.int64) + 180
        if bk == 0: u, c = np.unique(cell * 32 + d.year.values - 2000, return_counts=True); eff.append(pd.Series(c, index=u))
        m = (d.sp.values % NBK == bk) & ((d.flower.values >= 0.5) if which == 'plant' else True); K.append((d.sp.values[m].astype(np.int64) * 64800 + cell[m]) * 32 + d.year.values[m] - 2000); D.append(d.doy.values[m].astype(np.int16))
    key = np.concatenate(K); doy = np.concatenate(D); del K, D
    if len(key) == 0: continue
    o = np.lexsort((doy, key)); ks = key[o]; ds = doy[o].astype(np.float32); del key, doy, o; new = np.r_[True, ks[1:] != ks[:-1]]; st = np.flatnonzero(new); n = np.diff(np.r_[st, len(ks)]); nd = np.add.reduceat((new | np.r_[True, ds[1:] != ds[:-1]]).astype(np.int64), st)
    def q(p):
        x = p * (n - 1); lo = np.floor(x).astype(np.int64); hi = np.minimum(lo + 1, n - 1); return ds[st + lo] * (1 - (x - lo)) + ds[st + hi] * (x - lo)
    sp = ks // 32 // 64800; ang = ds * (2 * np.pi / 365); t = pd.DataFrame({'sp': sp, 's': np.sin(ang), 'c': np.cos(ang)}).groupby('sp').agg(s=('s', 'sum'), c=('c', 'sum'), n=('s', 'size'))
    for a, r in t.iterrows(): S[a] = (r.s, r.c, r.n)
    g = pd.DataFrame({'sp': sp[st], 'cell': (ks[st] // 32) % 64800, 'year': ks[st] % 32 + 2000, 'n': n, 'ndates': nd, 'q10': q(.1), 'q50': q(.5), 'q90': q(.9)}); out.append(g[(g.n >= 5) & (g.ndates >= 3)]); print(bk, len(ks), len(out[-1]), flush=True)
g = pd.concat(out); c = pd.DataFrame(S, index=['s', 'c', 'n']).T; c['conc'] = np.hypot(c.s, c.c) / c.n; g['conc'] = g.sp.map(c.conc); e = pd.concat(eff).groupby(level=0).sum(); g['eff'] = (g.cell * 32 + g.year - 2000).map(e)
g['lat'] = g.cell // 360 - 90 + 0.5; g['lon'] = g.cell % 360 - 180 + 0.5; g['w'] = g.q90 - g.q10; g.to_parquet(f'hu_{which}.parquet', index=False); print(which, len(g), 'units', g.sp.nunique(), 'species', g.cell.nunique(), 'cells')
