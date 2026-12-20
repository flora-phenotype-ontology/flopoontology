"""Fruit threshold sweep on identical units: onset from score >= t and from score >= 0.55, both on the units that exist at threshold t (30-65 N).
Also the paired flower-fruit comparison at each threshold. Appends to r06b_same_units.tsv."""
import numpy as np, pandas as pd, flib as F
K = F.K; d = F.load(['sp', 'year', 'doy', 'cy', 'cx', 'fruit'], F.W(['cy', 'fruit'], lambda x: (x.cy >= 15) & (x.cy < 32) & (x.fruit >= 55))); ref = pd.read_parquet('units_fruit.parquet'); cen = ref[K + ['cen', 'conc']].drop_duplicates(K)
fl = pd.read_parquet('units_flower.parquet'); pr = pd.read_parquet('paired.parquet')[K + ['py', 'q10', 'T_fl', 'P_fl', 'logn', 'yr', 'logeff', 'L']].rename(columns={'q10': 'q10_fl'})
X = ['aT', 'aP', 'yr', 'logn', 'logeff']; rows = []; base = ref[K + ['py', 'q10', 'aT', 'aP', 'yr', 'logeff', 'n']].rename(columns={'q10': 'q10_ref', 'n': 'n_ref'})
for t in (55, 65, 75, 85, 90):
    g = F.units(d[d.fruit >= t], cen=cen).merge(base, on=K + ['py']); g = g[g.groupby(K).py.transform('count') >= 5].copy(); g['logn'] = np.log(g.n)
    r = F.fit(g, 'q10', X, f'score >= {t / 100:.2f}: onset at this threshold'); rows.append(r); g['logn'] = np.log(g.n_ref); rows.append(F.fit(g, 'q10_ref', X, f'score >= {t / 100:.2f}: onset at 0.55 on the same units'))
    # paired with flowering: fruit onset at threshold t in days from 1 Jan of the flowering season (as in 05_paired.py: shift by the difference of the two reference onsets)
    p = pd.read_parquet('paired.parquet')[K + ['py', 'q10', 'q10_fr', 'T_fl', 'P_fl', 'logn', 'logn_fr', 'yr', 'logeff', 'lat']]; h = g[K + ['py', 'q10', 'q10_ref', 'cen']].rename(columns={'q10': 'qt'})
    # fruit season year can differ from the flowering season year by k; recover the pairing through the reference onset: q10_fr(paired) = q10_ref + cen + 365k
    for k in (0, 1, -1):
        hh = h.assign(py=h.py - k); m = p.merge(hh, on=K + ['py']); m = m[np.abs(m.q10_fr - (m.q10_ref + m.cen + 365 * k)) < 1e-6]
        if k == 0: M = m.assign(qt_abs=m.qt + m.cen)
        else: M = pd.concat([M, m.assign(qt_abs=m.qt + m.cen + 365 * k)])
    M = M[(M.lat >= 30) & (M.lat < 65)]; M = M[M.groupby(K).py.transform('count') >= 5].copy(); M['gap_t'] = M.qt_abs - M.q10; M['gap'] = M.q10_fr - M.q10
    for y, lab in [('q10', 'flowering onset'), ('qt_abs', 'fruiting onset at this threshold'), ('q10_fr', 'fruiting onset at 0.55'), ('gap_t', 'interval at this threshold'), ('gap', 'interval at 0.55')]:
        rows.append(F.fit(M, y, ['T_fl', 'P_fl', 'logn', 'logn_fr', 'yr', 'logeff'], f'paired, score >= {t / 100:.2f}: {lab} ~ T before flowering'))
o = pd.DataFrame([r for r in rows if r]); o.to_csv('r06b_same_units.tsv', sep='\t', index=False)
for _, r in o.iterrows():
    c = 'aT' if pd.notna(r.get('aT')) else 'T_fl'; print(f"{r.test[:90]:90s} sp {int(r.species):5d} u {int(r.units):6d} {r[c]:6.2f} ({r[c + '_lo']:5.2f},{r[c + '_hi']:5.2f})")
