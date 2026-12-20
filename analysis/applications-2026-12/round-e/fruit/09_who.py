"""Who, when and with what consequence (paired photograph units, 30-65 N unless stated). Reads paired.parquet, units_*.parquet, sp_traits.tsv.
Writes r09_who.tsv (strata), r09_season.tsv (sensitivity by calendar date of the event, both phases), r09_trend.tsv (days added since 1980), r09_consumers.tsv."""
import numpy as np, pandas as pd, os, flib as F
K = F.K; g = pd.read_parquet('paired.parquet'); t = pd.read_csv('sp_traits.tsv', sep='\t'); g = g.merge(t, on='sp', how='left'); N = g[(g.lat >= 30) & (g.lat < 65)].copy(); rows = []; ctl = ['yr', 'logeff']
def trio(z, tag):
    a = F.fit(z, 'q10', ['T_fl', 'P_fl', 'logn'] + ctl, tag + ' | flowering onset'); b = F.fit(z, 'q10_fr', ['T_fl', 'P_fl', 'logn_fr'] + ctl, tag + ' | fruiting onset'); c = F.fit(z, 'gap', ['T_fl', 'P_fl', 'logn', 'logn_fr'] + ctl, tag + ' | interval')
    for r in (a, b, c):
        if r: r['mean_interval'] = z.gap.mean(); rows.append(r)
def diff(z, flag, tag):
    z = z[z[flag].notna()].assign(Tx=lambda d: d.T_fl * d[flag])
    for y, ln in [('q10', ['logn']), ('q10_fr', ['logn_fr']), ('gap', ['logn', 'logn_fr'])]:
        r = F.fit(z, y, ['Tx', 'T_fl', 'P_fl'] + ln + ctl, f'DIFFERENCE {tag} | {y}')
        if r: rows.append(r)
trio(N, 'all')
for src, lab in [(N, 'flora or prediction'), (N[N.fleshy_flora.notna()].assign(fleshy=lambda d: d.fleshy_flora), 'flora value')]:
    trio(src[src.fleshy == 1], f'fleshy fruit ({lab})'); trio(src[src.fleshy == 0], f'dry fruit ({lab})'); diff(src, 'fleshy', f'fleshy minus dry ({lab})')
for ft in ['capsule', 'achene', 'berry', 'drupe', 'legume', 'nut', 'follicle', 'caryopsis', 'silique']:
    trio(N[N.ftype == ft], f'fruit type {ft} (flora or prediction)'); trio(N[N.ftype_flora == ft], f'fruit type {ft} (flora value)')
N['woody'] = N.growth.map({'woody': 1.0, 'herb': 0.0}); N['woody_p'] = N.habit_pred.map({'tree': 1.0, 'shrub': 1.0, 'herb': 0.0}); N['ann_p'] = N.life_pred.map({'annual': 1.0, 'perennial': 0.0})
trio(N[N.woody == 1], 'woody (flora value)'); trio(N[N.woody == 0], 'herb (flora value)'); diff(N, 'woody', 'woody minus herb (flora value)'); trio(N[N.woody_p == 1], 'woody (prediction)'); trio(N[N.woody_p == 0], 'herb (prediction)'); diff(N, 'woody_p', 'woody minus herb (prediction)')
trio(N[N.annual == 1], 'annual (flora value)'); trio(N[N.annual == 0], 'perennial (flora value)'); diff(N, 'annual', 'annual minus perennial (flora value)'); trio(N[N.ann_p == 1], 'annual (prediction)'); trio(N[N.ann_p == 0], 'perennial (prediction)')
s = N.drop_duplicates('sp').seed_length.dropna(); q = s.quantile([1 / 3, 2 / 3]).values
trio(N[N.seed_length <= q[0]], f'seed length, lower third (< {10 ** q[0] * 1000:.1f} mm; flora value)'); trio(N[(N.seed_length > q[0]) & (N.seed_length <= q[1])], 'seed length, middle third'); trio(N[N.seed_length > q[1]], f'seed length, upper third (> {10 ** q[1] * 1000:.1f} mm)')
N['seedz'] = (N.seed_length - s.mean()) / s.std(); diff(N, 'seedz', 'per SD of log seed length (flora value)')
for fam in N.drop_duplicates('sp').family.value_counts().head(14).index: trio(N[N.family == fam], f'family {fam}')
N['dfl365'] = N.dfl % 365; N['dfr365'] = (N.dfl + N.mgap) % 365
for lab, b in [('flowering onset before 1 May', N.dfl365 < 120), ('flowering onset May-June', (N.dfl365 >= 120) & (N.dfl365 < 181)), ('flowering onset from 1 July', N.dfl365 >= 181)]: trio(N[b & (N.mgap >= -30) & (N.mgap < 200)], lab)
for lab, b in [('fruiting onset before 1 July', N.dfr365 < 181), ('fruiting onset July-August', (N.dfr365 >= 181) & (N.dfr365 < 243)), ('fruiting onset from 1 September', N.dfr365 >= 243)]: trio(N[b & (N.mgap >= -30) & (N.mgap < 200)], lab)
N['late'] = (N.dfr365 >= 243) * 1.0; diff(N[(N.mgap >= -30) & (N.mgap < 200)], 'late', 'fruiting onset from 1 September minus earlier'); N['lgap'] = N.mgap / 30; diff(N[(N.mgap >= 0) & (N.mgap < 200)], 'lgap', 'per 30 days of mean interval (0-200 d)')
for lab, b in [('western North America (west of 100 W)', N.cx * 2 < -100), ('eastern North America', (N.cx * 2 >= -100) & (N.cx * 2 < -50)), ('Europe (15 W - 45 E)', (N.cx * 2 >= -16) & (N.cx * 2 < 45)), ('Asia (east of 45 E)', N.cx * 2 >= 45)]: trio(N[b], 'region ' + lab)
for lab, z in [('S 23-60', g[g.lat <= -23]), ('N 23-30', g[(g.lat >= 23) & (g.lat < 30)])]:
    trio(z, lab + ' all'); trio(z[z.fleshy == 1], lab + ' fleshy fruit'); trio(z[z.fleshy == 0], lab + ' dry fruit'); trio(z[(z.mgap >= 0) & (z.mgap < 60)], lab + ' mean interval 0-59 d')
F.show(rows).to_csv('r09_who.tsv', sep='\t', index=False)
# ---- sensitivity by calendar date of the event, each phase against the temperature of the 3 months before its own onset (all units of each phase, 30-65 N)
rows = []; U = {}
for ph in ('bud', 'flower', 'fruit'):
    u = pd.read_parquet(f'units_{ph}.parquet'); u = u[(u.lat >= 30) & (u.lat < 65)].copy(); u['day'] = (u.cen + u.mq10) % 365; u['phase'] = ph; U[ph] = u
    for lo, hi, lab in [(0, 91, 'Jan-Mar'), (91, 121, 'Apr'), (121, 152, 'May'), (152, 182, 'Jun'), (182, 213, 'Jul'), (213, 244, 'Aug'), (244, 305, 'Sep-Oct'), (305, 366, 'Nov-Dec')]:
        z = u[(u.day >= lo) & (u.day < hi)]; r = F.fit(z, 'q10', ['aT', 'aP', 'yr', 'logn', 'logeff'], f'{ph} onset in {lab}', extra=dict(phase=ph, mid=(lo + hi) / 2))
        if r: r['within_sd'] = (z.q10 - z.groupby(K).q10.transform('mean')).std(); rows.append(r)
        if ph == 'fruit':
            r = F.fit(z[z.conc >= .5], 'q10', ['aT', 'aP', 'yr', 'logn', 'logeff'], f'fruit (days concentrated) onset in {lab}', extra=dict(phase='fruit_conc', mid=(lo + hi) / 2))
            if r: rows.append(r)
# stacked: does the phase still matter at the same calendar date? day length at the mean onset date and latitude (CBM model, Forsythe et al. 1995)
def daylen(lat, day):
    th = 0.2163108 + 2 * np.arctan(0.9671396 * np.tan(0.00860 * (day - 186))); ph = np.arcsin(0.39795 * np.cos(th)); x = (np.sin(0.8333 * np.pi / 180) + np.sin(lat * np.pi / 180) * np.sin(ph)) / (np.cos(lat * np.pi / 180) * np.cos(ph)); return 24 - 24 / np.pi * np.arccos(np.clip(x, -1, 1))
for sel, lab in [(lambda u: u, 'all fruit units'), (lambda u: u[(u.phase != 'fruit') | (u.conc >= .5)], 'fruit units with concentrated days')]:
    z = sel(pd.concat([U['flower'], U['fruit']], ignore_index=True)).copy(); z['fe'] = z.phase + '_' + z.sp.astype(str) + '_' + z.cy.astype(str) + '_' + z.cx.astype(str); z['f'] = (z.phase == 'fruit') * 1.0; z['dl'] = daylen(z.lat.values, z.day.values); z['ddl'] = daylen(z.lat.values, z.day.values + 5) - daylen(z.lat.values, z.day.values - 5)
    z['Tf'] = z.aT * z.f; z['Td'] = z.aT * (z.day - 150) / 30; z['Td2'] = z.aT * ((z.day - 150) / 30) ** 2; z['Tdl'] = z.aT * (z.dl - 14); z['Tsh'] = z.aT * (z.ddl < 0); z['Pf'] = z.aP * z.f; z['nf'] = z.logn * z.f; z['ef'] = z.logeff * z.f; z['yf'] = z.yr * z.f; base = ['aP', 'Pf', 'yr', 'yf', 'logn', 'nf', 'logeff', 'ef']
    rows.append(F.fit(z, 'q10', ['Tf', 'aT'] + base, f'stacked ({lab}): fruit minus flower, no date term', fe='fe', extra=dict(phase='stack')))
    rows.append(F.fit(z, 'q10', ['Tf', 'aT', 'Td', 'Td2'] + base, f'stacked ({lab}): fruit minus flower at the same calendar date (date and date squared x T)', fe='fe', extra=dict(phase='stack')))
    rows.append(F.fit(z, 'q10', ['Tf', 'aT', 'Tdl', 'Tsh'] + base, f'stacked ({lab}): fruit minus flower at the same day length and sign of its change', fe='fe', extra=dict(phase='stack')))
    for ph in ('flower', 'fruit'):
        zz = z[z.phase == ph]; r = F.fit(zz, 'q10', ['Tsh', 'aT', 'Tdl', 'aP', 'yr', 'logn', 'logeff'], f'{ph} ({lab}): T x shortening days (after the solstice), with T x day length', fe='fe', extra=dict(phase='daylength'))
        if r: r['Tdl_b'] = r['Tdl']; rows.append(r)
o = pd.DataFrame([r for r in rows if r]); o.to_csv('r09_season.tsv', sep='\t', index=False)
# ---- days added to the interval since 1980: trend of the pre-flowering temperature (CRU, 1980-2025) x interval sensitivity
C = F.Clim(y0=1958, pre=False); p = N.drop_duplicates(K)[K + ['dfl', 'mgap']].copy(); yrs = np.arange(1980, 2026); tr = np.zeros(len(p)); M = np.zeros((len(yrs), len(p)))
for k, y in enumerate(yrs): M[k], _ = C.win(p.assign(py=y), p.dfl.values)
x = yrs - yrs.mean(); p['trend'] = (x[:, None] * (M - M.mean(0))).sum(0) / (x ** 2).sum() * 10; p['lon'] = p.cx * 2 + 1; out = []
ALL = [r for r in pd.read_csv('r09_who.tsv', sep='\t').to_dict('records')]
def sl(tag): r = [r for r in ALL if r['test'] == tag + ' | interval'][0]; return r['T_fl'], r['T_fl_lo'], r['T_fl_hi'], r['species']
for lab, b, tag in [('30-65 N, all', p.lon > -999, 'all'), ('western North America', p.lon < -100, 'region western North America (west of 100 W)'), ('eastern North America', (p.lon >= -100) & (p.lon < -50), 'region eastern North America'), ('Europe', (p.lon >= -16) & (p.lon < 45), 'region Europe (15 W - 45 E)'), ('Asia', p.lon >= 45, 'region Asia (east of 45 E)')]:
    try: s_, lo, hi, nsp = sl(tag)
    except IndexError: continue
    w = p[b].trend.mean() * 4.5; out.append(dict(region=lab, pairs=int(b.sum()), species=nsp, warming_per_decade=p[b].trend.mean(), warming_1980_2025=w, interval_per_C=s_, lo=lo, hi=hi, days_added=s_ * w, days_lo=lo * w, days_hi=hi * w, days_added_pooled_slope=sl('all')[0] * w))
pd.DataFrame(out).round(2).to_csv('r09_trend.tsv', sep='\t', index=False); print(pd.DataFrame(out).round(2).to_string(index=False))
# ---- consumers (GloBI feeding records of the food-chain analysis) of the plants with paired units
e = pd.read_csv(os.path.expanduser('~/tmp/paper-d/foodchain/edges.tsv.gz'), sep='\t', usecols=['taxon', 'cons', 'group', 'cfam']); sp = N.drop_duplicates('sp')[['taxon', 'fleshy', 'mgap']]; e = e.merge(sp, on='taxon'); out = []
for grp in ['bird', 'mammal', 'lepidoptera', 'other insect']:
    for lab, b in [('all plants with paired units', e.fleshy.notna() | True), ('fleshy-fruited', e.fleshy == 1)]:
        z = e[(e.group == grp) & b]; out.append(dict(group=grp, plants=lab, consumer_species=z.cons.nunique(), plant_species=z.taxon.nunique(), links=len(z)))
pd.DataFrame(out).to_csv('r09_consumers.tsv', sep='\t', index=False); print(pd.DataFrame(out).to_string(index=False))
z = e[(e.group == 'bird') & (e.fleshy == 1)]; print(z.groupby('cons').taxon.nunique().sort_values(ascending=False).head(12).to_dict()); print(z.groupby('cfam').cons.nunique().sort_values(ascending=False).head(8).to_dict())
