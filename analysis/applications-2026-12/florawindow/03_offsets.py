"""Flowering photographs against the flora's flowering window, per species; warming since 1961-1990 where the species is photographed."""
import sys, json, numpy as np, pandas as pd, netCDF4 as nc
THR = float(sys.argv[1]) if len(sys.argv) > 1 else 0.9
d = pd.read_parquet('obs_region.parquet'); tx = pd.read_csv('../flowering/data/obs-taxa.tsv', sep='\t').rename(columns={'species_taxon_id': 'sp'})
d = d.merge(tx, on='sp'); d['source'] = np.where(d.region == 1, 'eflora-foc', 'eflora-fna')
w = pd.read_csv('windows.tsv', sep='\t'); w = w[w.source.isin(['eflora-foc', 'eflora-fna']) & (w.scope == 'fl') & (w.n_months <= 6)]
w = w.sort_values('n_months').drop_duplicates(['taxon', 'source'])
d = d.merge(w[['taxon', 'source', 'kind', 'start', 'end', 'n_months']], on=['taxon', 'source'])
FIRST = np.array([0, 1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335]); LAST = np.array([0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334, 365])
S = FIRST[d.start.values]; L = d.n_months.values * 30.4
rel = (d.doy.values - S) % 365; rel = np.where(rel > 365 - (365 - L) / 2, rel - 365, rel)  # days after window start; outside days go to the nearer edge
d['rel'] = rel; d['before'] = rel < 0; d['after'] = rel > L; d['L'] = L
# climate: CRU TS 4.10, change of the mean temperature of the 3 months ending in the window's first month, 2011-2025 minus 1961-1990
ds = nc.Dataset('climate/cru_ts4.10.1901.2025.tmp.dat.nc'); T = ds['tmp']; lat0, lon0 = -89.75, -179.75
def clim(y0, y1):
    a = np.ma.filled(T[(y0 - 1901) * 12:(y1 - 1901 + 1) * 12].astype('float32'), np.nan); return a.reshape(-1, 12, a.shape[1], a.shape[2]).mean(0)
old, new = clim(1961, 1990), clim(2011, 2025)
i = np.clip(((d.lat.values - lat0) / 0.5).round().astype(int), 0, 359); j = np.clip(((d.lon.values - lon0) / 0.5).round().astype(int), 0, 719)
m0 = d.start.values - 1
dT = np.zeros(len(d), 'float32'); base = np.zeros(len(d), 'float32'); dTann = (new - old).mean(0)[i, j]
for k in range(3):
    mm = (m0 - k) % 12; dT += (new[mm, i, j] - old[mm, i, j]) / 3; base += old[mm, i, j] / 3
d['dT'] = dT; d['baseT'] = base; d['dTann'] = dTann
f = d[d.flower >= THR]
g = f.groupby(['taxon', 'source', 'kind', 'start', 'end', 'n_months'])
r = g.agg(n=('rel', 'size'), q10=('rel', lambda x: np.quantile(x, 0.1)), q50=('rel', 'median'), q90=('rel', lambda x: np.quantile(x, 0.9)), before=('before', 'mean'), after=('after', 'mean'),
          dT=('dT', 'mean'), baseT=('baseT', 'mean'), dTann=('dTann', 'mean'), lat=('lat', 'mean'), L=('L', 'first')).reset_index()
allobs = d.groupby(['taxon', 'source']).agg(n_all=('rel', 'size'), before_all=('before', 'mean'), after_all=('after', 'mean')).reset_index()  # observer effort outside the window
r = r.merge(allobs, on=['taxon', 'source']); r['end_off'] = r.q90 - r.L; r['genus'] = r.taxon.str.split().str[0]
r.to_csv(f'species_offsets_{THR}.tsv', sep='\t', index=False)
out = {}
for (src, kind), x in r[r.n >= 30].groupby(['source', 'kind']):
    out[f'{src}/{kind}'] = dict(species=len(x), median_n=float(x.n.median()), onset_minus_start_days=float(x.q10.median()), share_onset_before_start=float((x.q10 < 0).mean()),
        end_minus_end_days=float(x.end_off.median()), share_before=float(x.before.mean()), share_after=float(x['after'].mean()),
        all_obs_before=float(x.before_all.mean()), all_obs_after=float(x.after_all.mean()), dT=float(x.dT.mean()), dTann=float(x.dTann.mean()))
print(json.dumps(out, indent=1)); json.dump(out, open(f'summary_{THR}.json', 'w'), indent=1)
