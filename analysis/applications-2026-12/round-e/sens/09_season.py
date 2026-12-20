"""Question 5: peak (median), end (90th percentile) and length (90th minus 10th percentile) of flowering against temperature. -> results/season.tsv"""
import numpy as np, pandas as pd, lib
rng = np.random.default_rng(5); g = lib.load(); g = g[g.conc >= .5].copy(); R = lib.regions(g); rows = []
g['eff_dur'] = g.eff_q90 - g.eff_q10; g['q05_95'] = np.nan; g['iqr'] = np.nan
g['T_grow'] = g[['aT0', 'aT1', 'aT2']].mean(1)
for nm in ['N 30-65', 'S 23-60', 'N 23-30']:
    z = g[R[nm]]
    for y, lab, effc in [('q10', 'onset (10th percentile)', 'eff_q10'), ('med', 'peak (median)', 'eff_med'), ('q90', 'end (90th percentile)', 'eff_q90'), ('dur', 'length (90th minus 10th percentile)', 'eff_dur')]:
        for Tlab, T, P in [('temperature before onset', 'anomT', 'anomP')] + ([('temperature of the 3 months to the mean peak', 'anomT_med', 'anomP_med')] if y == 'med' else []) + ([('temperature of the 3 months to the mean end', 'anomT_q90', 'anomP_q90')] if y in ('q90', 'dur') else []):
            xs = [T, P, 'yr', 'logn', 'logeff']; tag = f'{nm} | {lab} | {Tlab}'
            rows.append(lib.row(tag, lib.fit(z, y, xs), T)); rows.append(lib.row(tag + ' | + effort timing (same percentile of all plant observations)', lib.fit(z, y, xs + ([effc] if y != 'dur' else ['eff_q10', 'eff_q90'])), T))
            rows.append(lib.row(tag + ' | equal numbers', lib.fit(z, 's10_' + y, xs), T))
            rows.append(lib.row(tag + ' | units with 30 or more flowering observations', lib.fit(z[z.n >= 30], y, xs), T))
            pl = [lib.fit(lib.shuffle_years(z, [T, P], rng), y, xs)[T] for _ in range(10)]; rows.append(dict(test=tag + ' | placebo (10 draws; mean, min, max)', term=T, est=np.mean(pl), lo=np.min(pl), hi=np.max(pl), species=z.sp.nunique(), units=len(z)))
    # both windows jointly for the end and the length
    for y in ('q90', 'dur'):
        r = lib.fit(z, y, ['anomT', 'anomT_q90', 'anomP', 'yr', 'logn', 'logeff']); rows.append(lib.row(f'{nm} | {y} | joint: temperature before onset', r, 'anomT')); rows.append(lib.row(f'{nm} | {y} | joint: temperature to the mean end', r, 'anomT_q90'))
    # the effort season itself: does the season of all plant observations lengthen?
    c = z.drop_duplicates(['cy', 'cx', 'py', 'cen']).copy()
    for y in ('eff_q10', 'eff_q90', 'eff_dur'): rows.append(lib.row(f'{nm} | all plant observations of the cell: {y}', lib.fit(c, y, ['anomT', 'anomP', 'yr', 'logeff']), 'anomT'))
    # by length of the species' season
    md = z.groupby('gid').dur.transform('mean'); qs = pd.qcut(md, 4)
    for iv in qs.cat.categories: rows.append(lib.row(f'{nm} | length | species x cell with mean length {iv.left:.0f} to {iv.right:.0f} days', lib.fit(z[qs == iv], 'dur', ['anomT'] + lib.BASE), 'anomT'))
o = pd.DataFrame(rows); o.to_csv(lib.OUT + 'season.tsv', sep='\t', index=False); pd.set_option('display.width', 250, 'display.max_colwidth', 140, 'display.max_rows', 2000); print(o.round(2).to_string(index=False))
