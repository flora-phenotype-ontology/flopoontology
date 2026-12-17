"""One aligned array of organ-visibility features per photograph, for ``baseline_v2.py --pool vis`` and ``--sizes hetero``.

Columns (float16, all in 0..1):
  pv:<model>:<label>      every label of every model in sota-out/phenovision/scores.npz (PhenoVision flower/fruit, PhenoVisionL leaf phenology)
  pn:<organ>              Pl@ntNet-style organ probabilities of sota-out/plantnet-organ/organ-probs.npz (BioCLIP 2 head, plantnet_organ.py)
  dino:<organ>:score      Grounding DINO: highest box score of the organ on the photograph (0 without a box)
  dino:<organ>:area       fraction of the photograph covered by that highest-scoring box (0 without a box)
Rows follow the order of ``train.load_embeddings(DATA/emb)`` (organ-vis-v1.npy) and of ``DATA/emb-field``
(organ-vis-v1-field.npy), i.e. the sorted ``emb-*.npy`` files and the ids in the matching ``.ids`` files. The ids of every row are
written next to them (``*.ids.npy``) and ``baseline_v2.py`` asserts that they equal the ids it loads. A photograph that a score
file does not cover gets the column mean (counts are printed). A photograph without a box of an organ gets 0 for that organ (the detector may not have run on it: not distinguishable).

    python organ_vis.py DATA            (CPU only, a few minutes; run it as a Slurm job)
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

MIN_BOXES = 10000                                       # detector organs with fewer boxes in all are left out


def emb_ids(folder):
    """The ids of train.load_embeddings(folder), without loading the embeddings; row counts are checked against the arrays."""
    ids = []
    for f in sorted(Path(folder).glob('emb-*.npy')):
        part = [int(x) for x in f.with_suffix('.ids').read_text().split()]
        rows = np.load(f, mmap_mode='r').shape[0]
        assert rows == len(part), (f, rows, len(part))
        ids += part
    return np.array(ids, np.int64)


def align(src, tgt):
    """For every id of tgt the position in src (-1 where absent)."""
    order = np.argsort(src, kind='stable')
    s = src[order]
    pos = np.searchsorted(s, tgt)
    pos = np.minimum(pos, len(s) - 1)
    ok = s[pos] == tgt
    return np.where(ok, order[pos], -1)


def main(data):
    D = Path(data)
    sid, fid = emb_ids(D / 'emb'), emb_ids(D / 'emb-field')
    print('embedding rows', len(sid), 'field rows', len(fid), 'distinct', len(set(sid.tolist())), len(set(fid.tolist())), flush=True)
    both = np.concatenate([sid, fid])
    cols, feats = [], []                                 # feats: (len(both),) float32 arrays, NaN where not covered

    def add(name, ids, values):
        idx = align(ids, both)
        v = np.where(idx >= 0, values[np.maximum(idx, 0)], np.nan).astype(np.float32)
        print(f'{name:40s} covered {np.isfinite(v).mean():.4f}', flush=True)
        cols.append(name); feats.append(v)

    z = np.load(D / 'sota-out' / 'phenovision' / 'scores.npz')
    for key in sorted(k for k in z.files if k.endswith('_prob')):
        model = key[:-5]
        labels = [str(s) for s in z[model + '_labels']]
        p = z[key]
        for k, lab in enumerate(labels):
            add(f'pv:{model}:{lab}', z['ids'].astype(np.int64), p[:, k])
    z = np.load(D / 'sota-out' / 'plantnet-organ' / 'organ-probs.npz')
    for k, organ in enumerate(z['organs']):
        add(f'pn:{organ}', z['ids'].astype(np.int64), z['prob'][:, k].astype(np.float32))

    # detector boxes: crops-v3 (training photographs) and crops-field (observers' photographs); duplicates by crop_id removed
    files = sorted((D / 'crops-v3').glob('boxes-*.tsv')) + [D / 'crops-field' / 'boxes-0.tsv', D / 'crops-field' / 'boxes-rest.tsv']
    cid, pid, org, sc, ar = [], [], [], [], []
    for f in files:
        n0 = len(cid)
        for r in csv.DictReader(open(f), delimiter='\t'):
            cid.append(int(r['crop_id'])); pid.append(int(r['photo_id'])); org.append(r['organ']); sc.append(float(r['score']))
            ar.append(max(float(r['x1']) - float(r['x0']), 0) * max(float(r['y1']) - float(r['y0']), 0))
        print('boxes', f.name, len(cid) - n0, flush=True)
    cid, pid, sc, ar = np.array(cid, np.int64), np.array(pid, np.int64), np.array(sc, np.float32), np.array(ar, np.float32)
    org = np.array(org)
    _, keep = np.unique(cid, return_index=True)
    print('boxes in all', len(cid), 'distinct crop ids', len(keep), flush=True)
    cid, pid, sc, ar, org = cid[keep], pid[keep], sc[keep], ar[keep], org[keep]
    print('photographs with a box of any organ', len(np.unique(pid)), flush=True)
    names, counts = np.unique(org, return_counts=True)
    print('organs', dict(zip(names.tolist(), counts.tolist())), flush=True)
    for o in names[counts >= MIN_BOXES]:
        m = org == o
        p_, s_, a_ = pid[m], sc[m], ar[m]
        order = np.lexsort((s_, p_))                     # by photograph, then score: the last of a photograph is its best box
        p_, s_, a_ = p_[order], s_[order], a_[order]
        last = np.r_[p_[1:] != p_[:-1], True]
        p_, s_, a_ = p_[last], s_[last], a_[last]
        for what, val in (('score', s_), ('area', a_)):
            idx = align(p_, both)
            v = np.where(idx >= 0, val[np.maximum(idx, 0)], 0.0).astype(np.float32)
            print(f'dino:{o}:{what:5s} photographs with a box {float((idx >= 0).mean()):.4f}', flush=True)
            cols.append(f'dino:{o}:{what}'); feats.append(v)
    X = np.stack(feats, 1)
    mean = np.nanmean(X, 0)
    miss = np.isnan(X)
    print('filled with the column mean:', {c: int(m) for c, m in zip(cols, miss.sum(0)) if m}, flush=True)
    X = np.where(miss, mean[None], X).astype(np.float16)
    assert np.isfinite(X).all()
    ns = len(sid)
    np.save(D / 'organ-vis-v1.npy', X[:ns]); np.save(D / 'organ-vis-v1.ids.npy', sid)
    np.save(D / 'organ-vis-v1-field.npy', X[ns:]); np.save(D / 'organ-vis-v1-field.ids.npy', fid)
    (D / 'organ-vis-v1.cols.json').write_text(json.dumps({'columns': cols, 'filled_mean': dict(zip(cols, mean.astype(float).tolist()))}, indent=1) + '\n')
    print('written', X[:ns].shape, X[ns:].shape, 'columns', len(cols), flush=True)
    print('column means', {c: round(float(m), 3) for c, m in zip(cols, mean)}, flush=True)


if __name__ == '__main__':
    main(sys.argv[1])
