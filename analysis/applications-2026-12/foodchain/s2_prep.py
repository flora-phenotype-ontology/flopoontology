"""GBIF Lepidoptera observations (download 10.15468/dl.qjgpe4) -> parquet with day of year and 2-degree cell."""
import pandas as pd, numpy as np, zipfile, pyarrow as pa, pyarrow.parquet as pq
z = zipfile.ZipFile('gbif/lepidoptera.zip'); f = z.open(z.namelist()[0]); w = None; n = 0; names = {}
for c in pd.read_csv(f, sep='\t', chunksize=4_000_000, quoting=3, dtype={'species': str, 'family': str, 'lifestage': str, 'datasetkey': str}, on_bad_lines='skip'):
    c = c.dropna(subset=['species', 'decimallatitude', 'decimallongitude', 'year', 'month', 'day'])
    d = pd.to_datetime(dict(year=c.year, month=c.month, day=c.day), errors='coerce'); c = c[d.notna()]; d = d[d.notna()]
    for s in c.species.unique():
        if s not in names: names[s] = len(names)
    st = c.lifestage.fillna('').str.lower(); stage = np.where(st.isin(['larva', 'caterpillar']), 1, np.where(st.isin(['pupa', 'egg']), 2, 0)).astype('int8')
    t = pa.table({'sp': c.species.map(names).astype('int32').values, 'year': c.year.astype('int16').values, 'doy': d.dt.dayofyear.astype('int16').values, 'lat': c.decimallatitude.astype('float32').values,
                  'lon': c.decimallongitude.astype('float32').values, 'stage': stage, 'inat': (c.datasetkey == '50c9509d-22c7-4a22-a47d-8c48425ef4a7').values})
    w = w or pq.ParquetWriter('lep_obs.parquet', t.schema); w.write_table(t); n += len(c)
w.close(); fam = None
pd.DataFrame({'sp': list(names.values()), 'species': list(names.keys())}).to_csv('lep_species.tsv', sep='\t', index=False); print(n, 'observations', len(names), 'species')
