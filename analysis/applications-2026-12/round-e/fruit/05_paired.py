"""Flowering and fruiting onset on the SAME species x cell x season units; temperature windows before flowering, before fruiting and
during the interval; direct regression of the interval. Reads units_*.parquet (03_units.py). Writes paired.parquet, r05_paired.tsv."""
import numpy as np, pandas as pd, flib as F
K = F.K; fl = pd.read_parquet('units_flower.parquet'); fr = pd.read_parquet('units_fruit.parquet'); bd = pd.read_parquet('units_bud.parquet'); C = F.Clim()
def pair(fl, fr, suf):
    """attach the phase 'fr' that follows flowering of the same species, cell and season; L = mean interval between mean onsets, in [-60, 305)"""
    a = fl[K + ['cen', 'mq10']].drop_duplicates(K); b = fr[K + ['cen', 'mq10']].drop_duplicates(K); m = a.merge(b, on=K, suffixes=('', '_b')); dfl = m.cen + m.mq10; dfr = m.cen_b + m.mq10_b
    m['L'] = ((dfr - dfl + 60) % 365) - 60; m['k'] = np.rint((dfl + m.L - dfr) / 365).astype(int)                # fruit season year = flower season year + k
    f2 = fr.merge(m[K + ['L', 'k']], on=K); f2['py'] = f2.py - f2.k                                               # season year of the flowering that precedes
    for c in ['q10', 'q25', 'med', 'q75', 'q90']: f2[c] = f2[c] + f2.cen + 365 * f2.k                              # days from 1 Jan of the flowering season year
    f2 = f2[K + ['py', 'L', 'n', 'conc', 'q10', 'q25', 'med', 'q75', 'q90']].rename(columns={c: c + suf for c in ['n', 'conc', 'q10', 'q25', 'med', 'q75', 'q90']}); return f2
g = fl.copy()
for c in ['q10', 'q25', 'med', 'q75', 'q90']: g[c] = g[c] + g.cen
g['dfl'] = g.cen + g.mq10; g = g.merge(pair(fl, fr, '_fr'), on=K + ['py']); g = g[g.groupby(K).py.transform('count') >= 5].copy()
g['logn_fr'] = np.log(g.n_fr); g['gap'] = g.q10_fr - g.q10; g['gap_med'] = g.med_fr - g.med; g['mgap'] = g.groupby(K).gap.transform('mean')
g['T_fl'], g['P_fl'] = C.win(g, g.dfl); g['T_fr'], g['P_fr'] = C.win(g, g.dfl + g.mgap); g['T_int'], g['nm_int'] = C.span(g, g.dfl, g.dfl + g.mgap); g['T_after'], _ = C.span(g, g.dfl + 30.4375, np.maximum(g.dfl + g.mgap, g.dfl + 30.4375))
g['T_fr1'], _ = C.win(g, g.dfl + g.mgap, nm=1); g['T_fl1'], _ = C.win(g, g.dfl, nm=1); g['annP'] = C.annP(g)
g.to_parquet('paired.parquet', index=False); print('paired units', len(g), 'species', g.sp.nunique(), 'pairs', len(g[K].drop_duplicates()))
print('mean interval between onsets per species x cell: quantiles', g.drop_duplicates(K).mgap.quantile([.05, .1, .25, .5, .75, .9, .95]).round(0).to_dict())
rows = []; ctl = ['yr', 'logeff']
def block(z, t):
    R = rows.append
    R(F.fit(z, 'q10', ['T_fl', 'P_fl', 'logn'] + ctl, t + 'flowering onset ~ T before flowering'))
    R(F.fit(z, 'q10_fr', ['T_fl', 'P_fl', 'logn_fr'] + ctl, t + 'fruiting onset ~ T before flowering'))
    R(F.fit(z, 'q10_fr', ['T_fr', 'P_fr', 'logn_fr'] + ctl, t + 'fruiting onset ~ T before fruiting'))
    R(F.fit(z, 'q10_fr', ['T_fl', 'T_after', 'P_fl', 'logn_fr'] + ctl, t + 'fruiting onset ~ T before flowering + T after flowering month'))
    R(F.fit(z, 'q10', ['T_fl', 'T_after', 'P_fl', 'logn'] + ctl, t + 'flowering onset ~ T before flowering + T after flowering month (placebo for T after)'))
    R(F.fit(z, 'gap', ['T_fl', 'P_fl', 'logn', 'logn_fr'] + ctl, t + 'interval ~ T before flowering'))
    R(F.fit(z, 'gap', ['T_fl', 'T_after', 'P_fl', 'logn', 'logn_fr'] + ctl, t + 'interval ~ T before flowering + T after flowering month'))
    R(F.fit(z, 'gap', ['T_int', 'logn', 'logn_fr'] + ctl, t + 'interval ~ T during interval (months of both onsets inclusive)'))
    R(F.fit(z, 'gap', ['q10', 'T_after', 'logn', 'logn_fr'] + ctl, t + 'interval ~ flowering onset date + T after flowering month'))
    R(F.fit(z, 'q10_fr', ['q10', 'logn', 'logn_fr'] + ctl, t + 'fruiting onset ~ flowering onset (days per day)'))
    R(F.fit(z, 'med', ['T_fl', 'P_fl', 'logn'] + ctl, t + 'flowering median ~ T before flowering')); R(F.fit(z, 'med_fr', ['T_fl', 'P_fl', 'logn_fr'] + ctl, t + 'fruiting median ~ T before flowering'))
    R(F.fit(z, 'q90', ['T_fl', 'P_fl', 'logn'] + ctl, t + 'flowering end (90th pct) ~ T before flowering')); R(F.fit(z, 'q90_fr', ['T_fl', 'P_fl', 'logn_fr'] + ctl, t + 'fruiting end (90th pct) ~ T before flowering'))
    R(F.fit(z, 'gap_med', ['T_fl', 'P_fl', 'logn', 'logn_fr'] + ctl, t + 'median-to-median interval ~ T before flowering'))
N = (g.lat >= 30) & (g.lat < 65); S = g.lat <= -23; SUB = (g.lat >= 23) & (g.lat < 30)
block(g[N], 'N 30-65: '); block(g[N & (g.conc >= .5)], 'N 30-65, flowering concentrated: '); block(g[N & (g.conc >= .5) & (g.conc_fr >= .5)], 'N 30-65, both concentrated: ')
for lab, b in [('interval < 0 d', g.mgap < 0), ('interval 0-14 d', (g.mgap >= 0) & (g.mgap < 15)), ('interval 15-29 d', (g.mgap >= 15) & (g.mgap < 30)), ('interval 30-59 d', (g.mgap >= 30) & (g.mgap < 60)), ('interval 60-119 d', (g.mgap >= 60) & (g.mgap < 120)), ('interval 120+ d', g.mgap >= 120)]:
    z = g[N & b]; t = f'N 30-65, {lab}: '
    for r in [F.fit(z, 'q10', ['T_fl', 'P_fl', 'logn'] + ctl, t + 'flowering onset ~ T before flowering'), F.fit(z, 'q10_fr', ['T_fl', 'P_fl', 'logn_fr'] + ctl, t + 'fruiting onset ~ T before flowering'),
              F.fit(z, 'q10_fr', ['T_fr', 'P_fr', 'logn_fr'] + ctl, t + 'fruiting onset ~ T before fruiting'), F.fit(z, 'gap', ['T_fl', 'P_fl', 'logn', 'logn_fr'] + ctl, t + 'interval ~ T before flowering'),
              F.fit(z, 'gap', ['T_fl', 'T_after', 'P_fl', 'logn', 'logn_fr'] + ctl, t + 'interval ~ T before flowering + T after flowering month')]: rows.append(r)
block(g[S], 'S 23-60: '); block(g[S & (g.conc >= .5)], 'S 23-60, flowering concentrated: '); block(g[SUB], 'N 23-30: '); block(g[g.lat.abs() < 23], 'tropics: ')
o = F.show(rows); o.to_csv('r05_paired.tsv', sep='\t', index=False)
# bud -> flower -> fruit sequence on common units (N 30-65), all against T before flowering
b2 = pair(fl, bd, '_bd'); h = g.merge(b2.drop(columns='L'), on=K + ['py']); h = h[h.groupby(K).py.transform('count') >= 5]; h['logn_bd'] = np.log(h.n_bd); z = h[(h.lat >= 30) & (h.lat < 65)]; rows2 = []
for y, ln, lab in [('q10_bd', 'logn_bd', 'bud onset'), ('med_bd', 'logn_bd', 'bud median'), ('q10', 'logn', 'flowering onset'), ('med', 'logn', 'flowering median'), ('q90', 'logn', 'flowering end'), ('q10_fr', 'logn_fr', 'fruiting onset'), ('med_fr', 'logn_fr', 'fruiting median'), ('q90_fr', 'logn_fr', 'fruiting end')]:
    r = F.fit(z, y, ['T_fl', 'P_fl', ln] + ctl, 'sequence (units with bud, flower and fruit), N 30-65: ' + lab, extra=dict(mean_day=(z[y]).mean())); rows2.append(r)
o2 = F.show(rows2); o2.to_csv('r05_sequence.tsv', sep='\t', index=False)
