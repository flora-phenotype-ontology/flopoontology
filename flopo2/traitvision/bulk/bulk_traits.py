"""iNaturalist bulk run, step 4: every FLOPOVision trait for every fingerprinted photograph (CPU is enough).

    python bulk_traits.py EMB_DIR OUT_DIR --heads DIR [--threads 32]

For each batch with EMB_DIR/batch-NNNN/DONE and no OUT_DIR/batch-NNNN.npz yet, applies the release heads (DIR holds
config.json and flopovision-heads.safetensors) to the stored BioCLIP 2 fingerprints. Writes OUT_DIR/batch-NNNN.npz with
photo_ids (int64) and per trait p_<trait> (float16, one column per value, order as in config.json) and c_<trait>.
The release heads were trained on all flora species; for a held-out estimate use the genus-fold heads instead.
"""
import argparse, json
from pathlib import Path
import numpy as np
import torch

ap = argparse.ArgumentParser()
ap.add_argument('emb'); ap.add_argument('out'); ap.add_argument('--heads', required=True); ap.add_argument('--threads', type=int, default=32)
a = ap.parse_args()
torch.set_num_threads(a.threads)
from safetensors.torch import load_file

cfg = json.loads((Path(a.heads) / 'config.json').read_text())
state = load_file(str(Path(a.heads) / 'flopovision-heads.safetensors'))
heads = {}
for trait, info in cfg['traits'].items():
    net = torch.nn.Sequential(torch.nn.Linear(cfg['embedding_dim'], cfg['hidden']), torch.nn.GELU(), torch.nn.Dropout(0.2),
                              torch.nn.Linear(cfg['hidden'], len(info['classes'])))
    net.load_state_dict({k[len(trait) + 1:]: v for k, v in state.items() if k.startswith(trait + '.')})
    heads[trait] = net.eval()

out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
for b in sorted(Path(a.emb).glob('batch-*')):
    target = out / f'{b.name}.npz'
    if not (b / 'DONE').exists() or target.exists():
        continue
    shards = sorted(b.glob('shard-*.npy'))
    z = np.concatenate([np.load(s) for s in shards])
    ids = np.concatenate([np.array(s.with_suffix('.ids').read_text().split(), dtype=np.int64) for s in shards])
    res = {'photo_ids': ids}
    with torch.no_grad():
        for trait, net in heads.items():
            p = np.empty((len(z), len(cfg['traits'][trait]['classes'])), np.float16)
            for i in range(0, len(z), 65536):
                p[i:i + 65536] = torch.softmax(net(torch.from_numpy(z[i:i + 65536]).float()), -1).numpy()
            res['p_' + trait] = p; res['c_' + trait] = np.array(cfg['traits'][trait]['classes'])
    tmp = out / f'{b.name}.tmp.npz'
    np.savez(tmp, **res); tmp.rename(target)
    print(b.name, len(ids), 'photographs', flush=True)
