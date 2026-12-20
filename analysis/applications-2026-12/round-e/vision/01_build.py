"""Build the analysis tables: predictions of the three models joined to the flora labels and the reference sets.
Outputs data/cat.parquet (taxon, trait, set, ref classes, per-model top / conf / probability string), data/num.parquet."""
import csv, gzip, re, sys, collections
import pandas as pd, numpy as np
R = '/mnt/data2/leechuck/flopoontology/local-corpora/trait-vision/'
B = R + 'bench-v1/'
RUNS = {'photo': 'bulk1dec-s0', 'd3': 'bulk1d3dec-s0', 'sheet': 'herb-d-cat-mlp-cal', 'gate': 'gate1dec-s0',
        'photoraw': 'bulk1-s0', 'sheetraw': 'herb-d-cat-mlp-cal-raw'}
ALIAS = {'plant_height': 'height', 'lifespan': 'life_span', 'life_form': 'habit', 'growth_form': 'habit'}
norm = lambda s: re.sub(r'[\s\-]+', '_', s.strip().lower())
csv.field_size_limit(10**9)

# references
ref_cat, ref_num = [], []
def op(f): return gzip.open(f, 'rt') if f.endswith('.gz') else open(f)
for name, f in [('indep', 'agreed-indep.tsv'), ('austraits', 'austraits.tsv.gz'), ('gift', 'gift.tsv.gz'), ('try', 'try7.tsv.gz'),
                ('westafrica', 'west-africa.tsv')]:
    for r in csv.DictReader(op(B + 'refs/' + f), delimiter='\t', quoting=csv.QUOTE_NONE):
        tr = ALIAS.get(norm(r['trait']), norm(r['trait']))
        if r['kind'] == 'cat':
            ref_cat.append((r['taxon'], tr, name, ';'.join(norm(v) for v in r['value'].split(';') if v.strip()), r['note']))
        elif r['kind'] == 'num' and r['note'].startswith('log10'):
            ref_num.append((r['taxon'], tr, name, float(r['value'])))
lab = {}
for r in csv.DictReader(open(R + 'labels-v6.tsv'), delimiter='\t', quoting=csv.QUOTE_NONE):
    if r['trait'].startswith('absent_'): continue
    ref_cat.append((r['taxon'], r['trait'], 'flora', ';'.join(norm(v) for v in r['allowed'].split('|') if v),
                    f"sources={r['sources']};rare={r['rare']};rel={r['reliability']}"))
for r in csv.DictReader(open(R + 'measure-labels-v4.tsv'), delimiter='\t'):
    ref_num.append((r['taxon'], r['trait'], 'flora', float(r['log10_m'])))
    
cat = pd.DataFrame(ref_cat, columns=['taxon', 'trait', 'set', 'ref', 'note'])
num = pd.DataFrame(ref_num, columns=['taxon', 'trait', 'set', 'ref'])
want = set(zip(cat.taxon, cat.trait)) | set(zip(num.taxon, num.trait))
print('reference rows', len(cat), len(num), 'pairs', len(want), flush=True)

for m, run in RUNS.items():
    pc, pn = {}, {}
    with gzip.open(B + 'runs/' + run + '/species-pred.tsv.gz', 'rt') as fh:
        fh.readline()
        for line in fh:
            t, tr, n, v = line.rstrip('\n').split('\t', 3)
            if (t, tr) not in want: continue
            if '=' in v: pc[t, tr] = (int(float(n)), v)
            else: pn[t, tr] = (int(float(n)), float(v))
    print(m, run, len(pc), len(pn), flush=True)
    k = list(zip(cat.taxon, cat.trait))
    cat[m + '_n'] = [pc[x][0] if x in pc else -1 for x in k]
    vals = [pc[x][1] if x in pc else None for x in k]
    top, conf, hit, pref = [], [], [], []
    for v, ref in zip(vals, cat.ref):
        if v is None:
            top.append(None); conf.append(np.nan); hit.append(np.nan); pref.append(np.nan); continue
        d = {}
        for kv in v.split(';'):
            a, _, b = kv.rpartition('='); d[norm(a)] = float(b)
        t = max(d, key=d.get); rs = ref.split(';')
        top.append(t); conf.append(d[t]); hit.append(float(t in rs)); pref.append(sum(d.get(c, 0) for c in rs))
    cat[m + '_top'] = top; cat[m + '_conf'] = conf; cat[m + '_hit'] = hit; cat[m + '_pref'] = pref
    if m in ('photo', 'sheet', 'd3'): cat[m + '_vals'] = vals
    k = list(zip(num.taxon, num.trait))
    num[m] = [pn[x][1] if x in pn else np.nan for x in k]
    num[m + '_n'] = [pn[x][0] if x in pn else -1 for x in k]
cat = cat[cat.photo_top.notna() | cat.sheet_top.notna()]
num = num[num.photo.notna() | num.sheet.notna()]
cat.to_parquet('data/cat.parquet'); num.to_parquet('data/num.parquet')
print(cat.groupby('set').size(), num.groupby('set').size())
