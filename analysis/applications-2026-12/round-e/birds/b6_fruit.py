"""Q6: birds that eat fruit against the fruiting onset of the plants they eat (GloBI feeding records), same cell and year, N 30-65.
The interval is the linear difference of the two dates, each measured relative to its own fixed seasonal centre, so there is no wrap of the
year; pairs are restricted to partners whose mean dates lie within a window. Writes r_fruit.tsv."""
import numpy as np, pandas as pd
from lib import *
g = units(); g = g[(g.lat >= 30) & (g.lat < 65)]; tx = pd.read_csv(PD + 'flowering/data/obs-taxa.tsv', sep='\t').rename(columns={'species_taxon_id': 'sp', 'taxon': 'plant'})
fr = pd.read_parquet(PD + 'foodchain/fruit_groups.parquet').merge(tx, on='sp'); fr = fr[(fr.lat >= 30) & (fr.lat < 65)]; fr['p_on'] = fr.cen + fr.q10
fr = fr[['plant', 'cy', 'cx', 'py', 'p_on', 'q10', 'n', 'logeff', 'anomT', 'fleshy']].rename(columns={'q10': 'p_q10', 'n': 'p_n', 'logeff': 'p_logeff', 'anomT': 'p_anom'}); fr['logpn'] = np.log(fr.p_n); fr['p_anom'] = anomaly(fr.cy.values, fr.cx.values, fr.py.values, (fr.p_on - fr.p_q10 + fr.groupby(['plant', 'cy', 'cx']).p_q10.transform('mean')).values); fr = fr.dropna(subset=['p_anom'])
e = pd.read_csv(PD + 'foodchain/edges.tsv.gz', sep='\t', usecols=['cons', 'taxon', 'part', 'group'], dtype=str); e = e[e.group == 'bird'].rename(columns={'cons': 'species', 'taxon': 'plant'})
fruit = e[e.part.fillna('').str.contains('fruit|fruto|seed|semilla', case=False)].groupby(['species', 'plant']).size().rename('records').reset_index(); anyf = e.groupby(['species', 'plant']).size().rename('records').reset_index()
XS = ['p_anom', 'yr', 'logn', 'logpn', 'logeff', 'p_logeff']
def build(ed):
    p = fr.merge(ed, on='plant').merge(g, on=['species', 'cy', 'cx', 'py']); p['pair'] = p.species + '|' + p.plant + '|' + p.cy.astype(str) + '_' + p.cx.astype(str); return p
def run(p, m, win=None):
    z = p[p[m].notna()].copy(); z = z[z.groupby('pair').py.transform('count') >= 5]
    if not len(z): return dict(birds=0, units=0)
    z['gap'] = ((z.cen + z[m] - z.p_on + 182) % 365) - 182; z['mgap'] = z.groupby('pair').gap.transform('mean')
    if win: z = z[z.mgap.abs() <= win]
    if z.species.nunique() < 5 or len(z) < 200: return dict(birds=z.species.nunique(), units=len(z))
    z['int'] = z[m] - z.p_q10; r = dict(birds=z.species.nunique(), plants=z.plant.nunique(), units=len(z), mean_gap=round(z.gap.mean(), 1))
    for y, lab in [('int', 'interval'), (m, 'bird'), ('p_q10', 'plant'), ('gap', 'circular_interval')]:
        ee = est2(z, y, XS, z.pair, 'p_anom'); r[lab] = ee['est']; r[lab + '_lo'] = ee['lo']; r[lab + '_hi'] = ee['hi']; r[lab + '_lo_sp'] = ee['lo_sp']; r[lab + '_hi_sp'] = ee['hi_sp']
    return r
rows = []
for etag, ed in [('eats fruit or seed', fruit), ('eats fruit or seed, 2+ records', fruit[fruit.records >= 2]), ('any feeding record', anyf)]:
    P = build(ed); winter = (P.cen >= 290) | (P.cen < 75); summer = (P.cen >= 120) & (P.cen < 243)
    for m, btag in [('q10', 'first records'), ('a50', 'arrival by share'), ('med', 'median day'), ('q90', 'last records'), ('sq90', 'last records by share')]:
        S = [('all pairs', P.conc >= 0), ('frugivores (AVONET niche)', P.niche == 'Frugivore'), ('residents (AVONET 1)', P.mig == 'resident'), ('migrants (AVONET 3)', P.mig.isin(['short', 'long'])), ('seasonal (amplitude >= 0.8)', P.amp >= 0.8),
             ('autumn and winter visitors (centre Nov-mid Mar, amplitude >= 0.8)', winter & (P.amp >= 0.8)), ('summer visitors (centre May-Aug, amplitude >= 0.8)', summer & (P.amp >= 0.8)), ('fleshy fruit', P.fleshy == 1), ('fleshy fruit, seasonal (amplitude >= 0.8)', (P.fleshy == 1) & (P.amp >= 0.8))]
        for stag, mask in S:
            for win in (None, 45, 30):
                if etag != 'eats fruit or seed' and win == 30: continue
                rows.append(dict(edges=etag, bird_measure=btag, stratum=stag, window_days=win or 'none', **run(P[mask], m, win)))
r = pd.DataFrame(rows); r = r[r.units > 0]; r.to_csv('r_fruit.tsv', sep='\t', index=False); pd.set_option('display.width', 300); pd.set_option('display.max_rows', 900); pd.set_option('display.max_colwidth', 50)
print(r[['edges', 'bird_measure', 'stratum', 'window_days', 'birds', 'plants', 'units', 'mean_gap', 'interval', 'interval_lo', 'interval_hi', 'bird', 'bird_lo', 'bird_hi', 'plant', 'plant_lo', 'plant_hi', 'circular_interval']].to_string(index=False))
