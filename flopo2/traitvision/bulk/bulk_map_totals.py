"""iNaturalist bulk run: add each trait's number of photographs and its 15 most photographed species to traits.json.

    python bulk_map_totals.py PHOTOMAP

PHOTOMAP holds traits.json (per trait: label, photographs counted, held-out agreement) and TRAIT/index.json.gz
(bulk_map.py). The Photo traits page shows these totals without fetching the index, which is about 2 MB per trait
and is fetched only when the search box is used.
"""
import gzip, json, sys
from pathlib import Path

d = Path(sys.argv[1]); m = json.loads((d / 'traits.json').read_text())
for t, info in m['traits'].items():
    ix = json.load(gzip.open(d / t / 'index.json.gz', 'rt'))
    info['photographs'] = ix['photographs']
    info['top'] = [[x[0], x[3]] for x in ix['taxa'] if x[1] == 'species'][:15]
tmp = d / 'traits.json.tmp'; tmp.write_text(json.dumps(m, separators=(',', ':'))); tmp.replace(d / 'traits.json')
print(len(m['traits']), 'traits')
