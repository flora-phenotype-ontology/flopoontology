"""Timing measures of each bird species x 2-degree cell x season-year.
Usage: b2_units.py effort   -> effort.npy (all bird records per cell and day, 2008-2025; dense, days 1..365)
       b2_units.py K        -> bird_buckets/u{K}.parquet
Measures (days relative to the circular centre 'cen' of the species in the cell):
  q10, med, mean : 10th percentile, median and mean day of the records (the measure of the earlier analysis is q10)
  q90, sq90      : 90th percentile of the records and of the share (last records, departure)
  sq10, smean    : the same on the 7-day share of all bird records in the cell that are of the species (effort-corrected)
  t50, t25       : first day after the seasonal trough on which the 7-day share stays for 5 days at or above the trough plus 50% (25%)
                   of the multi-year trough-to-peak amplitude of the species in the cell (threshold crossing)
  tlog           : day at which a logistic curve (binomial GLM of species records among all bird records per day, trough to peak) crosses
                   the same 50% level
  eq10           : 10th percentile day of all bird records of the cell in the same window (observer onset)
  a50, alog, amean: arrival step. The arrival date of the species in the cell is the steepest 14-day rise of the multi-year share curve in the
                   first half of the season (arr0); base and plateau are the mean share 7-37 days before and after it; a50 = first day within
                   45 days of arr0 on which the 7-day share stays 5 days at or above base + 50% of the step; alog = the same level on a logistic
                   curve fitted to the daily records within 45 days of arr0 (after Hurlbert and Liang 2012); amean = mean day of the share in
                   that window (mean passage date); step = (plateau - base) / plateau
  amp            : (peak - trough) / peak of the multi-year share curve; conc: circular concentration of the raw records"""
import sys, zipfile, numpy as np, pandas as pd
NY = 18; L = NY * 365
if sys.argv[1] == 'effort':
    z = zipfile.ZipFile(sys.argv[2]); E = np.zeros((90, 180, L), 'uint32'); cum = np.array([0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]); tot = 0
    for c in pd.read_csv(z.open(z.namelist()[0]), sep='\t', chunksize=5_000_000):
        c = c.dropna(); c = c[(c.month >= 1) & (c.month <= 12) & (c.day >= 1) & (c.day <= 31) & (c.year >= 2008) & (c.year <= 2025)]; mo = c.month.to_numpy().astype(int)
        doy = np.minimum(cum[mo - 1] + c.day.to_numpy().astype(int) + (((c.year.to_numpy().astype(int) % 4) == 0) & (mo > 2)), 365)
        np.add.at(E, (c.cy.to_numpy().astype(int) + 45, c.cx.to_numpy().astype(int) + 90, (c.year.to_numpy().astype(int) - 2008) * 365 + doy - 1), c.n.to_numpy().astype('uint32')); tot += int(c.n.sum())
    np.save('effort.npy', E); print('effort records', tot, 'cells', int((E.sum(2) > 0).sum())); sys.exit(0)
E = np.load('effort.npy', mmap_mode='r'); k = sys.argv[1]; d = pd.read_parquet(f'bird_buckets/{k}.parquet'); d = d[(d.year >= 2008) & (d.year <= 2025)]
d['t'] = (d.year.astype(int) - 2008) * 365 + np.minimum(d.doy.astype(int), 365) - 1; d = d.sort_values(['species', 'cy', 'cx']); ker = np.ones(7); rel = np.arange(365) - 182.0; out = []
def firstrun(ok, start, run=5):
    """first index >= start[i] at which ok is true for 'run' consecutive days; nan if none"""
    c = np.cumsum(np.concatenate([np.zeros((ok.shape[0], 1)), ok], 1), 1); r = (c[:, run:] - c[:, :-run]) == run; r[:, np.arange(365 - run + 1) < start] = False
    return np.where(r.any(1), r.argmax(1).astype(float), np.nan)
def logit_cross(y, m, xs, lt):
    """day at which a logistic curve fitted to y successes of m trials on days xs reaches logit level lt; nan if not rising"""
    if y.sum() < 10 or (m > 0).sum() < 14 or not np.isfinite(lt): return np.nan
    X = np.column_stack([np.ones(len(xs)), xs / 30.0]); bt = np.array([np.log((y.sum() + 0.5) / (m.sum() - y.sum() + 0.5)), 0.0])
    for _ in range(12):
        eta = np.clip(X @ bt, -30, 30); p = 1 / (1 + np.exp(-eta)); W = m * p * (1 - p); H = X.T @ (X * W[:, None]) + 1e-9 * np.eye(2)
        try: stp = np.linalg.solve(H, X.T @ (y - m * p))
        except np.linalg.LinAlgError: return np.nan
        bt = bt + stp
        if np.abs(stp).max() < 1e-6: break
    return (lt - bt[0]) / bt[1] * 30.0 if bt[1] > 0 else np.nan
sp = d.species.values; cy = d.cy.values; cx = d.cx.values; tt = d.t.values; nn = d.n.values
brk = np.flatnonzero((sp[1:] != sp[:-1]) | (cy[1:] != cy[:-1]) | (cx[1:] != cx[:-1])) + 1; st = np.concatenate([[0], brk]); en = np.concatenate([brk, [len(d)]])
for a, b in zip(st, en):
    n = nn[a:b]
    if n.sum() < 50: continue
    x = np.zeros(L); np.add.at(x, tt[a:b], n); ang = (np.arange(L) % 365 + 1) * 2 * np.pi / 365; s = (np.sin(ang) * x).sum(); c = (np.cos(ang) * x).sum(); cen = (np.arctan2(s, c) * 365 / (2 * np.pi)) % 365; conc = np.hypot(s, c) / x.sum()
    e = np.asarray(E[cy[a] + 45, cx[a] + 90], float); e = np.maximum(e, x); start = (np.arange(-1, NY + 1) * 365 + int(round(cen)) - 1 - 182); pys = np.arange(2007, 2007 + NY + 2); ok = (start >= 3) & (start + 365 <= L - 3)
    start = start[ok]; pys = pys[ok]; idx = start[:, None] + np.arange(365)[None, :]; nw = x[idx]; ew = e[idx]; tot = nw.sum(1); keep = tot >= 10
    if keep.sum() < 5: continue
    nw = nw[keep]; ew = ew[keep]; idx = idx[keep]; pys = pys[keep]; tot = tot[keep]
    cu = np.cumsum(nw, 1) / tot[:, None]; q10 = rel[(cu >= 0.1).argmax(1)]; med = rel[(cu >= 0.5).argmax(1)]; q90 = rel[(cu >= 0.9).argmax(1)]; mean = (nw * rel).sum(1) / tot; eq10 = rel[((np.cumsum(ew, 1) / np.maximum(ew.sum(1), 1)[:, None]) >= 0.1).argmax(1)]
    n7 = np.convolve(x, ker, 'same')[idx]; e7 = np.convolve(e, ker, 'same')[idx]; val = e7 >= 100; S = np.where(val, n7 / np.maximum(e7, 1), 0.0); good = val.sum(1) >= 300
    ss = S.sum(1); cs = np.cumsum(S, 1) / np.maximum(ss, 1e-12)[:, None]; sq10 = np.where(good & (ss > 0), rel[(cs >= 0.1).argmax(1)], np.nan); sq90 = np.where(good & (ss > 0), rel[(cs >= 0.9).argmax(1)], np.nan); smean = np.where(good & (ss > 0), (S * rel).sum(1) / np.maximum(ss, 1e-12), np.nan)
    t50 = np.full(len(pys), np.nan); t25 = t50.copy(); tlog = t50.copy(); a50 = t50.copy(); alog = t50.copy(); amean = t50.copy(); amp = np.nan; step = np.nan; arr0 = np.nan
    if good.sum() >= 5:
        P = (n7[good] * val[good]).sum(0) / np.maximum((e7[good] * val[good]).sum(0), 1); ipk = int(P.argmax()); itr = int(P[:ipk + 1].argmin()); pk = P[ipk]; tr = P[itr]; amp = (pk - tr) / pk if pk > 0 else np.nan
        if ipk - itr >= 14 and pk > tr:
            for frac, arr in ((0.5, t50), (0.25, t25)):
                thr = tr + frac * (pk - tr); f = firstrun((S >= thr) & val, itr); arr[:] = np.where(good, f - 182, np.nan)
            thr = tr + 0.5 * (pk - tr); lt = np.log(thr / (1 - thr)) if 0 < thr < 1 else np.nan; xs = np.arange(itr, ipk + 1) - 182.0
            for i in np.flatnonzero(good):
                v = logit_cross(nw[i, itr:ipk + 1], ew[i, itr:ipk + 1], xs, lt)
                if xs[0] - 30 <= v <= xs[-1] + 30: tlog[i] = v
        # arrival step: steepest rise of the multi-year share curve in the first half of the season
        Ps = np.convolve(P, np.ones(15) / 15, 'same'); dd = Ps[14:] - Ps[:-14]; lo_c, hi_c = 45, 190; A0 = int(dd[lo_c - 7:hi_c - 7].argmax()) + lo_c; B = P[A0 - 37:A0 - 7].mean(); Lv = P[A0 + 7:A0 + 37].mean()
        if Lv > B and Lv > 0:
            step = (Lv - B) / Lv; arr0 = A0 - 182.0; thr = B + 0.5 * (Lv - B); w0, w1 = A0 - 45, A0 + 46; f = firstrun((S >= thr) & val, w0); a50[:] = np.where(good & (f <= w1), f - 182, np.nan)
            lt = np.log(thr / (1 - thr)) if 0 < thr < 1 else np.nan; xs = np.arange(w0, w1) - 182.0; vw = val[:, w0:w1]; Sw = S[:, w0:w1] * vw; sw = Sw.sum(1); amean[:] = np.where(good & (vw.sum(1) >= 80) & (sw > 0), (Sw * xs).sum(1) / np.maximum(sw, 1e-12), np.nan)
            for i in np.flatnonzero(good):
                v = logit_cross(nw[i, w0:w1], ew[i, w0:w1], xs, lt)
                if xs[0] - 15 <= v <= xs[-1] + 15: alog[i] = v
    out.append(pd.DataFrame({'species': sp[a], 'cy': cy[a], 'cx': cx[a], 'py': pys, 'cen': cen, 'conc': conc, 'amp': amp, 'n': tot, 'eff': ew.sum(1), 'eq10': eq10, 'q10': q10, 'med': med, 'mean': mean, 'sq10': sq10, 'q90': q90, 'sq90': sq90, 'smean': smean, 't50': t50, 't25': t25, 'tlog': tlog, 'a50': a50, 'alog': alog, 'amean': amean, 'step': step, 'arr0': arr0}))
g = pd.concat(out, ignore_index=True); g.to_parquet(f'bird_buckets/u{k}.parquet', index=False); print(k, len(g), 'units', g.species.nunique(), 'species')
