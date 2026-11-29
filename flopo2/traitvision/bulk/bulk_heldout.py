"""iNaturalist bulk run: trait values per species from the genus-fold heads, on the photographs that show the organ.

    python bulk_heldout.py BASE HEADS LABELS TAXA OUT.tsv [BATCH ...]
      BASE = flopo-inat, HEADS = folder with fold-heads.safetensors, fold-config.json, flowering.safetensors,
      LABELS = labels-v5.tsv, TAXA = iNaturalist taxa.csv.gz (for the flowering-plant flag)

Every photograph is scored by the head trained without its genus, so a species the floras describe is a held-out test.
Flower traits use only photographs the flowering head scores >= 0.5, fruit traits those scored fruiting >= 0.5, the
other traits all photographs. Writes per species and trait: photos (all), photos_used, top value and its mean probability
over the used photographs, top_all (from all photographs), the flora values, angiosperm (0/1), genus_in_floras (0/1).
"""
import collections, csv, gzip, hashlib, json, sys
from pathlib import Path
import numpy as np
import torch
from safetensors.torch import load_file

base, heads, labels, taxa_csv, outp = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
batches = sys.argv[6:] or [f'batch-{i:04d}' for i in range(9)]
torch.set_num_threads(32)
FLOWER = {'flower_colour', 'corolla_shape', 'flower_position', 'inflorescence'}
FRUIT = {'fruit_colour', 'fruit_shape', 'fruit_type'}


def fold(genus):
    genus = 'Lysimachia' if genus == 'Anagallis' else genus
    return int(hashlib.md5(genus.encode()).hexdigest(), 16) % 5


def head(sd, n_out):
    net = torch.nn.Sequential(torch.nn.Linear(768, 1024), torch.nn.GELU(), torch.nn.Dropout(0.2), torch.nn.Linear(1024, n_out))
    net.load_state_dict(sd); return net.eval()


cfg = json.loads((heads / 'fold-config.json').read_text())
st = load_file(str(heads / 'fold-heads.safetensors'))
nets = {(f, t): head({k.split('.', 2)[2]: v for k, v in st.items() if k.startswith(f'f{f}.{t}.')}, len(i['classes']))
        for t, i in cfg['traits'].items() for f in range(5)}
pheno = head(load_file(str(heads / 'flowering.safetensors')), 3)

angio = set()
with gzip.open(taxa_csv, 'rt') as f:
    for r in csv.DictReader(f, delimiter='\t'):
        if '/47125/' in '/' + r['ancestry'] + '/':
            angio.add(r['taxon_id'])
flora = collections.defaultdict(dict)
for r in csv.DictReader(open(labels), delimiter='\t'):
    flora[r['trait']][r['taxon']] = r['allowed']
genera = {t: {s.split()[0] for s in v} for t, v in flora.items()}

acc_sel = collections.defaultdict(lambda: collections.defaultdict(float))   # (trait, taxon) -> vector sums
acc_all = collections.defaultdict(lambda: collections.defaultdict(float))
n_all, n_sel, is_angio = collections.Counter(), collections.Counter(), {}
with torch.no_grad():
    for b in batches:
        meta = {int(r['photo_id']): (r['taxon'], r['species_taxon_id'])
                for r in csv.DictReader(open(base / 'manifests' / f'{b}.tsv'), delimiter='\t')}
        for s in sorted((base / 'emb' / b).glob('shard-*.npy')):
            z = torch.from_numpy(np.load(s)).float()
            ids = [int(x) for x in s.with_suffix('.ids').read_text().split()]
            tx = [meta.get(i, ('', ''))[0] for i in ids]
            for i in ids:
                t, sid = meta.get(i, ('', ''))
                is_angio[t] = sid in angio
            ph = torch.sigmoid(pheno(z)).numpy()
            fo = np.array([fold(t.split()[0]) if t else 0 for t in tx])
            sp, inv = np.unique(np.array(tx), return_inverse=True)
            for trait, info in cfg['traits'].items():
                p = np.zeros((len(ids), len(info['classes'])), np.float32)
                for f in range(5):
                    j = np.flatnonzero(fo == f)
                    if len(j):
                        p[j] = torch.softmax(nets[(f, trait)](z[j]), -1).numpy()
                sel = ph[:, 0] >= 0.5 if trait in FLOWER else ph[:, 1] >= 0.5 if trait in FRUIT else np.ones(len(ids), bool)
                a_all = np.zeros((len(sp), p.shape[1])); np.add.at(a_all, inv, p)
                a_sel = np.zeros((len(sp), p.shape[1])); np.add.at(a_sel, inv[sel], p[sel])
                c_sel = np.bincount(inv[sel], minlength=len(sp))
                for k, t in enumerate(sp):
                    acc_all[trait][t] = acc_all[trait][t] + a_all[k]; acc_sel[trait][t] = acc_sel[trait][t] + a_sel[k]
                    n_sel[(trait, t)] += int(c_sel[k])
            for t, c in zip(*np.unique(np.array(tx), return_counts=True)):
                n_all[t] += int(c)
        print(b, flush=True)

with open(outp, 'w') as f:
    f.write('taxon\ttrait\tphotos\tphotos_used\ttop\ttop_p\ttop_all\tflora_values\tangiosperm\tgenus_in_floras\n')
    for trait, info in cfg['traits'].items():
        cl = info['classes']
        for t, va in acc_all[trait].items():
            if not t:
                continue
            ns = n_sel[(trait, t)]; vs = acc_sel[trait][t]
            top, tp = (cl[int(np.argmax(vs))], float(np.max(vs)) / ns) if ns else ('', 0.0)
            f.write(f"{t}\t{trait}\t{n_all[t]}\t{ns}\t{top}\t{tp:.3f}\t{cl[int(np.argmax(va))]}\t{flora[trait].get(t, '')}\t"
                    f"{int(is_angio.get(t, False))}\t{int(t.split()[0] in genera[trait])}\n")
print('wrote', outp)
