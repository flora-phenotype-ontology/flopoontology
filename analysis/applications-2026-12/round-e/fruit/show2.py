"""one line per stratum of r09_who.tsv: flowering, fruiting, interval slopes with block-year intervals"""
import pandas as pd, sys
o = pd.read_csv('r09_who.tsv', sep='\t'); f = lambda r, c='T_fl': f"{r[c]:6.2f} ({r[c + '_lo']:5.2f},{r[c + '_hi']:5.2f})"
d = o[~o.test.str.startswith('DIFF')].copy(); d['s'] = d.test.str.split(' \\| ').str[0]; d['w'] = d.test.str.split(' \\| ').str[1]
for s, z in d.groupby('s', sort=False):
    z = z.set_index('w'); print(f"{s[:62]:62s} sp {int(z.species.iloc[0]):5d} u {int(z.units.iloc[0]):6d} gap {z.mean_interval.iloc[0]:5.0f} | fl {f(z.loc['flowering onset'])} | fr {f(z.loc['fruiting onset'])} | int {f(z.loc['interval'])}")
for _, r in o[o.test.str.startswith('DIFF')].iterrows(): print(f"{r.test[:80]:80s} sp {int(r.species):5d} {f(r, 'Tx')}")
