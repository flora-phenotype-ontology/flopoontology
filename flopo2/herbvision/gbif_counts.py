"""Step 0 of the herbarium plan: how many GBIF preserved-specimen records with an image each vascular-plant species has.

    gbif_counts.py crawl OUT.tsv      species facet of the occurrence search, family by family (genus by genus for families
                                      with more species than one facet can page: 1,000 per call, offset up to 10,000)
No account and no download: only facet counts. Columns: familyKey, speciesKey, records.
"""
import json, sys, time, urllib.request

B = ('https://api.gbif.org/v1/occurrence/search?basisOfRecord=PRESERVED_SPECIMEN&mediaType=StillImage&limit=0'
     '&license=CC0_1_0&license=CC_BY_4_0&license=CC_BY_NC_4_0')


def get(q):
    for k in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request(B + q, headers={'User-Agent': 'herbarium-counts/0.1'}), timeout=120) as r:
                return json.load(r)
        except Exception as e:
            time.sleep(5 * (k + 1)); err = e
    raise err


def facet(q, name):
    out, off = [], 0
    while off <= 10000:
        c = get(f'{q}&facet={name}&facetLimit=1000&facetOffset={off}')['facets'][0]['counts']
        out += [(x['name'], x['count']) for x in c]
        if len(c) < 1000:
            return out, True
        off += 1000
        time.sleep(0.2)
    return out, False


def crawl(path):
    fams, _ = facet('&taxonKey=7707728', 'familyKey')
    with open(path, 'w') as o:
        o.write('familyKey\tspeciesKey\trecords\n')
        for i, (f, n) in enumerate(fams):
            sp, done = facet(f'&taxonKey={f}', 'speciesKey')
            if not done:
                gen, gdone = facet(f'&taxonKey={f}', 'genusKey')
                assert gdone, f
                sp = []
                for g, _ in gen:
                    s, d = facet(f'&taxonKey={g}', 'speciesKey'); assert d, g
                    sp += s
                sp = sorted(set(sp), key=lambda x: -x[1])
            for s, c in sp:
                o.write(f'{f}\t{s}\t{c}\n')
            o.flush()
            print(i + 1, len(fams), f, n, len(sp), flush=True)


if __name__ == '__main__':
    crawl(sys.argv[2])
