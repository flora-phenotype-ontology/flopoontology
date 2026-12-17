"""Phase 4 (scale): the training set pilot-v2 = pilot-v1 + photographs of further flora-described species from the IBEX bulk run.

Four commands; the first runs on the workstation (WCVP), the others on IBEX or ORIX as Slurm jobs (standalone, numpy only).

    names  TV_DIR SPECIES_TSV OUT_MAP      labels-v6 species that occur in the bulk manifests, matched as names.py does (WCVP accepted
                                           binomial); OUT_MAP columns: species_taxon_id, inat_name, taxon, new (1 = not a pilot-v1 species),
                                           obs. TV_DIR = local-corpora/trait-vision (labels-v6.tsv, inat-photos-v3-all.tsv, inat-taxa.csv.gz).
    pick   BASE MAP OUT_DIR [--cap 60]     IBEX: the photographs of the new species from BASE/manifests (BASE = flopo-inat). Per species whole
                                           observations in the order of a hash of the observation, added while the cap holds. Writes
                                           OUT_DIR/inat-photos-v4-new.tsv (columns of inat-photos-v3-all.tsv, taxon = accepted name) and
                                           OUT_DIR/pick.log.
    embed  BASE OUT_DIR                    IBEX: emb-new4.npy (float16, as the pilot-v1 files) + emb-new4.ids of the picked photographs, read from
                                           BASE/emb/batch-*/shard-*; also the equivalence check against pilot-v1 (OUT_DIR/equivalence.json) when
                                           OUT_DIR/pilot-sample.npz exists (ids, emb of photographs that pilot-v1 has too).
                                           and OUT_DIR/vis-new4.npy (21 columns of organ-vis-v1, NaN where not available) + vis-new4.mask.json
                                           from the phenology head output of the bulk run (traits/batch-*.npz, if it has them).
    merge  PILOT_V1 OUT_DIR PILOT_V2       ORIX (CPU): builds PILOT_V2: inat-photos-v4-all.tsv (all v3 rows first, then the new rows), emb/ with the
                                           pilot-v1 emb-*.npy and the new emb-new4 (symlinks), organ-vis-v1.npy with the new rows appended (column
                                           means fill what is missing), organ-vis-v1.mask.npy (uint8, one row per photo, 1 = real value), and
                                           symlinks of every other pilot-v1 entry.
"""
import argparse, collections, csv, gzip, hashlib, json, sys
from pathlib import Path

HEAD = 'photo_id\textension\tlicense\twidth\theight\tposition\tobservation_uuid\tobserver_id\tobserved_on\tlatitude\tlongitude\tinat_taxon_id\ttaxon'


def cmd_names(a):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from flopo2.taxon.wcvp import Wcvp
    from flopo2.traitvision.names import binomial
    tv = Path(a.tv)
    wanted = {r['taxon'] for r in csv.DictReader(open(tv / 'labels-v6.tsv'), delimiter='\t')}
    pilot = {r['taxon'] for r in csv.DictReader(open(tv / 'inat-photos-v3-all.tsv'), delimiter='\t')}
    fam, fam_name = {}, {}
    with gzip.open(tv / 'inat-taxa.csv.gz', 'rt') as fh:
        rows = list(csv.DictReader(fh, delimiter='\t', quoting=csv.QUOTE_NONE))
    for r in rows:
        if r['rank'] == 'family':
            fam_name[r['taxon_id']] = r['name']
    for r in rows:
        fam[r['taxon_id']] = next((fam_name[x] for x in r['ancestry'].split('/') if x in fam_name), '')
    del rows
    w = Wcvp()
    out, nsp, n_exact = [], 0, 0
    for r in csv.DictReader(open(a.species), delimiter='\t'):
        nsp += 1
        name, f = r['name'], fam.get(r['inat_taxon_id'], '')
        species = ' '.join(name.split()[:2])
        target = species if species in wanted else binomial(w, name, f)[0]
        if target not in wanted:
            target = binomial(w, species, f)[0]
        if target in wanted:
            out.append((r['inat_taxon_id'], name, target, int(target not in pilot), r['observations']))
            n_exact += target == species
    with open(a.out, 'w') as f:
        f.write('species_taxon_id\tinat_name\ttaxon\tnew\tobs\n')
        for o in out:
            f.write('\t'.join(map(str, o)) + '\n')
    print(f'bulk species {nsp}; matched to labels-v6 taxa {len(out)} ({n_exact} by the same name); '
          f'distinct labels-v6 taxa {len({o[2] for o in out})} of {len(wanted)}; new (not pilot-v1) {sum(o[3] for o in out)} iNat species, '
          f'{len({o[2] for o in out if o[3]})} taxa; pilot taxa in v3-all {len(pilot)}')


def cmd_pick(a):
    base = Path(a.base)
    m = {r['species_taxon_id']: r['taxon'] for r in csv.DictReader(open(a.map), delimiter='\t') if r['new'] == '1'}
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    by_obs = collections.defaultdict(lambda: collections.defaultdict(list))     # taxon -> observation -> rows
    seen = collections.Counter()
    for p in sorted((base / 'manifests').glob('batch-*.tsv')):
        with open(p) as f:
            f.readline()
            for line in f:
                c = line.rstrip('\n').split('\t')
                t = m.get(c[12])
                if t is None:
                    continue
                by_obs[t][c[6]].append(c[:12] + [t]); seen[t] += 1
        print(p.name, len(by_obs), sum(seen.values()), flush=True)
    n = 0
    with open(out / 'inat-photos-v4-new.tsv', 'w') as f:
        for t in sorted(by_obs):
            used = 0
            for ob in sorted(by_obs[t], key=lambda o: hashlib.md5(o.encode()).hexdigest()):
                rows = by_obs[t][ob]
                if used + len(rows) > a.cap:
                    continue
                for c in sorted(rows, key=lambda r: int(r[5])):
                    f.write('\t'.join(c) + '\n'); n += 1
                used += len(rows)
                if used == a.cap:
                    break
    (out / 'pick.log').write_text(f'species {len(by_obs)} photos available {sum(seen.values())} picked {n}\n')
    print('species', len(by_obs), 'photos available', sum(seen.values()), 'picked', n)


def cmd_embed(a):
    import numpy as np
    base, out = Path(a.base), Path(a.out)
    rows = [l.split('\t') for l in open(out / 'inat-photos-v4-new.tsv').read().splitlines()]
    want = {int(r[0]) for r in rows}
    embs, ids = [], []
    for s in sorted((base / 'emb').glob('batch-*/shard-*.ids')):
        sid = [int(x) for x in s.read_text().split()]
        hit = [k for k, i in enumerate(sid) if i in want]
        if hit:
            e = np.load(s.with_suffix('.npy'), mmap_mode='r')
            embs.append(np.asarray(e[hit])); ids += [sid[k] for k in hit]
    E = np.concatenate(embs).astype(np.float16)
    order = {int(r[0]): k for k, r in enumerate(rows)}                     # rows of the table first
    perm = np.argsort([order[i] for i in ids], kind='stable')
    E, ids = E[perm], [ids[k] for k in perm]
    # one row per photo id of the table; photographs without an embedding are dropped from the table
    have = set(ids)
    kept = [r for r in rows if int(r[0]) in have]
    seen = set(); keep_idx = []
    for k, i in enumerate(ids):
        if i not in seen:
            seen.add(i); keep_idx.append(k)
    E, ids = E[keep_idx], [ids[k] for k in keep_idx]
    np.save(out / 'emb-new4.npy', E)
    (out / 'emb-new4.ids').write_text('\n'.join(map(str, ids)) + '\n')
    with open(out / 'inat-photos-v4-new.tsv', 'w') as f:
        for r in kept:
            f.write('\t'.join(r) + '\n')
    print(f'photos in the table {len(rows)}; embedded {len(ids)}; table rows kept {len(kept)}', flush=True)
    # visibility: the bulk run stored the phenology head's scores (flowering, fruiting, budding) per photograph in BASE/pfold
    ids_a = np.array(ids, np.int64)
    pos = {int(i): k for k, i in enumerate(ids_a)}
    pheno = np.full((len(ids_a), 3), np.nan, np.float32)
    sample = {int(i) for i in (out / 'pilot-sample-ids.txt').read_text().split()} if (out / 'pilot-sample-ids.txt').exists() else set()
    spheno = {}
    for p in sorted((base / 'pfold').glob('batch-*.npz')):
        z = np.load(p)
        pi = z['photo_ids']
        hit = [k for k, i in enumerate(pi) if int(i) in pos or int(i) in sample]
        if hit:
            ph = z['pheno'][hit].astype(np.float32)
            for k, row in zip(hit, ph):
                if int(pi[k]) in pos:
                    pheno[pos[int(pi[k])]] = row
                if int(pi[k]) in sample:
                    spheno[int(pi[k])] = row
    cols = json.loads((out / 'organ-vis-cols.json').read_text())['columns']
    V = np.full((len(ids_a), len(cols)), np.nan, np.float32)
    V[:, cols.index('pv:phenovision:flower')] = pheno[:, 0]
    V[:, cols.index('pv:phenovision:fruit')] = pheno[:, 1]
    np.save(out / 'vis-new4.npy', V)
    np.save(out / 'vis-new4.ids.npy', ids_a)
    print('photos with a phenology score', int(np.isfinite(pheno[:, 0]).sum()), 'of', len(ids_a))
    if spheno:
        np.savez(out / 'pilot-sample-pheno.npz', ids=np.array(list(spheno), np.int64), pheno=np.array(list(spheno.values()), np.float32))


def cmd_equiv(a):
    """IBEX: cosine between the bulk embedding and the pilot-v1 embedding of the same photographs (OUT_DIR/pilot-sample.npz)."""
    import numpy as np
    base, out = Path(a.base), Path(a.out)
    ps = out / 'pilot-sample.npz'
    if True:
        z = np.load(ps)
        want = {int(i): k for k, i in enumerate(z['ids'])}
        got = {}
        for s in sorted((base / 'emb').glob('batch-000[0-8]/shard-*.ids')):
            sid = [int(x) for x in s.read_text().split()]
            hit = [k for k, i in enumerate(sid) if i in want and i not in got]
            if hit:
                e = np.load(s.with_suffix('.npy'), mmap_mode='r')
                for k in hit:
                    got[sid[k]] = np.asarray(e[k]).astype(np.float32)
        if got:
            cs = np.array([float(got[i] @ z['emb'][want[i]].astype(np.float32)) for i in got])
            rep = {'compared': len(got), 'cosine_min': float(cs.min()), 'cosine_median': float(np.median(cs)), 'cosine_mean': float(cs.mean()),
                   'cosine_lt_0.99': int((cs < 0.99).sum())}
        else:
            rep = {'compared': 0}
        (out / 'equivalence.json').write_text(json.dumps(rep, indent=1))
        print(rep)

def cmd_sample(a):
    """ORIX: the pilot-v1 embeddings of the photographs listed in IDS_FILE -> OUT.npz (ids, emb), for the equivalence check."""
    import numpy as np
    want = {int(x) for x in Path(a.ids).read_text().split()}
    ids, embs = [], []
    for f in sorted(Path(a.v1, 'emb').glob('emb-*.npy')):
        sid = [int(x) for x in f.with_suffix('.ids').read_text().split()]
        hit = [k for k, i in enumerate(sid) if i in want]
        if hit:
            e = np.load(f, mmap_mode='r'); embs.append(np.asarray(e[hit])); ids += [sid[k] for k in hit]
    np.savez(a.out, ids=np.array(ids, np.int64), emb=np.concatenate(embs))
    print('sample', len(ids), 'of', len(want))


def cmd_merge(a):
    import os, shutil
    import numpy as np
    v1, new, v2 = Path(a.v1), Path(a.new), Path(a.v2)
    v2.mkdir(parents=True, exist_ok=True)
    mine = {'emb', 'inat-photos-v4-all.tsv', 'inat-photos-v3-all.tsv', 'organ-vis-v1.npy', 'organ-vis-v1.ids.npy', 'organ-vis-v1.mask.npy',
            'organ-vis-v1.cols.json'}
    for p in sorted(v1.iterdir()):
        if p.name in mine or p.resolve() == v2.resolve() or (v2 / p.name).is_symlink() or (v2 / p.name).exists():
            continue
        os.symlink(p, v2 / p.name)
    # photo table: all v3 rows first, then the new ones (not already in v1; one row per photo id)
    old_ids = set()
    n1 = 0
    with open(v1 / 'inat-photos-v3-all.tsv') as f, open(v2 / 'inat-photos-v4-all.tsv', 'w') as o:
        for line in f:
            o.write(line); n1 += 1
            old_ids.add(line.split('\t', 1)[0])
        seen, n2 = set(), 0
        for line in open(new / 'inat-photos-v4-new.tsv'):
            i = line.split('\t', 1)[0]
            if i in old_ids or i in seen:
                continue
            seen.add(i); o.write(line); n2 += 1
    for name in ('inat-photos-v3-all.tsv',):
        if (v2 / name).is_symlink() or (v2 / name).exists():
            (v2 / name).unlink()
        os.symlink('inat-photos-v4-all.tsv', v2 / name)                 # baseline_v2.py reads this name
    print('photo table: v1 rows', n1 - 1, 'new rows', n2)
    # embeddings: pilot-v1 files by symlink, the new file moved in (train.load_embeddings reads every emb-*.npy of the folder)
    (v2 / 'emb').mkdir(exist_ok=True)
    for p in sorted((v1 / 'emb').iterdir()):
        if not (v2 / 'emb' / p.name).is_symlink():
            os.symlink(p, v2 / 'emb' / p.name)
    for ext in ('.npy', '.ids'):
        t = v2 / 'emb' / ('emb-new4' + ext)
        if not t.exists():
            shutil.move(str(new / ('emb-new4' + ext)), t)
    # visibility features in the row order of train.load_embeddings(v2/emb)
    def emb_ids(folder):
        out = []
        for f in sorted(Path(folder).glob('emb-*.npy')):
            part = [int(x) for x in f.with_suffix('.ids').read_text().split()]
            assert np.load(f, mmap_mode='r').shape[0] == len(part), f
            out += part
        return np.array(out, np.int64)
    ids = emb_ids(v2 / 'emb')
    cols = json.loads((v1 / 'organ-vis-v1.cols.json').read_text())
    mean = np.array([cols['filled_mean'][c] for c in cols['columns']], np.float32)
    u1, i1 = np.load(v1 / 'organ-vis-v1.npy'), np.load(v1 / 'organ-vis-v1.ids.npy')
    r1 = {}
    for k, i in enumerate(i1.tolist()):
        r1.setdefault(i, k)
    un, inn = np.load(new / 'vis-new4.npy'), np.load(new / 'vis-new4.ids.npy')
    rn = {i: k for k, i in enumerate(inn.tolist())}
    U = np.empty((len(ids), u1.shape[1]), np.float16)
    M = np.zeros(U.shape, np.uint8)                                      # 0 filled with the column mean, 1 as in organ-vis-v1, 2 phenology head
    use_proxy = a.proxy == 'use'
    for k, i in enumerate(ids.tolist()):
        if i in r1:
            U[k] = u1[r1[i]]; M[k] = 1
        else:
            row = un[rn[i]] if i in rn else np.full(U.shape[1], np.nan, np.float32)
            ok = np.isfinite(row) & use_proxy
            U[k] = np.where(ok, row, mean); M[k] = np.where(ok, 2, 0)
    np.save(v2 / 'organ-vis-v1.npy', U); np.save(v2 / 'organ-vis-v1.ids.npy', ids); np.save(v2 / 'organ-vis-v1.mask.npy', M)
    shutil.copy(v1 / 'organ-vis-v1.cols.json', v2 / 'organ-vis-v1.cols.json')
    new_rows = np.array([i not in r1 for i in ids.tolist()])
    print('organ-vis rows', len(ids), 'new rows', int(new_rows.sum()), 'real/proxy columns of new rows:',
          {c: int((M[new_rows][:, j] == 2).sum()) for j, c in enumerate(cols['columns']) if (M[new_rows][:, j] == 2).any()})


def cmd_check(a):
    """ORIX (CPU): the loaders of baseline_v2.fit on --data, and the genus buckets of the pilot photographs against pilot-v1."""
    import numpy as np
    sys.path.insert(0, str(a.src))
    import train as T
    import vis_pool as V
    v1, v2 = Path(a.v1), Path(a.v2)
    res = {}
    for name, D in (('v1', v1), ('v2', v2)):
        emb, ids = T.load_embeddings(D / 'emb')
        keys, _ = T.text_embeddings(D / 'emb')
        row_of = {}
        for n, i in enumerate(ids):
            row_of.setdefault(int(i), n)
        pid, taxa = [], []
        for r in csv.DictReader(open(D / 'inat-photos-v3-all.tsv'), delimiter='\t'):
            if int(r['photo_id']) in row_of:
                pid.append(int(r['photo_id'])); taxa.append(r['taxon'])
        gb = np.array([T.bucket(t.split()[0]) for t in taxa])
        femb, fids = T.load_embeddings(D / 'emb-field')
        cols, u_tr, u_fi = V.load_vis(D, ids, fids)
        x = emb[[row_of[i] for i in pid]]
        res[name] = dict(rows=len(ids), table_with_emb=len(pid), taxa=len(set(taxa)), emb_norm_mean=float(np.linalg.norm(x[:2000], axis=1).mean()),
                         vis=list(u_tr.shape), field=len(femb), pid=np.array(pid), gb=gb, x=x[:5000], taxa_list=taxa)
        print(name, {k: v for k, v in res[name].items() if k in ('rows', 'table_with_emb', 'taxa', 'emb_norm_mean', 'vis', 'field')}, flush=True)
    n1 = res['v1']['table_with_emb']
    same_pid = (res['v1']['pid'] == res['v2']['pid'][:n1]).all()
    same_gb = (res['v1']['gb'] == res['v2']['gb'][:n1]).all()
    same_x = np.allclose(res['v1']['x'], res['v2']['x'][:5000])
    new_taxa = set(res['v2']['taxa_list'][n1:]) - set(res['v1']['taxa_list'])
    overlap = set(res['v2']['taxa_list'][n1:]) & set(res['v1']['taxa_list'])
    gb_new = res['v2']['gb'][n1:]
    print('first rows identical (photo ids):', bool(same_pid), '; genus buckets of the pilot photographs unchanged:', bool(same_gb),
          '; embeddings of the first 5000 rows equal:', bool(same_x))
    print('new rows', len(gb_new), 'new taxa', len(new_taxa), 'taxa shared with v1 among new rows', len(overlap),
          'bucket counts of new rows', np.bincount(gb_new, minlength=10).tolist())
    print('v1 bucket counts', np.bincount(res['v1']['gb'], minlength=10).tolist())
    ps = v2 / 'new4-src' / 'pilot-sample-pheno.npz'
    if ps.exists():                                                      # phenology head (bulk) against PhenoVision (organ-vis-v1) on the same pilot photographs
        z = np.load(ps)
        cols, u_tr, _ = V.load_vis(v1, T.load_embeddings(v1 / 'emb')[1], T.load_embeddings(v1 / 'emb-field')[1])
        ids1 = T.load_embeddings(v1 / 'emb')[1]
        r1 = {}
        for k, i in enumerate(ids1.tolist()):
            r1.setdefault(i, k)
        sel = [k for k, i in enumerate(z['ids'].tolist()) if i in r1]
        rows = [r1[int(z['ids'][k])] for k in sel]
        for j, name in ((0, 'pv:phenovision:flower'), (1, 'pv:phenovision:fruit')):
            a_, b_ = z['pheno'][sel, j], u_tr[rows, cols.index(name)].astype(np.float32)
            print(f'proxy vs PhenoVision {name}: n {len(sel)} pearson {np.corrcoef(a_, b_)[0, 1]:.3f} mean head {a_.mean():.3f} mean PhenoVision {b_.mean():.3f}')
    ok = same_pid and same_gb and same_x and not overlap
    print('CHECK', 'OK' if ok else 'FAILED')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('names'); s.add_argument('tv'); s.add_argument('species'); s.add_argument('out')
    s = sub.add_parser('pick'); s.add_argument('base'); s.add_argument('map'); s.add_argument('out'); s.add_argument('--cap', type=int, default=60)
    s = sub.add_parser('embed'); s.add_argument('base'); s.add_argument('out')
    s = sub.add_parser('equiv'); s.add_argument('base'); s.add_argument('out')
    s = sub.add_parser('sample'); s.add_argument('v1'); s.add_argument('ids'); s.add_argument('out')
    s = sub.add_parser('merge'); s.add_argument('v1'); s.add_argument('new'); s.add_argument('v2'); s.add_argument('--proxy', choices=('use', 'mean'), default='use')
    s = sub.add_parser('check'); s.add_argument('v1'); s.add_argument('v2'); s.add_argument('--src', type=Path, required=True)
    a = p.parse_args()
    globals()['cmd_' + a.cmd](a)
