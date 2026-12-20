"""Rain effect (days per doubling of rainfall of the three preseason months) with the corrected window; both kinds of clustering via CL. -> rain.tsv"""
import numpy as np, pandas as pd, lib
g = lib.load(); g = g[g.conc >= .5]; rows = []; N = (g.lat >= 30) & (g.lat < 65); S = g.lat <= -23
for tag, m in [('N 30-65', N), ('N 30-65, under 500 mm', N & (g.annP < 500)), ('N 30-65, 500 mm or more', N & (g.annP >= 500)), ('N 23-30', (g.lat >= 23) & (g.lat < 30)), ('S 23-60', S), ('S 23-60, under 800 mm', S & (g.annP < 800)), ('S 23-60, 800 mm or more', S & (g.annP >= 800)), ('tropics', g.lat.abs() < 23)]:
    for lab, y, add in [('', 'q10', []), (' | + effort onset', 'q10', ['eff_q10']), (' | equal numbers', 's10_q10', [])]:
        r = lib.fit(g[m], y, ['anomT'] + lib.BASE + add)
        if r: rows.append(dict(test=tag + lab, rain_per_doubling=r['anomP'] * np.log(2), lo=r['anomP_lo'] * np.log(2), hi=r['anomP_hi'] * np.log(2), per_C=r['anomT'], T_lo=r['anomT_lo'], T_hi=r['anomT_hi'], species=r['species'], units=r['units']))
o = pd.DataFrame(rows); o.to_csv(lib.OUT + 'rain.tsv', sep='\t', index=False); pd.set_option('display.width', 220); print(o.round(2).to_string(index=False))
