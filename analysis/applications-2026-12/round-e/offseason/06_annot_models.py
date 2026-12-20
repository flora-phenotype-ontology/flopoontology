"""Step 6. Controls with human annotations (iNaturalist observers' phenology annotations from GBIF, 10.15468/dl.3a2pzw).
(a) error rates of the detector inside and outside the season; (b) does the false-positive rate move with temperature;
(c) the whole analysis with human labels only (k = annotated 'flowers', n = all annotated observations of the species in the late period).
Writes results/annot_errors.tsv, results/annot_models.tsv, data/annot_pos.parquet."""
import numpy as np, pandas as pd, lib
a = pd.read_parquet('data/annot.parquet'); P = pd.read_parquet('data/pairs.parquet')[['sp', 'cy', 'cx', 'pair']]; W = pd.read_parquet('data/windows_v50q90.parquet')[['pair', 's', 'L']]
a = a[(a.year >= 2008) & (a.year <= 2025)].merge(P, on=['sp', 'cy', 'cx']).merge(W, on='pair'); a = a[a.L <= 180].copy()
a['py'], a['ph'], a['after'], a['before'] = lib.position(a.doy.values, a.year.values, a.s.values, a.L.values)
U = pd.read_parquet('data/U_v50q90.parquet')[['pair', 'py', 'T', 'Tclim', 'yr', 'logeff', 'zone', 'complete', 'n_late', 'k_late']]
a = a.merge(U, on=['pair', 'py'], how='left'); a['det'] = a.flower >= 0.5; a['det90'] = a.flower >= 0.9; a['neg'] = ~a.h_flower
a['hclass'] = np.where(a.h_flower, 'flowers', np.where(a.h_none, 'no flowers or fruits', np.where(a.h_fruit & ~a.h_bud, 'fruits only', np.where(a.h_bud & ~a.h_fruit, 'buds only', 'buds and fruits'))))
a.to_parquet('data/annot_pos.parquet', index=False)
print('annotated observations in the analysed species x cells', len(a), 'species', a.sp.nunique(), 'by phase', a.groupby('ph').size().to_dict())
rows = []
for ph, lab in [(0, 'in season'), (1, 'after the season (late half)'), (2, 'before the season (early half)')]:
    x = a[a.ph == ph]
    for thr, col in [(0.5, 'det'), (0.9, 'det90')]:
        r = dict(period=lab, threshold=thr, annotated=len(x), human_flowering_share=x.h_flower.mean(), detector_share=x[col].mean(), recall=x.loc[x.h_flower, col].mean(), false_positive_rate=x.loc[x.neg, col].mean(), precision=x.loc[x[col], 'h_flower'].mean())
        for hc in ['no flowers or fruits', 'fruits only', 'buds only', 'buds and fruits']: r['fpr: ' + hc] = x.loc[x.hclass == hc, col].mean(); r['n: ' + hc] = int((x.hclass == hc).sum())
        rows.append(r)
E = pd.DataFrame(rows); E.to_csv(lib.OUT + 'annot_errors.tsv', sep='\t', index=False, float_format='%.4f'); pd.set_option('display.width', 250); print(E.round(3).T.to_string())
# (b) error rates against temperature, observation level, species x cell fixed effects, late period
out = []
def obs_lpm(x, y, tag):
    x = x.dropna(subset=['T']); x = x[x.groupby('pair').py.transform('nunique') >= 3]
    if len(x) < 500: return
    b, se = lib.lpm(x[y].values.astype(float), np.ones(len(x)), x[['T', 'yr']].values, x.pair.values, lib.clus(x))
    out.append(dict(test=tag, observations=len(x), species=x.sp.nunique(), mean=x[y].mean(), points_per_C=100 * b[0], points_lo=100 * (b[0] - 1.96 * se[0]), points_hi=100 * (b[0] + 1.96 * se[0])))
L = a[(a.ph == 1) & (a.complete == True)]
obs_lpm(L[L.neg], 'det', 'false-positive rate (score >= 0.5 among human not flowering), late period')
obs_lpm(L[L.neg], 'det90', 'false-positive rate (score >= 0.9), late period')
for hc in ['no flowers or fruits', 'fruits only', 'buds only']: obs_lpm(L[L.hclass == hc], 'det', f'false-positive rate among "{hc}", late period')
obs_lpm(L[L.h_flower], 'det', 'recall (score >= 0.5 among human flowering), late period'); obs_lpm(L[L.h_flower], 'det90', 'recall (score >= 0.9), late period')
for zn in ['N 30-65', 'S 23-60']: obs_lpm(L[L.neg & (L.zone == zn)], 'det', f'false-positive rate, late period, {zn}')
# (c) human labels only
def unit_fit(x, kcol, tag, minn=5, minyears=5, xs=('T', 'yr')):
    g = x.groupby(['pair', 'py', 'sp', 'cy', 'cx']).agg(n=(kcol, 'size'), k=(kcol, 'sum'), T=('T', 'first'), yr=('yr', 'first'), logeff=('logeff', 'first')).reset_index().dropna(subset=['T'])
    g = g[g.n >= minn]; g = g[g.groupby('pair').py.transform('count') >= minyears]
    if g.sp.nunique() < 20: return
    b, se, nu, ng = lib.cpois(g.k.values, g.n.values, g[list(xs)].values, g.pair.values, lib.clus(g)); b2, se2 = lib.lpm(g.k.values, g.n.values, g[list(xs)].values, g.pair.values, lib.clus(g))
    out.append(dict(test=tag, units=len(g), species=g.sp.nunique(), observations=int(g.n.sum()), mean=g.k.sum() / g.n.sum(), ratio_per_C=np.exp(b[0]), ratio_lo=np.exp(b[0] - 1.96 * se[0]), ratio_hi=np.exp(b[0] + 1.96 * se[0]),
                    points_per_C=100 * b2[0], points_lo=100 * (b2[0] - 1.96 * se2[0]), points_hi=100 * (b2[0] + 1.96 * se2[0]), trend_per_year=b[1], trend_se=se[1]))
for minn, my in [(5, 5), (3, 4), (10, 5)]:
    unit_fit(L, 'h_flower', f'human labels only: annotated flowering share, late period (>= {minn} annotated, >= {my} years)', minn, my)
    unit_fit(L, 'det', f'detector on the same annotated observations (>= {minn}, >= {my} years)', minn, my)
for zn in ['N 30-65', 'S 23-60']: unit_fit(L[L.zone == zn], 'h_flower', f'human labels only, {zn}'); unit_fit(L[L.zone == zn], 'det', f'detector on the same annotated observations, {zn}')
L2 = L[L.h_flower | L.h_none]; unit_fit(L2, 'h_flower', 'human labels only: flowers against "no flowers or fruits" (fruit-only and bud-only left out)'); 
for j, lab in enumerate(['1-30 days after the season end', '31-60 days', '61-90 days', '91 or more days']):
    unit_fit(L[np.minimum((L.after - 1) // 30, 3) == j], 'h_flower', 'human labels only, ' + lab, 3, 4)
# detector share on photographs that carry NO human annotation (so the detector was not trained on anything like them): unit counts minus the annotated ones
g = L.groupby(['pair', 'py']).agg(na=('det', 'size'), ka=('det', 'sum')).reset_index(); V = pd.read_parquet('data/U_v50q90.parquet').merge(g, on=['pair', 'py'], how='left').fillna({'na': 0, 'ka': 0})
V['n'] = V.n_late - V.na; V['k'] = (V.k_late - V.ka).clip(lower=0); V = V[V.complete & (V.n >= 5) & V['T'].notna()]; V = V[V.groupby('pair').py.transform('count') >= 5]
b, se, nu, ng = lib.cpois(V.k.values, V.n.values, V[['T', 'yr']].values, V.pair.values, lib.clus(V)); b2, se2 = lib.lpm(V.k.values, V.n.values, V[['T', 'yr']].values, V.pair.values, lib.clus(V))
out.append(dict(test='detector on photographs without any human annotation, late period', units=len(V), species=V.sp.nunique(), observations=int(V.n.sum()), mean=V.k.sum() / V.n.sum(), ratio_per_C=np.exp(b[0]), ratio_lo=np.exp(b[0] - 1.96 * se[0]), ratio_hi=np.exp(b[0] + 1.96 * se[0]),
                points_per_C=100 * b2[0], points_lo=100 * (b2[0] - 1.96 * se2[0]), points_hi=100 * (b2[0] + 1.96 * se2[0]), trend_per_year=b[1], trend_se=se[1]))
O = pd.DataFrame(out); O.to_csv(lib.OUT + 'annot_models.tsv', sep='\t', index=False, float_format='%.4f'); pd.set_option('display.max_colwidth', 110); print(O.round(3).to_string(index=False))
