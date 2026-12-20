"""Arrival alone by wintering class (table of arrival alone, Fig. 5d) with the three Selasphorus hummingbirds that AVONET codes as
sedentary (S. rufus, S. platycercus, S. sasin) counted as migrants; their class then follows the winter records, as for every
migrant. Same model as b4_alone.py (spring dates, day 45-200). Writes r4/r_selasphorus_alone.tsv."""
import os, sys, numpy as np, pandas as pd
os.chdir('/mnt/data1/leechuck/paper-e/birds'); sys.path.insert(0, '.')
from lib import *
g = units(); g = g[(g.lat >= 30) & (g.lat < 65)].copy(); g['unit'] = g.species + '_' + g.cy.astype(str) + '_' + g.cx.astype(str)
SEL = ['Selasphorus rufus', 'Selasphorus platycercus', 'Selasphorus sasin']
print(g[g.species.isin(SEL)].drop_duplicates('species')[['species', 'migration', 'winter_share', 'lat_winter', 'mig']].to_string())
g['mig2'] = g.mig; s = g.species.isin(SEL); g.loc[s, 'mig2'] = np.where(g.loc[s, 'winter_share'] < 0.03, 'long', 'short')
rows = []
for m in ['q10', 'sq10', 'a50', 'alog', 'amean']:
    z = g[g[m].notna()].copy(); z = z[z.groupby('unit').py.transform('count') >= 5]; z['mon'] = z.cen + z.groupby('unit')[m].transform('mean')
    z['anomT'] = anomaly(z.cy.values, z.cx.values, z.py.values, z.mon.values); z = z.dropna(subset=['anomT']); z = z[((z.mon % 365) >= 45) & ((z.mon % 365) <= 200)]
    for col, tag in (('mig', 'AVONET as published'), ('mig2', 'three Selasphorus as migrants')):
        for cls in ('short', 'long'):
            zz = z[z[col] == cls]
            rows.append(dict(measure=m, coding=tag, cls=cls, **est2(zz, m, ['anomT', 'yr', 'logn', 'logeff'], zz.unit, 'anomT'), species=zz.species.nunique(), units=len(zz)))
r = pd.DataFrame(rows); r.to_csv('r4/r_selasphorus_alone.tsv', sep='\t', index=False); pd.set_option('display.width', 250); print(r.to_string())
