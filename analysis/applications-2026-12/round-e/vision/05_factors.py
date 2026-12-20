"""Task 1: what limits accuracy. Learning curve against photographs, and one logistic model of per-species correctness.
Test set: flora labels with one allowed value, photograph model with the genus held out."""
import pandas as pd, numpy as np, re, json, gzip, csv
import statsmodels.api as sm
from lib import *
c = load_cat(['taxon', 'trait', 'set', 'ref', 'note', 'photo_top', 'photo_conf', 'photo_hit', 'photo_n', 'sheet_top', 'sheet_hit'])
sp = species()
f = c[(c.set == 'flora') & c.photo_top.notna()].copy()
f['nval'] = f.ref.str.count(';') + 1
f['nsrc'] = f.note.str.extract(r'sources=([^;]*)')[0].str.count(r'\|') + 1
f['wfo_only'] = f.note.str.extract(r'sources=([^;]*)')[0].isin(['wfo']).astype(float)
f['rel'] = pd.to_numeric(f.note.str.extract(r'rel=([0-9.]+)')[0], errors='coerce')
f = f.merge(sp[['taxon', 'family', 'genus', 'tropical', 'climate', 'cov_regional', 'n_areas', 'growth', 'clade', 'training_species']], on='taxon', how='left')
print('flora pairs with a photograph prediction', len(f), 'species', f.taxon.nunique(), 'single-valued', (f.nval == 1).sum())
# label noise seen directly: species with several values score as a hit more easily; keep single-valued pairs for the model
one = f[f.nval == 1].copy(); one['y'] = one.photo_hit
# class frequency of the true value within the trait
fr = one.groupby(['trait', 'ref']).size() / one.groupby('trait').size()
one['class_freq'] = fr.reindex(pd.MultiIndex.from_frame(one[['trait', 'ref']])).values
one['nclass'] = one.groupby('trait').ref.transform('nunique')
# genus: share of the other labelled congeners that carry a value different from the genus mode (leave the species out)
g = one.groupby(['trait', 'genus', 'ref']).size().rename('k').reset_index()
gt = g.groupby(['trait', 'genus']).k.agg(['sum', 'max']).rename(columns={'sum': 'gn', 'max': 'gmax'}).reset_index()
one = one.merge(gt, on=['trait', 'genus'], how='left').merge(g.rename(columns={'k': 'gown'}), on=['trait', 'genus', 'ref'], how='left')
one['genus_var'] = np.where(one.gn >= 4, 1 - one.gmax / one.gn, np.nan)
one['genus_same'] = np.where(one.gn >= 2, (one.gown - 1) / (one.gn - 1), np.nan)   # share of congeners with the species' own value
# family: is the species' value the most common value of its family among the other genera
fg = one.groupby(['trait', 'family', 'genus', 'ref']).size().rename('k').reset_index()
ft = fg.groupby(['trait', 'family', 'ref']).k.sum().rename('fk').reset_index()
def fam_mode(df):
    out = {}
    tot = ft.set_index(['trait', 'family', 'ref']).fk
    own = fg.set_index(['trait', 'family', 'genus', 'ref']).k
    return tot, own
tot, own = fam_mode(one)
ftw = ft.pivot_table(index=['trait', 'family'], columns='ref', values='fk', fill_value=0)
fgw = fg.pivot_table(index=['trait', 'family', 'genus'], columns='ref', values='k', fill_value=0)
rest = (ftw.reindex(fgw.index.droplevel('genus')).values - fgw.values)
restn = rest.sum(1); mode = np.array(fgw.columns)[rest.argmax(1)]; share = rest.max(1) / np.where(restn > 0, restn, 1)
fm = pd.DataFrame({'fam_mode': np.where(restn >= 5, mode, None), 'fam_mode_share': np.where(restn >= 5, share, np.nan), 'fam_n': restn}, index=fgw.index).reset_index()
one = one.merge(fm, on=['trait', 'family', 'genus'], how='left')
one['is_fam_mode'] = np.where(one.fam_mode.isna(), np.nan, (one.ref == one.fam_mode).astype(float))
# share of the species' own value among the other genera of the family (continuous version)
ownshare = pd.DataFrame(rest / np.where(restn > 0, restn, 1)[:, None], index=fgw.index, columns=fgw.columns).stack().rename('fam_share_own').reset_index()
ownshare.columns = ['trait', 'family', 'genus', 'ref', 'fam_share_own']
one = one.merge(ownshare, on=['trait', 'family', 'genus', 'ref'], how='left'); one.loc[one.fam_mode.isna(), 'fam_share_own'] = np.nan
# organ in view (flower and fruit traits): share of photographs with the organ
iv = pd.read_csv('data/inview.tsv.gz', sep='\t')
iv = iv.sort_values('photographs', ascending=False).drop_duplicates(['taxon', 'trait']); iv['inview'] = iv.photographs_in_view / iv.photographs.clip(lower=1)
one = one.merge(iv[['taxon', 'trait', 'inview', 'photographs_in_view']], on=['taxon', 'trait'], how='left')
# organ size: predicted log10 size of the organ the trait describes (photograph model, genus held out)
ps = pd.read_csv('data/photo-sizes-all.tsv.gz', sep='\t'); ps = ps[ps.trait.isin(['leaf_length', 'flower_diameter', 'fruit_length', 'height'])]
ps = ps.pivot_table(index='taxon', columns='trait', values='values', aggfunc='first').reset_index()
print('rows before merges', len(one))
one = one.merge(ps, on='taxon', how='left')
org = one.trait.map(ORGAN); one['organ'] = org
one['organ_size'] = np.select([org == 'leaf', org == 'flower', org == 'fruit'], [one.leaf_length, one.flower_diameter, one.fruit_length], one.height)
one['organ_size_z'] = one.groupby('organ').organ_size.transform(lambda x: (x - x.mean()) / x.std())
one['lphot'] = np.log10(one.photo_n.clip(lower=1))
one.to_parquet('data/one.parquet')

# ---- learning curve
bins = [0, 1, 2, 4, 8, 16, 32, 64, 128, 512, 1e9]; labs = ['1', '2', '3-4', '5-8', '9-16', '17-32', '33-64', '65-128', '129-512', '513+']
f['pb'] = pd.cut(f.photo_n, bins, labels=labs).astype(object)
S = Scorer(f, 'photo'); rows = []
for b in labs:
    mk = (S.d.pb == b).values
    for min_n in (5,):
        per = S.ba(mk, min_class=5, min_trait=30)
        bs = S.boot(lambda w: np.mean(list(S.ba(mk, w).values())), 100)
        rows.append(dict(set='flora', photographs=b, species=S.d.taxon[mk].nunique(), pairs=int(mk.sum()), traits=len(per), ba=np.mean(list(per.values())),
                         lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5), hit=S.d.inset[mk].mean(),
                         hit_single=one.y[one.photo_n.between(bins[labs.index(b)] + 1e-9, bins[labs.index(b) + 1])].mean(), **{'ba_' + k: v for k, v in per.items()}))
for s in ['gift', 'austraits', 'try']:
    x = c[(c.set == s) & c.photo_top.notna()].copy(); x['pb'] = pd.cut(x.photo_n, bins, labels=labs).astype(object); S2 = Scorer(x, 'photo')
    for b in labs:
        mk = (S2.d.pb == b).values; per = S2.ba(mk)
        if not per: continue
        bs = S2.boot(lambda w: np.mean(list(S2.ba(mk, w).values())), 100)
        rows.append(dict(set=s, photographs=b, species=S2.d.taxon[mk].nunique(), pairs=int(mk.sum()), traits=len(per), ba=np.mean(list(per.values())),
                         lo=np.nanpercentile(bs, 2.5), hi=np.nanpercentile(bs, 97.5), hit=S2.d.inset[mk].mean(), **{'ba_' + k: v for k, v in per.items()}))
pd.DataFrame(rows).to_csv('results/learning-curve.tsv', sep='\t', index=False, float_format='%.4f')
print(pd.DataFrame(rows)[['set', 'photographs', 'species', 'pairs', 'traits', 'ba', 'lo', 'hi', 'hit']].to_string())

# ---- controlled: the same species with the pilot sample of photographs and with all photographs
pil = pd.read_csv('data/pilot-cat.tsv.gz', sep='\t', header=None, names=['taxon', 'trait', 'pilot_n', 'v'], quoting=3)
pil['pilot_top'] = pil.v.map(lambda v: max((kv.rpartition('=') for kv in v.split(';')), key=lambda t: float(t[2]))[0])
both = one.merge(pil[['taxon', 'trait', 'pilot_n', 'pilot_top']], on=['taxon', 'trait'])
both['pilot_hit'] = (both.pilot_top.str.lower().str.replace(r'[\s\-]+', '_', regex=True) == both.ref).astype(float)
both['ratio'] = pd.cut(both.photo_n / both.pilot_n.clip(lower=1), [0, 1.01, 2, 5, 20, 100, 1e9], labels=['same', '1-2x', '2-5x', '5-20x', '20-100x', '>100x'])
ctl = both.groupby('ratio', observed=True).agg(pairs=('y', 'size'), species=('taxon', 'nunique'), median_pilot=('pilot_n', 'median'), median_all=('photo_n', 'median'),
                                acc_pilot=('pilot_hit', 'mean'), acc_all=('y', 'mean')).reset_index()
ctl['gain'] = ctl.acc_all - ctl.acc_pilot
# interval by species bootstrap
rng = np.random.default_rng(0); lo, hi = [], []
for r in ctl.ratio:
    d = both[both.ratio == r]; a = d.groupby('taxon').apply(lambda x: pd.Series({'s': (x.y - x.pilot_hit).sum(), 'n': len(x)})).values
    bs = [a[rng.integers(0, len(a), len(a))].sum(0) for _ in range(500)]; e = [b[0] / b[1] for b in bs]
    lo.append(np.percentile(e, 2.5)); hi.append(np.percentile(e, 97.5))
ctl['gain_lo'] = lo; ctl['gain_hi'] = hi
ctl.to_csv('results/learning-controlled.tsv', sep='\t', index=False, float_format='%.4f'); print(ctl.to_string())

# ---- the model
class Fit:
    """Logistic regression by Newton steps (small memory), cluster-robust covariance by genus."""
    def __init__(self, y, Z, groups):
        X = Z.values.astype(np.float32); self.names = list(Z.columns); b = np.zeros(X.shape[1])
        for it in range(50):
            p = 1 / (1 + np.exp(-(X @ b))); w = p * (1 - p)
            Hm = (X * w[:, None]).T @ X + 1e-8 * np.eye(X.shape[1]); g = X.T @ (y - p)
            step = np.linalg.solve(Hm, g); b = b + step
            if np.abs(step).max() < 1e-8: break
        p = np.clip(1 / (1 + np.exp(-(X @ b))), 1e-12, 1 - 1e-12)
        self.llf = float((y * np.log(p) + (1 - y) * np.log(1 - p)).sum())
        S = pd.DataFrame(X * (y - p)[:, None]).groupby(groups).sum().values
        Hi = np.linalg.inv(Hm); V = Hi @ (S.T @ S) @ Hi
        self.params = pd.Series(b, self.names); self.se = pd.Series(np.sqrt(np.diag(V)), self.names); self.p = p
    def conf_int(self):
        return pd.DataFrame({0: self.params - 1.96 * self.se, 1: self.params + 1.96 * self.se})
    def predict(self, Z=None): return pd.Series(self.p)
def fit(d, cols, fe='trait'):
    X = d[cols].astype(float).copy()
    for cn in cols:
        if X[cn].isna().any():
            X[cn + '_missing'] = X[cn].isna().astype(float); X[cn] = X[cn].fillna(X[cn].mean())
    sd = X.std()
    Z = ((X - X.mean()) / sd.replace(0, 1)).loc[:, sd > 0] if len(cols) else pd.DataFrame(index=d.index)
    if fe:
        D = pd.get_dummies(d[fe], drop_first=True, dtype=float); Z = pd.concat([Z, D.set_index(Z.index)], axis=1)
        # a missing-flag that is constant within traits is collinear with the trait effects: drop it
        for cn in [c_ for c_ in Z.columns if c_.endswith('_missing')]:
            if d.assign(m=Z[cn].values).groupby(fe).m.nunique().max() == 1: Z = Z.drop(columns=cn)
    Z.insert(0, 'const', 1.0)
    return Fit(d.y.values.astype(float), Z, pd.factorize(d.genus.fillna('?'))[0]), Z
def auc(y, p):
    from scipy.stats import rankdata
    r = rankdata(p); n1 = y.sum(); n0 = len(y) - n1
    return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
d = one.dropna(subset=['genus', 'family']).copy()
d['lfreq'] = np.log10(d.class_freq); d['multi_source'] = (d.nsrc >= 2).astype(float)
d['inview_ff'] = d.inview                      # NaN outside flower and fruit traits -> mean + missing flag (absorbed by trait effects)
FACT = {'photographs (log10)': ['lphot'], 'organ in view (share of photographs; flower and fruit traits)': ['inview_ff'],
        'label noise (sources, reliability)': ['multi_source', 'rel', 'wfo_only'], 'rarity of the class (log10 frequency)': ['lfreq'],
        'organ size (log10, within organ)': ['organ_size_z'], 'trait varies within the genus': ['genus_var'],
        'value is the usual one of the family (share among other genera)': ['fam_share_own']}
allc = [x for v in FACT.values() for x in v]
full, Z = fit(d, allc)
null, _ = fit(d, [])
res = []
p_full = full.predict(Z)
print('n', len(d), 'species', d.taxon.nunique(), 'genera', d.genus.nunique(), 'accuracy', d.y.mean())
print('full llf', full.llf, 'trait-only llf', null.llf, 'AUC full', auc(d.y.values, p_full.values), 'AUC trait only', auc(d.y.values, null.predict(_).values))
for name, cols in FACT.items():
    drop, Zd = fit(d, [x for x in allc if x not in cols]); alone, Za = fit(d, cols)
    for cn in cols:
        res.append(dict(factor=name, term=cn, odds_ratio_per_sd=np.exp(full.params[cn]), lo=np.exp(full.conf_int().loc[cn, 0]), hi=np.exp(full.conf_int().loc[cn, 1]),
                        sd=d[cn].std(), lr_drop=2 * (full.llf - drop.llf), share_of_explained_drop=(full.llf - drop.llf) / (full.llf - null.llf),
                        share_alone=(alone.llf - null.llf) / (full.llf - null.llf), auc_drop=auc(d.y.values, p_full.values) - auc(d.y.values, drop.predict(Zd).values)))
r = pd.DataFrame(res); r.to_csv('results/factors-model.tsv', sep='\t', index=False, float_format='%.4f'); print(r.to_string())
json.dump(dict(n=len(d), species=int(d.taxon.nunique()), genera=int(d.genus.nunique()), accuracy=float(d.y.mean()), llf_full=float(full.llf), llf_trait_only=float(null.llf),
               mcfadden_gain=float(1 - full.llf / null.llf), auc_full=float(auc(d.y.values, p_full.values)), auc_trait_only=float(auc(d.y.values, null.predict(_).values))),
          open('results/factors-model.json', 'w'), indent=1)
# plain-number version: accuracy by level of each factor
tab = []
def lev(name, s, order=None):
    for k, x in d.groupby(s, observed=True):
        tab.append(dict(factor=name, level=str(k), pairs=len(x), species=x.taxon.nunique(), accuracy=x.y.mean()))
lev('value is the most common one of the family', d.is_fam_mode.map({1.0: 'yes', 0.0: 'no'}))
lev('share of the value among other genera of the family', pd.cut(d.fam_share_own, [-.01, .1, .3, .5, .7, .9, 1]))
lev('class frequency in the trait', pd.cut(d.class_freq, [0, .02, .05, .1, .2, .4, 1]))
lev('trait varies within the genus (share of congeners off the mode)', pd.cut(d.genus_var, [-.01, 0, .1, .25, .5, 1]))
lev('photographs', pd.cut(d.photo_n, [0, 2, 9, 29, 99, 999, 1e9]))
lev('organ in view, share of photographs (flower and fruit traits)', pd.cut(d.inview, [-.01, 0, .1, .3, .6, 1]))
lev('organ size within organ (z)', pd.cut(d.organ_size_z, [-9, -1, -.3, .3, 1, 9]))
lev('sources', d.nsrc.clip(upper=4)); lev('only source is WFO', d.wfo_only)
pd.DataFrame(tab).to_csv('results/factors-levels.tsv', sep='\t', index=False, float_format='%.4f'); print(pd.DataFrame(tab).to_string())
# per trait
pt = []
for t, x in d.groupby('trait'):
    cols = [cn for cn in allc if x[cn].notna().sum() > 100 and x[cn].std() > 0]
    try:
        m, _z = fit(x, cols, fe=None)
        pt.append(dict(trait=t, n=len(x), accuracy=x.y.mean(), **{cn: np.exp(m.params[cn]) for cn in cols}))
    except Exception as e:
        print(t, e)
pd.DataFrame(pt).to_csv('results/factors-per-trait.tsv', sep='\t', index=False, float_format='%.3f'); print(pd.DataFrame(pt).round(2).to_string())
