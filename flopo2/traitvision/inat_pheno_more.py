"""More iNaturalist observations with a phenology annotation, for training the flowering / fruiting model.

Research-grade vascular plants with openly licensed photographs, observed between ``--from`` and ``--to`` (the end is the day
before the test period of ``phenology_fair.py``). Per month and annotation value a quota, so that all seasons and years are
covered: fruiting 2,400, flowering 2,000, budding 600, no flowers or fruits 600. Public API (v2 with a field list), one
request at a time with a pause. The run can be stopped and started again (finished month/value pairs are skipped).

    python -m flopo2.traitvision.inat_pheno_more OUTDIR [--from 2019-01 --to 2025-10-26]

Writes ``pheno-more.tsv`` (observation_uuid, observation, observed_on, taxon, values, photos) and ``inat-photos-pheno-more.tsv``
(photo_id, extension, license, position, observation_uuid, observed_on, taxon; at most four photographs per observation;
only photographs in the open-data bucket).
"""
import argparse
import calendar
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

VALUES = {13: 'flowering', 14: 'fruiting', 15: 'budding', 21: 'none'}
QUOTA = {14: 2400, 13: 2000, 15: 600, 21: 600}
FIELDS = '(uuid:!t,id:!t,observed_on:!t,taxon:(name:!t,rank:!t),annotations:(controlled_attribute_id:!t,controlled_value_id:!t,vote_score:!t),photos:(id:!t,url:!t,license_code:!t))'


def fetch(params):
    url = 'https://api.inaturalist.org/v2/observations?' + urllib.parse.urlencode(params)
    time.sleep(1.2)
    for attempt in range(8):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'research-client/1.0'})
            return json.load(urllib.request.urlopen(req, timeout=120))['results']
        except Exception:
            time.sleep(20 * (attempt + 1))
    return []


def main():
    p = argparse.ArgumentParser()
    p.add_argument('out', type=Path)
    p.add_argument('--from', dest='start', default='2019-01')
    p.add_argument('--to', default='2025-10-26')
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    done_f, obs_f, ph_f = a.out / 'pheno-more.done', a.out / 'pheno-more.tsv', a.out / 'inat-photos-pheno-more.tsv'
    done = set(done_f.read_text().split()) if done_f.exists() else set()
    seen = {l.split('\t')[0] for l in open(obs_f)} if obs_f.exists() else set()
    fo, fp = open(obs_f, 'a'), open(ph_f, 'a')
    if not seen:
        fo.write('observation_uuid\tobservation\tobserved_on\ttaxon\tvalues\tphotos\n')
        fp.write('photo_id\textension\tlicense\tposition\tobservation_uuid\tobserved_on\ttaxon\n')
    y, m = (int(x) for x in a.start.split('-'))
    while f'{y}-{m:02d}-01' <= a.to:
        d1 = f'{y}-{m:02d}-01'
        d2 = min(f'{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}', a.to)
        for value, quota in QUOTA.items():
            key = f'{y}-{m:02d}:{value}'
            if key in done:
                continue
            got = 0
            for page in range(1, quota // 200 + 1):
                res = fetch({'term_id': 12, 'term_value_id': value, 'taxon_id': 211194, 'quality_grade': 'research', 'photo_licensed': 'true',
                             'd1': d1, 'd2': d2, 'per_page': 200, 'page': page, 'order_by': 'id', 'order': 'asc', 'fields': FIELDS})
                for o in res:
                    if o['uuid'] in seen or not o.get('observed_on') or (o.get('taxon') or {}).get('rank') not in ('species', 'subspecies', 'variety', 'form', 'hybrid'):
                        continue
                    vals = sorted({VALUES[q['controlled_value_id']] for q in o.get('annotations') or []
                                   if q.get('controlled_attribute_id') == 12 and q.get('controlled_value_id') in VALUES and (q.get('vote_score') or 0) >= 0})
                    photos = [(q['id'], q['url'].rsplit('.', 1)[-1], q.get('license_code') or '') for q in o.get('photos') or []
                              if 'inaturalist-open-data' in (q.get('url') or '')][:4]
                    if not vals or not photos:
                        continue
                    seen.add(o['uuid'])
                    name = ' '.join(o['taxon']['name'].split()[:2])
                    fo.write(f"{o['uuid']}\t{o['id']}\t{o['observed_on']}\t{name}\t{'|'.join(vals)}\t{'|'.join(str(q[0]) for q in photos)}\n")
                    for k, (pid, ext, lic) in enumerate(photos):
                        fp.write(f"{pid}\t{ext}\t{lic}\t{k}\t{o['uuid']}\t{o['observed_on']}\t{name}\n")
                    got += 1
                if len(res) < 200:
                    break
            fo.flush(); fp.flush()
            with open(done_f, 'a') as f:
                f.write(key + '\n')
            print(key, got, len(seen), flush=True)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    print('done', len(seen), flush=True)


if __name__ == '__main__':
    main()
