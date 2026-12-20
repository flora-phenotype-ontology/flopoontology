"""H3b: do geophytes respond less to cold-season warming than other herbs? Winter model of `sens` (preseason and cold-season anomaly jointly) with trait interactions. -> out/winter.tsv"""
import numpy as np, pandas as pd, tlib
g = tlib.load(); rows = []
g['p_annual'] = np.where(g.p_life_span == 'annual', 1.0, np.where(g.p_life_span == 'perennial', 0.0, np.nan)); g['p_woody'] = np.where(g.p_habit.isin(['tree', 'shrub']), 1.0, np.where(g.p_habit == 'herb', 0.0, np.nan))
g['woody_all'] = g.woody.fillna(g.p_woody); g['annual_all'] = g.annual.fillna(g.p_annual)
g['perherb'] = (g.woody == 0) & (g.annual == 0); g['nonwoody_broad'] = (g.woody_all == 0) & (g.annual_all != 1) & (g.n_statements >= 10)
W = g[(g.wgap >= 0) & (g.wgap <= 5) & g.region.isin(['NAm', 'Eur', 'EAs'])].dropna(subset=['aTwin']).copy()
for tr, tname in [('geophyte', 'geophyte'), ('a_bulb', 'bulb'), ('a_rhizome', 'rhizome')]:
    for sname, m in [('perennial herbs (flora)', W.perherb), ('non-woody non-annual with a description', W.nonwoody_broad), ('all species with a description', W.n_statements >= 10)]:
        for cname, cm in [('all winters', W.Twin > -99), ('cold-season mean above -5 C', W.Twin > -5), ('cold-season mean above 0 C', W.Twin > 0)]:
            z = W[m & cm].copy()
            if tr == 'a_rhizome': z = z[z.geophyte == 0]
            n1 = z[z[tr] == 1].sp.nunique(); n0 = z[z[tr] == 0].sp.nunique()
            if min(n1, n0) < 15: continue
            z['Tx'] = z.anomT * z[tr]; z['Wx'] = z.aTwin * z[tr]; c2 = tlib.controls(z, 2); wc = []
            b = pd.cut(z.cday, [0, 120, 150, 180, 210, 366], right=False, labels=False)
            for k in (0, 1, 3, 4): z[f'Wx_d{k}'] = z.aTwin * (b == k); wc.append(f'Wx_d{k}')
            z['Wx_Twin'] = z.aTwin * (z.Twin - z.Twin.mean()) / 10; wc.append('Wx_Twin')
            for lab, xs, ab in [('W0 trait alone', [], None), ('W2 + flowering date, growth, cell climate (both anomalies)', c2 + wc, None), ('W3 within family (preseason slopes per family)', c2 + wc, 'family')]:
                r = tlib.fit(z, 'q10', ['anomT', 'aTwin', 'Tx', 'Wx'] + xs + tlib.BASE, absorb=ab, want=['Tx', 'Wx', 'aTwin', 'anomT'])
                for term, what in [('Wx', 'cold-season anomaly x trait'), ('Tx', 'preseason anomaly x trait'), ('aTwin', 'cold-season anomaly, reference class'), ('anomT', 'preseason anomaly, reference class')]:
                    e = tlib.out(f'{tname} | {sname} | {cname}', r, term, model=lab, what=what, n1=n1, n0=n0); rows.append(e)
o = pd.DataFrame(rows); o.to_csv('out/winter.tsv', sep='\t', index=False); pd.set_option('display.width', 250, 'display.max_colwidth', 90, 'display.max_rows', 1000)
print(o[o.term.isin(['Wx', 'Tx'])][['test', 'model', 'what', 'est', 'lo', 'hi', 'p', 'n1', 'n0', 'units']].round(3).to_string(index=False))
