"""Step 8. (a) Absolute size of flowering after the season in 2021-2025, corrected for detector error (recall and false-positive rate
measured on human-annotated photographs of the same period class). (b) Cost: does flowering after the season predict a later start or a
lower flowering share in the next main season? Writes results/levels.tsv, results/cost.tsv."""
import os, numpy as np, pandas as pd, lib
from scipy.stats import poisson
U = pd.read_parquet('data/U_v50q90.parquet'); a = pd.read_parquet('data/annot_pos.parquet', columns=['pair', 'py', 'ph', 'after', 'h_flower', 'det', 'det90', 'flower'])
rows = []
late = a[a.ph == 1]; far = late[late.after > 60]
def rates(x, col): return x.loc[x.h_flower, col].mean(), x.loc[~x.h_flower, col].mean()
u = U[U.complete & (U.py >= 2021)].copy(); u['n_far'] = u.n_s2 + u.n_s3; u['k_far'] = u.k_s2 + u.k_s3
for lab, x, n, k in [('late half of the off-season, score >= 0.5', late, u.n_late.sum(), u.k50_late.sum()), ('late half, score >= 0.9', late, u.n_late.sum(), u.k90_late.sum()), ('more than 60 days after the season end, score >= 0.5', far, u.n_far.sum(), u.k_far.sum())]:
    col = 'det90' if '0.9' in lab else 'det'; tpr, fpr = rates(x, col); raw = k / n
    rows.append(dict(quantity=lab, years='2021-2025', photographs=int(n), flagged=int(k), raw_share=raw, recall=tpr, false_positive_rate=fpr, corrected_share=(raw - fpr) / (tpr - fpr), annotated=len(x), human_share_in_annotated=x.h_flower.mean()))
# whole archive of the analysed pairs: where do flowering photographs fall
allu = U[(U.py >= 2021) & (U.py <= 2024)]; tot = allu.k_in.sum() + allu.k_late.sum() + allu.k_early.sum()
rows.append(dict(quantity='share of all flowering photographs (score >= 0.5) that fall in the late half of the off-season', years='2021-2024', photographs=int(tot), flagged=int(allu.k_late.sum()), raw_share=allu.k_late.sum() / tot))
rows.append(dict(quantity='share of all flowering photographs (score >= 0.5) that fall in the early half of the off-season', years='2021-2024', photographs=int(tot), flagged=int(allu.k_early.sum()), raw_share=allu.k_early.sum() / tot))
# species with flowering more than 60 days after the season end, beyond what false positives give (score >= 0.9 not stored by distance: use 0.5 with its false-positive rate)
tpr, fpr = rates(far, 'det'); s = u.groupby('sp').agg(n=('n_far', 'sum'), k=('k_far', 'sum')).reset_index()
for mn in [20, 50, 200]:
    x = s[s.n >= mn]; p = poisson.sf(x.k - 1, x.n * fpr); rows.append(dict(quantity=f'species with flowering more than 60 days after the season end above the false-positive expectation (Poisson P < 0.01), among species with at least {mn} photographs there', years='2021-2025', photographs=int(len(x)), flagged=int((p < 0.01).sum()), raw_share=(p < 0.01).mean(), false_positive_rate=fpr, corrected_share=((x.k / x.n).median() - fpr) / (tpr - fpr)))
    rows.append(dict(quantity=f'species with any flagged photograph more than 60 days after the season end (at least {mn} photographs)', years='2021-2025', photographs=int(len(x)), flagged=int((x.k > 0).sum()), raw_share=(x.k > 0).mean()))
pd.DataFrame(rows).to_csv(lib.OUT + 'levels.tsv', sep='\t', index=False, float_format='%.4f'); pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 120); print(pd.DataFrame(rows).round(4).to_string(index=False))
# ---- cost
G = pd.read_parquet(os.path.expanduser('~/tmp/paper-d/climq/d_groups.parquet'))          # onset of the main analysis: q10 relative to the species x cell centre
G = G.rename(columns={'py': 'py_next'}); U['py_next'] = U.py + 1; U['share_late'] = U.k_late / U.n_late.clip(lower=1); U['n_far'] = U.n_s1 + U.n_s2 + U.n_s3; U['share_far'] = (U.k_s1 + U.k_s2 + U.k_s3) / U.n_far.clip(lower=1)
nx = U[['pair', 'py', 'n_in', 'k_in']].rename(columns={'py': 'py_next', 'n_in': 'n_in_next', 'k_in': 'k_in_next'})
z = U[U.complete & (U.s + U.L <= 365) & (U.latc >= 30)].merge(G[['sp', 'cy', 'cx', 'py_next', 'q10', 'med', 'anomT', 'anomP', 'logn', 'logeff', 'cen', 'conc']].rename(columns={'logeff': 'logeff_next'}), on=['sp', 'cy', 'cx', 'py_next']).merge(nx, on=['pair', 'py_next'], how='left')
z = z[(z.cen >= z.s) & (z.cen <= z.s + z.L) & (z.conc >= 0.5)]; out = []
def run(x, pred, tag, minn=5):
    x = x[(x.n_late >= minn) if pred == 'share_late' else (x.n_far >= minn)]; x = x[x.groupby('pair').py.transform('count') >= 4]
    if x.sp.nunique() < 30: return
    for y, ylab in [('q10', 'start of the next season (10th percentile, days)'), ('med', 'median day of the next season (days)')]:
        for xs in [(pred, 'anomT', 'anomP', 'yr', 'logn', 'logeff_next'), (pred, 'anomT', 'anomP', 'yr', 'logn', 'logeff_next', 'T')]:
            b, se = lib.lpm(x[y].values, np.ones(len(x)), x[list(xs)].values.astype(float), x.pair.values, lib.clus(x))
            out.append(dict(test=tag, outcome=ylab, covariates='+'.join(xs[1:]), units=len(x), species=x.sp.nunique(), sd_predictor_within=(x[pred] - x.groupby('pair')[pred].transform('mean')).std(), effect_per_10_points=b[0] / 10, lo=(b[0] - 1.96 * se[0]) / 10, hi=(b[0] + 1.96 * se[0]) / 10, spring_T_effect=b[1]))
    xx = x[x.n_in_next >= 10]; xs = (pred, 'anomT', 'yr', 'T')
    b, se = lib.lpm(xx.k_in_next.values, xx.n_in_next.values, xx[list(xs)].values.astype(float), xx.pair.values, lib.clus(xx))
    out.append(dict(test=tag, outcome='flowering share of photographs in the next main season (share points)', covariates='+'.join(xs[1:]), units=len(xx), species=xx.sp.nunique(), effect_per_10_points=10 * b[0], lo=10 * (b[0] - 1.96 * se[0]), hi=10 * (b[0] + 1.96 * se[0])))
run(z, 'share_late', 'flowering share in the late half of the off-season (per 10 share points)'); run(z, 'share_late', 'the same, at least 20 late photographs', 20)
run(z, 'share_far', 'flowering share more than 30 days after the season end (per 10 share points)'); run(z, 'share_far', 'the same, at least 20 photographs', 20)
O = pd.DataFrame(out); O.to_csv(lib.OUT + 'cost.tsv', sep='\t', index=False, float_format='%.4f'); print(O.round(3).to_string(index=False))
