"""Units (species x 2-degree cell x season year) with onset, peak, end, equal-number onset, share-based onset and effort timing.
Same unit definition as ~/tmp/paper-d/climq/d_rain.py. Writes data/units_base.parquet. Run: TMPDIR=./tmp venv-python 01_build.py"""
import numpy as np, pandas as pd, pyarrow.parquet as pq
rng = np.random.default_rng(20261219)
pf = pq.ParquetFile('/home/leechuck/tmp/paper-d/flowering/data/obs.parquet')
KEY, YR, DOY, FL = [], [], [], []
for k in range(pf.metadata.num_row_groups):
    d = pf.read_row_group(k, columns=['sp', 'year', 'doy', 'lat', 'lon', 'flower']).to_pandas(); d = d[(d.year >= 2008) & (d.year <= 2025)]
    cy = np.floor(d.lat.values / 2).astype('int64'); cx = np.floor(d.lon.values / 2).astype('int64')
    KEY.append(d.sp.values.astype('int64') * 65536 + (cy + 64) * 512 + (cx + 128)); YR.append(d.year.values.astype('int16')); DOY.append(d.doy.values.astype('int16')); FL.append(d.flower.values >= 0.5)
key = np.concatenate(KEY); yr = np.concatenate(YR); doy = np.concatenate(DOY); fl = np.concatenate(FL); del KEY, YR, DOY, FL, d
print('observations 2008-2025', len(key), 'flowering', fl.sum(), flush=True)
# effort: daily counts of all plant observations per cell
ystart = {y: (pd.Timestamp(y, 1, 1) - pd.Timestamp(2007, 1, 1)).days for y in range(2007, 2028)}; ND = ystart[2027]
ys = np.array([ystart[y] for y in range(2007, 2028)]); day = ys[yr - 2007] + doy - 1
cell = (key % 65536).astype('int32'); ucell, cinv = np.unique(cell, return_inverse=True)
daily = np.bincount(cinv.astype('int64') * ND + day, minlength=len(ucell) * ND).reshape(len(ucell), ND).astype('float32'); del cinv, day, cell
cum = np.concatenate([np.zeros((len(ucell), 1), 'float32'), np.cumsum(daily, 1, dtype='float64').astype('float32')], 1)   # counts < 2^24 per cell? checked below
print('cells', len(ucell), 'max cumulative', cum.max(), flush=True)
# species x cell centre of the flowering season (circular mean), at least 50 flowering observations
uk, inv = np.unique(key, return_inverse=True); ang = doy * 2 * np.pi / 365
s = np.bincount(inv[fl], np.sin(ang[fl]), len(uk)); c = np.bincount(inv[fl], np.cos(ang[fl]), len(uk)); nn = np.bincount(inv[fl], minlength=len(uk))
okk = nn >= 50; cen = (np.arctan2(s / np.maximum(nn, 1), c / np.maximum(nn, 1)) * 365 / (2 * np.pi)) % 365; conc = np.hypot(s, c) / np.maximum(nn, 1)
keep = okk[inv]; inv = inv[keep]; yr = yr[keep]; doy = doy[keep]; fl = fl[keep]; del key, ang
diff = doy - cen[inv]; rel = (((diff + 182) % 365) - 182).astype('float32'); py = (yr + (diff > 182) * 1 - (diff < -182) * 1).astype('int64'); unit = inv.astype('int64') * 64 + (py - 2000); del diff, yr, doy
# flowering units
uf, finv, n = np.unique(unit[fl], return_inverse=True, return_counts=True); r = rel[fl]
o = np.lexsort((r, finv)); r_s = r[o]; start = np.concatenate([[0], np.cumsum(n)[:-1]])
def quant(rs, st, nn_, q):
    p = (nn_ - 1) * q; lo = np.floor(p).astype('int64'); fr = p - lo; return rs[st + lo] * (1 - fr) + rs[st + np.minimum(lo + 1, nn_ - 1)] * fr
U = pd.DataFrame(dict(unit=uf, n=n, q10=quant(r_s, start, n, .1), med=quant(r_s, start, n, .5), q90=quant(r_s, start, n, .9), q05=quant(r_s, start, n, .05), q25=quant(r_s, start, n, .25)))
# equal numbers: exactly 10 random flowering observations per unit
rnd = rng.random(len(r)); o2 = np.lexsort((rnd, finv)); rank = np.arange(len(r)) - np.repeat(start, n); sel = o2[rank < 10]; big = n >= 10
f10 = finv[sel]; r10 = r[sel]; o3 = np.lexsort((r10, f10)); r10 = r10[o3]; f10 = f10[o3]; u10, n10 = np.unique(f10, return_counts=True); st10 = np.concatenate([[0], np.cumsum(n10)[:-1]])
for q, nm in [(.1, 's10_q10'), (.5, 's10_med'), (.9, 's10_q90')]:
    v = np.full(len(uf), np.nan); v[u10] = quant(r10, st10, n10, q); v[~big] = np.nan; U[nm] = v
# share-based onset: first two-week bin in which the flowering share of the species' own observations crosses 0.5
ai = np.searchsorted(uf, unit); ai[ai >= len(uf)] = 0; hit = uf[ai] == unit; b = np.clip(np.floor((rel + 182) / 14), 0, 25).astype('int64')
A = np.bincount(ai[hit] * 26 + b[hit], minlength=len(uf) * 26).reshape(-1, 26); F = np.bincount(ai[hit & fl] * 26 + b[hit & fl], minlength=len(uf) * 26).reshape(-1, 26)
U['nall'] = A.sum(1)
for thr, nm in [(.5, 'share50'), (.25, 'share25')]:
    prev = np.full(len(uf), np.nan); prevc = np.zeros(len(uf)); res = np.full(len(uf), np.nan); done = np.zeros(len(uf), bool)
    for j in range(26):
        v = A[:, j] >= 3; sh = np.where(v, F[:, j] / np.maximum(A[:, j], 1), np.nan); cj = -182 + 14 * j + 7
        first = v & np.isnan(prev) & ~done; done |= first & (sh >= thr)                     # already above at the first bin: no onset
        cross = v & ~done & ~np.isnan(prev) & (prev < thr) & (sh >= thr)
        res[cross] = prevc[cross] + (thr - prev[cross]) / (sh[cross] - prev[cross]) * (cj - prevc[cross]); done |= cross
        prev[v] = sh[v]; prevc[v] = cj
    res[(U.nall.values < 30) | (U.n.values < 5)] = np.nan; U[nm] = res
del A, F, ai, hit, b
U = U[U.n >= 10].copy(); ki = (U.unit.values // 64); U['py'] = U.unit.values % 64 + 2000
U['sp'] = uk[ki] // 65536; U['cy'] = (uk[ki] % 65536) // 512 - 64; U['cx'] = (uk[ki] % 512) - 128; U['cen'] = cen[ki]; U['conc'] = conc[ki]; U['nn'] = nn[ki]
U = U[U.groupby(['sp', 'cy', 'cx']).py.transform('count') >= 5].copy()
# effort timing: 10th, 50th, 90th percentile of all plant observations of the cell in the same 365-day window
ci = np.searchsorted(ucell, ((U.cy.values + 64) * 512 + (U.cx.values + 128)).astype('int32')); st = ys[U.py.values - 2007] + np.round(U.cen.values).astype(int) - 1 - 182
okw = (st >= 0) & (st + 365 <= ND); out = {q: np.full(len(U), np.nan) for q in (.1, .5, .9)}; tot = np.full(len(U), np.nan); cal = np.zeros(len(U))
for a in range(0, len(U), 20000):
    sl = slice(a, a + 20000); g = okw[sl]; idx = np.where(g)[0] + a
    w = cum[ci[idx][:, None], st[idx][:, None] + np.arange(366)[None, :]]; w = w - w[:, :1]; t = w[:, -1]; tot[idx] = t
    for q in out: out[q][idx] = (w >= (q * t)[:, None]).argmax(1) - 182.0
    yy = U.py.values[idx].clip(2007, 2026); cal[idx] = cum[ci[idx], ys[yy + 1 - 2007]] - cum[ci[idx], ys[yy - 2007]]
U['eff_q10'] = out[.1]; U['eff_med'] = out[.5]; U['eff_q90'] = out[.9]; U['eff_win'] = tot; U['eff'] = cal
U.drop(columns='unit').to_parquet('data/units_base.parquet', index=False); print(U.shape, U.sp.nunique(), flush=True); print(U.describe().T.to_string())
