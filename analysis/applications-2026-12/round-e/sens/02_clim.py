"""CRU TS 4.10 monthly grids from Jan 1990, averaged to 2-degree cells -> data/cru2_<var>.npy (month, 90, 180). Args: var names."""
import sys, numpy as np, netCDF4 as nc, gzip, shutil, os
for var in sys.argv[1:]:
    f = f'cru/cru_ts4.10.1901.2025.{var}.dat.nc'          # downloaded from crudata.uea.ac.uk/cru/data/hrg/cru_ts_4.10/cruts.2604091129.v4.10/<var>/
    if not os.path.exists(f):
        with gzip.open(f + '.gz', 'rb') as a, open(f, 'wb') as b: shutil.copyfileobj(a, b)
    ds = nc.Dataset(f); out = []
    for y in range(1990, 2026):
        a = np.ma.filled(ds[var][(y - 1901) * 12:(y - 1900) * 12].astype('float32'), np.nan); out.append(np.nanmean(a.reshape(12, 90, 4, 180, 4), axis=(2, 4)))
    np.save(f'data/cru2_{var}.npy', np.concatenate(out)); ds.close(); os.remove(f); print(var, np.concatenate(out).shape)
