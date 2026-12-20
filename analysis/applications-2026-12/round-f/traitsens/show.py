import pandas as pd, sys
o = pd.read_csv('out/main.tsv', sep='\t'); pd.set_option('display.width', 250, 'display.max_colwidth', 62, 'display.max_rows', 3000)
o['m'] = o.model.str[:2]; o['c'] = o.est.round(2).astype(str) + ' (' + o.lo.round(2).astype(str) + ',' + o.hi.round(2).astype(str) + ')'
m = o[o.variant == 'main']
print(m[m.region == 'N 30-65'].pivot_table(index=['hyp', 'contrast', 'n1', 'n0'], columns='m', values='c', aggfunc='first', sort=False).to_string())
print(m[m.m == 'M2'].pivot_table(index=['contrast'], columns='region', values='c', aggfunc='first', sort=False).to_string())
print(m[m.m == 'M3'].pivot_table(index=['contrast'], columns='region', values='c', aggfunc='first', sort=False).to_string())
v = o[(o.variant != 'main') & o.variant.notna()]; v['vv'] = v.m + ' ' + v.variant.str[:22]
print(v.pivot_table(index=['contrast'], columns='vv', values='c', aggfunc='first', sort=False).to_string())
