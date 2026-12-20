"""H2: state pairs that are rarer than lineage explains. Reads out/pairs_cells.tsv -> out/forbidden.tsv, out/forbidden_summary.tsv"""
from lib import *
from scipy.stats import norm
C = pd.read_csv(D + '/out/pairs_cells.tsv', sep='\t')
def bh(p):
    p = np.asarray(p); o = np.argsort(p); q = np.empty(len(p)); q[o] = np.minimum.accumulate((p[o] * len(p) / (np.arange(len(p)) + 1))[::-1])[::-1]; return q
rows = []; summ = []
for null in ('family', 'genus'):
    a = C[(C.set == 'all') & (C.null == null) & (C.exp >= 20)].copy(); a['p_under'] = norm.cdf(a.z); a['q'] = bh(a.p_under); a['p_over'] = norm.sf(a.z); a['q_over'] = bh(a.p_over)
    key = ['t1', 's1', 't2', 's2']
    for other in ('foc_species', 'other_species', 'single_state', 'reliable'):
        b = C[(C.set == other) & (C.null == null)][key + ['obs', 'exp', 'ratio']].rename(columns={'obs': 'obs_' + other, 'exp': 'exp_' + other, 'ratio': 'ratio_' + other}); a = a.merge(b, on=key, how='left')
    a['null'] = null; rows.append(a)
    for kind, g in list(a.groupby('kind')) + [('all pairs', a)]:
        fb = g[(g.ratio < 0.5) & (g.q < 0.05)]; rep = fb[(fb.exp_foc_species >= 5) & (fb.exp_other_species >= 5)]
        summ.append(dict(null=null, kind=kind, cells_tested=len(g), median_ratio=g.ratio.median(), share_ratio_below_0_5=(g.ratio < 0.5).mean(), share_ratio_0_8_to_1_25=((g.ratio > 0.8) & (g.ratio < 1.25)).mean(), under_half_fdr=len(fb), share_under_half_fdr=len(fb) / len(g),
                         empty_cells=int((g.obs == 0).sum()), testable_in_both_halves=len(rep), replicated_both_below_0_67=int(((rep.ratio_foc_species < 0.67) & (rep.ratio_other_species < 0.67)).sum()),
                         over_double_fdr=int(((g.ratio > 2) & (g.q_over < 0.05)).sum())))
A = pd.concat(rows); A.to_csv(D + '/out/forbidden_cells_all.tsv', sep='\t', index=False, float_format='%.4f')
F = A[(A.ratio < 0.5) & (A.q < 0.05)].sort_values(['null', 'ratio']); F.to_csv(D + '/out/forbidden.tsv', sep='\t', index=False, float_format='%.4f')
S = pd.DataFrame(summ); S.to_csv(D + '/out/forbidden_summary.tsv', sep='\t', index=False, float_format='%.4f')
pd.set_option('display.width', 250, 'display.max_columns', 40); print(S.round(3).to_string())
print(F[F.null == 'family'][['t1', 's1', 't2', 's2', 'kind', 'obs', 'exp', 'ratio', 'ratio_foc_species', 'ratio_other_species', 'ratio_reliable']].round(2).to_string())
