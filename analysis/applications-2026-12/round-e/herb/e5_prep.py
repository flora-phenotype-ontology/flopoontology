"""One table of dated, georeferenced sheets: record labels (whole GBIF archive) and detector scores (pilot sheets)."""
import numpy as np, pandas as pd, datetime, json
L = pd.read_csv('ibex/labelled.tsv.gz', sep='\t', dtype={'institutionCode': str, 'countryCode': str, 'species': str, 'family': str}, keep_default_na=False, na_values=[''])
L = L.rename(columns={'speciesKey': 'spk', 'institutionCode': 'inst', 'flower': 'fl', 'fruit': 'fr'}); print('labelled, dated records', len(L))
P = pd.read_csv('ibex/pilot-records.tsv', sep='\t', dtype=str, keep_default_na=False, quoting=3,
                usecols=['gbifID', 'speciesKey', 'species', 'family', 'institutionCode', 'countryCode', 'decimalLatitude', 'decimalLongitude', 'year', 'month', 'day', 'startDayOfYear', 'endDayOfYear'])
n = dict(pilot_records=len(P))
for c in ('year', 'month', 'day', 'decimalLatitude', 'decimalLongitude', 'speciesKey', 'gbifID'): P[c] = pd.to_numeric(P[c], errors='coerce')
rng = (P.startDayOfYear != '') & (P.endDayOfYear != '') & (P.startDayOfYear != P.endDayOfYear)
P = P[P.year.notna() & P.month.notna() & P.day.notna() & ~rng & P.speciesKey.notna()]; n['pilot_full_date'] = len(P)
P['doy'] = pd.to_datetime(dict(year=P.year.clip(1700, 2026), month=P.month, day=P.day), errors='coerce').dt.dayofyear; P = P[P.doy.notna()]
P = P.rename(columns={'gbifID': 'gbifID', 'speciesKey': 'spk', 'institutionCode': 'inst', 'decimalLatitude': 'lat', 'decimalLongitude': 'lon'})
bad = P.lat.isna() | P.lon.isna() | ((P.lat.abs() < 1e-6) & (P.lon.abs() < 1e-6)); P.loc[bad, ['lat', 'lon']] = np.nan; n['pilot_dated_georeferenced'] = int((~bad).sum())
S = pd.read_csv('detector/scores-all.tsv', sep='\t').rename(columns={'flower': 'det_fl', 'fruit': 'det_fr'})
P = P.merge(S, on='gbifID', how='left'); n['pilot_dated_with_score'] = int(P.det_fl.notna().sum()); n['pilot_dated_georef_with_score'] = int((P.det_fl.notna() & P.lat.notna()).sum())
A = L.merge(P[['gbifID', 'det_fl', 'det_fr']], on='gbifID', how='left'); A['pilot'] = A.gbifID.isin(P.gbifID)
U = P[~P.gbifID.isin(L.gbifID) & P.det_fl.notna()].copy(); U['fl'] = -1; U['fr'] = -1; U['class'] = 'no label'; U['pilot'] = True; n['pilot_detector_only_dated'] = len(U)
cols = ['gbifID', 'spk', 'species', 'family', 'inst', 'countryCode', 'lat', 'lon', 'year', 'month', 'day', 'doy', 'fl', 'fr', 'class', 'det_fl', 'det_fr', 'pilot']
D = pd.concat([A[cols], U[cols]], ignore_index=True)
for c in ('spk', 'year', 'month', 'day', 'doy'): D[c] = D[c].astype('int32')
for c in ('species', 'family', 'inst', 'countryCode', 'class'): D[c] = D[c].astype(str)
D.to_parquet('sheets.parquet', index=False); n['table_rows'] = len(D); n['georeferenced'] = int(D.lat.notna().sum())
n['label_flower_georef'] = int(((D.fl == 1) & D.lat.notna()).sum()); n['label_fruit_only_georef'] = int(((D.fl == 0) & (D.fr == 1) & D.lat.notna()).sum()); n['label_sterile_georef'] = int(((D.fl == 0) & (D.fr == 0) & D.lat.notna()).sum())
print(json.dumps(n, indent=1)); json.dump(n, open('prep_counts.json', 'w'), indent=1)
print(D.groupby(pd.cut(D.year, [1700, 1850, 1900, 1950, 1990, 2030]), observed=True).agg(n=('fl', 'size'), fl=('fl', lambda x: (x == 1).sum())))
print('day of month == 1 share', (D.day == 1).mean(), 'Jan 1 share', ((D.day == 1) & (D.month == 1)).mean())
