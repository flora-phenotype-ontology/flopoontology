"""Climate per 2-degree cell. Reads the 2-degree CRU TS 4.10 arrays of paper-e/sens (pre, tmp, tmn, tmx; Jan 1990 - Dec 2025) and
builds the same for cloud cover (cld, downloaded here). Writes data/clim_cells.parquet (climatology 1991-2020: annual rain, rainfall
seasonality and phase, temperature range and phase, cloud phase) and data/anom_<var>.npy (month, 90, 180) anomalies."""
import numpy as np, pandas as pd, netCDF4 as nc, gzip, shutil, os
S = '/mnt/data1/leechuck/paper-e/sens/data/'
if not os.path.exists('data/cru2_cld.npy'):
    f = 'cru/cld.nc'
    if not os.path.exists(f):
        with gzip.open(f + '.gz', 'rb') as a, open(f, 'wb') as b: shutil.copyfileobj(a, b)
    ds = nc.Dataset(f); out = []
    for y in range(1990, 2026):
        a = np.ma.filled(ds['cld'][(y - 1901) * 12:(y - 1900) * 12].astype('float32'), np.nan); out.append(np.nanmean(a.reshape(12, 90, 4, 180, 4), axis=(2, 4)))
    np.save('data/cru2_cld.npy', np.concatenate(out)); ds.close(); os.remove(f)
V = {v: np.load((S if v != 'cld' else 'data/') + f'cru2_{v}.npy') for v in ['pre', 'tmp', 'tmn', 'cld']}
print({v: a.shape for v, a in V.items()})
ang = (np.arange(12) + 0.5) * 2 * np.pi / 12
def vec(c):                                   # c: (12, 90, 180) non-negative; mean-vector length and phase in months (0-12, 0.5 = mid January)
    s = (c * np.sin(ang)[:, None, None]).sum(0); k = (c * np.cos(ang)[:, None, None]).sum(0); t = c.sum(0)
    return np.hypot(s, k) / np.where(t > 0, t, np.nan), (np.arctan2(s, k) * 12 / (2 * np.pi)) % 12
cl = {v: np.stack([a[12:372][m::12].mean(0) for m in range(12)]) for v, a in V.items()}     # 1991-2020
out = {}
out['annP'] = cl['pre'].sum(0); out['pseas'], out['pphase'] = vec(cl['pre'])
out['mat'] = cl['tmp'].mean(0); out['trange'] = cl['tmp'].max(0) - cl['tmp'].min(0); _, out['tphase'] = vec(cl['tmp'] - cl['tmp'].min(0))
out['cseas'], out['cphase'] = vec(cl['cld'] - cl['cld'].min(0)); out['crange'] = cl['cld'].max(0) - cl['cld'].min(0)
_, out['sunphase'] = vec((100 - cl['cld']) - (100 - cl['cld']).min(0))                         # phase of the clearest season
out['drymonths'] = (cl['pre'] < 60).sum(0).astype('float32')
# second harmonic share of rainfall (bimodal regimes)
s2 = (cl['pre'] * np.sin(2 * ang)[:, None, None]).sum(0); k2 = (cl['pre'] * np.cos(2 * ang)[:, None, None]).sum(0); out['pseas2'] = np.hypot(s2, k2) / np.where(out['annP'] > 0, out['annP'], np.nan)
cy, cx = np.meshgrid(np.arange(90) - 45, np.arange(180) - 90, indexing='ij')
d = pd.DataFrame({k: v.ravel() for k, v in out.items()}); d['cy'] = cy.ravel(); d['cx'] = cx.ravel(); d = d.dropna(subset=['annP']); d.to_parquet('data/clim_cells.parquet', index=False)
np.save('data/clim_pre.npy', cl['pre'])
for v, a in V.items():
    c = np.tile(cl[v], (36, 1, 1))
    np.save(f'data/anom_{v}.npy', (a - c).astype('float32'))
print(d.describe().T)
t = d[(d.cy >= -11) & (d.cy <= 10)]; print(t[['annP', 'pseas', 'pphase', 'trange', 'cphase']].describe().T)
