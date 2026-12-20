"""Counts of all and flowering observations per species x 2-degree cell x year x month, 2008-2025, all latitudes.
Writes data/counts.parquet (sp, cy, cx, year, month, A, F). Run: TMPDIR=./tmp venv-python 01_build.py"""
import numpy as np, pandas as pd, pyarrow.parquet as pq
pf = pq.ParquetFile('/home/leechuck/tmp/paper-d/flowering/data/obs.parquet')
cum = np.array([0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334, 366])
parts = []
for k in range(pf.metadata.num_row_groups):
    d = pf.read_row_group(k, columns=['sp', 'year', 'doy', 'lat', 'lon', 'flower']).to_pandas(); d = d[(d.year >= 2008) & (d.year <= 2025)]
    leap = ((d.year.values % 4) == 0) & (d.doy.values > 59); doy = d.doy.values - leap          # day 60 of a leap year stays in February
    month = np.searchsorted(cum, doy, side='left').clip(1, 12)                                  # doy 1..31 -> 1
    cy = np.floor(d.lat.values / 2).astype('int64'); cx = np.floor(d.lon.values / 2).astype('int64')
    key = ((d.sp.values.astype('int64') * 128 + (cy + 64)) * 256 + (cx + 128)) * 512 + (d.year.values - 2000) * 16 + month
    fl = (d.flower.values >= 0.5)
    u, inv = np.unique(key, return_inverse=True)
    parts.append(pd.DataFrame(dict(key=u, A=np.bincount(inv, minlength=len(u)), F=np.bincount(inv, fl, minlength=len(u)).astype('int64'))))
    if k % 10 == 0: print(k, len(d), flush=True)
g = pd.concat(parts).groupby('key', sort=True)[['A', 'F']].sum().reset_index(); k = g.key.values
g['month'] = (k % 16).astype('int8'); g['year'] = ((k % 512) // 16 + 2000).astype('int16'); k = k // 512
g['cx'] = (k % 256 - 128).astype('int16'); k = k // 256; g['cy'] = (k % 128 - 64).astype('int16'); g['sp'] = (k // 128).astype('int32')
g = g.drop(columns='key'); g['A'] = g.A.astype('int32'); g['F'] = g.F.astype('int32'); g.to_parquet('data/counts.parquet', index=False)
print(len(g), g.A.sum(), g.F.sum(), g.month.value_counts().sort_index().to_dict())
t = g[(g.cy >= -12) & (g.cy < 12)]; print('tropics rows', len(t), 'obs', t.A.sum(), 'flowering', t.F.sum(), 'species', t.sp.nunique())
