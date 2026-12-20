"""Rainfall from the CRU TS 4.10 file downloaded from crudata.uea.ac.uk (the local copy sits on a slow disk)."""
import numpy as np, netCDF4 as nc, gzip, shutil
with gzip.open('cru/pre.nc.gz', 'rb') as f, open('cru/pre.nc', 'wb') as o: shutil.copyfileobj(f, o, 1 << 24)
ds = nc.Dataset('cru/pre.nc'); v = ds['pre']; out = np.lib.format.open_memmap('cru_pre.npy', mode='w+', dtype=np.float32, shape=v.shape)
for a in range(0, v.shape[0], 120): out[a:a + 120] = np.ma.filled(v[a:a + 120].astype('float32'), np.nan)
out.flush(); print('pre', v.shape, float(np.nanmean(out[:12])), flush=True)
t = np.load('cru_tmp.npy', mmap_mode='r'); print('tmp check: last year mean', float(np.nanmean(t[-12:])), 'first', float(np.nanmean(t[:12])), flush=True)
