"""Reduce the per-observation table to the columns needed here (read-only source: ~/tmp/paper-d/flowering/data/obs.parquet).
Writes obs_small.parquet: sp, year, doy, cy, cx (2-degree cell indices), flower, fruit, bud as integer percent (0-100)."""
import numpy as np, pandas as pd, pyarrow as pa, pyarrow.parquet as pq, os
pf = pq.ParquetFile(os.path.expanduser('~/tmp/paper-d/flowering/data/obs.parquet')); w = None; n = 0
for k in range(pf.metadata.num_row_groups):
    d = pf.read_row_group(k, columns=['sp', 'year', 'doy', 'lat', 'lon', 'flower', 'fruit', 'bud']).to_pandas(); d = d[(d.year >= 2008) & (d.year <= 2025)]
    o = pd.DataFrame({'sp': d.sp.astype('int32'), 'year': d.year.astype('int16'), 'doy': d.doy.astype('int16'), 'cy': np.floor(d.lat / 2).astype('int8'), 'cx': np.floor(d.lon / 2).astype('int16')})
    for c in ['flower', 'fruit', 'bud']: o[c] = np.rint(d[c].fillna(0).values * 100).astype('uint8')
    t = pa.Table.from_pandas(o, preserve_index=False); w = w or pq.ParquetWriter('obs_small.parquet', t.schema, compression='zstd'); w.write_table(t); n += len(o)
w.close(); print(n)
