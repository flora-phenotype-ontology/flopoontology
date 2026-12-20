"""H1 calibration: (a) the dimensionality statistics after correcting correlations for the reliability of flora values (kappa between two floras);
(b) the same pipeline on size traits cut into quartiles; (c) categorical and size traits together: do the size traits load on the categorical axes?
-> out/axes_calib.tsv, out/axes_size_in_cat.tsv"""
from lib import *
import json
rng = np.random.default_rng(12)
meta, lab = load(); meta = meta.set_index('taxon')
SZ = ['height', 'leaf_area', 'seed_length', 'fruit_length', 'petal_length']
def ind_from_wide(W, minn=300):
    cols = []; names = []; tr = []
    for t in W.columns:
        v = W[t]; obs = v.notna().values
        for s, c in v.value_counts().items():
            if c < minn: continue
            x = np.full(len(W), np.nan, dtype=np.float32); x[obs] = (v.values[obs] == s); cols.append(x); names.append(f'{t}:{s}'); tr.append(t)
    return np.array(cols).T, names, np.array(tr)
def pcorr(X): return pd.DataFrame(X).corr(min_periods=200).fillna(0).values
def cross_only(C, tr):
    C = C.copy(); C[tr[:, None] == tr[None, :]] = 0; np.fill_diagonal(C, 1); return C
def summ(C, tag, extra=None):
    w = np.sort(np.linalg.eigvalsh(C))[::-1]; wc = w.clip(0)
    r = dict(set=tag, variables=len(C), participation_ratio=wc.sum() ** 2 / (wc ** 2).sum(), relative_dimension=(wc.sum() ** 2 / (wc ** 2).sum()) / len(C), share_first=wc[0] / wc.sum(), share_first2=wc[:2].sum() / wc.sum(), share_first5=wc[:5].sum() / wc.sum(),
             mean_abs_cross_r=float(np.abs(C[np.triu_indices(len(C), 1)])[np.abs(C[np.triu_indices(len(C), 1)]) > 0].mean()))
    if extra: r.update(extra)
    return r
rows = []
W = wide(lab, MAIN); X, names, tr = ind_from_wide(W); C = cross_only(pcorr(X), tr); rows.append(summ(C, 'categorical, 22 traits, as observed'))
kap = pd.DataFrame(json.load(open(TV + '/extraction-agreement.json'))).T.kappa.astype(float); k = np.array([kap.get(t, kap.median()) for t in tr])
Cc = C / np.sqrt(k[:, None] * k[None, :]); np.fill_diagonal(Cc, 1); Cc = np.clip(Cc, -1, 1); rows.append(summ(Cc, 'categorical, corrected for reliability (kappa between floras, median %.2f)' % np.median(k)))
Cc2 = C / 0.5; np.fill_diagonal(Cc2, 1); Cc2 = np.clip(Cc2, -1, 1); rows.append(summ(Cc2, 'categorical, bound: every correlation doubled (reliability 0.5)'))
B = meta[SZ].apply(lambda s: pd.qcut(s, 4, labels=False)); Xs, ns, ts = ind_from_wide(B); Cs = cross_only(pcorr(Xs), ts); rows.append(summ(Cs, 'five size traits in quartiles, same pipeline'))
B3 = meta[['height', 'leaf_area', 'seed_length']].apply(lambda s: pd.qcut(s, 4, labels=False)); X3, n3, t3 = ind_from_wide(B3); rows.append(summ(cross_only(pcorr(X3), t3), 'height, leaf area, seed length in quartiles, same pipeline'))
Cr = meta[SZ].corr(min_periods=200).values; rows.append(summ(Cr, 'five size traits, continuous')); rows.append(summ(meta[['height', 'leaf_area', 'seed_length']].corr().values, 'height, leaf area, seed length, continuous'))
# binary summaries of categorical traits: one indicator per trait (its most frequent state) to remove the within-trait structure entirely
Xb = np.column_stack([np.where(W[t].notna(), (W[t] == W[t].value_counts().index[0]).astype(float), np.nan) for t in W.columns]); Cb = pcorr(Xb); rows.append(summ(Cb, 'categorical, one indicator per trait (most frequent state)'))
Bb = meta[SZ].apply(lambda s: (s > s.median()).where(s.notna()).astype(float)); rows.append(summ(pcorr(Bb.values), 'five size traits, above/below median'))
# within families
fam = meta.family.reindex(W.index).values; Xw = (pd.DataFrame(X) - pd.DataFrame(X).groupby(fam).transform('mean')).values; rows.append(summ(cross_only(pcorr(Xw), tr), 'categorical, within families'))
Bw = meta[SZ] - meta[SZ].groupby(meta.family).transform('mean'); rows.append(summ(Bw.corr(min_periods=200).values, 'five size traits, continuous, within families'))
pd.DataFrame(rows).to_csv(D + '/out/axes_calib.tsv', sep='\t', index=False, float_format='%.4f'); pd.set_option('display.width', 250); print(pd.DataFrame(rows).round(3).to_string())
# (c) how much of each size trait do the categorical traits explain, and how much of each categorical state do the size traits explain (species, cross-validated by family)
from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.model_selection import GroupKFold
sp = W.index; Z = np.nan_to_num((X - np.nanmean(X, 0)) / np.nanstd(X, 0)); ntr = W.notna().sum(1).values; m = meta.reindex(sp); out = []
for z in SZ + ['mat', 'logmap']:
    ok = (ntr >= 8) & m[z].notna().values; y = m[z].values[ok]; g = m.family.values[ok].astype(str); pred = np.zeros(ok.sum())
    for a, b in GroupKFold(5).split(Z[ok], y, g): pred[b] = Ridge(alpha=30).fit(Z[ok][a], y[a]).predict(Z[ok][b])
    out.append(dict(target=z, predictors='all categorical states', n=int(ok.sum()), R2_families_held_out=1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum()))
    for nm, cols in (('vegetative states', [SYSTEM[t] == 'veg' for t in tr]), ('reproductive states', [SYSTEM[t] == 'rep' for t in tr]), ('habit and life span only', [t in ('habit', 'life_span') for t in tr])):
        cols = np.array(cols); pred = np.zeros(ok.sum())
        for a, b in GroupKFold(5).split(Z[ok], y, g): pred[b] = Ridge(alpha=30).fit(Z[ok][a][:, cols], y[a]).predict(Z[ok][b][:, cols])
        out.append(dict(target=z, predictors=nm, n=int(ok.sum()), R2_families_held_out=1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum()))
pd.DataFrame(out).to_csv(D + '/out/axes_size_in_cat.tsv', sep='\t', index=False, float_format='%.4f'); print(pd.DataFrame(out).round(3).to_string())
