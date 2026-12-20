"""Task 6: organ visibility. (a) Field test per observation, recomputed on ws from the stored field predictions (genus held
out), the field embeddings and the deployed organ and phenology heads; (b) species-level rerun with only the photographs that
show the organ (run gate1dec-s0) against the main run, paired bootstrap over species."""
import numpy as np, pandas as pd, csv, collections, json
from lib import *
T = '/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/'
H = np.load('data/organ-heads.npz')
ORG = ['bark', 'flower', 'fruit', 'habit', 'leaf', 'other']
def gelu(x):
    from scipy.special import erf
    return 0.5 * x * (1 + erf(x / np.sqrt(2)))
def head(n, x): return gelu(x @ H[n + '.0.weight'].T + H[n + '.0.bias']) @ H[n + '.3.weight'].T + H[n + '.3.bias']
embs, ids = [], []
for part in ('emb-0', 'emb-rest'):
    e = np.load(T + f'emb-field/{part}.npy'); i = [int(x) for x in open(T + f'emb-field/{part}.ids').read().split()]
    embs.append(e.astype(np.float32)); ids += i
x = np.concatenate(embs); print('field embeddings', x.shape, len(ids), 'norm', np.linalg.norm(x[:5], axis=1))
zo = head('organ', x); po = np.exp(zo - zo.max(1, keepdims=True)); po /= po.sum(1, keepdims=True)
pp = 1 / (1 + np.exp(-head('phenology', x)))
row = {i: n for n, i in enumerate(ids)}
obs = collections.defaultdict(list)
for r in csv.DictReader(open(T + 'field-obs-photos.tsv'), delimiter='\t'):
    if int(r['photo_id']) in row: obs[r['observation']].append(row[int(r['photo_id'])])
organ_of = {'flower_colour': 'flowering', 'fruit_colour': 'fruiting', 'leaf_margin': 'leaf', 'leaf_arrangement': 'leaf', 'leaf_complexity': 'leaf', 'habit': 'habit', 'spines': 'bark'}
rng = np.random.default_rng(0); out = []; recs_all = []
for trait, organ in organ_of.items():
    z = np.load(T + f'baseline-v6/field/field-pred-{trait}.npz', allow_pickle=True); classes = list(z['classes'])
    s, hit = [], []
    for o, val, p in zip(z['observation'], z['value'], z['prob']):
        rows = obs.get(str(o))
        if not rows or val not in classes: continue
        sc = pp[rows, 0].max() if organ == 'flowering' else pp[rows, 1].max() if organ == 'fruiting' else po[rows, ORG.index(organ)].max()
        # the deployed rule for flowers and fruits (organs.py): flower = max(organ head, flowering head); fruit = organ head
        s.append(sc); hit.append(classes.index(val) == int(np.argmax(p)))
    s, hit = np.array(s), np.array(hit, float)
    q = np.quantile(s, [1 / 3, 2 / 3])
    def ci(m):
        if m.sum() == 0: return np.nan, np.nan, np.nan
        h = hit[m]; bs = [h[rng.integers(0, len(h), len(h))].mean() for _ in range(1000)]
        return h.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)
    for name, m in [('score below 0.1', s < 0.1), ('0.1-0.3', (s >= .1) & (s < .3)), ('0.3-0.5', (s >= .3) & (s < .5)), ('0.5 or more', s >= .5),
                    ('lowest third', s < q[0]), ('highest third', s >= q[1]), ('all', s > -1)]:
        a, lo, hi = ci(m); out.append(dict(trait=trait, organ=organ, group=name, observations=int(m.sum()), accuracy=a, lo=lo, hi=hi))
    lo_m, hi_m = s < 0.1, s >= 0.5
    if lo_m.sum() >= 20 and hi_m.sum() >= 20:
        d = [hit[hi_m][rng.integers(0, hi_m.sum(), hi_m.sum())].mean() - hit[lo_m][rng.integers(0, lo_m.sum(), lo_m.sum())].mean() for _ in range(1000)]
        out.append(dict(trait=trait, organ=organ, group='difference (0.5 or more) - (below 0.1)', observations=int(lo_m.sum() + hi_m.sum()),
                        accuracy=hit[hi_m].mean() - hit[lo_m].mean(), lo=np.percentile(d, 2.5), hi=np.percentile(d, 97.5)))
F = pd.DataFrame(out); F.to_csv('results/gate-field-test.tsv', sep='\t', index=False, float_format='%.4f'); print(F.round(3).to_string())

# (b) species level
c = load_cat(['taxon', 'trait', 'set', 'ref', 'photo_top', 'photo_hit', 'photo_n', 'gate_top', 'gate_hit', 'gate_n'])
c = c[c.photo_top.notna()]
GT = ['flower_colour', 'corolla_shape', 'inflorescence', 'flower_position', 'fruit_type', 'fruit_colour', 'fruit_shape']
iv = pd.read_csv('data/inview.tsv.gz', sep='\t'); gated = sorted(iv.trait.unique()); print('gated traits', gated)
rows = []
for s in ['flora', 'indep', 'austraits', 'gift', 'try', 'westafrica']:
    x = c[(c.set == s) & c.trait.isin(gated)]
    if len(x) < 100: continue
    Sa, Sb = Scorer(x, 'photo'), Scorer(x, 'gate'); ba, bb = Sa.ba(), Sb.ba(); tl = sorted(set(ba) & set(bb))
    A = Sa.boot(lambda w: [Sa.ba(None, w).get(t, np.nan) for t in tl], 300); Bm = Sb.boot(lambda w: [Sb.ba(None, w).get(t, np.nan) for t in tl], 300)
    for i, t in enumerate(tl):
        d = Bm[:, i] - A[:, i]; m = (Sa.d.trait == t)
        rows.append(dict(set=s, trait=t, species=int(m.sum()), changed=float((Sa.d.photo_top[m].values != Sb.d.gate_top[m].values).mean()),
                         all_photographs=ba[t], organ_in_view_only=bb[t], difference=bb[t] - ba[t], lo=np.nanpercentile(d, 2.5), hi=np.nanpercentile(d, 97.5)))
G = pd.DataFrame(rows); G.to_csv('results/gate-species-level.tsv', sep='\t', index=False, float_format='%.4f'); print(G.round(3).to_string())
ivs = iv.assign(share=iv.photographs_in_view / iv.photographs.clip(lower=1)).groupby('trait').agg(species=('taxon', 'size'), none_in_view=('photographs_in_view', lambda q: (q == 0).mean()),
        median_share=('share', 'median'), mean_share=('share', 'mean')).reset_index()
ivs.to_csv('results/gate-inview-share.tsv', sep='\t', index=False, float_format='%.4f'); print(ivs.round(3).to_string())
