"""Combine two benchmark runs per species and trait: sheets and photographs as two sources of evidence.

    combine_runs.py RUN_A RUN_B OUT_RUN [--w 0.5] [--union]

Categorical traits: normalised product p_A^(1-w) * p_B^w over the values both runs know (a value missing in one run
gets 1e-3 there).  Sizes and counts: (1-w) a + w b.  Rows present in one run only are kept as they are with --union,
else dropped (the comparison is then on the species both runs cover).
"""
import argparse, gzip, os


def read(path):
    d = {}
    with gzip.open(os.path.join(path, 'species-pred.tsv.gz'), 'rt') as f:
        next(f)
        for line in f:
            t, tr, n, v = line.rstrip('\n').split('\t')
            d[(t, tr)] = (n, v)
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('a'); ap.add_argument('b'); ap.add_argument('out'); ap.add_argument('--w', type=float, default=0.5); ap.add_argument('--union', action='store_true')
    a = ap.parse_args()
    A, B = read(a.a), read(a.b)
    os.makedirs(a.out, exist_ok=True)
    n = 0
    with gzip.open(os.path.join(a.out, 'species-pred.tsv.gz'), 'wt', compresslevel=3) as o:
        o.write('taxon\ttrait\tphotographs\tvalues\n')
        for k in sorted(set(A) | set(B)):
            if k not in A or k not in B:
                if a.union:
                    x = A.get(k) or B.get(k); o.write(f'{k[0]}\t{k[1]}\t{x[0]}\t{x[1]}\n')
                continue
            (na, va), (nb, vb) = A[k], B[k]
            if '=' in va and '=' in vb:
                pa = {x.split('=')[0]: float(x.split('=')[1]) for x in va.split(';')}
                pb = {x.split('=')[0]: float(x.split('=')[1]) for x in vb.split(';')}
                p = {c: max(pa.get(c, 0), 1e-3) ** (1 - a.w) * max(pb.get(c, 0), 1e-3) ** a.w for c in set(pa) | set(pb)}
                s = sum(p.values())
                v = ';'.join(f'{c}={p[c] / s:.3f}' for c in sorted(p))
            elif '=' not in va and '=' not in vb:
                v = f'{(1 - a.w) * float(va) + a.w * float(vb):.4f}'
            else:
                continue
            o.write(f'{k[0]}\t{k[1]}\t{int(float(na)) + int(float(nb))}\t{v}\n'); n += 1
    open(os.path.join(a.out, 'split.txt'), 'w').write('genus\n')
    print('combined rows', n)


if __name__ == '__main__':
    main()
