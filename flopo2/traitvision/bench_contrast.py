"""Within-genus contrasts: does a model tell apart species of one genus that the floras describe differently?

Every run of ``baseline_v2.py`` predicts a species with heads that never saw its genus. A model that only recognises the clade
answers the same for all species of a genus and scores 0.5 here; a model that reads the trait from the photographs scores higher.
The image model's knowledge of species names cannot help: the heads have no label of the genus.

* categorical trait: pairs of congeners with disjoint flora sets S_A, S_B; right when
  log P_A(S_A) - log P_A(S_B) > log P_B(S_A) - log P_B(S_B)
* size or count: pairs of congeners whose flora values differ by more than a factor of 1.5; right when the predictions are ordered the same way

A genus counts once per trait (mean over its pairs, at most 200 drawn); a trait needs 20 genera; species need 5 photographs.

    python -m flopo2.traitvision.bench_contrast RUN_DIR [RUN_DIR ...] --data local-corpora/trait-vision [--taxa FILE] [--out FILE.json]

RUN_DIR holds ``species-pred.tsv.gz`` (species_pred.py); several RUN_DIRs are seeds of one arm and are averaged.
"""
import argparse
import collections
import csv
import gzip
import itertools
import json
import math
import random
import statistics
from pathlib import Path

SIZES = ('height', 'leaf_length', 'leaf_width', 'fruit_length', 'fruit_width', 'seed_length', 'petal_length', 'flower_diameter', 'leaflet_length', 'leaflet_width')


def references(data, labels, measures):
    lab, num = collections.defaultdict(dict), collections.defaultdict(dict)
    for r in csv.DictReader(open(data / labels), delimiter='\t'):
        if not r['trait'].startswith('absent_'):
            lab[r['trait']][r['taxon']] = frozenset(r['allowed'].split('|'))
    for r in csv.DictReader(open(data / measures), delimiter='\t'):
        num[r['trait']][r['taxon']] = float(r['log10_m'])
    return lab, num


def score(run, lab, num, keep=None, min_photos=5, max_pairs=200, min_genera=20):
    """{trait: (score, genera, pairs)} of one run."""
    pc, pn = collections.defaultdict(dict), collections.defaultdict(dict)
    for r in csv.DictReader(gzip.open(Path(run) / 'species-pred.tsv.gz', 'rt'), delimiter='\t'):
        if (keep is not None and r['taxon'] not in keep) or int(r['photographs']) < min_photos:
            continue
        v = r['values']
        if '=' in v:
            pc[r['trait']][r['taxon']] = {k: float(x) for k, x in (kv.split('=') for kv in v.split(';'))}
        else:
            try:
                pn[r['trait']][r['taxon']] = float(v)
            except ValueError:
                pass
    out, rng = {}, random.Random(0)

    def per_genus(p, ref, differ, right):
        by = collections.defaultdict(list)
        for t in p:
            if t in ref:
                by[t.split()[0]].append(t)
        accs, n = [], 0
        for g in sorted(by):
            pairs = [(a, b) for a, b in itertools.combinations(sorted(by[g]), 2) if differ(ref[a], ref[b])]
            if len(pairs) > max_pairs:
                pairs = rng.sample(pairs, max_pairs)
            if pairs:
                accs.append(statistics.mean(right(a, b) for a, b in pairs)); n += len(pairs)
        return (statistics.mean(accs), len(accs), n) if len(accs) >= min_genera else None

    for trait, p in pc.items():
        ref = lab.get(trait, {})

        def right(a, b, p=p, ref=ref):
            f = lambda q: math.log(sum(q.get(v, 0) for v in ref[a]) + 1e-6) - math.log(sum(q.get(v, 0) for v in ref[b]) + 1e-6)
            da, db = f(p[a]), f(p[b])
            return 1.0 if da > db else 0.5 if da == db else 0.0
        r = per_genus(p, ref, lambda x, y: not (x & y), right)
        if r:
            out[trait] = r
    for trait, p in pn.items():
        ref = num.get(trait, {})

        def right(a, b, p=p, ref=ref):
            d = (p[a] - p[b]) * (ref[a] - ref[b])
            return 1.0 if d > 0 else 0.5 if d == 0 else 0.0
        r = per_genus(p, ref, lambda x, y: abs(x - y) > math.log10(1.5), right)
        if r:
            out[trait] = r
    return out


def summary(res):
    """Means over seeds per trait, and over traits per kind."""
    traits = sorted(set.intersection(*[set(r) for r in res]))
    per = {t: {'score': statistics.mean(r[t][0] for r in res), 'genera': res[0][t][1], 'pairs': res[0][t][2]} for t in traits}
    kind = lambda t: 'counts' if t.startswith('n_') else 'sizes' if t in SIZES else 'categorical'
    groups = collections.defaultdict(list)
    for t in traits:
        groups[kind(t)].append(per[t]['score'])
    return {'mean': {k: statistics.mean(v) for k, v in groups.items()}, 'traits': per, 'runs': len(res)}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('runs', nargs='+', type=Path)
    p.add_argument('--data', type=Path, default=Path('local-corpora/trait-vision'))
    p.add_argument('--labels', default='labels-v6.tsv')
    p.add_argument('--measures', default='measure-labels-v4.tsv')
    p.add_argument('--taxa', type=Path, help='file of taxa, one per line: only these species')
    p.add_argument('--out', type=Path)
    a = p.parse_args()
    lab, num = references(a.data, a.labels, a.measures)
    keep = set(a.taxa.read_text().split('\n')) if a.taxa else None
    s = summary([score(r, lab, num, keep) for r in a.runs])
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(s, indent=1) + '\n')
    print('within-genus contrasts', ' '.join(f'{k} {v:.3f}' for k, v in sorted(s['mean'].items())), f"({s['runs']} run(s))")


if __name__ == '__main__':
    main()
