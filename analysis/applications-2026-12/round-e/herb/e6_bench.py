"""Task 2: does FLOPOVision-Sheet read flower (fruit) traits better for species whose sheets show flowers (fruits)?
Species are split into thirds by the mean detector score of their sheets; balanced accuracy against flora values (genus held out)."""
import numpy as np, pandas as pd, gzip, json, sys
R = '/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/'; RUN = sys.argv[1] if len(sys.argv) > 1 else 'herb-d-cat-mlp-cal-raw'
rng = np.random.default_rng(0)
sc = pd.read_csv('detector/scores-all.tsv', sep='\t'); key = pd.read_csv('pilot-key.tsv', sep='\t', usecols=['taxon', 'gbifID', 'family'], dtype={'gbifID': 'int64'})
sc = sc.merge(key, on='gbifID'); thr = json.load(open('detector/thresholds.json'))
sp = sc.groupby('taxon').agg(sheets=('flower', 'size'), flower=('flower', 'mean'), fruit=('fruit', 'mean'), fl_share=('flower', lambda x: (x >= thr['flower']).mean()), fr_share=('fruit', lambda x: (x >= thr['fruit']).mean()), family=('family', 'first')).reset_index()
sp = sp[sp.sheets >= 5]; print('species with >= 5 scored sheets', len(sp))
TR = {'flower': ['flower_colour', 'corolla_shape', 'inflorescence', 'flower_position'], 'fruit': ['fruit_colour', 'fruit_shape', 'fruit_type'], 'control': ['leaf_margin', 'leaf_arrangement', 'leaf_complexity', 'habit']}
want = set(sum(TR.values(), [])); pred = {}
with gzip.open(R + f'bench-v1/runs/{RUN}/species-pred.tsv.gz', 'rt') as f:
    f.readline()
    for l in f:
        t, tr, n, v = l.rstrip('\n').split('\t')
        if tr in want and v: pred[(t, tr)] = max((x.split('=') for x in v.split(';')), key=lambda x: float(x[1]))[0]
classes = {}
for (t, tr), v in pred.items(): classes.setdefault(tr, set()).add(v)
def refs(name):
    if name == 'flora':
        d = pd.read_csv(R + 'labels-v6.tsv', sep='\t', usecols=['taxon', 'trait', 'allowed']); d = d[d.trait.isin(want)]; return d.rename(columns={'allowed': 'value'}).assign(value=lambda x: x.value.str.split('|'))
    d = pd.read_csv(R + 'bench-v1/refs/agreed-indep.tsv', sep='\t', usecols=['taxon', 'trait', 'value']); d = d[d.trait.isin(want)]; return d.assign(value=lambda x: x.value.str.split(';'))
def bal_acc(eff, top):
    cl = np.unique(eff); return float(np.mean([(top[eff == c] == c).mean() for c in cl]))
rows = []
for refname in ('flora', 'agreed-indep'):
    ref = refs(refname).merge(sp, on='taxon')
    for group, traits in TR.items():
        for organ in (['flower', 'fruit'] if group == 'control' else [group]):
            for tr in traits:
                z = ref[ref.trait == tr]; rec = []
                for t, vs, s, sh, fam in zip(z.taxon, z.value, z[organ], z[organ[:2] + '_share'], z.family):
                    p = pred.get((t, tr)); ok = [v for v in vs if v in classes.get(tr, ())]
                    if p is None or not ok: continue
                    rec.append((s, sh, fam, p if p in ok else ok[0], p, p in ok))
                if len(rec) < 150: continue
                q = pd.DataFrame(rec, columns=['score', 'share', 'family', 'eff', 'top', 'hit'])
                for split in ('all species', 'within family'):
                    r = q.score.rank(pct=True) if split == 'all species' else q.groupby('family').score.rank(pct=True)
                    if split == 'within family': keep = q.groupby('family').score.transform('size') >= 6
                    else: keep = pd.Series(True, index=q.index)
                    third = np.minimum((r * 3).astype(int), 2)
                    out = dict(reference=refname, trait=tr, split_by=organ + ' score', ranking=split, species=int(keep.sum()))
                    for k, nm in enumerate(('low', 'mid', 'high')):
                        g = q[keep & (third == k)]; e, t_ = g.eff.values, g.top.values
                        bs = [bal_acc(e[i], t_[i]) for i in (rng.integers(0, len(g), len(g)) for _ in range(300))]
                        out[nm + '_n'] = len(g); out[nm + '_share'] = round(g.share.mean(), 3); out[nm + '_bacc'] = round(bal_acc(e, t_), 3); out[nm + '_lo'] = round(np.percentile(bs, 2.5), 3); out[nm + '_hi'] = round(np.percentile(bs, 97.5), 3); out[nm + '_hit'] = round(g.hit.mean(), 3)
                    lo, hi = q[keep & (third == 0)], q[keep & (third == 2)]
                    bd = [bal_acc(hi.eff.values[i], hi.top.values[i]) - bal_acc(lo.eff.values[j], lo.top.values[j]) for i, j in ((rng.integers(0, len(hi), len(hi)), rng.integers(0, len(lo), len(lo))) for _ in range(300))]
                    out['high_minus_low'] = round(out['high_bacc'] - out['low_bacc'], 3); out['diff_lo'] = round(np.percentile(bd, 2.5), 3); out['diff_hi'] = round(np.percentile(bd, 97.5), 3)
                    rows.append(out)
o = pd.DataFrame(rows); o.to_csv(f'bench_by_organ_share_{RUN}.tsv', sep='\t', index=False); pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40)
print(o[['reference', 'trait', 'split_by', 'ranking', 'species', 'low_share', 'high_share', 'low_bacc', 'mid_bacc', 'high_bacc', 'high_minus_low', 'diff_lo', 'diff_hi']].to_string(index=False))
