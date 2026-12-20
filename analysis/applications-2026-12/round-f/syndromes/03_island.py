#!/usr/bin/env python
"""Island endemics against mainland species of the same genus (and family): H1 spines, H2 woodiness, H3 flowers, H4 seeds
and fruits. Per trait, layer and island class: stratified (Mantel-Haenszel) difference and odds ratio, bootstrap over strata
(genera or families), permutation of the island label within strata. Output out/island.tsv, out/island_accuracy.tsv"""
import sys, numpy as np, pandas as pd
rng = np.random.default_rng(1)
M = pd.read_parquet('data/species.parquet')
P = pd.read_csv('data/photo_bc2.tsv.gz', sep='\t', low_memory=False); P = P[P.use == 1]
p = P[P.trait == 'leaf_arrangement'].drop_duplicates('taxon').set_index('taxon'); M['ph_opposite'] = p.value.map({'opposite': 1.0, 'alternate': 0.0}).reindex(M.index)
for t in ('seed_length', 'flower_diameter'):
    p = P[P.trait == t].drop_duplicates('taxon').set_index('taxon'); M['ph_' + t] = pd.to_numeric(p.value, errors='coerce').reindex(M.index)
del P
M['fl_whitegreen'] = ((M.fl_white + M.fl_green) > 0).astype(float).where(M.fl_colour.notna())
M['fl_bluepurple'] = ((M.fl_blue + M.fl_purple) > 0).astype(float).where(M.fl_colour.notna())
M['fl_redorange'] = ((M.fl_red + M.fl_orange) > 0).astype(float).where(M.fl_colour.notna())
M['ph_whitegreen'] = M.ph_colour.isin(['white', 'green']).astype(float).where(M.ph_colour.notna())
M['ph_bluepurple'] = M.ph_colour.isin(['blue', 'purple']).astype(float).where(M.ph_colour.notna())
M['ph_redorange'] = M.ph_colour.isin(['red', 'orange']).astype(float).where(M.ph_colour.notna())
M['ph_white'] = (M.ph_colour == 'white').astype(float).where(M.ph_colour.notna())
M['ph_yellow'] = (M.ph_colour == 'yellow').astype(float).where(M.ph_colour.notna())
M['ph_red'] = (M.ph_colour == 'red').astype(float).where(M.ph_colour.notna())
M['ph_spiny_hi'] = M.ph_spiny.where((M.ph_spiny_conf >= 0.7) & (M.ph_n >= 5))
M['all_spiny'] = M.cu_spiny.fillna(M.fl_spiny).fillna(M.cw_spiny)          # any stated value (curated first)
M['all_woody'] = M.cu_woody.fillna(M.fl_woody)
M['all_seed_length'] = M.fl_seed_length.fillna(M.cu_seed_length)
M['fl_flower_size'] = M.fl_flower_diameter.fillna(M.fl_petal_length + 0.3)   # petal length x2 as diameter where no diameter
M.to_parquet('data/species2.parquet')

def strat(d, y, stratum, binary, nboot=1000, nperm=1000):
    """d: rows with y, 'isl' (1 island endemic, 0 mainland), stratum. MH-weighted difference, MH odds ratio."""
    d = d[[y, 'isl', stratum]].dropna()
    g = d.groupby(stratum).isl.agg(['sum', 'count']); keep = g.index[(g['sum'] > 0) & (g['sum'] < g['count'])]
    d = d[d[stratum].isin(keep)]
    if len(keep) < 5: return None
    codes, _ = pd.factorize(d[stratum]); k = codes.max() + 1; yv = d[y].values.astype(float); iv = d.isl.values.astype(int)
    def tabs(iv_):
        n1 = np.bincount(codes, iv_, k); n0 = np.bincount(codes, 1 - iv_, k)
        s1 = np.bincount(codes, yv * iv_, k); s0 = np.bincount(codes, yv * (1 - iv_), k)
        return n1, n0, s1, s0
    def est(n1, n0, s1, s0, w=None):
        if w is None: w = np.ones(len(n1))
        ok = (n1 > 0) & (n0 > 0); n = n1 + n0
        wt = w * np.where(ok, n1 * n0 / np.maximum(n, 1), 0)
        diff = np.sum(wt * (s1 / np.maximum(n1, 1) - s0 / np.maximum(n0, 1))) / wt.sum()
        if not binary: return diff, np.nan
        a, b, c, e = s1, n1 - s1, s0, n0 - s0
        num = np.sum(w * np.where(ok, a * e / np.maximum(n, 1), 0)); den = np.sum(w * np.where(ok, b * c / np.maximum(n, 1), 0))
        return diff, (num / den if den > 0 else np.nan)
    T = tabs(iv); diff, orr = est(*T)
    bd, bo = [], []
    for _ in range(nboot):
        w = np.bincount(rng.integers(0, k, k), minlength=k).astype(float); a, b = est(*T, w); bd.append(a); bo.append(b)
    # permutation within strata
    order = np.argsort(codes, kind='stable'); cs = codes[order]; bounds = np.r_[0, np.flatnonzero(np.diff(cs)) + 1, len(cs)]
    pd_ = []
    for _ in range(nperm):
        iv2 = iv.copy(); key = rng.random(len(iv)); o2 = np.lexsort((key, codes)); iv2[o2] = iv[order]
        pd_.append(est(*tabs(iv2))[0])
    pperm = (np.sum(np.abs(pd_) >= abs(diff)) + 1) / (nperm + 1)
    n1, n0, s1, s0 = T
    return dict(strata=int(k), n_island=int(n1.sum()), n_mainland=int(n0.sum()), mean_island=float(s1.sum() / n1.sum()), mean_mainland=float(s0.sum() / n0.sum()),
                diff=diff, diff_lo=np.nanpercentile(bd, 2.5), diff_hi=np.nanpercentile(bd, 97.5), OR=orr,
                OR_lo=np.nanpercentile(bo, 2.5) if binary else np.nan, OR_hi=np.nanpercentile(bo, 97.5) if binary else np.nan, p_perm=pperm)

TESTS = [  # hypothesis, trait column, binary, extra stratum column
    ('H2 woody', 'fl_woody', 1, None), ('H2 woody', 'cu_woody', 1, None), ('H2 woody', 'wc_woody', 1, None), ('H2 woody', 'ph_woody', 1, None),
    ('H1 spiny', 'cw_spiny', 1, 'cw_source'), ('H1 spiny', 'cw_spiny_stem', 1, 'cw_source'), ('H1 spiny', 'fl_spiny', 1, None), ('H1 spiny', 'cu_spiny', 1, None),
    ('H1 spiny', 'all_spiny', 1, None), ('H1 spiny', 'ph_spiny', 1, None), ('H1 spiny', 'ph_spiny_hi', 1, None), ('H1 spiny', 'ph_spiny_p', 0, None),
    ('H3 white or green', 'fl_whitegreen', 1, None), ('H3 white or green', 'ph_whitegreen', 1, None), ('H3 white', 'fl_white', 1, None), ('H3 white', 'ph_white', 1, None),
    ('H3 green', 'fl_green', 1, None), ('H3 blue or purple', 'fl_bluepurple', 1, None), ('H3 blue or purple', 'ph_bluepurple', 1, None),
    ('H3 red or orange', 'fl_redorange', 1, None), ('H3 red or orange', 'ph_redorange', 1, None), ('H3 yellow', 'fl_yellow', 1, None), ('H3 yellow', 'ph_yellow', 1, None),
    ('H3 flower size', 'fl_flower_size', 0, None), ('H3 flower size', 'fl_petal_length', 0, None), ('H3 flower size', 'ph_flower_diameter', 0, None),
    ('H4 seed length', 'fl_seed_length', 0, None), ('H4 seed length', 'cu_seed_length', 0, None), ('H4 seed length', 'all_seed_length', 0, None), ('H4 seed length', 'ph_seed_length', 0, None),
    ('H4 fleshy fruit', 'fl_fleshy', 1, None), ('H4 fleshy fruit', 'cu_fleshy', 1, None), ('H4 fleshy fruit', 'ph_fleshy', 1, None),
    ('placebo opposite leaves', 'fl_opposite', 1, None), ('placebo opposite leaves', 'ph_opposite', 1, None),
]
rows = []
for cls in ('oceanic', 'fragment', 'contisl'):
    D = M[M.island.isin([cls, 'mainland'])].copy(); D['isl'] = (D.island == cls).astype(int)
    for hyp, y, binary, extra in TESTS:
        for level in ('genus', 'family'):
            D['_s'] = D[level] if extra is None else D[level] + '|' + D[extra].fillna('')
            r = strat(D, y, '_s', binary)
            if r is None: r = dict(strata=0)
            r.update(hypothesis=hyp, trait=y, island_class=cls, within=level); rows.append(r)
            print(cls, level, y, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items() if k not in ('hypothesis', 'trait', 'island_class', 'within')}, flush=True)
R = pd.DataFrame(rows)
cols = ['hypothesis', 'trait', 'island_class', 'within', 'strata', 'n_island', 'n_mainland', 'mean_island', 'mean_mainland', 'diff', 'diff_lo', 'diff_hi', 'OR', 'OR_lo', 'OR_hi', 'p_perm']
R[cols].to_csv('out/island.tsv', sep='\t', index=False, float_format='%.4f')

# accuracy of the photograph head on island endemics against mainland species (reference: curated, then flora)
acc = []
for ref, ph in (('cu_spiny', 'ph_spiny'), ('fl_spiny', 'ph_spiny'), ('cw_spiny', 'ph_spiny'), ('cu_woody', 'ph_woody'), ('wc_woody', 'ph_woody'), ('fl_woody', 'ph_woody'), ('fl_whitegreen', 'ph_whitegreen')):
    for cls in ('mainland', 'contisl', 'fragment', 'oceanic'):
        d = M[(M.island == cls)][[ref, ph]].dropna()
        if len(d) < 20: continue
        pos = d[d[ref] == 1][ph]; negv = d[d[ref] == 0][ph]
        acc.append(dict(reference=ref, prediction=ph, island_class=cls, n=len(d), n_pos=len(pos), sensitivity=pos.mean(), specificity=1 - negv.mean(), prevalence_ref=d[ref].mean(), prevalence_pred=d[ph].mean()))
pd.DataFrame(acc).to_csv('out/island_accuracy.tsv', sep='\t', index=False, float_format='%.3f')
print(pd.DataFrame(acc).to_string())
