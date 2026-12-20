"""Task 4: calibration of the stated confidence (photograph and sheet models, genus held out) and of the expected accuracy
of the predicted layer, overall and by region."""
import pandas as pd, numpy as np, json, csv, gzip, re
from lib import *
rng = np.random.default_rng(0)
sp = species()
sp['trop'] = np.where(sp.climate == 'unknown', None, np.where(sp.tropical, 'tropical', 'not tropical'))
sp['described'] = np.where(sp.training_species == 1, 'in training', 'not in training')
c = load_cat(['taxon', 'trait', 'set', 'ref', 'photo_top', 'photo_conf', 'photo_hit', 'photo_n', 'sheet_top', 'sheet_conf', 'sheet_hit',
              'photoraw_conf', 'photoraw_hit', 'sheetraw_conf', 'sheetraw_hit'])
c = c.merge(sp[['taxon', 'trop', 'continent', 'described', 'climate']], on='taxon', how='left')
EDGES = np.linspace(0, 1, 11)
def rel(d, conf, hit):
    d = d[[conf, hit, 'taxon']].dropna(); b = np.minimum((d[conf].values * 10).astype(int), 9)
    g = pd.DataFrame({'b': b, 'c': d[conf].values, 'h': d[hit].values}).groupby('b').agg(n=('h', 'size'), conf=('c', 'mean'), acc=('h', 'mean'))
    ece = (np.abs(g.acc - g.conf) * g.n).sum() / g.n.sum()
    return g, ece, d[conf].mean(), d[hit].mean(), len(d)
bins, summ = [], []
for model, conf, hit in [('photo', 'photo_conf', 'photo_hit'), ('sheet', 'sheet_conf', 'sheet_hit'), ('photo, posterior', 'photoraw_conf', 'photoraw_hit'),
                         ('sheet, posterior', 'sheetraw_conf', 'sheetraw_hit')]:
    for s in ['flora', 'indep', 'austraits', 'gift', 'try']:
        x = c[c.set == s]
        groups = [('all', 'all', x)] + [(v, l, x[x[v] == l]) for v in ('trop', 'continent', 'described') for l in x[v].dropna().unique()]
        if model in ('photo', 'sheet'):
            groups += [('trait', t, x[x.trait == t]) for t in x.trait.unique()]
        for v, l, d in groups:
            if d[conf].notna().sum() < 300: continue
            g, ece, mc, mh, n = rel(d, conf, hit)
            # interval of (mean accuracy - mean confidence) by species bootstrap
            a = d.dropna(subset=[conf, hit]).assign(z=lambda q: q[hit] - q[conf]).groupby('taxon').z.agg(['sum', 'size']).values
            bs = [a[rng.integers(0, len(a), len(a))].sum(0) for _ in range(300)]; e = [q[0] / q[1] for q in bs]
            summ.append(dict(model=model, set=s, variable=v, level=l, pairs=n, species=len(a), mean_confidence=mc, accuracy=mh, gap=mh - mc,
                             gap_lo=np.percentile(e, 2.5), gap_hi=np.percentile(e, 97.5), ece=ece))
            for b, r in g.iterrows():
                bins.append(dict(model=model, set=s, variable=v, level=l, bin=f'{b/10:.1f}-{(b+1)/10:.1f}', n=int(r.n), confidence=r.conf, accuracy=r.acc))
pd.DataFrame(summ).to_csv('results/calibration-summary.tsv', sep='\t', index=False, float_format='%.4f')
pd.DataFrame(bins).to_csv('results/calibration-bins.tsv', sep='\t', index=False, float_format='%.4f')
S = pd.DataFrame(summ); print(S[S.variable != 'trait'].round(3).to_string())

# ---- predicted layer: expected accuracy against the references (pairs without a flora statement)
P = pd.read_csv('/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/predicted-layer/predicted-traits.tsv.gz', sep='\t',
                usecols=['taxon', 'trait', 'value', 'evidence', 'expected_accuracy', 'confidence', 'photographs', 'sheets'])
P['value'] = P.value.str.lower().str.replace(r'[\s\-]+', '_', regex=True)
refs = pd.read_parquet('data/cat.parquet', columns=['taxon', 'trait', 'set', 'ref'])
refs = refs[refs.set.isin(['austraits', 'gift', 'try', 'westafrica'])]
# cat.parquet keeps only pairs with a benchmark prediction; read the reference files again for pairs outside it
R = '/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/bench-v1/refs/'
AL = {'plant_height': 'height', 'lifespan': 'life_span', 'life_form': 'habit', 'growth_form': 'habit'}
rr = []
for name, f in [('austraits', 'austraits.tsv.gz'), ('gift', 'gift.tsv.gz'), ('try', 'try7.tsv.gz'), ('westafrica', 'west-africa.tsv')]:
    q = pd.read_csv(R + f, sep='\t', quoting=3); q = q[q.kind == 'cat']
    q['trait'] = q.trait.str.lower().replace(AL); q['set'] = name
    q['ref'] = q.value.str.lower().str.replace(r'[ \-]+', '_', regex=True)
    rr.append(q[['taxon', 'trait', 'set', 'ref']])
refs = pd.concat(rr)
m = P.merge(refs, on=['taxon', 'trait'])
m['hit'] = [float(v in r.split(';')) for v, r in zip(m.value, m.ref)]
m = m.merge(sp[['taxon', 'trop', 'continent']], on='taxon', how='left')
print('predicted-layer pairs with a reference value', len(m), m.groupby('set').size().to_dict())
out = []
def add(v, l, d):
    if len(d) < 200: return
    a = d.assign(z=d.hit - d.expected_accuracy).groupby('taxon').z.agg(['sum', 'size']).values
    bs = [a[rng.integers(0, len(a), len(a))].sum(0) for _ in range(300)]; e = [q[0] / q[1] for q in bs]
    out.append(dict(variable=v, level=l, pairs=len(d), species=d.taxon.nunique(), expected=d.expected_accuracy.mean(), observed=d.hit.mean(),
                    gap=d.hit.mean() - d.expected_accuracy.mean(), gap_lo=np.percentile(e, 2.5), gap_hi=np.percentile(e, 97.5)))
for s in ['ALL REFERENCES', 'austraits', 'gift', 'try', 'westafrica']:
    d = m if s == 'ALL REFERENCES' else m[m.set == s]
    add(s, 'all', d)
    for ev in ['agree', 'differ', 'sheets', 'photos']: add(s, 'evidence: ' + ev, d[d.evidence == ev])
    for l in ['tropical', 'not tropical']: add(s, l, d[d.trop == l])
    for l in d.continent.dropna().unique(): add(s, l, d[d.continent == l])
    for lo, hi in [(0, .5), (.5, .6), (.6, .7), (.7, .8), (.8, .9), (.9, 1.01)]:
        add(s, f'expected accuracy {lo:.1f}-{min(hi, 1):.1f}', d[(d.expected_accuracy >= lo) & (d.expected_accuracy < hi)])
        for l in ['tropical', 'not tropical']:
            add(s, f'expected accuracy {lo:.1f}-{min(hi, 1):.1f}, {l}', d[(d.expected_accuracy >= lo) & (d.expected_accuracy < hi) & (d.trop == l)])
    for t in d.trait.unique(): add(s, 'trait: ' + t, d[d.trait == t])
O = pd.DataFrame(out); O.to_csv('results/predicted-layer-calibration.tsv', sep='\t', index=False, float_format='%.4f')
print(O[~O.level.str.startswith('trait')].round(3).to_string())
