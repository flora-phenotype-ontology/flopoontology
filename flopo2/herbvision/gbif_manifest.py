"""Pilot manifest of herbarium sheets: for every flora species with sheets, up to 300 GBIF preserved-specimen records with an
image (one search call per species, no account), and from these up to 30 sheets, at most 10 per institution, institutions
taken in turn.

    gbif_manifest.py SPECIES.tsv OUT.tsv [threads]     SPECIES.tsv: taxon <tab> speciesKey; resumes from OUT.tsv
Columns: taxon, speciesKey, gbifID, picked, institutionCode, datasetKey, license, year, country, recordedBy, recordNumber,
eventDate, image URL.
"""
import collections, json, sys, threading, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

B = ('https://api.gbif.org/v1/occurrence/search?basisOfRecord=PRESERVED_SPECIMEN&mediaType=StillImage&limit=300'
     '&license=CC0_1_0&license=CC_BY_4_0&license=CC_BY_NC_4_0&speciesKey=')
PAUSE = 0.5
LIC = {'http://creativecommons.org/publicdomain/zero/1.0/legalcode': 'CC0', 'http://creativecommons.org/licenses/by/4.0/legalcode': 'CC-BY',
       'http://creativecommons.org/licenses/by-nc/4.0/legalcode': 'CC-BY-NC'}


def get(key):
    k = 0
    while True:                                   # GBIF answers 429 when asked too fast: wait and go on, never give up
        try:
            time.sleep(PAUSE)
            with urllib.request.urlopen(urllib.request.Request(B + key, headers={'User-Agent': 'herbarium-manifest/0.1'}), timeout=120) as r:
                return json.load(r)['results']
        except Exception as e:
            k += 1
            time.sleep(min(600, 30 * k) if getattr(e, 'code', 0) == 429 else min(300, 5 * k))


def rows(taxon, key):
    recs = []
    for r in get(key):
        url = next((m.get('identifier') for m in r.get('media', []) if m.get('type') == 'StillImage' and m.get('identifier')), None)
        if url:
            recs.append((r, url))
    by = collections.defaultdict(list)
    for r, u in recs:
        by[r.get('institutionCode') or r.get('datasetKey')].append(r['key'])
    picked, seen_event = set(), set()
    ev = {r['key']: (r.get('recordNumber'), r.get('eventDate')) for r, _ in recs}   # collector names are spelled differently per herbarium
    for turn in range(10):
        for inst in sorted(by, key=lambda i: -len(by[i])):
            if len(picked) >= 30 or turn >= len(by[inst]):
                continue
            k = by[inst][turn]
            e = ev[k]
            if e[0] and e[1] and e in seen_event:                 # a duplicate of the same gathering
                continue
            seen_event.add(e); picked.add(k)
    f = lambda x: str(x if x is not None else '').replace('\t', ' ').replace('\n', ' ')
    return [[taxon, key, f(r['key']), '1' if r['key'] in picked else '0', f(r.get('institutionCode')), f(r.get('datasetKey')),
             LIC.get(r.get('license'), f(r.get('license'))), f(r.get('year')), f(r.get('countryCode')), f(r.get('recordedBy')),
             f(r.get('recordNumber')), f(r.get('eventDate')), f(u)] for r, u in recs]


def main(species, out, threads=4):
    done = set()
    try:
        done = {l.split('\t', 2)[1] for l in open(out)}
    except FileNotFoundError:
        pass
    todo = [l.rstrip('\n').split('\t') for l in open(species)]
    todo = [t for t in todo if t[1] not in done]
    lock, n = threading.Lock(), [0]
    with open(out, 'a') as o:
        def work(t):
            rs = rows(*t)
            with lock:
                for r in rs:
                    o.write('\t'.join(r) + '\n')
                if not rs:
                    o.write(f'{t[0]}\t{t[1]}\t\t0' + '\t' * 9 + '\n')
                n[0] += 1
                if n[0] % 500 == 0:
                    o.flush(); print(n[0], len(todo), flush=True)
        with ThreadPoolExecutor(threads) as ex:
            list(ex.map(work, todo))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 4)
