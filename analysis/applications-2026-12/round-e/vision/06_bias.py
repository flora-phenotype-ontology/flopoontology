"""Task 3: are the errors biased towards the lineage?
A  lineage and image share of each trait's accuracy (family-majority baseline against the model)
B  pair test within genus, within family (different genera), between families
C  binary traits: recall of the family's usual and unusual value, over-prediction of the usual value, attenuation factors
D  sizes: slope of prediction on reference (shrinkage), overall / within family / within genus, with a second reference as instrument."""
import pandas as pd, numpy as np, json, gzip, sys, itertools
from lib import *
rng = np.random.default_rng(0)
PART = sys.argv[1] if len(sys.argv) > 1 else 'ABCD'
sp = species()
c = load_cat(['taxon', 'trait', 'set', 'ref', 'photo_top', 'photo_hit', 'photo_n', 'photo_vals', 'd3_top', 'd3_hit', 'd3_vals', 'sheet_top', 'sheet_hit', 'sheet_vals',
              'photoraw_top', 'sheetraw_top'])
c = c.merge(sp[['taxon', 'family', 'genus', 'order', 'clade']], on='taxon', how='left')
norm = lambda s: s.strip().lower().replace(' ', '_').replace('-', '_')

# ---------- A. family-majority baseline: most common allowed value among labelled species of the other genera of the family
lab = pd.read_csv('/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/labels-v6.tsv', sep='\t', quoting=3, usecols=['taxon', 'genus', 'family', 'trait', 'allowed'])
lab = lab[~lab.trait.str.startswith('absent_')]
lab['v'] = lab.allowed.str.split('|'); lab['w'] = 1 / lab.v.str.len()
ex = lab.explode('v'); ex['v'] = ex.v.map(norm)
fam = ex.groupby(['trait', 'family', 'v']).w.sum().rename('fw').reset_index()
gen = ex.groupby(['trait', 'family', 'genus', 'v']).w.sum().rename('gw').reset_index()
glob = ex.groupby(['trait', 'v']).w.sum().rename('aw').reset_index()
gmode = glob.sort_values('aw', ascending=False).drop_duplicates('trait').set_index('trait').v
keys = c[['trait', 'family', 'genus']].drop_duplicates().dropna()
k = keys.merge(fam, on=['trait', 'family']).merge(gen, on=['trait', 'family', 'genus', 'v'], how='left').fillna({'gw': 0})
k['rest'] = k.fw - k.gw
tot = k.groupby(['trait', 'family', 'genus']).rest.transform('sum')
k['share'] = k.rest / tot.where(tot > 0)
km = k[tot >= 3].sort_values('share', ascending=False).drop_duplicates(['trait', 'family', 'genus'])[['trait', 'family', 'genus', 'v', 'share']].rename(columns={'v': 'fam_top', 'share': 'fam_share'})
c = c.merge(km, on=['trait', 'family', 'genus'], how='left')
c['fam_top'] = c.fam_top.fillna(c.trait.map(gmode))
c['fam_hit'] = [float(t in r.split(';')) for t, r in zip(c.fam_top, c.ref)]
c['glob_top'] = c.trait.map(gmode)
rows = []
for s in (['flora'] + SETS if 'A' in PART else []):
    for sub in ['photo', 'sheet']:
        x = c[(c.set == s) & c[sub + '_top'].notna()]
        if len(x) < 100: continue
        Sm = Scorer(x, sub); Sf = Scorer(x.assign(fam_hit=x.fam_hit), 'fam'); Sd = Scorer(x, 'd3') if sub == 'photo' else None
        bm, bf = Sm.ba(), Sf.ba()
        bd = Sd.ba() if Sd is not None else {}
        nboot = 200
        bsm = Sm.boot(lambda w: [Sm.ba(None, w).get(t, np.nan) for t in sorted(bm)], nboot)
        bsf = Sf.boot(lambda w: [Sf.ba(None, w).get(t, np.nan) for t in sorted(bm)], nboot)   # same seed -> same species draws (same rows)
        for i, t in enumerate(sorted(bm)):
            if t not in bf: continue
            d = Sm.d[Sm.d.trait == t]; K = d.e.nunique(); ch = 1 / K
            gain = bsm[:, i] - bsf[:, i]
            rows.append(dict(set=s, model=sub, trait=t, species=len(d), classes=K, chance=ch, family_ba=bf[t], model_ba=bm[t], d3_ba=bd.get(t, np.nan),
                             image_gain=bm[t] - bf[t], gain_lo=np.nanpercentile(gain, 2.5), gain_hi=np.nanpercentile(gain, 97.5),
                             lineage_share=(bf[t] - ch) / (bm[t] - ch) if bm[t] > ch else np.nan,
                             family_acc=Sf.d.inset[Sf.d.trait == t].mean(), model_acc=d.inset.mean()))
        mm = [r for r in rows if r['set'] == s and r['model'] == sub]
        tl = sorted(bm); ii = [i for i, t in enumerate(tl) if t in bf]
        g = np.nanmean(bsm[:, ii], 1) - np.nanmean(bsf[:, ii], 1)
        rows.append(dict(set=s, model=sub, trait='MEAN', species=Sm.d.taxon.nunique(), classes=np.nan, chance=np.mean([r['chance'] for r in mm]), family_ba=np.mean([r['family_ba'] for r in mm]),
                         model_ba=np.mean([r['model_ba'] for r in mm]), d3_ba=np.nanmean([r['d3_ba'] for r in mm]), image_gain=np.mean([r['image_gain'] for r in mm]),
                         gain_lo=np.percentile(g, 2.5), gain_hi=np.percentile(g, 97.5),
                         lineage_share=(np.mean([r['family_ba'] for r in mm]) - np.mean([r['chance'] for r in mm])) / (np.mean([r['model_ba'] for r in mm]) - np.mean([r['chance'] for r in mm])),
                         family_acc=np.mean([r['family_acc'] for r in mm]), model_acc=np.mean([r['model_acc'] for r in mm])))
        print(s, sub, rows[-1], flush=True)
if 'A' in PART: pd.DataFrame(rows).to_csv('results/lineage-image.tsv', sep='\t', index=False, float_format='%.4f')

# ---------- B. pair test at three levels
f = c[(c.set == 'flora') & ~c.ref.str.contains(';')].copy()
def parse(v):
    if v is None: return None
    return {norm(a): float(b) for a, _, b in (kv.rpartition('=') for kv in v.split(';'))}
def pairs_score(d, col, level, max_pairs=200, min_groups=20, B=300):
    """d: rows of one trait with dict column col. level genus / family / other. Returns score, groups, pairs, interval."""
    P = d[col].values; ref = d.ref.values; gen = d.genus.values; fa = d.family.values
    cls = sorted(set(ref)); L = np.array([[np.log(max(p.get(r, 0), 1e-6)) for r in cls] for p in P]); idx = {r: i for i, r in enumerate(cls)}
    ri = np.array([idx[r] for r in ref])
    def right(a, b):   # arrays of row indices
        return ((L[a, ri[a]] - L[a, ri[b]]) > (L[b, ri[a]] - L[b, ri[b]])) + 0.5 * ((L[a, ri[a]] - L[a, ri[b]]) == (L[b, ri[a]] - L[b, ri[b]]))
    res = []
    key = gen if level == 'genus' else fa
    if level == 'other':
        n = len(d); a = rng.integers(0, n, 400000); b = rng.integers(0, n, 400000)
        m = (ri[a] != ri[b]) & (fa[a] != fa[b]); a, b = a[m], b[m]
        r = right(a, b)
        # cluster by family of the first species
        g = pd.Series(r).groupby(fa[a]).agg(['sum', 'size'])
        est = g['sum'].sum() / g['size'].sum(); bs = []
        for _ in range(B):
            s = g.iloc[rng.integers(0, len(g), len(g))]; bs.append(s['sum'].sum() / s['size'].sum())
        return est, len(g), int(len(a)), np.percentile(bs, 2.5), np.percentile(bs, 97.5), np.array(bs)
    groups = pd.Series(np.arange(len(d))).groupby(key).apply(lambda x: x.values)
    for gname, rows_ in groups.items():
        if len(rows_) < 2 or len(set(ri[rows_])) < 2: continue
        if len(rows_) > 300: rows_ = rng.choice(rows_, 300, replace=False)
        a, b = np.triu_indices(len(rows_), 1); a, b = rows_[a], rows_[b]
        m = ri[a] != ri[b]
        if level == 'family': m &= gen[a] != gen[b]
        a, b = a[m], b[m]
        if len(a) == 0: continue
        if len(a) > max_pairs:
            pk = rng.choice(len(a), max_pairs, replace=False); a, b = a[pk], b[pk]
        res.append((right(a, b).mean(), len(a)))
    if len(res) < min_groups: return None
    r = np.array(res); bs = np.array([r[rng.integers(0, len(r), len(r)), 0].mean() for _ in range(B)])
    return r[:, 0].mean(), len(r), int(r[:, 1].sum()), np.percentile(bs, 2.5), np.percentile(bs, 97.5), bs
rowsB = []; store = {}
for model in (['photo', 'd3', 'sheet'] if 'B' in PART else []):
    x = f[f[model + '_vals'].notna()].copy()
    if model != 'sheet': x = x[x.photo_n >= 5]
    x['P'] = x[model + '_vals'].map(parse)
    for level in ['genus', 'family', 'other']:
        bss = []
        for t, d in x.groupby('trait'):
            d = d.dropna(subset=['genus', 'family'])
            r = pairs_score(d, 'P', level); print(model, level, t, None if r is None else r[:3], flush=True)
            if r is None: continue
            rowsB.append(dict(model=model, level=level, trait=t, score=r[0], groups=r[1], pairs=r[2], lo=r[3], hi=r[4])); bss.append(r[5])
        m = [q for q in rowsB if q['model'] == model and q['level'] == level]
        bm = np.mean(bss, 0)
        rowsB.append(dict(model=model, level=level, trait='MEAN', score=np.mean([q['score'] for q in m]), groups=sum(q['groups'] for q in m), pairs=sum(q['pairs'] for q in m),
                          lo=np.percentile(bm, 2.5), hi=np.percentile(bm, 97.5)))
        print(rowsB[-1], flush=True)
if 'B' in PART: pd.DataFrame(rowsB).to_csv('results/pair-test.tsv', sep='\t', index=False, float_format='%.4f')

# ---------- C. binary traits: usual and unusual value of the family
rowsC = []
for s in (['flora', 'indep'] if 'C' in PART else []):
    x = c[(c.set == s) & ~c.ref.str.contains(';') & c.photo_top.notna() & c.fam_share.notna()].copy()
    x['usual'] = (x.ref == x.fam_top)
    for model, col in [('photo', 'photo_top'), ('photo, no rare-class shift', 'photoraw_top'), ('sheet', 'sheet_top'), ('sheet, no rare-class shift', 'sheetraw_top')]:
        for t, d in list(x[x.trait.isin(BIN)].groupby('trait')) + [('ALL BINARY', x[x.trait.isin(BIN)]), ('ALL MULTI-CLASS', x[~x.trait.isin(BIN)])]:
            d = d[d[col].notna()]
            if len(d) < 50 or d.usual.nunique() < 2: continue
            def stat(d):
                hit = (d[col] == d.ref).values; u = d.usual.values; pu = (d[col] == d.fam_top).values
                sens, spec = hit[~u].mean(), hit[u].mean()
                ppv = (~u[~pu]).mean() if (~pu).any() else np.nan; npv = u[pu].mean()
                return [u.mean(), pu.mean(), spec, sens, sens + spec - 1, ppv + npv - 1, ppv, (~u).sum()]
            e = stat(d); codes = pd.factorize(d.taxon)[0]; gi = pd.Series(np.arange(len(d))).groupby(codes).apply(lambda q: q.values).values
            bs = np.array([stat(d.iloc[np.concatenate(gi[rng.integers(0, len(gi), len(gi))])]) for _ in range(200)])
            lo, hi = np.nanpercentile(bs, [2.5, 97.5], axis=0)
            rowsC.append(dict(set=s, model=model, trait=t, pairs=len(d), unusual=int(e[7]), true_share_usual=e[0], predicted_share_usual=e[1], over_prediction=e[1] - e[0],
                              over_lo=np.nanpercentile(bs[:, 1] - bs[:, 0], 2.5), over_hi=np.nanpercentile(bs[:, 1] - bs[:, 0], 97.5),
                              recall_usual=e[2], recall_unusual=e[3], recall_unusual_lo=lo[3], recall_unusual_hi=hi[3],
                              youden_J=e[4], J_lo=lo[4], J_hi=hi[4], ppv_npv_1=e[5], precision_unusual=e[6]))
    print(pd.DataFrame(rowsC).tail(40).round(3).to_string(), flush=True)
if 'C' in PART: pd.DataFrame(rowsC).to_csv('results/family-bias-binary.tsv', sep='\t', index=False, float_format='%.4f')
if 'D' not in PART: sys.exit()

# ---------- D. sizes
n = pd.read_parquet('data/num.parquet').merge(sp[['taxon', 'family', 'genus', 'abslat', 'mat']], on='taxon', how='left')
def slopes(d, x, y, B=300):
    """slope of y on x: overall, within family, within genus (demeaned); bootstrap over genera."""
    d = d[[x, y, 'family', 'genus']].dropna()
    def est(d):
        out = []
        for g in (None, 'family', 'genus'):
            a, b = d[x].values, d[y].values
            if g:
                k = d.groupby(g)[x].transform('size').values > 1
                a = (d[x] - d.groupby(g)[x].transform('mean')).values[k]; b = (d[y] - d.groupby(g)[y].transform('mean')).values[k]
            out.append((a * b).sum() / (a * a).sum() if g else np.cov(a, b)[0, 1] / a.var(ddof=1))
        return out
    e = est(d); gi = pd.Series(np.arange(len(d))).groupby(d.genus.values).apply(lambda q: q.values).values
    bs = np.array([est(d.iloc[np.concatenate(gi[rng.integers(0, len(gi), len(gi))])]) for _ in range(B)])
    return e, np.percentile(bs, 2.5, 0), np.percentile(bs, 97.5, 0), len(d)
rowsD = []
for model in ['photo', 'sheet']:
    for s in ['flora', 'austraits', 'gift', 'try']:
        for t, d in n[n.set == s].groupby('trait'):
            d = d[d[model].notna()]
            if len(d) < 300: continue
            e, lo, hi, k = slopes(d, 'ref', model)          # prediction on reference: shrinkage
            e2, lo2, hi2, _ = slopes(d, model, 'ref')       # reference on prediction: calibration slope
            rr = dict(model=model, set=s, trait=t, species=k, sd_ref=d.ref.std(), sd_pred=d[model].std(), pearson=np.corrcoef(d.ref, d[model])[0, 1])
            for i, lv in enumerate(['all', 'within_family', 'within_genus']):
                rr.update({f'pred_on_ref_{lv}': e[i], f'pred_on_ref_{lv}_lo': lo[i], f'pred_on_ref_{lv}_hi': hi[i],
                           f'ref_on_pred_{lv}': e2[i], f'ref_on_pred_{lv}_lo': lo2[i], f'ref_on_pred_{lv}_hi': hi2[i]})
            rowsD.append(rr)
D = pd.DataFrame(rowsD); D.to_csv('results/size-slopes.tsv', sep='\t', index=False, float_format='%.4f')
print(D[['model', 'set', 'trait', 'species', 'pearson', 'pred_on_ref_all', 'pred_on_ref_within_family', 'pred_on_ref_within_genus', 'ref_on_pred_all', 'ref_on_pred_within_family', 'ref_on_pred_within_genus']].round(3).to_string())
# instrument: two references for the same species (flora value and AusTraits / GIFT / TRY); slope of prediction on the error-free value
w = n.pivot_table(index=['taxon', 'trait', 'family', 'genus'], columns='set', values='ref').reset_index()
pr = n.drop_duplicates(['taxon', 'trait'])[['taxon', 'trait', 'photo', 'sheet']]
w = w.merge(pr, on=['taxon', 'trait'])
rowsI = []
for model in ['photo', 'sheet']:
    for other in ['austraits', 'gift', 'try']:
        for t, d in w.groupby('trait'):
            d = d[['flora', other, model, 'family', 'genus']].dropna()
            if len(d) < 300: continue
            def est(d):
                out = []
                for g in (None, 'family', 'genus'):
                    q = d[['flora', other, model]]
                    if g: q = q - d.groupby(g)[['flora', other, model]].transform('mean')
                    cv = np.cov(q.values.T)
                    out += [cv[1, 2] / cv[1, 1], cv[0, 2] / cv[0, 1], cv[0, 1] / np.sqrt(cv[0, 0] * cv[1, 1])]   # naive slope on other; IV slope (flora as instrument); corr of the two references
                return out
            e = est(d); gi = pd.Series(np.arange(len(d))).groupby(d.genus.values).apply(lambda q: q.values).values
            bs = np.array([est(d.iloc[np.concatenate(gi[rng.integers(0, len(gi), len(gi))])]) for _ in range(300)])
            lo, hi = np.percentile(bs, [2.5, 97.5], 0)
            rr = dict(model=model, reference=other, trait=t, species=len(d))
            for i, lv in enumerate(['all', 'within_family', 'within_genus']):
                rr.update({f'naive_{lv}': e[3 * i], f'iv_{lv}': e[3 * i + 1], f'iv_{lv}_lo': lo[3 * i + 1], f'iv_{lv}_hi': hi[3 * i + 1], f'ref_corr_{lv}': e[3 * i + 2]})
            rowsI.append(rr)
I = pd.DataFrame(rowsI); I.to_csv('results/size-slopes-iv.tsv', sep='\t', index=False, float_format='%.4f'); print(I.round(3).to_string())
# worked example: height against absolute latitude, flora values and predictions on the same species
ex = n[(n.set == 'flora') & (n.trait == 'height')].dropna(subset=['photo', 'abslat', 'family'])
def lat(d):
    out = []
    for y in ('ref', 'photo'):
        for g in (None, 'family'):
            a = d.abslat / 10; b = d[y]
            if g: a = a - d.groupby(g).abslat.transform('mean') / 10; b = b - d.groupby(g)[y].transform('mean')
            out.append(((a - a.mean()) * (b - b.mean())).sum() / ((a - a.mean()) ** 2).sum())
    return out
e = lat(ex); gi = pd.Series(np.arange(len(ex))).groupby(ex.genus.values).apply(lambda q: q.values).values
bs = np.array([lat(ex.iloc[np.concatenate(gi[rng.integers(0, len(gi), len(gi))])]) for _ in range(300)])
lo, hi = np.percentile(bs, [2.5, 97.5], 0)
out = dict(species=len(ex), names=['flora, all', 'flora, within family', 'prediction, all', 'prediction, within family'], slope_per_10deg=e, lo=lo.tolist(), hi=hi.tolist(),
           ratio_all=e[2] / e[0], ratio_all_ci=np.percentile(bs[:, 2] / bs[:, 0], [2.5, 97.5]).tolist(),
           ratio_within_family=e[3] / e[1], ratio_within_family_ci=np.percentile(bs[:, 3] / bs[:, 1], [2.5, 97.5]).tolist())
json.dump(out, open('results/size-example-latitude.json', 'w'), indent=1); print(out)
