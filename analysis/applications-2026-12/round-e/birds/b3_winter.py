"""Per bird species: share of the records north of 22 N that fall in December-February (winter share) and their mean latitude in
June-July and December-January. A migrant with almost no winter records north of 22 N winters in the tropics or beyond (long distance)."""
import pandas as pd, numpy as np
rows = []
for k in range(16):
    d = pd.read_parquet(f'bird_buckets/{k}.parquet', columns=['species', 'cy', 'doy', 'n']); d = d[d.cy >= 11]; d['lat'] = d.cy * 2 + 1.0
    d['win'] = (d.doy >= 335) | (d.doy <= 59); d['dj'] = (d.doy >= 335) | (d.doy <= 31); d['jj'] = (d.doy >= 152) & (d.doy <= 212)
    for s, x in d.groupby('species'):
        rows.append(dict(species=s, n_north=int(x.n.sum()), winter_share=x.n[x.win].sum() / x.n.sum(), lat_summer=np.average(x.lat[x.jj], weights=x.n[x.jj]) if x.jj.any() else np.nan, lat_winter=np.average(x.lat[x.dj], weights=x.n[x.dj]) if x.dj.any() else np.nan))
pd.DataFrame(rows).to_csv('bird_winter.tsv', sep='\t', index=False); print(len(rows))
