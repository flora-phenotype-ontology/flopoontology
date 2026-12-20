import os, numpy as np, pandas as pd
D = '/mnt/data1/leechuck/paper-f/morphospace'
os.environ['TMPDIR'] = D + '/tmp'
R = '/mnt/data2/leechuck/flopoontology'; TV = R + '/local-corpora/trait-vision'
VEG = ['habit', 'life_span', 'posture', 'branching', 'stem_shape', 'stem_hair', 'leaf_shape', 'leaf_hair', 'leaf_apex', 'leaf_base',
       'leaf_texture', 'leaf_margin', 'leaf_arrangement', 'leaf_attachment', 'leaf_persistence']
REP = ['inflorescence', 'flower_position', 'flower_colour', 'corolla_shape', 'fruit_shape', 'fruit_type', 'fruit_colour']
MAIN = VEG + REP
BIASED = ['leaf_complexity', 'spines', 'substrate', 'leaf_position']      # floras state the marked state: sensitivity only
SYSTEM = {**{t: 'veg' for t in VEG + BIASED}, **{t: 'rep' for t in REP}}
ORGAN = {'habit': 'plant', 'life_span': 'plant', 'posture': 'stem', 'branching': 'stem', 'stem_shape': 'stem', 'stem_hair': 'stem',
         **{t: 'leaf' for t in VEG if t.startswith('leaf')}, 'inflorescence': 'flower', 'flower_position': 'flower', 'flower_colour': 'flower',
         'corolla_shape': 'flower', 'fruit_shape': 'fruit', 'fruit_type': 'fruit', 'fruit_colour': 'fruit'}
SRC = {'foc': ['eflora-foc'], 'fna': ['eflora-fna', 'nybg-naf'], 'wfo': ['wfo'],
       'afr': ['kew-african', 'fdac', 'flora-zimbabwe', 'flora-gabon', 'powo-fz', 'powo-ftea', 'africa-tree-db', 'powo-fsom', 'powo-fwta', 'korup-flora']}
ZONES = ['wet tropical', 'seasonally dry tropical', 'subtropical', 'temperate', 'desert or dry shrubland', 'subalpine or subarctic', 'montane tropical']
def load():
    meta = pd.read_parquet(D + '/data/meta.parquet'); lab = pd.read_parquet(D + '/data/labels.parquet'); return meta, lab
STATECOL = os.environ.get('FORM_STATE', 'state')   # 'state' = most frequent allowed state; 'state_r' = random allowed state
OUTTAG = '' if STATECOL == 'state' else '_' + STATECOL
def wide(lab, traits=None, col=None):
    col = col or STATECOL
    """species x trait table of single states (most frequent allowed state)"""
    l = lab if traits is None else lab[lab.trait.isin(traits)]
    return l.pivot(index='taxon', columns='trait', values=col)
def srcmask(lab, key):
    pat = '|'.join(SRC[key]); return lab.sources.str.contains(pat, regex=True)
K = {4: ['leaf_shape', 'flower_colour', 'habit', 'leaf_hair'], 6: ['leaf_shape', 'flower_colour', 'habit', 'leaf_hair', 'leaf_apex', 'fruit_shape'],
     8: ['leaf_shape', 'flower_colour', 'habit', 'leaf_hair', 'leaf_apex', 'fruit_shape', 'leaf_base', 'inflorescence']}   # traits with most species, fixed before results
def complete(lab, k, traits=None):
    """complete cases on trait set k -> (index of species, integer code matrix, number of states per trait)"""
    tr = traits or K[k]; W = wide(lab, tr).dropna()
    M = np.column_stack([pd.Categorical(W[t]).codes for t in tr]); ns = [W[t].nunique() for t in tr]
    return W.index, M, ns
def combo(M, ns=None):
    base = M.max(0) + 1 if ns is None else np.array(ns); c = np.zeros(len(M), dtype=np.int64)
    for j in range(M.shape[1]): c = c * int(base[j]) + M[:, j]
    return c
def perm_within(M, g, rng):
    """permute every column independently within groups g (integer codes)"""
    out = np.empty_like(M); o = np.argsort(g, kind='stable'); gs = g[o]
    for j in range(M.shape[1]):
        p = np.lexsort((rng.random(len(gs)), gs)); out[o, j] = M[o[p], j]
    return out

from itertools import combinations
_rng = np.random.default_rng(22)
def codes(s): return pd.factorize(s)[0]
def stats(a, b, g, na, nb):
    """a, b state codes; g group codes. returns observed table, expected table and variance under permutation within group, chi2-type statistic"""
    ng = g.max() + 1
    O3 = np.zeros((ng, na, nb)); np.add.at(O3, (g, a, b), 1)
    n = O3.sum((1, 2)); ra = O3.sum(2); rb = O3.sum(1)
    keep = n >= 2; O3 = O3[keep]; n = n[keep]; ra = ra[keep]; rb = rb[keep]
    E3 = ra[:, :, None] * rb[:, None, :] / n[:, None, None]
    V3 = E3 * (1 - ra / n[:, None])[:, :, None] * (1 - rb / n[:, None])[:, None, :] * (n / (n - 1))[:, None, None]   # hypergeometric variance
    return O3.sum(0), E3.sum(0), V3.sum(0), int(n.sum())
def assoc(a, b, g, na, nb, nperm=30):
    """bias-corrected association within groups: T = sum_cells (O-E)^2/E on the pooled within-group table; null mean by permutation"""
    O, E, V, N = stats(a, b, g, na, nb)
    ok = E > 0
    T = (((O - E) ** 2)[ok] / E[ok]).sum()
    # permutation within group
    order = np.argsort(g, kind='stable'); gs = g[order]; bs = b[order]; a_s = a[order]
    bounds = np.r_[0, np.cumsum(np.bincount(gs))]
    Tn = []
    for _ in range(nperm):
        key = _rng.random(len(gs)); p = np.lexsort((key, gs)); bp = bs[p]
        Op = stats(a_s, bp, gs, na, nb)[0]; Tn.append((((Op - E) ** 2)[ok] / E[ok]).sum())
    Tn = np.array(Tn); k = min((O.sum(1) > 0).sum(), (O.sum(0) > 0).sum()) - 1
    v2 = max(T - Tn.mean(), 0) / (N * max(k, 1))
    return np.sqrt(v2), T, Tn.mean(), Tn.std(), N, O, E, V
