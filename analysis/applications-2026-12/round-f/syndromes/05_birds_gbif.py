#!/usr/bin/env python
"""Open proxy for the richness of specialised flower birds per botanical country: number of species of hummingbirds
(Trochilidae), sunbirds (Nectariniidae) and honeyeaters (Meliphagidae) with at least 10 GBIF occurrence records inside the
convex hull of the botanical country (GBIF occurrence search API, facet on speciesKey; no login). Output out/birds_by_country.tsv"""
import json, time, urllib.request, urllib.parse, sys, os
W = int(sys.argv[1]); NW = int(sys.argv[2])
DONE = {l.split('\t')[0] for f in os.listdir('out') if f.startswith('birds_part') for l in open('out/' + f)}
from shapely.geometry import shape, box
from shapely.geometry.polygon import orient
UA = {'User-Agent': 'research-client/1.0'}
def get(url):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r: return json.load(r)
        except Exception as e:
            err = e; time.sleep(5 * (i + 1))
    print('FAILED', url[:200], err, flush=True); return None
fam = {}
for f in ('Trochilidae', 'Nectariniidae', 'Meliphagidae'):
    fam[f] = get('https://api.gbif.org/v1/species/match?rank=family&name=' + f)['usageKey']
print(fam, flush=True)
feats = json.load(open('ext/tdwg/level3.geojson'))['features']
out = open(f'out/birds_part{W + 1}.tsv', 'a')
for i, ft in enumerate(feats):
    if i % NW != W or ft['properties']['LEVEL3_COD'] in DONE: continue
    g = shape(ft['geometry'])
    if g.geom_type == 'MultiPolygon' and (g.bounds[2] - g.bounds[0]) > 300:      # crosses the date line: use the largest part
        g = max(g.geoms, key=lambda p: p.area)
    h = g.convex_hull.simplify(0.05)
    if h.geom_type != 'Polygon' or h.area < 1e-4: h = g.centroid.buffer(0.25).envelope
    h = orient(h.intersection(box(-180, -90, 180, 90)), 1.0)
    wkt = 'POLYGON((' + ','.join(f'{x:.3f} {y:.3f}' for x, y in h.exterior.coords) + '))'
    row = [ft['properties']['LEVEL3_COD']]
    for f, k in fam.items():
        d = get('https://api.gbif.org/v1/occurrence/search?' + urllib.parse.urlencode({'familyKey': k, 'geometry': wkt, 'hasCoordinate': 'true', 'hasGeospatialIssue': 'false', 'basisOfRecord': 'HUMAN_OBSERVATION', 'facet': 'speciesKey', 'facetLimit': 600, 'limit': 0}))
        n = sum(1 for c in d['facets'][0]['counts'] if c['count'] >= 10) if d and d.get('facets') else -1
        row.append(str(n))
    out.write('\t'.join(row) + '\n'); out.flush(); time.sleep(0.2)
print('done')
