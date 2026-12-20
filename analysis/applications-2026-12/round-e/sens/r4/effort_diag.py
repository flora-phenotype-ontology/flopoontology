"""Why does weighting flowering records by the inverse of all plant observations remove the response to temperature?
(1) Does the seasonal curve of all plant observations itself move with spring temperature?
(2) The same weighted onset with the effort counted from photographs without flowers, and from other species only.
Writes effort_diag.json. Design of ~/tmp/paper-d/flowering/07_effort.py."""
import json, sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/leechuck/tmp/paper-d/flowering')
import os; os.chdir('/home/leechuck/tmp/paper-d/flowering')
import flowlib as F
df = pd.read_parquet('data/obs.parquet', columns=['sp', 'year', 'doy', 'lat', 'lon', 'flower'])
d = df[(df.year >= 2008) & (df.year <= 2025)].reset_index(drop=True); del df
Tm = F.load_cru(); out = {}
cid = F.cell_id(d.lat.values, d.lon.values); lat = F.cell_center(cid)[0]
north = (lat >= 30) & (lat < 65)
fl = d.flower.values >= 0.5
out['share_flowering_all'] = float(fl[north].mean())
out['share_flowering_first_half'] = float(fl[north & (d.doy.values <= 181)].mean())

# (1) the curve of all plant observations, and of photographs without flowers, per cell and year
def curve(mask, name):
    t = pd.DataFrame({'cell': cid[mask], 'year': d.year.values[mask], 'doy': d.doy.values[mask]})
    t = t[t.doy <= 212]
    g = t.groupby(['cell', 'year']).doy.agg(n='size', q10=lambda v: np.quantile(v, .1), med='median').reset_index()
    g = g[g.n >= 200]; g['sp'] = 0
    for on in ('q10', 'med'):
        h = F.add_temperature(g, Tm, onset=on); la = F.cell_center(h.cell.values)[0]; h = h[(la >= 30) & (la < 65)]
        h = h[h.groupby('cell').year.transform('count') >= 5]
        b, se = F.fe_fit(h[on].values, np.column_stack([h.anom.values]), h.cell.values, h.cell.values)
        out[f'curve_{name}_{on}'] = dict(slope=float(b[0]), lo=float(b[0] - 1.96 * se[0]), hi=float(b[0] + 1.96 * se[0]), cell_years=int(len(h)), cells=int(h.cell.nunique()))
        print(name, on, out[f'curve_{name}_{on}'], flush=True)
curve(np.ones(len(d), bool), 'all')
curve(~fl, 'without_flowers')
curve(fl, 'flowering')

# (2) weighted median onset with three effort counts
def weighted(effmask, name, own_out=False):
    cy = cid.astype(np.int64) * 64 + (d.year.values - 2000)
    ucy, inv = np.unique(cy, return_inverse=True)
    week = np.minimum((d.doy.values - 1) // 7, 52)
    eff = np.bincount((inv * 53 + week)[effmask], minlength=len(ucy) * 53).reshape(-1, 53).astype(np.float64)
    sel = fl
    sp = d.sp.values[sel].astype(np.int64); c = cid[sel].astype(np.int64); yr = d.year.values[sel].astype(np.int64); doy = d.doy.values[sel].astype(np.int64)
    e = eff[inv[sel], week[sel]]
    key = (sp * 16200 + c) * 64 + (yr - 2000)
    if own_out:                                                   # effort without the photographs of the species itself
        own = pd.Series(np.ones(len(d))).groupby([d.sp.values.astype(np.int64) * 16200 * 64 * 53 + cy * 53 + week]).transform('size').values[sel] if False else None
        k2 = (d.sp.values.astype(np.int64) * 16200 + cid) * 64 + (d.year.values - 2000)
        kk = k2 * 53 + week
        uk, ik, cnt = np.unique(kk, return_inverse=True, return_counts=True)
        e = e - cnt[ik][sel]
    w = 1.0 / np.maximum(e, 1.0)
    o = np.lexsort((doy, key)); key, sp, c, yr, doy, w = key[o], sp[o], c[o], yr[o], doy[o], w[o]
    start = np.flatnonzero(np.r_[True, key[1:] != key[:-1]]); n = np.diff(np.r_[start, len(key)])
    cw = np.cumsum(w); base = np.repeat(cw[start] - w[start], n); gtot = np.repeat(np.add.reduceat(w, start), n)
    hit = np.flatnonzero((cw - base) / gtot >= 0.5); g_of = np.repeat(np.arange(len(start)), n)
    first = np.full(len(start), len(key)); np.minimum.at(first, g_of[hit], hit)
    g = pd.DataFrame({'sp': sp[start], 'cell': c[start], 'year': yr[start], 'n': n, 'wmed': doy[np.minimum(first, len(key) - 1)].astype(float),
                      'med': doy[start + np.rint(.5 * (n - 1)).astype(np.int64)].astype(float)})
    g = g[g.n >= 10]
    for on in ('med', 'wmed'):
        h = F.add_temperature(g, Tm, onset=on); la = F.cell_center(h.cell.values)[0]; h = h[(la >= 30) & (la < 65)]
        h = h[h.groupby(['sp', 'cell']).year.transform('count') >= 5]
        b, se = F.fe_fit(h[on].values, np.column_stack([h.anom.values]), h.sp.astype(np.int64) * 16200 + h.cell, h.sp)
        out[f'{name}_{on}'] = dict(slope=float(b[0]), lo=float(b[0] - 1.96 * se[0]), hi=float(b[0] + 1.96 * se[0]), units=int(len(h)),
                                   species=int(h.sp.nunique()), sd_within=float(h.groupby(['sp', 'cell'])[on].std().mean()))
        print(name, on, out[f'{name}_{on}'], flush=True)
weighted(np.ones(len(d), bool), 'effort_all')
weighted(~fl, 'effort_without_flowers')
weighted(np.ones(len(d), bool), 'effort_other_species', own_out=True)
json.dump(out, open('/mnt/data1/leechuck/paper-e/sens/r4/effort_diag.json', 'w'), indent=1)
