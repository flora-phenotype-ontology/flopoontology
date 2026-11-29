"""iNaturalist bulk run: per-photograph trait values from the genus-fold heads, and the flowering/fruiting score.

    python bulk_photo_fold.py BASE HEADS [--threads 32]

For each batch with BASE/emb/batch-NNNN/DONE and no BASE/pfold/batch-NNNN.npz, scores every photograph with the head
trained without its genus (fold = md5(genus) mod 5, Anagallis with Lysimachia; genus from the manifest's taxon) and writes
photo_ids (int64), pheno (float16: flowering, fruiting, budding) and per trait p_<trait> (float16) and c_<trait>.
HEADS holds fold-heads.safetensors, fold-config.json and flowering.safetensors (fold_heads.py).
"""
import argparse, csv, hashlib, json
from pathlib import Path
import numpy as np
import torch
from safetensors.torch import load_file

ap = argparse.ArgumentParser()
ap.add_argument('base', type=Path); ap.add_argument('heads', type=Path); ap.add_argument('--threads', type=int, default=32)
a = ap.parse_args()
torch.set_num_threads(a.threads)


def fold(genus):
    genus = 'Lysimachia' if genus == 'Anagallis' else genus
    return int(hashlib.md5(genus.encode()).hexdigest(), 16) % 5


def head(sd, n_out):
    net = torch.nn.Sequential(torch.nn.Linear(768, 1024), torch.nn.GELU(), torch.nn.Dropout(0.2), torch.nn.Linear(1024, n_out))
    net.load_state_dict(sd); return net.eval()


cfg = json.loads((a.heads / 'fold-config.json').read_text())
st = load_file(str(a.heads / 'fold-heads.safetensors'))
nets = {(f, t): head({k.split('.', 2)[2]: v for k, v in st.items() if k.startswith(f'f{f}.{t}.')}, len(i['classes']))
        for t, i in cfg['traits'].items() for f in range(5)}
pheno = head(load_file(str(a.heads / 'flowering.safetensors')), 3)
out = a.base / 'pfold'; out.mkdir(exist_ok=True)

for b in sorted((a.base / 'emb').glob('batch-*')):
    target = out / f'{b.name}.npz'
    if not (b / 'DONE').exists() or target.exists():
        continue
    genus = {int(r['photo_id']): r['taxon'].split()[0] for r in csv.DictReader(open(a.base / 'manifests' / f'{b.name}.tsv'), delimiter='\t')}
    shards = sorted(b.glob('shard-*.npy'))
    z = np.concatenate([np.load(s) for s in shards])
    ids = np.concatenate([np.array(s.with_suffix('.ids').read_text().split(), dtype=np.int64) for s in shards])
    fo = np.array([fold(genus.get(int(i), '')) for i in ids])
    res = {'photo_ids': ids, 'pheno': np.empty((len(ids), 3), np.float16)}
    for t, i in cfg['traits'].items():
        res['p_' + t] = np.empty((len(ids), len(i['classes'])), np.float16); res['c_' + t] = np.array(i['classes'])
    with torch.no_grad():
        for s in range(0, len(ids), 65536):
            x = torch.from_numpy(z[s:s + 65536]).float(); f_ = fo[s:s + 65536]
            res['pheno'][s:s + 65536] = torch.sigmoid(pheno(x)).numpy()
            for t in cfg['traits']:
                p = np.empty((len(x), len(cfg['traits'][t]['classes'])), np.float32)
                for f in range(5):
                    j = np.flatnonzero(f_ == f)
                    if len(j):
                        p[j] = torch.softmax(nets[(f, t)](x[j]), -1).numpy()
                res['p_' + t][s:s + 65536] = p
    tmp = out / f'{b.name}.tmp.npz'
    np.savez(tmp, **res); tmp.rename(target)
    print(b.name, len(ids), flush=True)
