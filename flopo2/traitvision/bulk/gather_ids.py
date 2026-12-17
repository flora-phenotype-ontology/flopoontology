"""Rows of a bulk embedding run for a list of photo ids, in the order of the list.

    gather_ids.py EMB_DIR IDS_FILE OUT_PREFIX      EMB_DIR/batch-*/shard-*.npy|.ids -> OUT_PREFIX.npy (float16) and OUT_PREFIX.ids
Ids that the run does not have get a zero row; their number is printed.

    gather_ids.py --assemble V1_EMB NEW_PREFIX ORDER_EMB OUT_DIR
One emb-0.npy/.ids in OUT_DIR with the rows in the id order of ORDER_EMB (all its emb-*.ids, sorted by file name): rows from
V1_EMB/emb-0 where it has the id, else from NEW_PREFIX. This gives an alternative embedding folder for pilot-v2 row for row.
"""
import sys
from pathlib import Path
import numpy as np


def gather(emb, idsf, out):
    want = [int(x) for x in Path(idsf).read_text().split()]
    pos = {}
    for k, i in enumerate(want):
        pos.setdefault(i, k)
    E, got = None, np.zeros(len(want), bool)
    for n, s in enumerate(sorted(Path(emb).glob('batch-*/shard-*.ids'))):
        sid = np.array(s.read_text().split(), np.int64)
        hit = [(k, pos[int(i)]) for k, i in enumerate(sid) if int(i) in pos]
        if hit:
            e = np.load(s.with_suffix('.npy'), mmap_mode='r')
            if E is None:
                E = np.zeros((len(want), e.shape[1]), np.float16)
            a, b = zip(*hit)
            E[list(b)] = e[list(a)]; got[list(b)] = True
        if n % 1000 == 0:
            print(n, int(got.sum()), flush=True)
    for k, i in enumerate(want):                       # repeated ids in the list
        if not got[k] and got[pos[i]]:
            E[k] = E[pos[i]]; got[k] = True
    np.save(out + '.npy', E); Path(out + '.ids').write_text('\n'.join(map(str, want)) + '\n')
    print('wanted', len(want), 'found', int(got.sum()), 'zero rows', int((~got).sum()), flush=True)


def assemble(v1, new, order, out):
    ids = []
    for f in sorted(Path(order).glob('emb-*.ids')):
        ids += [int(x) for x in f.read_text().split()]
    e1 = np.load(Path(v1) / 'emb-0.npy', mmap_mode='r'); i1 = [int(x) for x in (Path(v1) / 'emb-0.ids').read_text().split()]
    e2 = np.load(new + '.npy', mmap_mode='r'); i2 = [int(x) for x in Path(new + '.ids').read_text().split()]
    p1, p2 = {}, {}
    for k, i in enumerate(i1): p1.setdefault(i, k)
    for k, i in enumerate(i2): p2.setdefault(i, k)
    Path(out).mkdir(parents=True, exist_ok=True)
    E = np.lib.format.open_memmap(Path(out) / 'emb-0.npy', mode='w+', dtype=np.float16, shape=(len(ids), e1.shape[1]))
    a = np.array([p1.get(i, -1) for i in ids]); b = np.array([p2.get(i, -1) for i in ids])
    m1 = a >= 0; m2 = ~m1 & (b >= 0)
    E[m1] = e1[np.sort(a[m1])][np.argsort(np.argsort(a[m1]))]
    E[m2] = e2[np.sort(b[m2])][np.argsort(np.argsort(b[m2]))]
    E.flush()
    (Path(out) / 'emb-0.ids').write_text('\n'.join(map(str, ids)) + '\n')
    zero = int((np.abs(E[::97]).sum(1) == 0).sum())
    print('rows', len(ids), 'from v1', int(m1.sum()), 'from the bulk run', int(m2.sum()), 'missing', int((~m1 & ~m2).sum()), 'zero rows in a 1/97 sample', zero)


if __name__ == '__main__':
    if sys.argv[1] == '--assemble':
        assemble(*sys.argv[2:6])
    else:
        gather(*sys.argv[1:4])
