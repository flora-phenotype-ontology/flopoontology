"""Reduce all-records.tsv.gz (every record of the GBIF archive) to small tables.  Pure Python.
  labelled.tsv     records whose reproductiveCondition/lifeStage the rules resolve, with a full date
  cellyear.tsv     2-degree cell x year: number and circular sums of day of year of ALL dated, georeferenced records
  unlabelled.tsv   dated, georeferenced records without a resolved label, of species with >= MINFL labelled flowering records
  mapping-all.tsv  value string -> class, counts (values seen at least 3 times)
  counts.json"""
import sys, gzip, json, math, datetime, collections
sys.path.insert(0, sys.argv[2]); import repro_rules as R
O = sys.argv[1]; MINFL = 20
cache = {}
def cls(txt):
    v = cache.get(txt)
    if v is None: v = cache[txt] = R.classify(txt)
    return v
def parse(p, ix):
    y, m, d = p[ix['year']], p[ix['month']], p[ix['day']]
    try: y = int(y); doy = datetime.date(y, int(m), int(d)).timetuple().tm_yday
    except ValueError: return None
    s, e = p[ix['startDayOfYear']], p[ix['endDayOfYear']]
    if s and e and s != e: return None                                    # a date range
    try: la = float(p[ix['decimalLatitude']]); lo = float(p[ix['decimalLongitude']])
    except ValueError: la = lo = None
    if la is not None and (abs(la) < 1e-6 and abs(lo) < 1e-6 or abs(la) > 90 or abs(lo) > 180): la = lo = None
    return y, int(m), int(d), doy, la, lo
n = collections.Counter(); vc = collections.Counter(); nfl = collections.Counter(); cell = {}
with gzip.open(O + '/all-records.tsv.gz', 'rt', encoding='utf-8', errors='replace') as f, open(O + '/labelled.tsv', 'w') as fo:
    h = f.readline().rstrip('\n').split('\t'); ix = {c: i for i, c in enumerate(h)}
    fo.write('gbifID\tspeciesKey\tspecies\tfamily\tinstitutionCode\tcountryCode\tlat\tlon\tuncertainty_m\tyear\tmonth\tday\tdoy\tflower\tfruit\tclass\n')
    for l in f:
        p = l.rstrip('\n').split('\t'); n['records'] += 1
        if len(p) != len(h): n['bad'] += 1; continue
        txt = (p[ix['reproductiveCondition']].strip() + ' ; ' + p[ix['lifeStage']].strip()).strip(' ;')
        fl, fr, c = cls(txt) if txt else (-1, -1, 'empty'); n['class ' + c] += 1
        if txt: vc[(c, txt.lower())] += 1
        d = parse(p, ix)
        if d is None: n['no full date'] += 1; continue
        n['dated'] += 1
        y, m, dd, doy, la, lo = d
        if la is not None:
            n['dated and georeferenced'] += 1
            k = (int(math.floor(la / 2)), int(math.floor(lo / 2)), y); a = 2 * math.pi * doy / 365.25
            v = cell.get(k)
            if v is None: v = cell[k] = [0, 0.0, 0.0]
            v[0] += 1; v[1] += math.sin(a); v[2] += math.cos(a)
        if (fl >= 0 or fr >= 0) and p[ix['speciesKey']]:
            n['labelled and dated'] += 1
            if la is not None:
                n['labelled, dated, georeferenced'] += 1
                if fl == 1: nfl[p[ix['speciesKey']]] += 1
            fo.write('\t'.join([p[0], p[ix['speciesKey']], p[ix['species']], p[ix['family']], p[ix['institutionCode']], p[ix['countryCode']], '' if la is None else f'{la:.3f}', '' if lo is None else f'{lo:.3f}',
                                p[ix['coordinateUncertaintyInMeters']], str(y), str(m), str(dd), str(doy), str(fl), str(fr), c]) + '\n')
print(json.dumps(n, indent=1), flush=True)
with open(O + '/cellyear.tsv', 'w') as fo:
    fo.write('cy\tcx\tyear\tn\tssin\tscos\n')
    for (cy, cx, y), v in cell.items(): fo.write(f'{cy}\t{cx}\t{y}\t{v[0]}\t{v[1]:.4f}\t{v[2]:.4f}\n')
with open(O + '/mapping-all.tsv', 'w') as fo:
    fo.write('class\tvalue\tn\n')
    for (c, t), k in sorted(vc.items(), key=lambda x: (x[0][0], -x[1])):
        if k >= 3: fo.write(f'{c}\t{t}\t{k}\n')
keep = {s for s, k in nfl.items() if k >= MINFL}; n['species with >= %d labelled flowering records' % MINFL] = len(keep)
with gzip.open(O + '/all-records.tsv.gz', 'rt', encoding='utf-8', errors='replace') as f, open(O + '/unlabelled.tsv', 'w') as fo:
    f.readline(); fo.write('speciesKey\tlat\tlon\tyear\tdoy\tinstitutionCode\n')
    for l in f:
        p = l.rstrip('\n').split('\t')
        if len(p) != len(h) or p[ix['speciesKey']] not in keep: continue
        txt = (p[ix['reproductiveCondition']].strip() + ' ; ' + p[ix['lifeStage']].strip()).strip(' ;')
        fl, fr, c = cls(txt) if txt else (-1, -1, 'empty')
        if fl >= 0 or fr >= 0: continue
        d = parse(p, ix)
        if d is None or d[4] is None: continue
        fo.write(f"{p[ix['speciesKey']]}\t{d[4]:.2f}\t{d[5]:.2f}\t{d[0]}\t{d[3]}\t{p[ix['institutionCode']]}\n"); n['unlabelled written'] += 1
json.dump(n, open(O + '/counts.json', 'w'), indent=1); print(json.dumps(n, indent=1))
