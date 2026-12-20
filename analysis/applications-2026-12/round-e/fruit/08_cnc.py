"""Second ground data set: Chronicles of Nature Calendar (Ovaskainen et al. 2020, Sci. Data 7:47; Zenodo 10.5281/zenodo.3607556, v1.0.5, CC BY 4.0),
phenology recorded by staff of nature reserves of the former USSR. Phases used: onset of blooming; onset of fruiting (unripe); onset of fruiting (ripe);
onset of fruit dispersion. Units: species x site x year with both phases, 1960-2018, species x sites with >= 5 years; temperature as in the photograph analysis."""
import numpy as np, pandas as pd, flib as F
D = 'cnc/chronicle-of-nature-calendar.v1.0.5/'; p = pd.read_csv(D + 'phenology.csv', low_memory=False); tx = pd.read_csv(D + 'taxonomy.csv'); st = pd.read_csv(D + 'studysites.csv').drop_duplicates('studysite')
tx = tx[(tx.kindgom == 'Plantae') & (tx.taxonomiclevel == 'Species')][['taxonidentifier', 'species', 'family', 'class']].drop_duplicates('taxonidentifier')
p = p[(p.quality == 'OK') & (p.year >= 1960)].merge(tx, on='taxonidentifier').merge(st, on='studysite'); print('plant records 1960-2018', len(p), 'species', p.species.nunique(), 'sites', p.studysite.nunique())
C = F.Clim(y0=1958, pre=False); rows = []; PH = {'fl': 'onset of blooming', 'unripe': 'onset of fruiting (unripe)', 'ripe': 'onset of fruiting (ripe)', 'disp': 'onset of fruit dispersion', 'endfl': 'end of blooming'}
def tab(ev): return p[p.eventtype == ev].groupby(['species', 'studysite', 'year']).agg(d=('dayofyear', 'mean'), lat=('latitude', 'first'), lon=('longitude', 'first'), family=('family', 'first')).reset_index()
T = {k: tab(v) for k, v in PH.items()}; print({k: len(v) for k, v in T.items()})
def units(a, b):
    u = T[a].merge(T[b][['species', 'studysite', 'year', 'd']], on=['species', 'studysite', 'year'], suffixes=('', '_b')).rename(columns={'d': 'fl', 'd_b': 'fr'}); u = u[u.fr >= u.fl]
    u = u[u.groupby(['species', 'studysite']).year.transform('count') >= 5].copy(); u['sp'] = pd.factorize(u.species)[0]; u['fe'] = u.species + '_' + u.studysite; u['cy'] = np.floor(u.lat / 2).astype(int); u['cx'] = np.floor(u.lon / 2).astype(int); u['py'] = u.year; return u
for a, b, lab in [('fl', 'unripe', 'first unripe fruit'), ('fl', 'ripe', 'first ripe fruit'), ('fl', 'disp', 'onset of fruit dispersal'), ('fl', 'endfl', 'end of flowering'), ('unripe', 'ripe', 'unripe -> ripe (fl = unripe)')]:
    u = F.ground_block(units(a, b), C, rows, f'CNC {lab}: ', yc=1995); u.to_csv(f'cnc_units_{b if a == "fl" else "unripe_ripe"}.tsv', sep='\t', index=False)
    for per, bb in [('1960-1989', u.py < 1990), ('1990-2018', u.py >= 1990)]:
        z = u[bb]; z = z[z.groupby('fe').py.transform('count') >= 5]; F.ground_block(z, C, rows, f'CNC {lab}, {per}: ', yc=1995, strata=False)
# the three-phase sequence on identical units
m = T['fl'].merge(T['unripe'][['species', 'studysite', 'year', 'd']], on=['species', 'studysite', 'year'], suffixes=('', '_u')).merge(T['ripe'][['species', 'studysite', 'year', 'd']].rename(columns={'d': 'd_r'}), on=['species', 'studysite', 'year'])
m = m[(m.d_u >= m.d) & (m.d_r >= m.d_u)]; m = m[m.groupby(['species', 'studysite']).year.transform('count') >= 5].copy(); m['sp'] = pd.factorize(m.species)[0]; m['fe'] = m.species + '_' + m.studysite; m['cy'] = np.floor(m.lat / 2).astype(int); m['cx'] = np.floor(m.lon / 2).astype(int); m['py'] = m.year.astype(int)
m['T_fl'], _ = C.win(m, m.groupby('fe').d.transform('mean')); m['yr'] = m.py - 1995
for y, lab in [('d', 'first flower'), ('d_u', 'first unripe fruit'), ('d_r', 'first ripe fruit')]: rows.append(F.fit(m, y, ['T_fl', 'yr'], f'CNC same units, three phases, T before flowering: {lab}', fe='fe', extra=dict(mean_gap=(m[y] - m.d).mean())))
F.show(rows).to_csv('r08_cnc.tsv', sep='\t', index=False)
