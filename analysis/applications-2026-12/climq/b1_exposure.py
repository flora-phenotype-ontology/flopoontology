"""Climate change per WGSRPD level-3 region (CRU TS 4.10, 2011-2025 minus 1961-1990) and per species over its native range (WCVP)."""
import json, numpy as np, pandas as pd, netCDF4 as nc, shapely
from shapely.geometry import shape
R = 'REPO/'
def clim(var, y0, y1):
    ds = nc.Dataset(f'../florawindow/climate/cru_ts4.10.1901.2025.{var}.dat.nc'); a = np.ma.filled(ds[var][(y0 - 1901) * 12:(y1 - 1901 + 1) * 12].astype('float32'), np.nan)
    return a.reshape(-1, 12, 360, 720)
t0, t1 = clim('tmp', 1961, 1990), clim('tmp', 2011, 2025); p0, p1 = clim('pre', 1961, 1990), clim('pre', 2011, 2025)
dT = t1.mean((0, 1)) - t0.mean((0, 1))
hot0 = t0.max(1).mean(0); hot1 = t1.max(1).mean(0); dHot = hot1 - hot0                     # warmest month of each year
sdT = t0.mean(1).std(0); zT = dT / sdT                                                    # warming in units of year-to-year SD (novelty of the climate)
dP = (p1.sum(1).mean(0) - p0.sum(1).mean(0)) / p0.sum(1).mean(0)                           # relative change of annual precipitation
base = t0.mean((0, 1)); lat = np.arange(-89.75, 90, 0.5); lon = np.arange(-179.75, 180, 0.5)
gy = np.gradient(base, axis=0) / 55.5; gx = np.gradient(base, axis=1) / (55.5 * np.cos(np.deg2rad(lat))[:, None]); grad = np.hypot(gx, gy)  # C per km
vel = np.abs(dT) / 50 * 10 / np.clip(grad, 1e-3, None)                                    # km per decade over ~50 years, gradient floored
X, Y = np.meshgrid(lon, lat); wgt = np.cos(np.deg2rad(Y)); rows = []
for f in json.load(open(R + 'config/wgsrpd-level3.geojson'))['features']:
    g = shape(f['geometry']); x0, y0, x1, y1 = g.bounds; j = (lon >= x0 - .5) & (lon <= x1 + .5); i = (lat >= y0 - .5) & (lat <= y1 + .5)
    m = shapely.contains_xy(g, X[np.ix_(i, j)], Y[np.ix_(i, j)]) & np.isfinite(dT[np.ix_(i, j)])
    if not m.any():
        c = g.representative_point(); ii, jj = np.abs(lat - c.y).argmin(), np.abs(lon - c.x).argmin(); m = None
    def avg(a):
        if m is None: return float(a[ii, jj])
        s = a[np.ix_(i, j)][m]; w = wgt[np.ix_(i, j)][m]; return float(np.nansum(s * w) / np.nansum(w * np.isfinite(s)))
    rows.append(dict(code=f['properties']['code'], name=f['properties']['name'], dT=avg(dT), dHot=avg(dHot), zT=avg(zT), dP=avg(dP), vel=avg(vel), baseT=avg(base), cells=0 if m is None else int(m.sum())))
r = pd.DataFrame(rows); r.to_csv('region_exposure.tsv', sep='\t', index=False)
print(r[['dT', 'dHot', 'zT', 'dP', 'vel']].describe().round(2)); print(r.sort_values('dT').tail(8)[['name', 'dT', 'dHot', 'zT', 'dP']].round(2).to_string(index=False)); print(r.sort_values('zT').tail(8)[['name', 'dT', 'zT']].round(2).to_string(index=False))
w = pd.read_csv(R + 'local-corpora/wcvp/raw/wcvp_distribution.csv', sep='|', usecols=['plant_name_id', 'area_code_l3', 'introduced', 'extinct', 'location_doubtful'])
w = w[(w.introduced == 0) & (w.extinct == 0) & (w.location_doubtful == 0)].merge(r, left_on='area_code_l3', right_on='code')
n = pd.read_csv(R + 'local-corpora/wcvp/raw/wcvp_names.csv', sep='|', usecols=['plant_name_id', 'taxon_rank', 'taxon_status', 'taxon_name', 'family'], dtype=str)
n = n[(n.taxon_rank == 'Species') & (n.taxon_status == 'Accepted')]; n['plant_name_id'] = n.plant_name_id.astype(int)
s = w.groupby('plant_name_id').agg(n_regions=('code', 'size'), dT=('dT', 'mean'), dHot=('dHot', 'mean'), zT=('zT', 'mean'), dP=('dP', 'mean'), vel=('vel', 'mean'), baseT=('baseT', 'mean'), dT_min=('dT', 'min')).reset_index().merge(n, on='plant_name_id')
s.rename(columns={'taxon_name': 'taxon'}).to_csv('species_exposure.tsv.gz', sep='\t', index=False); print(len(s), 'species;', s[['n_regions', 'dT', 'dHot', 'zT', 'dP']].describe().round(2).loc[['mean', '25%', '50%', '75%']])
