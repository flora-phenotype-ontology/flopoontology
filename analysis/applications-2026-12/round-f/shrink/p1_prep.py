"""Sheet table without outcomes: date, place, herbarium, image size and source, detector scores, climate windows."""
import numpy as np, pandas as pd
from shlib import *
P = pd.read_csv(H + 'ibex/pilot-records.tsv', sep='\t', dtype=str, keep_default_na=False, quoting=3,
                usecols=['gbifID', 'species', 'genus', 'family', 'institutionCode', 'countryCode', 'stateProvince', 'decimalLatitude', 'decimalLongitude', 'coordinateUncertaintyInMeters', 'elevation', 'year', 'month', 'day', 'startDayOfYear', 'endDayOfYear'])
P = P.rename(columns={'institutionCode': 'inst', 'countryCode': 'country', 'decimalLatitude': 'lat', 'decimalLongitude': 'lon', 'coordinateUncertaintyInMeters': 'unc', 'elevation': 'elev'})
for c in ('gbifID', 'year', 'month', 'day', 'lat', 'lon', 'unc', 'elev'): P[c] = pd.to_numeric(P[c], errors='coerce')
K = pd.read_csv(H + 'pilot-key.tsv', sep='\t', dtype=str, keep_default_na=False, quoting=3, usecols=['taxon', 'gbifID']); K['gbifID'] = pd.to_numeric(K.gbifID)
P = P.merge(K.drop_duplicates('gbifID'), on='gbifID', how='left')
n = {'records': len(P)}
rng = (P.startDayOfYear != '') & (P.endDayOfYear != '') & (P.startDayOfYear != P.endDayOfYear)
P['dated'] = P.year.between(1902, 2024) & P.month.between(1, 12) & P.day.between(1, 31) & ~rng
P['doy'] = pd.to_datetime(dict(year=P.year.where(P.dated, 2000), month=P.month.where(P.dated, 1), day=P.day.where(P.dated, 1)), errors='coerce').dt.dayofyear
P.loc[~P.dated, 'doy'] = np.nan
bad = P.lat.isna() | P.lon.isna() | ((P.lat.abs() < 1e-6) & (P.lon.abs() < 1e-6)) | (P.lat.abs() > 90) | (P.lon.abs() > 180); P.loc[bad, ['lat', 'lon']] = np.nan
a = pd.read_csv('data/done-images.tsv', sep='\t', header=None, names=['gbifID', 'w', 'h', 'bytes', 'ow', 'oh']); a['src'] = 'publisher'
b = pd.read_csv('data/done-images-gbif.tsv', sep='\t', header=None, names=['gbifID', 'w', 'h', 'bytes', 'ow', 'oh']); b['src'] = 'gbif-cache'
I = pd.concat([a, b]).drop_duplicates('gbifID'); P = P.merge(I, on='gbifID', how='left')
S = pd.read_csv(H + 'detector/scores-all.tsv', sep='\t').rename(columns={'flower': 'det_fl', 'fruit': 'det_fr'}).drop_duplicates('gbifID'); P = P.merge(S, on='gbifID', how='left')
g = P.lat.notna() & P.dated; G = P[g]
la, lo = G.lat.values, G.lon.values; tend = ((G.year.values - 1901) * 12 + G.month.values - 1).astype(int)
for mths in (3, 6, 12):
    at, ap, nt = window(la, lo, tend, mths); P.loc[g, f'aT{mths}'] = at; P.loc[g, f'aP{mths}'] = ap; P.loc[g, f'nT{mths}'] = nt
at, ap, nt = window(la, lo, tend + 12, 6); P.loc[g, 'aT6_lead'] = at; P.loc[g, 'aP6_lead'] = ap          # placebo: the same months one year after collection
at, ap, nt = window(la, lo, tend - 12, 6); P.loc[g, 'aT6_lag'] = at                                       # the year before (carry-over)
mat, anp, warm = site(la, lo); P.loc[g, 'mat'] = mat; P.loc[g, 'annP'] = anp; P.loc[g, 'warmT'] = warm
P['cy'] = np.floor(P.lat / 2); P['cx'] = np.floor(P.lon / 2)
P = P.drop(columns=['startDayOfYear', 'endDayOfYear'])
for c in ('species', 'genus', 'family', 'inst', 'country', 'stateProvince', 'taxon', 'src'): P[c] = P[c].fillna('').astype(str)
P.to_parquet('data/sheets.parquet', index=False)
n.update(dated=int(P.dated.sum()), dated_located=int(g.sum()), with_image=int(P.w.notna().sum()), with_detector=int(P.det_fl.notna().sum()), with_aT6=int(P.aT6.notna().sum()))
print(n); print(P[['aT3', 'aT6', 'aT12', 'aT6_lead', 'aP6', 'mat', 'annP', 'w', 'h', 'det_fl']].describe().T)
print(P.groupby('src').agg(n=('w', 'size'), w=('w', 'median'), h=('h', 'median'), year=('year', 'median')))
