"""CRU TS 4.10 monthly temperature and precipitation 1901-2025 at 0.5 degree as float32 .npy (months, 360, 720), NaN over sea."""
import numpy as np, netCDF4 as nc
for var in ('tmp', 'pre'):
    ds = nc.Dataset(f'/home/leechuck/tmp/paper-d/florawindow/climate/cru_ts4.10.1901.2025.{var}.dat.nc'); v = ds[var]
    out = np.lib.format.open_memmap(f'cru_{var}.npy', mode='w+', dtype=np.float32, shape=v.shape)
    for a in range(0, v.shape[0], 120): out[a:a + 120] = np.ma.filled(v[a:a + 120].astype('float32'), np.nan)
    out.flush(); print(var, v.shape, float(ds['lat'][0]), float(ds['lon'][0]), np.nanmean(out[:12]))
