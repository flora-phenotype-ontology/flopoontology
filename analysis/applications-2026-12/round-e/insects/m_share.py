"""Share-based onset for the insect side (the analogue of the share-based flowering onset): per species x 2-degree cell x calendar year, the share of the
species among all records of its group (Lepidoptera; bees; hoverflies) in 14-day bins (bins with >= 20 group records), and the first upward crossing of
0.5 (and 0.25) of the species x cell peak share (peak of the share pooled over years), linearly interpolated; >= 10 records of the species in the year.
Dividing by all records of the group removes the seasonal course of observer activity. Usage: m_share.py lep|bee -> insect_share_TAG.parquet"""
import sys, numpy as np, pandas as pd, pyarrow.parquet as pq
from lib import PD
tag = sys.argv[1]; NB = 27
if tag == 'lep': src = PD + 'foodchain/lep_obs.parquet'; P = pd.read_parquet('pairs_lep.parquet', columns=['sp', 'cy', 'cx']).drop_duplicates(); egrp = None
else:
    src = 'bees_obs.parquet'; P = pd.read_parquet('pairs_bee_obs.parquet', columns=['sp', 'cy', 'cx']).drop_duplicates(); S = pd.read_csv('bees_species.tsv', sep='\t'); egrp = np.zeros(S.sp.max() + 1, np.int64); egrp[S.sp.values] = np.where(S.family == 'Syrphidae', 2, 1)
want = np.unique(P.sp.values.astype(np.int64) * 16200 + (P.cy.values.astype(np.int64) + 45) * 180 + P.cx.values + 90); pf = pq.ParquetFile(src); cols = ['sp', 'year', 'doy', 'lat', 'lon'] + (['spec'] if tag != 'lep' else []); SK = {}; GK = {}
def acc(D, key):
    u, c = np.unique(key, return_counts=True); return pd.concat([D, pd.Series(c, index=u)]).groupby(level=0).sum() if len(D) else pd.Series(c, index=u)
S_ = pd.Series(dtype='int64'); G_ = pd.Series(dtype='int64'); bs = []; bg = []
for k in range(pf.metadata.num_row_groups):
    d = pf.read_row_group(k, columns=cols).to_pandas(); d = d[(d.year >= 2008) & (d.year <= 2025)]
    if 'spec' in d: d = d[~d.spec]
    cell = (np.floor(d.lat.values / 2).astype(np.int64) + 45) * 180 + np.floor(d.lon.values / 2).astype(np.int64) + 90; yr = d.year.values.astype(np.int64) - 2000; b = np.minimum((d.doy.values.astype(np.int64).clip(1, 366) - 1) // 14, NB - 1)
    grp = egrp[d.sp.values] if egrp is not None else np.zeros(len(d), np.int64); u, c = np.unique(((grp * 16200 + cell) * 64 + yr) * 32 + b, return_counts=True); bg.append(pd.Series(c, index=u))
    sc = d.sp.values.astype(np.int64) * 16200 + cell; m = np.isin(sc, want); u, c = np.unique((sc[m] * 64 + yr[m]) * 32 + b[m], return_counts=True); bs.append(pd.Series(c, index=u))
    if len(bs) >= 8 or k == pf.metadata.num_row_groups - 1:
        S_ = pd.concat([S_] + bs).groupby(level=0).sum(); G_ = pd.concat([G_] + bg).groupby(level=0).sum(); bs = []; bg = []; print(k, len(S_), len(G_), flush=True)
s = S_.rename('n').rename_axis('k').reset_index(); s['b'] = s.k % 32; s['yr'] = (s.k // 32) % 64; s['sc'] = s.k // 32 // 64; s['sp'] = s.sc // 16200; s['cell'] = s.sc % 16200
s['grp'] = egrp[s.sp.values] if egrp is not None else 0; s['gk'] = ((s.grp * 16200 + s.cell) * 64 + s.yr) * 32 + s.b; s['tot'] = G_.reindex(s.gk.values).values
uy, gi = np.unique(s.sc.values * 64 + s.yr.values, return_inverse=True); NG = len(uy); n = np.zeros((NG, NB)); tot = np.zeros((NG, NB)); n[gi, s.b.values] = s.n.values
# group totals for every bin of each species x cell x year (also bins where the species has no record)
gk_all = ((( (egrp[(uy // 64 // 16200)] if egrp is not None else 0) * 16200 + (uy // 64) % 16200) * 64 + uy % 64)[:, None] * 32 + np.arange(NB)[None, :]); tot = G_.reindex(gk_all.ravel()).fillna(0).values.reshape(NG, NB)
us, si = np.unique(uy // 64, return_inverse=True); pn = np.zeros((len(us), NB)); pt = np.zeros((len(us), NB)); np.add.at(pn, si, n); np.add.at(pt, si, tot); peak = np.nanmax(np.where(pt >= 100, pn / np.maximum(pt, 1), np.nan), axis=1)[si]
share = np.where(tot >= 20, n / np.maximum(tot, 1), np.nan)
def crossing(frac):
    thr = frac * peak; out = np.full(NG, np.nan); prev_c = np.full(NG, np.nan); prev_s = np.full(NG, np.nan); done = np.zeros(NG, bool); seen = np.zeros(NG, bool)
    for j in range(NB):
        x = share[:, j]; v = ~np.isnan(x); c = 14 * j + 7.5; hit = v & ~done & seen & (x >= thr) & (prev_s < thr)
        out[hit] = prev_c[hit] + (thr[hit] - prev_s[hit]) / (x[hit] - prev_s[hit]) * (c - prev_c[hit]); done |= hit; done |= v & ~seen & (x >= thr); prev_c[v] = c; prev_s[v] = x[v]; seen |= v
    return out
o = pd.DataFrame({'sp': (uy // 64 // 16200).astype(np.int32), 'cell': (uy // 64) % 16200, 'py': (uy % 64 + 2000).astype(np.int16), 'i_nshare': n.sum(1), 'i_share50': crossing(0.5), 'i_share25': crossing(0.25)})
o['cy'] = (o.cell // 180 - 45).astype(np.int16); o['cx'] = (o.cell % 180 - 90).astype(np.int16); o = o[(o.i_nshare >= 10) & o.i_share50.notna()].drop(columns='cell'); o.to_parquet(f'insect_share_{tag}.parquet', index=False); print('share units', len(o), o.sp.nunique())
