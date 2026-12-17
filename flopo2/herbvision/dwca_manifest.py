"""Sheet manifest from the registered GBIF download (Darwin Core archive, doi:10.15468/dl.wxp2vn).

    dwca_manifest.py ZIP FLORA_KEYS.tsv OUTDIR [--per-species 30] [--per-institution 10]

Pass 1 streams occurrence.txt: writes records.tsv.gz (all records, a few columns) and picks the pilot sheets: for every flora
species (FLORA_KEYS: taxon <tab> GBIF speciesKey) up to --per-species records, at most --per-institution from one herbarium,
herbaria taken in turn, one record per gathering (same collector number and date), order by a hash of the record id.
Pass 2 streams multimedia.txt: writes media.tsv.gz (all still images) and pilot.tsv with the first image of each picked record.
"""
import argparse, collections, csv, gzip, hashlib, io, subprocess, sys
csv.field_size_limit(1 << 30)
KEEP = ['gbifID', 'speciesKey', 'species', 'genus', 'family', 'institutionCode', 'datasetKey', 'license', 'year', 'countryCode',
        'recordNumber', 'eventDate', 'catalogNumber']


def stream(zipf, member):
    p = subprocess.Popen(['unzip', '-p', zipf, member], stdout=subprocess.PIPE, bufsize=1 << 24)
    return io.TextIOWrapper(p.stdout, encoding='utf-8', errors='replace', newline='')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('zip'); ap.add_argument('flora'); ap.add_argument('out')
    ap.add_argument('--per-species', type=int, default=30); ap.add_argument('--per-institution', type=int, default=10)
    a = ap.parse_args()
    flora = {}
    for l in open(a.flora):
        t, k = l.rstrip('\n').split('\t'); flora[k] = t
    cand = collections.defaultdict(lambda: collections.defaultdict(list))      # speciesKey -> institution -> [(hash, row)]
    fh = stream(a.zip, 'occurrence.txt')
    head = fh.readline().rstrip('\n').split('\t'); ix = [head.index(c) for c in KEEP]
    n = 0
    with gzip.open(f'{a.out}/records.tsv.gz', 'wt', compresslevel=4) as o:
        o.write('\t'.join(KEEP) + '\n')
        for line in fh:
            r = line.rstrip('\n').split('\t')
            if len(r) != len(head):
                continue
            v = [r[i] for i in ix]
            o.write('\t'.join(v) + '\n')
            n += 1
            if n % 5000000 == 0:
                print('occurrence', n, flush=True)
            if v[1] in flora:
                inst = v[5] or v[6]
                L = cand[v[1]][inst]
                h = hashlib.md5(v[0].encode()).hexdigest()
                L.append((h, v))
                if len(L) > 4 * a.per_institution:                       # keep the lowest hashes only
                    L.sort(key=lambda x: x[0]); del L[2 * a.per_institution:]
    print('records', n, 'flora species with records', len(cand), flush=True)
    picked = {}
    for k, by in cand.items():
        for L in by.values():
            L.sort(key=lambda x: x[0])
        seen, m, took = set(), 0, collections.Counter()
        for turn in range(2 * a.per_institution):
            for inst in sorted(by, key=lambda i: -len(by[i])):
                if m >= a.per_species or turn >= len(by[inst]) or took[inst] >= a.per_institution:
                    continue
                v = by[inst][turn][1]
                e = (v[10], v[11])
                if v[10] and v[11] and e in seen:                        # another sheet of the same gathering
                    continue
                seen.add(e); picked[v[0]] = v; m += 1; took[inst] += 1
    print('picked', len(picked), flush=True)
    fh = stream(a.zip, 'multimedia.txt')
    head = fh.readline().rstrip('\n').split('\t'); gi, ti, fi, ii, li = (head.index(c) for c in ('gbifID', 'type', 'format', 'identifier', 'license'))
    url, n = {}, 0
    with gzip.open(f'{a.out}/media.tsv.gz', 'wt', compresslevel=4) as o:
        o.write('gbifID\tformat\tidentifier\tlicense\n')
        for line in fh:
            r = line.rstrip('\n').split('\t')
            if len(r) != len(head) or r[ti] != 'StillImage' or not r[ii]:
                continue
            o.write(f'{r[gi]}\t{r[fi]}\t{r[ii]}\t{r[li]}\n')
            n += 1
            if n % 5000000 == 0:
                print('media', n, flush=True)
            if r[gi] in picked and r[gi] not in url:
                url[r[gi]] = (r[fi], r[ii])
    with open(f'{a.out}/pilot.tsv', 'w') as o:
        o.write('taxon\t' + '\t'.join(KEEP) + '\tformat\turl\n')
        for g, v in picked.items():
            if g in url:
                o.write(flora[v[1]] + '\t' + '\t'.join(v) + '\t' + '\t'.join(url[g]) + '\n')
    print('pilot sheets with image', len(url), flush=True)


if __name__ == '__main__':
    main()
