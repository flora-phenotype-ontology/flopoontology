"""H0 (gate): does the genus-held-out per-sheet prediction follow the LeafMachine3 measurement of the same sheet WITHIN species?"""
import numpy as np, pandas as pd, json
from shlib import *
rng = np.random.default_rng(0)
z = np.load('data/pred.npz', allow_pickle=True); cols = [str(c) for c in z['cols']]
PR = pd.DataFrame(z['P'], columns=cols); PR['gbifID'] = z['ids']; PR['fold'] = z['fold']
L = pd.read_csv('data/lm3_sheets.tsv', sep='\t'); M = pd.read_parquet('data/sheets.parquet', columns=['gbifID', 'inst', 'src', 'det_fl', 'year', 'doy', 'h', 'w', 'family'])
D = L.merge(PR, on='gbifID').merge(M, on='gbifID', how='left'); print('LM3 sheets with predictions', len(D), 'species', D.taxon.nunique())
D['rel_len'] = D.med_blen_px - np.log10(D.height_px)            # leaf length as a fraction of the image height (no ruler)
def within(d, a, b, K=['taxon'], nmin=3, B=1000):
    d = d.dropna(subset=[a, b]); g = d.groupby(K)[a].transform('size'); d = d[g >= nmin]
    if d[K[0]].nunique() < 30: return None
    x = d[a] - d.groupby(K)[a].transform('mean'); y = d[b] - d.groupby(K)[b].transform('mean')
    gid = pd.factorize(pd.MultiIndex.from_frame(d[K]))[0]; ng = gid.max() + 1
    sxy = np.bincount(gid, x * y, ng); sxx = np.bincount(gid, x * x, ng); syy = np.bincount(gid, y * y, ng)
    r = sxy.sum() / np.sqrt(sxx.sum() * syy.sum()); bs = []
    for _ in range(B):
        k = rng.integers(0, ng, ng); bs.append(sxy[k].sum() / np.sqrt(sxx[k].sum() * syy[k].sum()))
    tot = np.corrcoef(d[a], d[b])[0, 1]
    spm = d.groupby('taxon')[[a, b]].mean(); between = np.corrcoef(spm[a], spm[b])[0, 1]
    return dict(r_within=r, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5), sheets=len(d), groups=int(ng), r_all_sheets=tot, r_species_means=between,
                slope_within=sxy.sum() / syy.sum(), sd_pred_within=float(np.sqrt(sxx.sum() / len(d))), sd_lm3_within=float(np.sqrt(syy.sum() / len(d))))
rows = []
SETS = {'ruler, >=3 leaves': (D.cf_source == 'measured_from_ruler') & (D.n_len >= 3), 'any scale, >=3 leaves': D.n_len >= 3, 'ruler, >=5 leaves': (D.cf_source == 'measured_from_ruler') & (D.n_len >= 5)}
PAIRS = [('A_ridge_leaf_length', 'med_len'), ('A_mlp_leaf_length', 'med_len'), ('B_ridge_len', 'med_len'), ('A_mlp_leaf_length', 'p90_len'), ('B_ridge_len', 'p90_len'),
         ('A_ridge_leaf_width', 'med_wid'), ('A_mlp_leaf_width', 'med_wid'), ('B_ridge_wid', 'med_wid'),
         ('A_ridge_leaf_area', 'med_area'), ('A_mlp_leaf_area', 'med_area'), ('B_ridge_area', 'med_area'),
         ('A_mlp_lw', 'med_lw'), ('B_ridge_lw', 'med_lw'), ('B_lw_from_len_wid', 'med_lw'),
         ('A_mlp_leaf_length', 'rel_len'), ('B_ridge_len', 'rel_len'), ('B_ridge_blen_px', 'med_blen_px'),
         ('A_mlp_height', 'med_len'), ('A_mlp_seed_length', 'med_len'), ('A_mlp_petal_length', 'med_len')]
D['A_mlp_lw'] = D.A_mlp_leaf_length - D.A_mlp_leaf_width; D['B_lw_from_len_wid'] = D.B_ridge_len - D.B_ridge_wid
for sname, k in SETS.items():
    for a, b in PAIRS:
        for K, kn in ((['taxon'], 'species'), (['taxon', 'inst'], 'species x herbarium'), (['taxon', 'src'], 'species x image source')):
            if sname != 'ruler, >=3 leaves' and kn != 'species': continue
            nm = 3 if kn == 'species' else 2
            r = within(D[k], a, b, K, nm)
            if r: r.update(set=sname, pred=a, lm3=b, within=kn); rows.append(r)
R = pd.DataFrame(rows)[['set', 'within', 'pred', 'lm3', 'r_within', 'lo', 'hi', 'sheets', 'groups', 'r_species_means', 'r_all_sheets', 'slope_within', 'sd_pred_within', 'sd_lm3_within']]
R.to_csv('gate_results.tsv', sep='\t', index=False, float_format='%.4f')
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 200); print(R.round(3).to_string())
# how reliable is LM3 itself within species?  (split leaves cannot be redone here; report spread)  nuisance share of the predictions:
k = SETS['ruler, >=3 leaves']; d = D[k].copy()
print('LM3 ruler sheets', len(d), 'species', d.taxon.nunique(), 'median leaves per sheet', d.n_len.median())
# nuisance: share of within-species variance of the prediction explained by herbarium, image source, flower score, day of year (all pilot sheets)
A = PR.merge(pd.read_parquet('data/sheets.parquet', columns=['gbifID', 'taxon', 'inst', 'src', 'det_fl', 'doy', 'year', 'h']), on='gbifID')
A = A[A.taxon != '']; out = {}
for c in ('A_mlp_leaf_length', 'B_ridge_len'):
    a = A.dropna(subset=[c]); a = a[a.groupby('taxon')[c].transform('size') >= 5]
    y = a[c] - a.groupby('taxon')[c].transform('mean'); v0 = y.var(); res = {'sheets': len(a), 'sd_within_species_log10': float(np.sqrt(v0)), 'sd_total': float(a[c].std())}
    y2 = a[c] - a.groupby(['taxon', 'inst'])[c].transform('mean'); res['share_herbarium'] = float(1 - y2.var() / v0)
    y3 = a[c] - a.groupby(['taxon', 'src'])[c].transform('mean'); res['share_image_source'] = float(1 - y3.var() / v0)
    b = a.dropna(subset=['det_fl']); yb = b[c] - b.groupby('taxon')[c].transform('mean'); xb = b.det_fl - b.groupby('taxon').det_fl.transform('mean'); res['r_flower_score'] = float(np.corrcoef(yb, xb)[0, 1])
    b = a.dropna(subset=['h']); yb = b[c] - b.groupby('taxon')[c].transform('mean'); xb = np.log10(b.h) - np.log10(b.h).groupby(b.taxon).transform('mean'); res['r_log_image_height'] = float(np.corrcoef(yb, xb)[0, 1])
    out[c] = res
json.dump(out, open('gate_nuisance.json', 'w'), indent=1); print(json.dumps(out, indent=1))
