"""Stream the GBIF bird download (10.15468/dl.wj3xta; species x 2-degree cell x day counts) into 16 parquet files by species."""
import zipfile, os, numpy as np, pandas as pd, pyarrow as pa, pyarrow.parquet as pq
os.makedirs('bird_buckets', exist_ok=True); z = zipfile.ZipFile('/home/leechuck/tmp/paper-d/foodchain/gbif/birds.zip'); W = {}; n = 0
cum = np.array([0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334])
for c in pd.read_csv(z.open(z.namelist()[0]), sep='\t', quoting=3, chunksize=4_000_000, dtype={'species': str, 'cy': 'float32', 'cx': 'float32', 'year': 'float32', 'month': 'float32', 'day': 'float32', 'n': 'float32'}):
    c = c.dropna(); mo = c.month.to_numpy().astype(int); dy = c.day.to_numpy().astype(int); ok = (mo >= 1) & (mo <= 12) & (dy >= 1) & (dy <= 31); c = c[ok]; mo = mo[ok]; dy = dy[ok]
    t = pd.DataFrame({'species': c.species.values, 'cy': c.cy.astype('int16').values, 'cx': c.cx.astype('int16').values, 'year': c.year.astype('int16').values,
                      'doy': (cum[mo - 1] + dy + (((c.year.to_numpy().astype(int) % 4) == 0) & (mo > 2))).astype('int16'), 'n': c.n.astype('int32').values})
    b = (pd.util.hash_array(t.species.to_numpy(dtype=object), categorize=True) % 16).astype(int)
    for k in range(16):
        tab = pa.Table.from_pandas(t[b == k], preserve_index=False)
        if k not in W: W[k] = pq.ParquetWriter(f'bird_buckets/{k}.parquet', tab.schema)
        W[k].write_table(tab)
    n += len(t); print(n, flush=True)
for w in W.values(): w.close()
open('bird_buckets/done', 'w').close(); print('done', n)
