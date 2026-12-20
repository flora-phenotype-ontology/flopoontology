"""Insect onsets per species x 2-degree cell x season year, as foodchain/s2_main.py (circular mean day per species x cell with >= 50 records; day relative
to it; 10th percentile and median per season year with >= 10 records; >= 5 years per species x cell), plus
 q10fix: equal numbers, mean over 6 draws of the 10th percentile of 10 records drawn without replacement;
 med1/n1: median day of the first generation where the pooled seasonal curve of the species x cell (>= 200 records, 5-day bins, Gaussian smoothing sd 7.5 d)
          has two peaks at least 30 d apart, the second at least 25% of the highest, and a trough below 60% of the lower peak; records before the trough;
 effort per effort group (Lepidoptera; bees; hoverflies) x cell x calendar year: number of records, their 10th percentile and median day.
Usage: d_units.py OBS.parquet SPECIES.tsv OUT_PREFIX [obs|spec|all]"""
import sys, numpy as np, pandas as pd, pyarrow.parquet as pq
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks
src, spfile, out, which = sys.argv[1], sys.argv[2], sys.argv[3], (sys.argv[4] if len(sys.argv) > 4 else 'all'); rng = np.random.default_rng(7)
S = pd.read_csv(spfile, sep='\t'); egrp = np.zeros(S.sp.max() + 1, np.int64)
if 'family' in S: egrp[S.sp.values] = np.where(S.family == 'Syrphidae', 2, 1)
pf = pq.ParquetFile(src); cols = ['sp', 'year', 'doy', 'lat', 'lon'] + (['spec'] if 'spec' in pf.schema_arrow.names else []); NBK = int(sys.argv[5]) if len(sys.argv) > 5 else 12
def read(bucket):
    A = {k: [] for k in ('sp', 'cell', 'year', 'doy')}
    for k in range(pf.metadata.num_row_groups):
        d = pf.read_row_group(k, columns=cols).to_pandas(); d = d[(d.year >= 2008) & (d.year <= 2025)]
        if which == 'obs' and 'spec' in d: d = d[~d.spec]
        if which == 'spec': d = d[d.spec]
        if bucket is not None: d = d[d.sp % NBK == bucket]
        A['sp'].append(d.sp.values.astype(np.int32)); A['cell'].append(((np.floor(d.lat.values / 2).astype(np.int32) + 45) * 180 + np.floor(d.lon.values / 2).astype(np.int32) + 90).astype(np.int16)); A['year'].append(d.year.values.astype(np.int16)); A['doy'].append(d.doy.values.astype(np.int16))
        if bucket is None:   # effort pass: reduce to counts per group x cell x year x day
            key = ((egrp[A['sp'][-1]] * 16200 + A['cell'][-1].astype(np.int64)) * 64 + (A['year'][-1] - 2000)) * 367 + A['doy'][-1]; u, c = np.unique(key, return_counts=True); A['sp'][-1] = u; A['cell'][-1] = c; A['year'][-1] = A['doy'][-1] = np.zeros(0, np.int16)
    return (np.concatenate(A[k]) for k in ('sp', 'cell', 'year', 'doy'))
# effort
u, c, _, _ = read(None); h = pd.DataFrame({'k': u, 'c': c}).groupby('k').c.sum().reset_index(); h['doy'] = h.k % 367; h['ek'] = h.k // 367; h = h.sort_values(['ek', 'doy']); h['cum'] = h.groupby('ek').c.cumsum(); h['tot'] = h.groupby('ek').c.transform('sum')
E = h.groupby('ek').tot.first().rename('i_eff').reset_index(); E['i_effq10'] = h[h.cum >= 0.1 * h.tot].groupby('ek').doy.first().values; E['i_effmed'] = h[h.cum >= 0.5 * h.tot].groupby('ek').doy.first().values
E['egrp'] = E.ek // 64 // 16200; E['cy'] = ((E.ek // 64) % 16200) // 180 - 45; E['cx'] = ((E.ek // 64) % 16200) % 180 - 90; E['year'] = E.ek % 64 + 2000; E.drop(columns='ek').to_parquet(out + '_effort.parquet', index=False); print(out, which, int(E.i_eff.sum()), 'records', len(E), 'cell-years', flush=True); del h, u, c
def bucket(bk):
    sp, cell, year, doy = read(bk); N = len(sp)
    if N == 0: return None
    # species x cell centre
    sc = sp.astype(np.int64) * 16200 + cell; usc, inv = np.unique(sc, return_inverse=True); del sc, sp, cell; ang = doy * (2 * np.pi / 365); nn = np.bincount(inv); s = np.bincount(inv, np.sin(ang)) / nn; c = np.bincount(inv, np.cos(ang)) / nn; del ang
    cen = (np.arctan2(s, c) * 365 / (2 * np.pi)) % 365; conc = np.hypot(s, c); k = nn[inv] >= 50; inv, year, doy = inv[k], year[k], doy[k]
    diff = doy - cen[inv]; rel = (((diff + 182) % 365) - 182).astype(np.float32); py = (year + (diff > 182) * 1 - (diff < -182) * 1).astype(np.int64); del diff, year, doy
    # first generation: trough of the pooled curve
    B = 73; hb = np.clip(((rel + 182.5) // 5).astype(np.int64), 0, B - 1); big = np.flatnonzero(nn >= 200); pos = np.full(len(usc), -1); pos[big] = np.arange(len(big)); m = pos[inv] >= 0
    Hh = np.bincount(pos[inv[m]] * B + hb[m], minlength=len(big) * B).reshape(len(big), B).astype(float); Hs = gaussian_filter1d(Hh, 1.5, axis=1, mode='constant'); trough = np.full(len(usc), np.nan)
    for r in range(len(big)):
        h = Hs[r]; pk, _ = find_peaks(h, height=0.25 * h.max(), distance=6)
        if len(pk) >= 2:
            a, b = pk[0], pk[1]; t = a + np.argmin(h[a:b + 1])
            if h[t] < 0.6 * min(h[a], h[b]): trough[big[r]] = t * 5 - 182.5 + 2.5
    del Hh, Hs, hb, m
    # units
    uk = inv * 64 + (py - 2000); o = np.lexsort((rel, uk)); uks = uk[o]; rs = rel[o]; del uk, o, py
    st = np.flatnonzero(np.r_[True, uks[1:] != uks[:-1]]); n = np.diff(np.r_[st, len(uks)])
    def quant(q, st=st, n=n, x=rs):
        p = q * (n - 1); lo = np.floor(p).astype(np.int64); fr = p - lo; hi = np.minimum(lo + 1, n - 1); return x[st + lo] * (1 - fr) + x[st + hi] * fr
    q10 = quant(.1); med = quant(.5); ui = uks[st] // 64; upy = uks[st] % 64 + 2000
    # first generation median
    tr = trough[uks // 64]; g1 = rs < tr; c1 = np.r_[0, np.cumsum(g1)]; n1 = c1[st + n] - c1[st]; p = 0.5 * (n1 - 1); lo = np.floor(np.maximum(p, 0)).astype(np.int64); hi = np.minimum(lo + 1, np.maximum(n1 - 1, 0)); med1 = np.where(n1 >= 10, rs[st + lo] * (1 - (p - lo)) + rs[np.minimum(st + hi, len(rs) - 1)] * (p - lo), np.nan)
    # equal numbers: 10 records without replacement, 6 draws
    ok = n >= 10; uord = np.repeat(np.arange(len(st)), n); recok = ok[uord]; rs2 = rs[recok]; uo2 = uord[recok].astype(np.float64); st2 = np.flatnonzero(np.r_[True, uo2[1:] != uo2[:-1]]); acc = np.zeros(len(st2)); R = 6
    for _ in range(R):
        oo = np.argsort(uo2 + rng.random(len(uo2)) * 0.999, kind='stable'); x = np.sort(rs2[oo][st2[:, None] + np.arange(10)[None, :]], axis=1); acc += x[:, 0] + 0.9 * (x[:, 1] - x[:, 0])
    q10fix = np.full(len(st), np.nan); q10fix[ok] = acc / R
    g = pd.DataFrame({'sp': (usc[ui] // 16200).astype(np.int32), 'cy': ((usc[ui] % 16200) // 180 - 45).astype(np.int16), 'cx': ((usc[ui] % 16200) % 180 - 90).astype(np.int16), 'py': upy, 'cen': cen[ui], 'conc': conc[ui], 'n': n, 'q10': q10, 'med': med,
                      'q10fix': q10fix, 'med1': med1, 'n1': n1, 'trough': trough[ui]})[ok]
    g = g[g.groupby(['sp', 'cy', 'cx']).py.transform('count') >= 5]; print(bk, N, 'records', len(big), 'species x cell with >= 200 records,', int(np.isfinite(trough).sum()), 'with two generations', flush=True); return g
g = pd.concat([x for x in (bucket(b) for b in range(NBK)) if x is not None]); g.to_parquet(out + '_units.parquet', index=False); print(len(g), 'units', g.sp.nunique(), 'species', len(g[['sp', 'cy', 'cx']].drop_duplicates()), 'species x cell', int(g.trough.notna().sum()), 'units with two generations', flush=True)
