"""iNaturalist bulk run, step 5: one row per species and trait from the per-photo trait values of the chosen batches.

    python bulk_species_summary.py BASE LABELS OUT.tsv [BATCH ...]     # BASE = flopo-inat; LABELS = labels-v5.tsv

Per species: photographs, the mean probability of every value (photographs of one species averaged), the top value and
its mean probability, and whether the floras give a value for this species (flora_values; empty if none) or for its genus.
Species the floras describe were seen by the release heads; the others are new trait values.
"""
import collections, csv, sys
from pathlib import Path
import numpy as np

base, labels, outp = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
batches = sys.argv[4:] or [f'batch-{i:04d}' for i in range(9)]

flora = collections.defaultdict(dict)
for r in csv.DictReader(open(labels), delimiter='\t'):
    flora[r['trait']][r['taxon']] = r['allowed']
genera = {t: {s.split()[0] for s in v} for t, v in flora.items()}

sums, counts, names = {}, collections.Counter(), {}
for b in batches:
    meta = {}
    for r in csv.DictReader(open(base / 'manifests' / f'{b}.tsv'), delimiter='\t'):
        meta[int(r['photo_id'])] = r['taxon']
    z = np.load(base / 'traits' / f'{b}.npz')
    sp = np.array([meta.get(int(i), '') for i in z['photo_ids']])
    uniq, inv = np.unique(sp, return_inverse=True)
    for k in z.files:
        if not k.startswith('p_'):
            continue
        trait = k[2:]; names[trait] = list(z['c_' + trait])
        acc = np.zeros((len(uniq), z[k].shape[1])); np.add.at(acc, inv, z[k].astype(np.float32))
        d = sums.setdefault(trait, {})
        for u, row in zip(uniq, acc):
            d[u] = d.get(u, 0) + row
    for u, n in zip(*np.unique(sp, return_counts=True)):
        counts[u] += n
    print(b, len(sp), flush=True)

with open(outp, 'w') as f:
    f.write('taxon\ttrait\tphotos\ttop\ttop_p\tflora_values\tgenus_in_floras\tmean_p\n')
    for trait, d in sorted(sums.items()):
        for t, row in sorted(d.items()):
            if not t:
                continue
            p = row / counts[t]; j = int(p.argmax())
            f.write(f"{t}\t{trait}\t{counts[t]}\t{names[trait][j]}\t{p[j]:.3f}\t{flora[trait].get(t, '')}\t"
                    f"{int(t.split()[0] in genera[trait])}\t{'|'.join(f'{x:.3f}' for x in p)}\n")
print('wrote', outp)
