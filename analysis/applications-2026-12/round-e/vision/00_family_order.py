"""Family -> order, class from the GBIF backbone (open API; one request per WCVP family)."""
import csv, json, sys, time, urllib.request, urllib.parse
W = '/mnt/data2/leechuck/flopoontology/local-corpora/wcvp/raw/wcvp_names.csv'
fams = set()
with open(W, encoding='utf-8') as fh:
    r = csv.reader(fh, delimiter='|', quoting=csv.QUOTE_NONE); h = next(r)
    i, s = h.index('family'), h.index('taxon_status')
    for row in r:
        if row[s] == 'Accepted' and row[i]:
            fams.add(row[i])
out = open('data/family-order.tsv', 'w'); out.write('family\torder\tclass\tphylum\n')
for f in sorted(fams):
    u = 'https://api.gbif.org/v1/species/match?' + urllib.parse.urlencode({'name': f, 'rank': 'family', 'kingdom': 'Plantae'})
    for k in range(3):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'research-client/1.0'}), timeout=30)); break
        except Exception as e:
            d = {}; time.sleep(2)
    out.write(f"{f}\t{d.get('order','')}\t{d.get('class','')}\t{d.get('phylum','')}\n"); out.flush()
