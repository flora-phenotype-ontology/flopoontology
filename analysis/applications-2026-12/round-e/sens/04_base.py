"""Main estimate, observer-activity controls, and the preseason window (question 6). -> results/base.tsv, results/window.tsv"""
import numpy as np, pandas as pd, lib
rng = np.random.default_rng(1); rows = []
gr = lib.load(ref=True); g = lib.load(); R = lib.regions(g); Rr = lib.regions(gr)
def controls(z, tag, y='q10', T='anomT', extra=[], term=None, nplac=20):
    term = term or T; xs = [T] + extra + lib.BASE; out = []
    out.append(lib.row(tag + ' | covariates: rain, year, log n, log effort', lib.fit(z, y, xs), term))
    out.append(lib.row(tag + ' | no covariates', lib.fit(z, y, [T] + extra), term))
    out.append(lib.row(tag + ' | + effort onset (10th percentile of all plant observations)', lib.fit(z, y, xs + ['eff_q10']), term))
    out.append(lib.row(tag + ' | equal numbers (10 random flowering observations per unit)', lib.fit(z, 's10_' + y if y in ('q10', 'med', 'q90', 'dur') else y, xs), term))
    if y == 'q10':
        out.append(lib.row(tag + ' | share-based onset (0.5 of own observations)', lib.fit(z, 'share50', xs, min_years=5), term))
        out.append(lib.row(tag + ' | share-based onset (0.25)', lib.fit(z, 'share25', xs, min_years=5), term))
    pl = [lib.fit(lib.shuffle_years(z, [c for c in z.columns if c.startswith(('anomT', 'anomP', 'aT', 'd_'))], rng), y, xs)[term] for _ in range(nplac)]
    out.append(dict(test=tag + f' | placebo: climate shuffled among years within species x cell ({nplac} draws; mean, min, max)', term=term, est=np.mean(pl), lo=np.min(pl), hi=np.max(pl), species=z.sp.nunique(), units=len(z)))
    return out
if __name__ == '__main__':
    for nm in R:
        rows.append(lib.row(f'{nm} | reference window definition (d_rain.py), seasonal species', lib.fit(gr[Rr[nm] & (gr.conc >= .5)], 'q10', ['anomT'] + lib.BASE), 'anomT'))
        z = g[R[nm] & (g.conc >= .5)]; rows += controls(z, f'{nm} | corrected window, seasonal species')
        rows.append(lib.row(f'{nm} | corrected window, all species', lib.fit(g[R[nm]], 'q10', ['anomT'] + lib.BASE), 'anomT'))
        rows.append(lib.row(f'{nm} | corrected window, units whose onset month wraps the year only', lib.fit(z[z.wrap], 'q10', ['anomT'] + lib.BASE), 'anomT'))
        rows.append(lib.row(f'{nm} | reference window, same wrapped units', lib.fit(gr[Rr[nm] & (gr.conc >= .5) & gr.wrap], 'q10', ['anomT'] + lib.BASE), 'anomT'))
    o = pd.DataFrame(rows); o.to_csv(lib.OUT + 'base.tsv', sep='\t', index=False); pd.set_option('display.width', 250, 'display.max_colwidth', 110); print(o.round(2).to_string(index=False))
    # ---- windows
    W = []; S = g[g.conc >= .5].copy(); Rs = lib.regions(S)
    for w in (1, 2, 3, 4, 6): S[f'T_w{w}'] = S[[f'aT{k}' for k in range(w)]].mean(1)
    S['T_b3'] = S[['aT1', 'aT2', 'aT3']].mean(1); S['anomP_w3'] = S.anomP
    # window chosen per species, cross-fitted: chosen on odd season years, applied to even years, and the reverse
    half = (S.py % 2).values; cand = [1, 2, 3, 4, 6]; S['T_best_cv'] = np.nan; S['T_best_in'] = np.nan; S['w_cv'] = np.nan; S['w_in'] = np.nan
    def choose(z):
        sc = {}
        for w in cand:
            c = ['q10', f'T_w{w}']; x = z[c] - z[c].groupby(z.gid).transform('mean'); sxy = (x.q10 * x[f'T_w{w}']).groupby(z.sp).sum(); sxx = (x[f'T_w{w}'] ** 2).groupby(z.sp).sum(); sc[w] = sxy ** 2 / sxx
        return pd.DataFrame(sc).fillna(-1).idxmax(axis=1)
    for h in (0, 1):
        ch = choose(S[half != h]); wsel = S.sp.map(ch); m = (half == h)
        for w in cand: mm = m & (wsel == w).values; S.loc[mm, 'T_best_cv'] = S.loc[mm, f'T_w{w}']; S.loc[mm, 'w_cv'] = w
    ch = choose(S); wsel = S.sp.map(ch)
    for w in cand: mm = (wsel == w).values; S.loc[mm, 'T_best_in'] = S.loc[mm, f'T_w{w}']; S.loc[mm, 'w_in'] = w
    for nm in Rs:
        z = S[Rs[nm]]
        for w in (1, 2, 3, 4, 6):
            for lab, xs in [('', [f'T_w{w}', f'anomP_w{w}', 'yr', 'logn', 'logeff']), (' + effort onset', [f'T_w{w}', f'anomP_w{w}', 'yr', 'logn', 'logeff', 'eff_q10'])]:
                r = lib.fit(z, 'q10', xs); W.append(dict(lib.row(f'{nm} | {w} month(s) ending in the onset month{lab}', r, f'T_w{w}'), r2=r['_model'].rsquared if r else np.nan, sdT=(z[f'T_w{w}'] - z.groupby('gid')[f'T_w{w}'].transform('mean')).std()))
            r = lib.fit(z, 's10_q10', [f'T_w{w}', f'anomP_w{w}', 'yr', 'logn', 'logeff']); W.append(lib.row(f'{nm} | {w} month(s), equal numbers', r, f'T_w{w}'))
        W.append(lib.row(f'{nm} | 3 months before the onset month (onset month excluded)', lib.fit(z, 'q10', ['T_b3'] + lib.BASE), 'T_b3'))
        W.append(lib.row(f'{nm} | window chosen per species on the other half of the years (cross-fitted)', lib.fit(z, 'q10', ['T_best_cv'] + lib.BASE), 'T_best_cv'))
        W.append(lib.row(f'{nm} | window chosen per species on the same years (optimistic)', lib.fit(z, 'q10', ['T_best_in'] + lib.BASE), 'T_best_in'))
        sp1 = z.drop_duplicates('sp'); W.append(dict(test=f'{nm} | share of species by chosen window (1,2,3,4,6 months)', term='w_in', est=np.nan, species=len(sp1), extra=' '.join(f'{(sp1.w_in == w).mean():.2f}' for w in cand)))
    o = pd.DataFrame(W); o.to_csv(lib.OUT + 'window.tsv', sep='\t', index=False); print(o.round(3).to_string(index=False))
