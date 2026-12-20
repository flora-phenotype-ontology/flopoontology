"""GBIF download of bees and hoverflies (gbif/bees.zip) -> bees_obs.parquet (sp, year, doy, lat, lon, spec = preserved specimen, inat) and bees_species.tsv."""
import pandas as pd, numpy as np, zipfile, pyarrow as pa, pyarrow.parquet as pq
z = zipfile.ZipFile('gbif/bees.zip'); f = z.open(z.namelist()[0]); w = None; n = 0; names = {}; meta = {}; cnt = {}
for c in pd.read_csv(f, sep='\t', chunksize=2_000_000, quoting=3, dtype={'species': str, 'genus': str, 'family': str, 'basisofrecord': str, 'datasetkey': str}, on_bad_lines='skip'):
    c = c.dropna(subset=['species', 'decimallatitude', 'decimallongitude', 'year', 'month', 'day']); d = pd.to_datetime(dict(year=c.year, month=c.month, day=c.day), errors='coerce'); c = c[d.notna()]; d = d[d.notna()]
    for s, ge, fa in c[['species', 'genus', 'family']].drop_duplicates().itertuples(index=False):
        if s not in names: names[s] = len(names); meta[s] = (ge, fa)
    for k, v in c.groupby(['family', 'basisofrecord']).size().items(): cnt[k] = cnt.get(k, 0) + v
    t = pa.table({'sp': c.species.map(names).astype('int32').values, 'year': c.year.astype('int16').values, 'doy': d.dt.dayofyear.astype('int16').values, 'lat': c.decimallatitude.astype('float32').values,
                  'lon': c.decimallongitude.astype('float32').values, 'spec': (c.basisofrecord == 'PRESERVED_SPECIMEN').values, 'inat': (c.datasetkey == '50c9509d-22c7-4a22-a47d-8c48425ef4a7').values})
    w = w or pq.ParquetWriter('bees_obs.parquet', t.schema); w.write_table(t); n += len(c)
w.close(); pd.DataFrame({'sp': list(names.values()), 'species': list(names.keys()), 'genus': [meta[s][0] for s in names], 'family': [meta[s][1] for s in names]}).to_csv('bees_species.tsv', sep='\t', index=False)
print(n, 'records', len(names), 'species'); print(pd.Series(cnt).unstack().to_string())
