"""Task 5: photographs against sheets on the species that have both."""
import pandas as pd, numpy as np, json, hashlib
import statsmodels.api as sm
from scipy.stats import spearmanr, rankdata
from lib import *
rng = np.random.default_rng(0)
sp = species(); sp['trop'] = np.where(sp.climate == 'unknown', None, np.where(sp.tropical, 'tropical', 'not tropical'))
c = load_cat(['taxon', 'trait', 'set', 'ref', 'photo_top', 'photo_conf', 'photo_hit', 'photo_n', 'sheet_top', 'sheet_conf', 'sheet_hit', 'sheet_n'])
c = c[c.photo_top.notna() & c.sheet_top.notna()].merge(sp[['taxon', 'family', 'genus', 'growth', 'clade', 'trop', 'continent']], on='taxon', how='left')
COLOUR = ['flower_colour', 'fruit_colour']
# ---- per trait, per reference set
rows = []
for s in ['flora', 'indep', 'austraits', 'gift', 'try', 'westafrica']:
    x = c[c.set == s]; Sp, Ss = Scorer(x, 'photo'), Scorer(x, 'sheet')
    bp, bs_ = Sp.ba(), Ss.ba(); tl = sorted(set(bp) & set(bs_))
    A = Sp.boot(lambda w: [Sp.ba(None, w).get(t, np.nan) for t in tl], 200); Bm = Ss.boot(lambda w: [Ss.ba(None, w).get(t, np.nan) for t in tl], 200)
    for i, t in enumerate(tl):
        d = A[:, i] - Bm[:, i]
        rows.append(dict(set=s, trait=t, species=int((Sp.d.trait == t).sum()), photo_ba=bp[t], sheet_ba=bs_[t], sheet_minus_photo=bs_[t] - bp[t],
                         lo=np.nanpercentile(-d, 2.5), hi=np.nanpercentile(-d, 97.5), photo_acc=Sp.d.inset[Sp.d.trait == t].mean(), sheet_acc=Ss.d.inset[Ss.d.trait == t].mean()))
    d = np.nanmean(Bm, 1) - np.nanmean(A, 1)
    rows.append(dict(set=s, trait='MEAN', species=Sp.d.taxon.nunique(), photo_ba=np.mean([bp[t] for t in tl]), sheet_ba=np.mean([bs_[t] for t in tl]),
                     sheet_minus_photo=np.mean([bs_[t] - bp[t] for t in tl]), lo=np.percentile(d, 2.5), hi=np.percentile(d, 97.5), photo_acc=Sp.d.inset.mean(), sheet_acc=Ss.d.inset.mean()))
T = pd.DataFrame(rows); T.to_csv('results/photo-sheet-traits.tsv', sep='\t', index=False, float_format='%.4f'); print(T.round(3).to_string())

# ---- which plants: difference in the share of right values, by stratum (flora labels, one value; and GIFT)
ps = pd.read_csv('data/photo-sizes-all.tsv.gz', sep='\t'); ps = ps[ps.trait.isin(['leaf_length', 'flower_diameter', 'fruit_length', 'height'])]
ps = ps.pivot_table(index='taxon', columns='trait', values='values', aggfunc='first').reset_index()
c = c.merge(ps, on='taxon', how='left')
org = c.trait.map(ORGAN); c['organ'] = org
c['organ_size'] = np.select([org == 'leaf', org == 'flower', org == 'fruit'], [c.leaf_length, c.flower_diameter, c.fruit_length], c.height)
c['size_class'] = c.groupby('organ').organ_size.transform(lambda q: pd.qcut(q, 3, labels=['small', 'middle', 'large']).astype(object))
c['organ_size_z'] = c.groupby('organ').organ_size.transform(lambda x: (x - x.mean()) / x.std())
c['photos_class'] = pd.cut(c.photo_n, [0, 9, 99, 1e9], labels=['1-9 photographs', '10-99', '100+']).astype(object)
c['sheets_class'] = pd.cut(c.sheet_n, [0, 4, 14, 1e9], labels=['1-4 sheets', '5-14', '15+']).astype(object)
c['kind'] = np.where(c.trait.isin(COLOUR), 'colour', c.organ)
c['organ_x_size'] = c.organ + ', ' + c.size_class
rows = []
for s in ['flora', 'gift', 'austraits']:
    x = c[c.set == s]
    if s == 'flora': x = x[~x.ref.str.contains(';')]
    for v in ['kind', 'growth', 'clade', 'trop', 'continent', 'size_class', 'organ_x_size', 'photos_class', 'sheets_class']:
        for l, d in x.groupby(v):
            if len(d) < 300 or l == 'unknown': continue
            a = d.assign(z=d.sheet_hit - d.photo_hit).groupby('taxon').z.agg(['sum', 'size']).values
            bs = [a[rng.integers(0, len(a), len(a))].sum(0) for _ in range(300)]; e = [q[0] / q[1] for q in bs]
            rows.append(dict(set=s, variable=v, level=l, pairs=len(d), species=len(a), photo_acc=d.photo_hit.mean(), sheet_acc=d.sheet_hit.mean(),
                             sheet_minus_photo=d.sheet_hit.mean() - d.photo_hit.mean(), lo=np.percentile(e, 2.5), hi=np.percentile(e, 97.5)))
W = pd.DataFrame(rows); W.to_csv('results/photo-sheet-plants.tsv', sep='\t', index=False, float_format='%.4f'); print(W.round(3).to_string())

# ---- why: among pairs where exactly one model is right, which one
x = c[(c.set == 'flora') & ~c.ref.str.contains(';') & (c.photo_hit != c.sheet_hit)].dropna(subset=['genus']).copy()
x['y'] = x.sheet_hit
X = pd.DataFrame({'organ size (z, within organ)': x.organ_size_z.fillna(0), 'log10 photographs': np.log10(x.photo_n.clip(lower=1)), 'log10 sheets': np.log10(x.sheet_n.clip(lower=1)),
                  'colour trait': x.trait.isin(COLOUR).astype(float), 'flower trait (not colour)': ((x.organ == 'flower') & ~x.trait.isin(COLOUR)).astype(float),
                  'fruit trait (not colour)': ((x.organ == 'fruit') & ~x.trait.isin(COLOUR)).astype(float), 'leaf trait': (x.organ == 'leaf').astype(float),
                  'stem trait': (x.organ == 'stem').astype(float), 'tree or shrub': x.growth.isin(['tree', 'shrub']).astype(float), 'tropical': (x.trop == 'tropical').astype(float)})
Xs = X.copy()
for k in ['organ size (z, within organ)', 'log10 photographs', 'log10 sheets']: Xs[k] = (X[k] - X[k].mean()) / X[k].std()
m = sm.GLM(x.y.values, sm.add_constant(Xs), family=sm.families.Binomial()).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(x.genus)[0]})
ci = m.conf_int()
Y = pd.DataFrame({'term': m.params.index, 'odds_ratio_sheet_wins': np.exp(m.params.values), 'lo': np.exp(ci[0].values), 'hi': np.exp(ci[1].values), 'p': m.pvalues.values})
Y['note'] = f'{len(x)} discordant pairs, {x.taxon.nunique()} species; sheet right in {x.y.mean():.3f}; baseline = whole-plant traits; continuous terms per SD'
Y.to_csv('results/photo-sheet-why.tsv', sep='\t', index=False, float_format='%.4f'); print(Y.round(3).to_string())

# ---- sizes
n = pd.read_parquet('data/num.parquet'); n = n[n.photo.notna() & n.sheet.notna()]
rows = []
for s in ['flora', 'austraits', 'gift', 'try']:
    for t, d in n[n.set == s].groupby('trait'):
        if len(d) < 300: continue
        def st(d): return [spearmanr(d.ref, d.photo)[0], spearmanr(d.ref, d.sheet)[0], np.median(np.abs(d.photo - d.ref)), np.median(np.abs(d.sheet - d.ref)),
                           spearmanr(d.ref, (d.photo + d.sheet) / 2)[0]]
        e = st(d); bs = np.array([st(d.iloc[rng.integers(0, len(d), len(d))]) for _ in range(200)])
        rows.append(dict(set=s, trait=t, species=len(d), photo_spearman=e[0], sheet_spearman=e[1], diff=e[1] - e[0], lo=np.percentile(bs[:, 1] - bs[:, 0], 2.5),
                         hi=np.percentile(bs[:, 1] - bs[:, 0], 97.5), photo_err=e[2], sheet_err=e[3], mean_of_both_spearman=e[4], median_log10_m=d.ref.median()))
Z = pd.DataFrame(rows); Z.to_csv('results/photo-sheet-sizes.tsv', sep='\t', index=False, float_format='%.4f'); print(Z.round(3).to_string())

# ---- agreement as a predictor of correctness
def auc(y, p):
    r = rankdata(p); n1 = y.sum(); n0 = len(y) - n1
    return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
rows = []
for s in ['flora', 'indep', 'austraits', 'gift', 'try', 'westafrica']:
    x = c[c.set == s].dropna(subset=['genus']).copy(); x['agree'] = (x.photo_top == x.sheet_top).astype(float)
    half = x.genus.map(lambda g: int(hashlib.md5(g.encode()).hexdigest()[:4], 16) % 2).values
    def feats(d, k):
        cols = {'conf': ['photo_conf'], 'conf+agree': ['photo_conf', 'agree'], 'conf+agree+sheet conf': ['photo_conf', 'agree', 'sheet_conf']}[k]
        F = d[cols].copy()
        if 'sheet_conf' in cols: F['agree_x_sheet'] = d.agree * d.sheet_conf
        return sm.add_constant(pd.concat([F, pd.get_dummies(d.trait, drop_first=True, dtype=float)], axis=1))
    r = dict(set=s, pairs=len(x), species=x.taxon.nunique(), agree=x.agree.mean(), photo_acc=x.photo_hit.mean(), sheet_acc=x.sheet_hit.mean(),
             right_if_agree=x.photo_hit[x.agree == 1].mean(), photo_right_if_differ=x.photo_hit[x.agree == 0].mean(), sheet_right_if_differ=x.sheet_hit[x.agree == 0].mean(),
             auc_agree_only=auc(x.photo_hit.values, x.agree.values), auc_conf_only=auc(x.photo_hit.values, x.photo_conf.values))
    for k in ['conf', 'conf+agree', 'conf+agree+sheet conf']:
        ps_ = np.zeros(len(x))
        for h in (0, 1):
            F = feats(x, k); mm = sm.GLM(x.photo_hit.values[half != h], F[half != h], family=sm.families.Binomial()).fit()
            ps_[half == h] = mm.predict(F[half == h])
        r['auc_' + k + ' (trait effects, other half of genera)'] = auc(x.photo_hit.values, ps_)
    rows.append(r)
G = pd.DataFrame(rows); G.to_csv('results/photo-sheet-agreement.tsv', sep='\t', index=False, float_format='%.4f'); print(G.round(3).T.to_string())
# agreement per trait (flora set)
x = c[c.set == 'flora'].copy(); x['agree'] = (x.photo_top == x.sheet_top)
pt = x.groupby('trait').apply(lambda d: pd.Series(dict(pairs=len(d), agree=d.agree.mean(), right_if_agree=d.photo_hit[d.agree].mean(), photo_right_if_differ=d.photo_hit[~d.agree].mean(),
                                                         sheet_right_if_differ=d.sheet_hit[~d.agree].mean()))).reset_index()
pt.to_csv('results/photo-sheet-agreement-traits.tsv', sep='\t', index=False, float_format='%.4f'); print(pt.round(3).to_string())
