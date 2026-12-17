"""Frozen reference sets of traitbench-v1 (plan: docs/flopo-trait-vision-plan-2026-12.md, Phase 0).

One TSV per reference set in ``local-corpora/trait-vision/bench-v1/refs/``, all with the columns

    taxon  trait  kind  value  source  note

* taxon   accepted binomial as in labels-v5.tsv (names matched like validate_external.py: taxon-names-v3.tsv, else the first two words)
* trait   our trait names (labels-v5 traits, sizes and counts of baseline-v6/s0/species-pred.tsv.gz), or absent_<organ> (set G)
* kind    cat (value = one class, or several joined by ';': the note says "any-of" or "all-of"), num (value = log10 of metres
          for sizes, log10 of the count for counts: the unit of measure-labels-v3.tsv and of the size predictions) or bin
* source  data set identifier
* note    how the value was made, with counts

    python -m flopo2.traitvision.bench_refs all local-corpora/trait-vision     # everything, then README.md
    python -m flopo2.traitvision.bench_refs {folds,agreed,austraits,try7,gift,matrices,absence,readme} local-corpora/trait-vision

Run with ``~/.cache/flopo-venv/bin/python`` (validate_external imports numpy). Scratch files go to ~/tmp/bench-scratch/.
"""
import collections
import csv
import gzip
import hashlib
import json
import math
import os
import re
import statistics
import subprocess
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from flopo2.traitvision import validate_external as VE

csv.field_size_limit(10 ** 9)
SCRATCH = Path(os.path.expanduser('~/tmp/bench-scratch'))
HEAD = ['taxon', 'trait', 'kind', 'value', 'source', 'note']
TRY_DIR = Path(os.path.expanduser('~/tmp/try-v7/work'))
ATLAS_TSV = Path('local-corpora/saudi-flora/releases/20261202-0900/downloads/tsv')

# ---------------------------------------------------------------------------------------------------------------- lineages
AGGREGATORS = ('wfo',)                              # plus every powo-* source
LINEAGE = {  # source -> editorial lineage; floras that share an editor, a text base or a database count once
    'eflora-foc': 'foc', 'eflora-mfoc': 'foc', 'plants-tibet': 'foc',             # Flora of China and the Tibet account built on it
    'kew-african': 'kew-african', 'flora-zimbabwe': 'kew-african', 'ncvc': 'saudi-ncvc-guide',  # Flora Zimbabwe follows Flora Zambesiaca
    'usda-plants': 'usda', 'feis-plants': 'usda', 'silvics-na': 'usda',           # USDA PLANTS, USFS FEIS and Silvics are fed by one another
    'plazi': 'plazi', 'phytokeys': 'plazi',                                       # Plazi treatments include the PhytoKeys papers
}


def is_aggregator(s):
    return s in AGGREGATORS or s.startswith('powo')


def lineage(s):
    return LINEAGE.get(s, s)


# ---------------------------------------------------------------------------------------------------------------- common
def binomial(name):
    """Genus + epithet of a plant name. Fix of tools/trait_comparison/compare.py: only a standalone hybrid sign (x, X, ×) is dropped,
    a leading × is stripped from a token, and the case is kept ('Carex flacca' stays 'Carex flacca')."""
    w = [t for t in re.split(r'\s+', (name or '').strip()) if t and t not in ('×', 'x', 'X')]
    w = [t.lstrip('×') for t in w]
    if len(w) >= 2 and w[0][:1].isupper() and w[1][:1].islower() and re.match(r"^[A-Za-z-]+$", w[0]) and re.match(r"^[a-z-]+$", w[1]):
        return f'{w[0]} {w[1]}'
    return None


def selftest():
    assert binomial('Carex flacca') == 'Carex flacca'
    assert binomial('Carex × flacca') == 'Carex flacca' and binomial('Carex x flacca L.') == 'Carex flacca'
    assert binomial('Phlox subulata subsp. brittonii') == 'Phlox subulata'
    assert binomial('×Gaulnettya wisleyensis') == 'Gaulnettya wisleyensis'
    assert binomial('Mentha ×piperita') == 'Mentha piperita'
    assert binomial('Alnus') is None and binomial('') is None


class Ctx:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.out = self.folder / 'bench-v1' / 'refs'
        self.out.mkdir(parents=True, exist_ok=True)
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.name = {r['taxon']: r['accepted'] for r in csv.DictReader(open(self.folder / 'taxon-names-v3.tsv'), delimiter='\t')}
        self._labels = None
        self._photo = None
        self.stats = json.loads((self.out / 'stats.json').read_text()) if (self.out / 'stats.json').exists() else {}

    def acc(self, t):
        return self.name.get(t) or ' '.join(t.replace('_', ' ').split()[:2])

    def accb(self, t):
        """Accepted name of a raw name: fixed binomial first, then the same lookup as validate_external."""
        b = binomial(t)
        return self.acc(b) if b else None

    @property
    def labels(self):
        """-> {(taxon, trait): (allowed set, sources set, genus, family)} from labels-v5.tsv"""
        if self._labels is None:
            self._labels = {}
            for r in csv.DictReader(open(self.folder / 'labels-v5.tsv'), delimiter='\t'):
                self._labels[r['taxon'], r['trait']] = (set(r['allowed'].split('|')), set(r['sources'].split('|')) - {''}, r['genus'], r['family'])
        return self._labels

    @property
    def label_taxa(self):
        return {t for t, _ in self.labels}

    @property
    def photo_taxa(self):
        if self._photo is None:
            self._photo = {l.split('\t', 1)[0] for l in gzip.open(self.folder / 'baseline-v6' / 's0' / 'species-pred.tsv.gz', 'rt')
                           if l.split('\t', 2)[1] == 'height'}
        return self._photo

    def write(self, fname, rows, notes=None):
        """rows: (taxon, trait, kind, value, source, note); writes the file and records counts per trait."""
        n = collections.Counter()
        lab, pho = self.label_taxa, self.photo_taxa
        st = collections.defaultdict(lambda: collections.Counter())
        path = self.out / fname
        with open(path, 'w') as f:
            f.write('\t'.join(HEAD) + '\n')
            for r in rows:
                assert len(r) == 6 and '\t' not in ''.join(map(str, r)), r
                f.write('\t'.join(map(str, r)) + '\n')
                st[r[1]]['rows'] += 1
                st[r[1]]['in_labels'] += r[0] in lab
                st[r[1]]['photographed'] += r[0] in pho
                if r[2] == 'cat':
                    for v in r[3].split(';'):
                        st[r[1]]['class:' + v] += 1
                elif r[2] == 'bin':
                    st[r[1]]['class:' + r[3]] += 1
        if path.stat().st_size > 5 * 2 ** 20:                       # big tables are stored gzip-compressed (fname + .gz)
            subprocess.run(['gzip', '-9', '-f', str(path)], check=True)
            self.stats.setdefault('_gz', [])
            if fname not in self.stats['_gz']:
                self.stats['_gz'].append(fname)
        self.stats[fname] = {k: dict(v) for k, v in sorted(st.items())}
        (self.out / 'stats.json').write_text(json.dumps(self.stats, indent=1) + '\n')
        print(fname, {k: v['rows'] for k, v in sorted(st.items())}, flush=True)


def lg(v):
    return f'{math.log10(v):.4f}'


# ---------------------------------------------------------------------------------------------------------------- folds
def bucket(genus):
    return int(hashlib.md5(genus.encode()).hexdigest()[:8], 16) % 10


def fold(text):
    b = bucket(text)
    return next(f for f in range(5) if (b - 2 * f) % 10 < 2)


def folds(ctx):
    """folds.tsv: every taxon of labels-v5 and of the reference files (family from labels-v5, else the atlas taxa table)."""
    fam, taxa = {}, set()
    for (t, _), (_, _, g, f) in ctx.labels.items():
        fam[t] = f
    taxa |= set(fam)
    for p in sorted(ctx.out.glob('*.tsv*')):
        if p.name.startswith('folds.tsv'):
            continue
        for r in csv.DictReader(gzip.open(p, 'rt') if p.suffix == '.gz' else open(p), delimiter='\t'):
            taxa.add(r['taxon'])
    missing = taxa - set(fam)
    gfam = collections.defaultdict(collections.Counter)                       # genus -> family, for species without a flora record
    for t, f_ in list(fam.items()):
        gfam[t.split()[0]][f_] += 1
    if missing and (ATLAS_TSV / 'taxa.tsv.gz').exists():
        for r in csv.DictReader(gzip.open(ATLAS_TSV / 'taxa.tsv.gz', 'rt'), delimiter='\t', quoting=csv.QUOTE_NONE):
            n = binomial(r['name'])
            if r['family'] and n:
                gfam[n.split()[0]][r['family']] += 1
                if n in missing:
                    fam.setdefault(n, r['family'])
    from_genus = 0
    for t in missing:
        if t not in fam and gfam.get(t.split()[0]):
            fam[t] = gfam[t.split()[0]].most_common(1)[0][0]
            from_genus += 1
    with open(ctx.out / 'folds.tsv', 'w') as f:
        f.write('taxon\tgenus\tfamily\tgenus_fold\tfamily_fold\n')
        for t in sorted(taxa):
            g = t.split()[0]
            fa = fam.get(t, '')
            f.write(f'{t}\t{g}\t{fa}\t{fold(g)}\t{fold(fa) if fa else ""}\n')
    subprocess.run(['gzip', '-9', '-f', str(ctx.out / 'folds.tsv')], check=True)
    ctx.stats.setdefault('_gz', [])
    if 'folds.tsv' not in ctx.stats['_gz']:
        ctx.stats['_gz'].append('folds.tsv')
    ctx.stats['folds.tsv'] = {'taxa': len(taxa), 'without_family': sum(1 for t in taxa if t not in fam), 'family_from_genus': from_genus}
    (ctx.out / 'stats.json').write_text(json.dumps(ctx.stats, indent=1) + '\n')
    print('folds.tsv', len(taxa), 'taxa;', ctx.stats['folds.tsv']['without_family'], 'without family')


# ---------------------------------------------------------------------------------------------------------------- A
def agreed(ctx):
    """A: values stated by two or more floras of distinct editorial lineages (wfo and powo-* neither count nor supply lineages)."""
    # the WFO share of the old agreed-v5.tsv (floras >= 2): rows, source pairs
    old = collections.Counter()
    for r in csv.DictReader(open(ctx.folder / 'agreed-v5.tsv'), delimiter='\t'):
        k = int(r['floras'])
        old['rows'] += 1
        old[f'rows_floras_{min(k, 3)}'] += 1
        if k < 2:
            continue
        srcs = ctx.labels[r['taxon'], r['trait']][1]
        assert len(srcs) == k, (r, srcs)
        w = 'wfo' in srcs
        wp = any(is_aggregator(s) for s in srcs)
        old['rows2'] += 1
        old['rows2_with_wfo'] += w
        old['rows2_with_wfo_or_powo'] += wp
        old['pairs'] += k * (k - 1) // 2
        old['pairs_with_wfo'] += (k - 1) if w else 0
        old['pairs_with_wfo_or_powo'] += sum(1 for a in srcs for b in srcs if a < b and (is_aggregator(a) or is_aggregator(b)))
        indep = {lineage(s) for s in srcs if not is_aggregator(s)}
        old['rows2_lost_without_aggregators'] += len(indep) < 2
        old['rows2_wfo_only_pair'] += (k == 2 and w)
        old['rows2_all_distinct_flora_sources'] += len({s for s in srcs if not is_aggregator(s)}) >= 2
    ctx.stats['wfo_share_agreed_v5'] = dict(old)
    rows, multi = [], []
    cnt = collections.Counter()
    for (t, trait), (allowed, srcs, _, _) in sorted(ctx.labels.items()):
        lins = sorted({lineage(s) for s in srcs if not is_aggregator(s)})
        aggs = sorted(s for s in srcs if is_aggregator(s))
        info = f"n_lineages={len(lins)}; lineages={'|'.join(lins)}; n_sources={len(srcs)}; aggregators={'|'.join(aggs) or '-'}"
        if len(allowed) == 1:
            if len(lins) >= 2:
                rows.append((t, trait, 'cat', next(iter(allowed)), 'labels-v5', f'single value stated by every source (all agree); {info}'))
            cnt['single_value_one_lineage' if len(lins) == 1 else 'single_value_no_independent_lineage'] += 1
        else:
            multi.append((t, trait, 'cat', ';'.join(sorted(allowed)), 'labels-v5',
                          f'any-of: floras list several values (variable species or floras that differ; a prediction inside the set is a hit); {info}'))
    ctx.write('agreed-indep.tsv', rows)
    ctx.write('multi-value.tsv', multi)
    ctx.stats['agreed_excluded'] = dict(cnt)
    (ctx.out / 'stats.json').write_text(json.dumps(ctx.stats, indent=1) + '\n')
    print('wfo share', {k: v for k, v in old.items()})


# ---------------------------------------------------------------------------------------------------------------- B
AUS_SELECT = ('plant_growth_form', 'life_history', 'leaf_compoundness', 'leaf_phyllotaxis', 'plant_physical_defence_structures')


def austraits(ctx):
    """B: AusTraits v7.0.0. Categories: union over observations (any-of). Sizes: as validate_external.austraits (height = largest
    maximum, others = geometric mean of the median minimum and the median maximum, else the median), as log10 m."""
    ref = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    dsets = collections.defaultdict(lambda: collections.defaultdict(set))
    num = collections.defaultdict(lambda: collections.defaultdict(list))
    f = open(ctx.folder / 'external' / 'austraits' / 'data' / 'austraits-7.0.0' / 'traits.csv', encoding='latin-1')
    for r in csv.DictReader(f):
        t = r['trait_name']
        if len(r['taxon_name'].split()) < 2:
            continue
        sp = ctx.accb(r['taxon_name'])
        if not sp:
            continue
        if t in AUS_SELECT:
            trait, m = VE.AUS[t][0], VE.AUS[t][1]
            for tok in r['value'].split():
                c = m.get(tok)
                if c:
                    ref[t][sp][c] += 1
                    dsets[t][sp].add(r['dataset_id'])
        elif t in VE.AUS_SIZES and r['unit'] in VE.UNIT:
            try:
                v = float(r['value']) * VE.UNIT[r['unit']]
            except ValueError:
                continue
            if v > 0:
                num[t][sp].append((r['value_type'], v, r['dataset_id']))
    rows = []
    for t in AUS_SELECT:
        trait = VE.AUS[t][0]
        for sp, c in sorted(ref[t].items()):
            both = 'both classes kept' if trait == 'spines' and len(c) > 1 else ''
            rows.append((sp, trait, 'cat', ';'.join(sorted(c)), 'austraits-v7',
                         f"any-of: union over {sum(c.values())} observation tokens in {len(dsets[t][sp])} datasets; " + ','.join(f'{k}:{v}' for k, v in sorted(c.items())) + (f'; {both}' if both else '')))
    for t, (k, how) in VE.AUS_SIZES.items():
        hi = 130 if k == 'height' else 6
        for sp, vals in sorted(num[t].items()):
            mx = [v for ty, v, _ in vals if ty == 'maximum']
            mn = [v for ty, v, _ in vals if ty == 'minimum']
            other = [v for ty, v, _ in vals if ty not in ('maximum', 'minimum')]
            if how == 'max':
                v, rule = max(mx or other or mn), 'largest of the maximum values' if mx else 'largest value'
            elif mn and mx:
                v, rule = math.sqrt(statistics.median(mn) * statistics.median(mx)), 'geometric mean of median minimum and median maximum'
            else:
                v, rule = float(statistics.median(mx or other or mn)), 'median of ' + ('maxima' if mx else 'values' if other else 'minima')
            if 1e-4 <= v <= hi:
                rows.append((sp, k, 'num', lg(v), 'austraits-v7', f'log10 m; {rule}; {len(vals)} values in {len({d for _, _, d in vals})} datasets'))
    ctx.write('austraits.tsv', rows)


# ---------------------------------------------------------------------------------------------------------------- C
TRY_SIZE = {'3106': 'height', '3107': 'height', '144': 'leaf_length', '940': 'leaf_length', '145': 'leaf_width', '27': 'seed_length',
            '918': 'fruit_length', '917': 'fruit_width'}
TRY_CAT = {'42': ('growth form', 'habit'), '38': ('woodiness', 'woodiness'), '59': ('life cycle', 'life_span'),
           '37': ('deciduousness', 'leaf_persistence'), '99': ('fruit type', 'fruit_type')}
TRY_UNIT = {'mm': 1e-3, 'cm': 1e-2, 'm': 1.0}
CENTRAL = {'Single', 'Mean', 'Best estimate', 'Median', 'Site specific mean', 'Site specific species mean', 'Species mean', ''}
TRY_OUT = {  # dataset -> reason (flora compilations, literature compilations and sources of our own); everything else is kept
    '4': 'BiolFlor (Kuehn et al. 2004): attributes of the German flora compiled from floras',
    '25': 'LEDA Traitbase: height, life form and growth form compiled from regional floras and BiolFlor',
    '28': 'Global Seed Mass, Plant Height (Moles et al. 2004): heights taken from floras and literature',
    '57': 'Categorical Plant Traits Database (unpublished TRY compilation of categorical values)',
    '68': 'FET Jena (Wirth & Lichstein 2009): tree traits compiled from literature, including Silvics of North America (our source silvics-na)',
    '71': 'BIOPOP (Poschlod et al. 2003): compiled from floras and literature',
    '92': 'PLANTSdata USDA (USDA PLANTS compilation; our source usda-plants)',
    '104': 'Categorical Plant Traits Database (unpublished TRY compilation of categorical values)',
    '110': 'Categorical Plant Traits Database (unpublished TRY compilation of categorical values)',
    '116': 'Netherlands Plant Height Database: heights of the Dutch flora, compiled (unpublished); equalled flora bounds in the old 10% test',
    '122': 'Plant Habit Database (unpublished compilation)',
    '164': 'Italian Alps Plant Traits (Bragazza 2009): floristic approach, traits taken from Flora d\'Italia',
    '174': 'Ecological Flora of the British Isles (flora compilation)',
    '175': 'BASECO: floristic database of the Mediterranean French flora',
    '178': 'PLANTATT: attributes of British and Irish plants (flora compilation)',
    '203': 'Plant Traits from Romania: the reference is the Illustrated Flora of Romania',
    '214': 'Maximum Height of Chinese Tree Species (Silva Sinica; forestry flora)',
    '243': 'CLO-PLA: clonal traits of the Central European flora compiled from literature and floras',
    '251': 'Xylem/Phloem Database (Schweingruber & Landolt): wood atlas, heights and habits from handbooks',
    '279': 'Global Leaf Phenology (Zanne et al. 2014): compiled from floras and databases',
    '280': 'Global Woodiness Database (Zanne et al. 2014): compiled from floras and databases',
    '341': 'eHALOPH: halophyte database compiled from literature',
    '350': 'Trait Data for African Plants, Photo Guide (Dressler et al. 2014): from African floras, among them ours',
    '365': 'Tree of Sex: sexual systems compiled from literature',
    '380': 'Engemann et al. 2016 plant growth form dataset for the New World: compiled from floras, USDA PLANTS and TRY',
    '412': None,
    '421': 'LECA, Traits of the European Alpine Flora (Thuiller): compiled from floras (Flora Alpina)',
    '460': 'TRY Categorical Traits Dataset (update 2018): compilation of categorical values from floras and databases',
    '471': 'Species Growth Forms of Angiosperms (Sheremetiev & Chebotareva): literature compilation',
    '474': 'BROT 2.0: Mediterranean Basin traits compiled from floras and literature',
    '498': 'Fruit type, fruit dimension and flowering time (Chen et al. 2017): from floras and literature',
    '499': 'Growth form data for Australian species (Chen et al. 2017): from floras',
    '500': 'Pladias: life forms and heights of the Czech flora (flora compilation)',
    '540': 'PalmTraits 1.0: compiled from palm monographs and floras (also reported apart in gift.tsv)',
    '673': 'Wagenfuehr Woodatlas: wood atlas, heights from a handbook',
    '715': 'Taseski et al. 2019 global growth form database: compiled from floras, herbaria and the web',
    '897': 'LandEcoTraits: compilation',
    '909': 'Liu et al. 2019 hydraulic traits and maximum height: maximum heights from literature and floras',
    '918': 'UkrTrait (Vynokurov et al. 2024): compiled from Ukrainian floras and literature plus field data',
    '925': 'Functional trait data for northeastern North America (Waller et al. 2022): compiled from regional floras and USDA PLANTS',
}
TRY_OUT = {k: v for k, v in TRY_OUT.items() if v}


def try_catval(c, v):
    """compare_try.catval: one class or None (bare codes and double-class values left out)."""
    v = v.strip().lower()
    out = set()
    if c == 'growth form':
        if re.search(r'\btree|^t$', v):
            out.add('tree')
        if re.search(r'shrub|^s$', v):
            out.add('shrub')
        if re.search(r'\bherb|forb|grass|graminoid|^h$', v):
            out.add('herb')
    elif c == 'woodiness':
        if re.search(r'non[- ]?woody|not woody|herbaceous|^herb|^h$', v):
            out.add('non-woody')
        if re.search(r'(?<!non-)(?<!non )(?<!not )\bwoody$|^woody|^w$', v):
            out.add('woody')
    elif c == 'life cycle':
        if re.search(r'biennial|^b$', v):
            out.add('biennial')
        if re.search(r'\bannuals?\b|^a$', v):
            out.add('annual')
        if re.search(r'perennial|^p$|^per$', v):
            out.add('perennial')
    elif c == 'deciduousness':
        if re.search(r'semi|brevi|briefly', v):
            return None
        if re.search(r'deciduous|summer.?green|aestival|^d$', v):
            out.add('deciduous')
        if re.search(r'(?<!non)evergreen|^e$|^ev$', v):
            out.add('evergreen')
    elif c == 'fruit type':
        for k in ('capsule', 'berry', 'drupe', 'legume'):
            if k in v and 'aggregate' not in v:
                out.add(k)
        if v == 'pod' or 'loment' in v:
            out.add('legume')
    return out.pop() if len(out) == 1 else None


def try7(ctx):
    selftest()
    names = {}
    for l in open(TRY_DIR / 'datasets.tsv', encoding='latin-1'):
        a = l.rstrip('\n').split('\t', 1)
        names[a[0]] = a[1] if len(a) > 1 else ''
    num = collections.defaultdict(lambda: collections.defaultdict(list))          # (trait, sp) -> dataset -> [(central?, v)]
    cat = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))  # (trait, sp) -> class -> dataset -> n
    skipped = collections.Counter()
    out_rows = collections.Counter()
    with gzip.open(TRY_DIR / 'try-traits.tsv.gz', 'rt', encoding='latin-1') as f:
        r = csv.reader(f, delimiter='\t', quoting=csv.QUOTE_NONE)
        next(r)
        for row in r:
            ds, name, tid, _tn, _did, dn, orig, _ou, kind, std, unit, dup, risk, _ss = row[:14]
            if tid not in TRY_SIZE and tid not in TRY_CAT:
                continue
            if dup:
                skipped['duplicate (OrigObsDataID set)'] += 1
                continue
            try:
                if risk and float(risk) > 4:
                    skipped['ErrorRisk > 4'] += 1
                    continue
            except ValueError:
                pass
            if ds in TRY_OUT:
                out_rows[ds] += 1
                continue
            sp = ctx.accb(name)
            if not sp:
                skipped['name without a binomial'] += 1
                continue
            if tid in TRY_SIZE:
                dnl = dn.lower()
                trait = TRY_SIZE[tid]
                if 'categorical' in dnl:
                    skipped['categorical size (length class)'] += 1
                    continue
                if trait.startswith('leaf') and 'leaflet' in dnl:
                    skipped['leaflet row'] += 1
                    continue
                fct = TRY_UNIT.get(unit)
                try:
                    v = float(std) * fct if fct else None
                except ValueError:
                    v = None
                if v and 1e-4 <= v <= (130 if trait == 'height' else 6):
                    num[trait, sp][ds].append((kind in CENTRAL, v))
                else:
                    skipped['size without a usable standard value'] += 1
            else:
                c, trait = TRY_CAT[tid]
                if 'metamorphoses' in dn.lower():
                    continue
                val = try_catval(c, orig)
                if val:
                    cat[trait, sp][val][ds] += 1
                else:
                    skipped['categorical value ambiguous or not mapped'] += 1
    rows = []
    for (trait, sp), per in sorted(num.items(), key=lambda x: x[0]):
        cen = {d: [v for c_, v in vs if c_] for d, vs in per.items()}
        cen = {d: v for d, v in cen.items() if v}
        if cen:
            use, how = cen, 'central values (single, mean, median)'
        else:
            use, how = {d: [v for _, v in vs] for d, vs in per.items()}, 'extreme-only (minimum, maximum, high, low): no central value in any kept dataset'
        meds = [statistics.median(v) for v in use.values()]
        rows.append((sp, trait, 'num', lg(statistics.median(meds)),
                     'try7:' + '+'.join(sorted(use, key=int)[:8]) + ('+...' if len(use) > 8 else ''),
                     f'log10 m; median over datasets of the dataset medians; {how}; {len(use)} datasets, {sum(len(v) for v in use.values())} values'))
    for (trait, sp), per in sorted(cat.items(), key=lambda x: x[0]):
        ds_all = sorted({d for c in per.values() for d in c}, key=int)
        rows.append((sp, trait, 'cat', ';'.join(sorted(per)),
                     'try7:' + '+'.join(ds_all[:8]) + ('+...' if len(ds_all) > 8 else ''),
                     'any-of: union over datasets; ' + ','.join(f'{c}:{len(per[c])}ds' for c in sorted(per)) + (
                         '; no model head for woodiness (woody = tree/shrub/climber, non-woody = herb)' if trait == 'woodiness' else '')))
    ctx.write('try7.tsv', rows)
    ctx.stats['try7_excluded_datasets'] = {d: {'name': names.get(d, ''), 'reason': r, 'rows_left_out': out_rows[d]} for d, r in sorted(TRY_OUT.items(), key=lambda x: int(x[0]))}
    ctx.stats['try7_skipped_rows'] = dict(skipped)
    (ctx.out / 'stats.json').write_text(json.dumps(ctx.stats, indent=1) + '\n')


# ---------------------------------------------------------------------------------------------------------------- E
GIFT_MAP = dict(VE.GIFT)
GIFT_MAP['4.13.1'] = ('spines', {'yes': 'present', 'no': 'absent'})                  # both classes
GIFT_AGG = {  # ref_ID -> why it is left out although the SHARED pattern does not match it
    10193: 'WCSP (World Checklist of Selected Plant Families): aggregator, passes on floras and herbaria; POWO descends from it',
    10280: 'Engemann et al. 2016: compiled from floras, USDA PLANTS and TRY',
    10233: 'TRY (Kattge et al. 2011): aggregator that includes the compilations listed for try7.tsv',
    10190: 'Zanne et al. 2014 woodiness and phenology: compiled from floras and databases',
    10191: 'LEDA (Kleyer et al. 2008): compiled from regional floras',
}
ISLAND_REFS = {10342}                                                                # Canary Islands flora (Muer et al. 2016); IDs below 10000 are island floras
GIFT_SHARED_RE = re.compile(VE.SHARED.pattern.replace('PLANTS Database', '(?-i:PLANTS Database)'), re.I)


def clean(text):
    t = unicodedata.normalize('NFKC', text or '')
    t = re.sub('[​-‍﻿­]', '', t)
    return re.sub(r'\s+', ' ', t).strip()


def gift(ctx):
    G = ctx.folder / 'external' / 'gift'
    species = {r['work_ID']: ctx.accb(r['work_species']) for r in json.load(open(G / 'species.json'))}
    refs = {}
    for r in json.load(open(G / 'references.json')):
        refs.setdefault(abs(int(r['ref_ID'])), clean(r.get('ref_long')))
    shared = {}
    for i, t in refs.items():
        if i in GIFT_AGG:
            shared[i] = GIFT_AGG[i]
        elif GIFT_SHARED_RE.search(t):
            shared[i] = 'floristic source that is also one of ours (pattern ' + GIFT_SHARED_RE.search(t).group(0) + ')'
    # check named in the task: the USDA reference must now match and the Fern & Fern one must not
    assert 10129 in shared and 10199 not in shared and 10193 in shared, (10129 in shared, 10199 in shared)
    rid = lambda r: [abs(int(x)) for x in str(r.get('references') or '').replace(' ', '').split(',') if x.lstrip('-').isdigit()]
    dropped = collections.Counter()
    use_ref = collections.Counter()
    rows = []
    for tid, (trait, m) in GIFT_MAP.items():
        if not (G / f'trait-{tid}.json').exists():
            continue
        per = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, set()]))
        for r in json.load(open(G / f'trait-{tid}.json')):
            sp = species.get(r['work_ID'])
            c = m.get(str(r['trait_value']).strip().lower())
            if not sp or not c:
                continue
            ids = rid(r)
            if any(i in shared for i in ids):
                dropped[trait] += 1
                for i in ids:
                    if i in shared:
                        use_ref[i] += 1
                continue
            e = per[sp][c]
            e[0] += 1
            e[1] |= set(ids)
        for sp, cl in sorted(per.items()):
            ids = set().union(*[e[1] for e in cl.values()])
            tags = []
            if 10354 in ids:
                tags.append('PALM (PalmTraits, ref 10354): report apart')
            if trait in ('flower_colour', 'fruit_colour') and (ids & ISLAND_REFS or any(i < 10000 for i in ids)):
                tags.append('ISLAND COLOUR TABLE (island floras, Canary Islands): report apart')
            rows.append((sp, trait, 'cat', ';'.join(sorted(cl)), 'gift:' + '+'.join(map(str, sorted(ids)[:6])) + ('+...' if len(ids) > 6 else ''),
                         'any-of: GIFT records without a shared source; ' + ','.join(f'{c}:{e[0]}rec' for c, e in sorted(cl.items()))
                         + (f"; {'; '.join(tags)}" if tags else '') + (f'; classes expressible by GIFT: {",".join(sorted(set(m.values())))}')))
    for tid, (trait, unit) in VE.GIFT_SIZES.items():
        if not (G / f'trait-{tid}.json').exists():
            continue
        per = collections.defaultdict(list)
        refsof = collections.defaultdict(set)
        for r in json.load(open(G / f'trait-{tid}.json')):
            sp = species.get(r['work_ID'])
            try:
                v = float(r['trait_value']) * unit
            except (TypeError, ValueError):
                continue
            if not sp or v <= 0:
                continue
            ids = rid(r)
            if any(i in shared for i in ids):
                dropped[trait] += 1
                continue
            per[sp].append(v)
            refsof[sp] |= set(ids)
        for sp, vs in sorted(per.items()):
            ids = refsof[sp]
            rows.append((sp, trait, 'num', lg(statistics.median(vs)), 'gift:' + '+'.join(map(str, sorted(ids)[:6])) + ('+...' if len(ids) > 6 else ''),
                         f"log10 m; median of {len(vs)} GIFT records without a shared source; GIFT maximum-type value (traits {tid})"
                         + ('; PALM (PalmTraits, ref 10354): report apart' if 10354 in ids else '')))
    ctx.write('gift.tsv', rows)
    ctx.stats['gift_excluded_references'] = {str(i): {'reason': shared[i], 'text': refs[i][:160], 'records_left_out': use_ref[i]} for i in sorted(shared)}
    ctx.stats['gift_records_left_out_per_trait'] = dict(dropped)
    (ctx.out / 'stats.json').write_text(json.dumps(ctx.stats, indent=1) + '\n')


# ---------------------------------------------------------------------------------------------------------------- F
def matrices(ctx):
    """F: the three hand-built matrices of Marcos et al. 2025, with the class maps of validate_external (any-of per species)."""
    E = ctx.folder / 'external' / 'AutomaticTraitExtraction' / 'LLM' / 'Data' / 'DataFrames'
    for fname, f, west, src in (('west-africa.tsv', 'DF_West.csv', True, 'bonnet2005'), ('caribbean.tsv', 'DF_Caribbean.csv', False, 'marcos2025-caribbean'),
                                ('palms.tsv', 'DF_Palm.csv', False, 'kissling2019-palms')):
        rows = list(csv.reader(open(E / f)))
        head, vals = rows[0], rows[1]
        cat = collections.defaultdict(lambda: collections.defaultdict(set))
        vocab = collections.defaultdict(set)
        num = {}
        for k in range(1, len(head)):
            m = VE.WEST.get(head[k]) if west else VE.TOKENS.get(head[k])
            if m:
                vocab[m[0]] |= set(m[1].values())
        for r in rows[3:]:
            sp = ctx.accb(r[0]) or ctx.acc(r[0])
            for k in range(1, len(head)):
                cell = r[k].strip() if k < len(r) else ''
                if not west and head[k] == 'Measurement' and vals[k] in VE.PALM_SIZES and cell:
                    try:
                        v = float(cell)
                    except ValueError:
                        continue
                    trait, unit = VE.PALM_SIZES[vals[k]]
                    if v > 0:
                        num[sp, trait] = math.log10(v * unit)
                if cell != '1':
                    continue
                if west and head[k] in VE.WEST:
                    trait, m = VE.WEST[head[k]]
                    c = m.get(vals[k], m.get('*'))
                    if c:
                        cat[trait][sp].add(c)
                elif not west and head[k] in VE.TOKENS:
                    trait, m = VE.TOKENS[head[k]]
                    for tok in vals[k].split(','):
                        tok = tok.strip().lower()
                        c = m.get(tok) or next((v for w, v in m.items() if w != '*' and tok.split('-')[-1].split()[-1:] == [w]), None) or m.get('*')
                        if tok == 'absent' and trait == 'spines':
                            c = 'absent'
                        if c and tok != 'not applicable':
                            cat[trait][sp].add(c)
        out = []
        for trait in sorted(cat):
            for sp, s in sorted(cat[trait].items()):
                out.append((sp, trait, 'cat', ';'.join(sorted(s)), src, f"any-of: classes of the matrix columns marked 1; classes this matrix can express: {','.join(sorted(vocab[trait]))}"))
        for (sp, trait), v in sorted(num.items()):
            out.append((sp, trait, 'num', f'{v:.4f}', src, 'log10 m; ' + {'height': 'maximum stem height', 'fruit_length': 'average fruit length', 'fruit_width': 'average fruit width'}[trait]))
        ctx.write(fname, out)


# ---------------------------------------------------------------------------------------------------------------- G
ORGANS = ('spines', 'petals', 'stipules', 'petiole', 'bracts', 'pappus', 'leaves')
SPINE_ENT = {'spine', 'thorn', 'prickle'}
PRESENCE_ENT = {'spines': SPINE_ENT, 'petals': {'petal', 'banner petal', 'keel petal', 'wing petal'}, 'stipules': {'stipule'},
                'petiole': {'petiole'}, 'bracts': {'bract', 'inflorescence bract'}, 'pappus': {'pappus', 'pappus element'},
                'leaves': {'leaf', 'leaf lamina', 'leaflet', 'compound leaf'}}
ABSENT_ENT = {'spines': SPINE_ENT, 'petals': {'petal'}, 'stipules': {'stipule'}, 'petiole': {'petiole'}, 'bracts': {'bract'}, 'pappus': {'pappus'},
              'leaves': {'leaf'}}
ABSENT_CONTAINER = {'spines': {'', 'stem', 'branch', 'shoot system', 'plant', 'twig'}, 'petals': {'', 'flower', 'corolla'}, 'stipules': {'', 'leaf'},
                    'petiole': {'', 'leaf'}, 'bracts': {'', 'inflorescence', 'flower'}, 'pappus': {'', 'fruit', 'achene fruit'}, 'leaves': {''}}
WHOLE_SPINY = {'whole plant', 'stem', 'branch', 'twig'}
STRONG = {'', 'always', 'usually', 'mostly', 'generally', 'typically', 'constantly'}
SEX = re.compile(r'male|female|staminate|pistillate|sterile|neuter|ray|disc', re.I)
KEEP_ENT = SPINE_ENT | {e for s in PRESENCE_ENT.values() for e in s} | WHOLE_SPINY


def scan_source(args):
    """Rows of one atlas trait table about the seven organs, as compact tuples (awk prefilter on the entity label)."""
    src, path = args
    head = gzip.open(path, 'rt').readline().rstrip('\n').split('\t')
    ix = {h: i + 1 for i, h in enumerate(head)}
    want = ['taxon_name', 'status', 'annotation', 'negated', 'entity_label', 'quality_label', 'presence', 'frequency', 'container_label', 'stage_id',
            'bearer_state_id', 'whole_id', 'source_text', 'low']
    ents = '|'.join(sorted(KEEP_ENT))
    prog = ('BEGIN{FS="\\t"} NR>1 && $%d ~ /^(%s)$/ && ($%d !~ /^(whole plant|stem|branch|twig)$/ || $%d ~ /spin|thorn|prickl|armed|aculeat/) {print %s}'
            % (ix['entity_label'], ents, ix['entity_label'], ix['quality_label'], ' "\\t" '.join('$%d' % ix[c] for c in want)))
    p = subprocess.run(f"zcat '{path}' | awk '{prog}'", shell=True, capture_output=True, text=True, check=True)
    out = []
    for line in p.stdout.splitlines():
        v = line.split('\t')
        if len(v) == len(want):
            out.append(dict(zip(want, v), source=src))
    return out


def absence(ctx):
    """G: presence and absence of seven organs from explicit statements of the atlas release 20261202-0900 (per-statement records:
    organ, negation, presence qualifier, frequency, container). Calls are made over species-rank accepted records only."""
    cache = SCRATCH / 'absence-scan.json.gz'
    if cache.exists():
        recs = json.load(gzip.open(cache, 'rt'))
    else:
        files = [(p.name[len('traits-'):-len('.tsv.gz')], p) for p in sorted(ATLAS_TSV.glob('traits-*.tsv.gz'))
                 if p.name not in ('traits-all.tsv.gz', 'traits-fdac-genera.tsv.gz')]
        recs = []
        with ThreadPoolExecutor(6) as ex:
            for src, rr in zip([s for s, _ in files], ex.map(scan_source, files)):
                print('scanned', src, len(rr), flush=True)
                recs += rr
        with gzip.open(cache, 'wt') as f:
            json.dump(recs, f)
    call = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(set)))   # taxon -> organ -> 'absent'/'present' -> sources
    why = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(collections.Counter)))
    ev = collections.defaultdict(list)
    skipped = collections.Counter()
    for r in recs:
        if r['status'] != 'accepted':
            skipped['status not accepted'] += 1
            continue
        sp = binomial(r['taxon_name'])
        if not sp or len(re.sub(r'\s*[×x]\s*', ' ', r['taxon_name']).split()) != 2:
            skipped['not species rank'] += 1
            continue
        sp = ctx.acc(sp)
        ent, q, neg = r['entity_label'], r['quality_label'], r['negated'] == 'true'
        qual_ok = r['presence'] == '' and r['frequency'] in STRONG and not r['stage_id'] and not r['bearer_state_id'] and not r['whole_id']
        if not qual_ok:
            skipped['qualified (variable, frequency, stage, state, whole)'] += 1
            continue
        if SEX.search(r['container_label']):
            skipped['container names a sex or sterile part'] += 1
            continue
        s = r['source']
        for organ in ORGANS:
            status = None
            how = None
            if organ == 'spines' and ent in WHOLE_SPINY:
                if re.search(r'spin|thorn|prickl|armed|aculeat', q):
                    status, how = ('absent' if neg else 'present'), f'{ent} {q}' + (' negated' if neg else '')
                    if neg and r['container_label']:
                        status = None
            elif organ == 'petiole':
                if ent == 'petiole':
                    if neg and q == 'present' and r['container_label'] in ABSENT_CONTAINER['petiole']:
                        status, how = 'absent', 'petiole absent'
                    elif not neg:
                        status, how = 'present', 'petiole stated'
                elif ent in ('leaf', 'leaf lamina') and not r['container_label']:
                    if q.startswith('sessile') and re.search(r'sub-?sessile', r['source_text'], re.I):
                        pass                                     # "subsessile" is a very short petiole: neither call
                    elif q.startswith('sessile'):
                        status, how = ('present' if neg else 'absent'), 'leaf sessile' + (' negated' if neg else '')
                    elif q == 'petiolate':
                        status, how = ('absent' if neg else 'present'), 'leaf petiolate' + (' negated' if neg else '')
            elif ent in PRESENCE_ENT[organ] and organ != 'spines' or (organ == 'spines' and ent in SPINE_ENT):
                if neg:
                    if q == 'present' and ent in ABSENT_ENT[organ] and r['container_label'] in ABSENT_CONTAINER[organ]:
                        status, how = 'absent', f'{ent} absent'
                elif r['container_label'] not in ('fruit', 'capsule fruit', 'calyx', 'flower', 'inflorescence', 'bract', 'corolla') or organ != 'spines':
                    status, how = 'present', f'{ent} stated'
            if status:
                call[sp][organ][status].add(s)
                why[sp][organ][status][how] += 1
                if status == 'absent' and len(ev[sp, organ]) < 3:
                    ev[sp, organ].append(f"{s}: {r['source_text'][:100]}")
    rows = []
    for sp in sorted(call):
        for organ in ORGANS:
            c = call[sp].get(organ)
            if not c or not (c.get('absent') or c.get('present')):
                continue
            a, p = c.get('absent', set()), c.get('present', set())
            value = 'conflict' if a and p else 'absent' if a else 'present'
            lin = lambda S: len({lineage(s) for s in S if not is_aggregator(s)})
            ways = '|'.join(sorted({h for st in ('absent', 'present') for h in why[sp][organ][st]}))
            note = (f"explicit statements of the atlas release 20261202-0900 ({ways}); absent in {len(a)} source(s) [{'|'.join(sorted(a))}], present in {len(p)} "
                    f"[{'|'.join(sorted(p))}]; independent lineages absent={lin(a)} present={lin(p)} total={lin(a | p)}"
                    + (f"; example: {ev[sp, organ][0]}" if a and ev.get((sp, organ)) else ''))
            rows.append((sp, 'absent_' + organ, 'bin', value, 'atlas-20261202', note.replace('\t', ' ')))
    ctx.write('absence.tsv', rows)
    ctx.stats['absence_skipped_records'] = dict(skipped)
    ph, lab = ctx.photo_taxa, ctx.label_taxa
    cnt = collections.defaultdict(collections.Counter)
    for t, trait, _, v, _, note in rows:
        cnt[trait]['all', v] += 1
        if t in lab:
            cnt[trait]['in_labels', v] += 1
        if t in ph:
            cnt[trait]['photographed', v] += 1
        if v != 'conflict' and re.search(r'total=([2-9])', note):
            cnt[trait]['2plus_lineages', v] += 1
            if t in ph:
                cnt[trait]['photographed_2plus_lineages', v] += 1
    ctx.stats['absence_counts'] = {t: {f'{a}|{b}': n for (a, b), n in c.items()} for t, c in cnt.items()}
    (ctx.out / 'stats.json').write_text(json.dumps(ctx.stats, indent=1) + '\n')


# ---------------------------------------------------------------------------------------------------------------- README
def readme(ctx):
    S = ctx.stats
    L = []
    w = L.append
    w('# traitbench-v1: frozen reference sets\n')
    w('Built by `flopo2/traitvision/bench_refs.py` (run with `~/.cache/flopo-venv/bin/python -m flopo2.traitvision.bench_refs all local-corpora/trait-vision`).')
    w('Files over 5 MB are stored gzip-compressed (`.tsv.gz`): ' + ', '.join(f'`{x}.gz`' for x in S.get('_gz', [])) + '.\n')
    w('Every file has the columns `taxon  trait  kind  value  source  note`. Taxa are accepted binomials as in `labels-v5.tsv` (names matched as in')
    w('`validate_external.py`: `taxon-names-v3.tsv`, else the first two words). Reference data are used for testing only, never for training.\n')
    w('* `kind=cat`: `value` is one class, or classes joined by `;`. The note says `any-of` (the species may show any of them: a prediction in the set is a hit;')
    w('  the reference lists alternatives or several sources) for every file here. No file uses all-of.')
    w('* `kind=num`: `value` is log10 of metres (sizes) or log10 of the count (counts), the unit of `measure-labels-v3.tsv` and of the size predictions in')
    w('  `baseline-v6/s0/species-pred.tsv.gz`.')
    w('* `kind=bin`: `present`, `absent` or `conflict` (set G; `conflict` is kept out of scoring).')
    w('* "in labels" counts rows whose taxon has any label in `labels-v5.tsv`; "photographed" counts rows whose taxon is one of the 33,281 species of')
    w('  `baseline-v6/s0/species-pred.tsv.gz`.')
    w('* `folds.tsv`: taxon, genus, family, genus_fold, family_fold. `bucket(x) = int(md5(x)[:8], 16) % 10`; fold f holds out the buckets with `(bucket - 2f) % 10 < 2`')
    w('  (genus fold: bucket of the genus; family fold: the same rule on the family name). Family comes from labels-v5, else from the atlas taxa table, else (species with no flora record) from the family of the same genus in these tables ('
      f"{S.get('folds.tsv', {}).get('family_from_genus', '?')} taxa); "
      f"{S.get('folds.tsv', {}).get('without_family', '?')} of {S.get('folds.tsv', {}).get('taxa', '?')} taxa have no family and no family fold.\n")

    def table(fname, title):
        st = S.get(fname)
        if not st:
            return
        w(f'### {fname}: {title}\n')
        w('| trait | rows | in labels | photographed | classes |')
        w('|---|---:|---:|---:|---|')
        for trait, c in st.items():
            cl = ', '.join(f"{k[6:]} {v}" for k, v in c.items() if k.startswith('class:'))
            w(f"| {trait} | {c['rows']:,} | {c['in_labels']:,} | {c['photographed']:,} | {cl} |")
        w('')

    w('## A. Two independent floras agree (`agreed-indep.tsv`, `multi-value.tsv`)\n')
    w('Built from `labels-v5.tsv` (column `sources`). **Excluded: `wfo` and every `powo-*` source** (aggregators: neither counted nor named as a lineage).')
    w('Sources are collapsed into editorial lineages, because several are one text base: `eflora-foc` + `eflora-mfoc` + `plants-tibet` (Flora of China),')
    w('`kew-african` + `flora-zimbabwe` (Flora Zambesiaca base), `usda-plants` + `feis-plants` + `silvics-na` (USDA), `plazi` + `phytokeys`. Every other source is its own lineage')
    w('(this grouping is a judgement of the builder; the lineage list of each row is in the note).')
    w('`agreed-indep.tsv`: species-trait pairs with exactly one allowed value in labels-v5 (so every source stated that value; labels-v5 keeps sources per')
    w('species-trait, not per value, hence species with several values cannot be attributed to sources) and at least 2 independent lineages.')
    w('`spines` present-and-absent conflicts were already dropped by the labels builder. `multi-value.tsv`: species-trait pairs with several allowed values')
    w('(value = set, any-of), with the number of lineages in the note (filter on `n_lineages` as needed; with one lineage the set may be a single flora\'s polymorphism).\n')
    o = S.get('wfo_share_agreed_v5', {})
    if o:
        w('### WFO share of the old `agreed-v5.tsv` (review claim: 74%)\n')
        w(f"`agreed-v5.tsv` has {o['rows']:,} rows, {o['rows2']:,} of them with two or more sources (`floras >= 2`). Sources per row are those of labels-v5.\n")
        w(f"* rows with floras >= 2 that include `wfo`: {o['rows2_with_wfo']:,} = **{o['rows2_with_wfo'] / o['rows2']:.1%}**")
        w(f"* ... include `wfo` or any `powo-*`: {o['rows2_with_wfo_or_powo']:,} = {o['rows2_with_wfo_or_powo'] / o['rows2']:.1%}")
        w(f"* source pairs involving `wfo` (a row with k sources has k(k-1)/2 pairs): {o['pairs_with_wfo']:,} of {o['pairs']:,} = {o['pairs_with_wfo'] / o['pairs']:.1%}; with `wfo` or `powo-*`: {o['pairs_with_wfo_or_powo'] / o['pairs']:.1%}")
        w(f"* rows that stop being agreed (fewer than 2 independent lineages) once wfo and powo-* are removed: {o['rows2_lost_without_aggregators']:,} = **{o['rows2_lost_without_aggregators'] / o['rows2']:.1%}**")
        w(f"* two-source rows whose pair includes wfo: {o['rows2_wfo_only_pair']:,}\n")
    table('agreed-indep.tsv', 'counts per trait')
    table('multi-value.tsv', 'counts per trait')

    w('## B. AusTraits v7.0.0 (`austraits.tsv`)\n')
    w('From `external/austraits` as `validate_external.austraits` reads it (class maps `VE.AUS`): growth form (`habit`), life history (`life_span`), leaf compoundness')
    w('(`leaf_complexity`), phyllotaxis (`leaf_arrangement`), physical defence (`spines`, both `absent` and `present`: a species with both is listed with both, any-of), sizes.')
    w('Categories: union over observations. Sizes: height = largest maximum; leaf and fruit lengths, widths and seed length = geometric mean of the median minimum')
    w('and median maximum, else the median; values outside 0.1 mm to 130 m (height) or 6 m (others) dropped (as in the labels). No dataset was left out. Growth-form tokens')
    w('without a counterpart (fern, geophyte, palmoid, ...) and `stinging_or_irritant_hairs` are dropped.\n')
    table('austraits.tsv', 'counts per trait')

    w('## C. TRY 7, request 54720 (`try7.tsv`)\n')
    w('Trait rows of `~/tmp/try-v7/work/try-traits.tsv.gz`. Filters and trait mapping of `tools/trait_comparison/compare_try.py`: duplicates (OrigObsDataID set) and')
    w('ErrorRisk > 4 left out; leaf rows named leaflet left out; categorical length classes left out; categorical values from the same regular expressions (bare')
    w('codes 0/1, yes/no and two-class values left out). Names: own `binomial()` (the one in `compare.py` strips the trailing "x " of genera ending in x, so')
    w('`binomial(\'Carex flacca\')` returned None, and lower-cases the genus; not used). Nothing of `compare.py` is imported, so no row is skipped for lacking a')
    w('lower bound. Traits: height (3106, 3107), leaf_length (144, 940), leaf_width (145), seed_length (27), fruit_length (918), fruit_width (917) as log10 m;')
    w('habit (42), woodiness (38; no model head: derive from habit), life_span (59), leaf_persistence (37), fruit_type (99).')
    w('Sizes: per dataset the median of its central values (single, mean, median, best estimate, species mean); the species value is the median over datasets of these,')
    w('so no big dataset (Tallo, 0.5 M rows) dominates. Species with only minimum/maximum/high/low rows are kept and marked `extreme-only` in the note.')
    w('Values outside 0.1 mm to 130 m (height) or 6 m (others) dropped. Categories: union over datasets (any-of), with the number of datasets per class in the note.')
    w('The old "10% of values equal an atlas bound" rule is replaced by this **named list of left-out datasets** (flora compilations, literature compilations, and')
    w('sources of our own); every other dataset is kept (field-measured ones: RAINFOR 34, GLOPNET 20, XFT 241, Laughlin 193, Fonseca/Wright 63, Neotropical 64, Tundra Trait Team,')
    w('China Plant Trait Database, Tallo, herbarium leaf-size sets, ...). Datasets that the old 10% rule flagged but which are measured data are therefore back in.')
    w('The reasons come from dataset names and reference texts only (many references are "unpub."); uncertain calls are listed in the report of the builder.\n')
    w('| dataset | name | rows left out | reason |')
    w('|---:|---|---:|---|')
    for d, e in S.get('try7_excluded_datasets', {}).items():
        w(f"| {d} | {e['name']} | {e['rows_left_out']:,} | {e['reason']} |")
    w('')
    w('Rows skipped by the other filters: ' + ', '.join(f'{k} {v:,}' for k, v in S.get('try7_skipped_rows', {}).items()) + '\n')
    table('try7.tsv', 'counts per trait')

    w('## D. iNaturalist observers\n')
    w('Unchanged: the existing field test. Table `local-corpora/trait-vision/field-test-v3.tsv` (columns observation, trait, class, taxon, photos; 19,185 labelled observations:')
    w('flower_colour 12,187, habit 4,690, leaf_arrangement 726, leaf_margin 635, leaf_complexity 494, fruit_colour 223, spines 230), written by `flopo2/traitvision/field_test.py`')
    w('from the observation fields, read by `baseline_v2.py` (observers\' test and training rows) and scored in `observer_tests.py`. Not copied here.\n')

    w('## E. GIFT 3 (`gift.tsv`)\n')
    w('From `external/gift` (class maps `VE.GIFT`, `VE.GIFT_SIZES`, plus 4.13.1 spines with both `yes`=present and `no`=absent). A GIFT record names all its sources in `references`;')
    w('**a record is left out if any of its references is on the list below.** Reference texts are normalised first (Unicode NFKC, all whitespace to one space,')
    w('zero-width characters removed), which fixes the old miss of ref 10129 (USDA "PLANTS Database" with a no-break space) and, with a case-sensitive match for "PLANTS Database",')
    w('the old false exclusion of ref 10199 (Fern & Fern, Useful Tropical Plants Database). The list = the `SHARED` pattern of `validate_external.py` (floras that are also ours; unchanged,')
    w('it still matches some regional checklists by words such as "Central Africa", "Tibet", "Kew Bulletin": that only costs rows) + named aggregators that pass on our floras:')
    w('WCSP 10193 (and thereby POWO), Engemann et al. 2016 (10280), TRY (10233), Zanne et al. 2014 (10190), LEDA (10191). Not left out although they are compilations: GlobalTreeSearch')
    w('(10321, 10598; tree lists, the largest `habit` supplier), Flora do Brasil, regional checklists. Palm records (PalmTraits, ref 10354) and island colour tables (island floras and the')
    w('Canary Islands flora ref 10342, traits flower and fruit colour) are kept and marked `PALM` / `ISLAND COLOUR TABLE` in the note so that they can be reported apart.')
    w('Habit classes GIFT expresses: herb, shrub, tree (value `other` and climbers dropped); substrate: epiphytic, terrestrial (`facultative` dropped).\n')
    w('| ref_ID | records left out | reference | reason |')
    w('|---:|---:|---|---|')
    for i, e in S.get('gift_excluded_references', {}).items():
        w(f"| {i} | {e['records_left_out']:,} | {e['text'][:110].replace('|', '/')} | {e['reason']} |")
    w('')
    w('Records left out per trait: ' + ', '.join(f'{k} {v:,}' for k, v in S.get('gift_records_left_out_per_trait', {}).items()) + '\n')
    table('gift.tsv', 'counts per trait')

    w('## F. Hand-built matrices (`west-africa.tsv`, `caribbean.tsv`, `palms.tsv`)\n')
    w('From `external/AutomaticTraitExtraction/LLM/Data/DataFrames` (Bonnet et al. 2005 West African savanna trees; Dutch Caribbean woody species; PalmTraits matrix of Kissling et al. 2019),')
    w('through the column and token maps of `validate_external.py` (`WEST`, `TOKENS`, `PALM_SIZES`). A cell of 1 gives a class; a species-trait pair is the set of its classes (any-of).')
    w('The note lists the classes the matrix can express. A missing 1 in a trait means unknown, not "none". Palm sizes (stem height, fruit length, width) as log10 m.\n')
    for fn, t in (('west-africa.tsv', 'West Africa'), ('caribbean.tsv', 'Caribbean'), ('palms.tsv', 'palms')):
        table(fn, t)

    w('## G. Presence and absence of organs (`absence.tsv`)\n')
    w('Organs: spines/thorns/prickles (`absent_spines`), petals, stipules, petiole (leaf petiolate against sessile), bracts, pappus, leaves. Source: the per-statement records of the atlas release')
    w('`local-corpora/saudi-flora/releases/20261202-0900/downloads/tsv/traits-<source>.tsv.gz` (all sources; the atlas annotations follow pattern 15, `docs/odp/15-absence-of-a-part.md`:')
    w('"stipules absent", "exstipulate", "apetalous", "aphyllous" and the privative words become the part with quality *present*, negated). (`pilot-assertions-v5.tsv` was not used: it has no')
    w('stipule, bract, pappus or petiole records.) Only species-rank records with status `accepted`. `value` per species and organ:')
    w('* `absent`: a record for the organ with negated=true and quality *present* (`petal absent`, `stipule absent`, ...); for spines also a negated spiny/thorny/prickly/armed on the whole plant,')
    w('  stem or branch ("unarmed", "spineless"); for the petiole a negated *present* on the petiole, a sessile leaf, or a negated petiolate leaf ("subsessile" gives no call).')
    w('* `present`: any non-negated record of the organ (a part with a shape, size or count: `petals 5`, `stipules ovate`, `petiole 2 cm`; for spines spine/thorn/prickle records not on fruit,')
    w('  calyx, flower, bract or inflorescence, or a spiny whole plant, stem or branch), for the petiole also a petiolate leaf, for leaves any leaf, lamina, leaflet or compound-leaf record.')
    w('* `conflict`: both calls exist (kept out of scoring).')
    w('Records qualified as variable (`presence` variable), by a frequency other than always/usually/mostly/generally/typically, by a stage or bearer state, by a qualified whole, or whose container is')
    w('a male/female/sterile part, are ignored; an absence stated for a container that is only part of the plant (leaf of the stem, bract of the peduncle, ...) is ignored.')
    w('The note gives the statement types, the sources for each call and the number of independent lineages (as in A; `total=` is the number of independent lineages over absent and present).')
    w('Sources counted include `wfo` and `powo-*` (the note shows them in the source lists, but lineage counts leave them out); a call with `total=0` rests on aggregators alone.')
    w('Species counted by the number of floras: see `2plus_lineages` below.\n')
    ac = S.get('absence_counts', {})
    if ac:
        w('| organ | absent (all) | present (all) | conflict | absent in labels | present in labels | absent photographed | present photographed | conflict photographed | absent, 2+ lineages, photographed | present, 2+ lineages, photographed |')
        w('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
        for t, c in sorted(ac.items()):
            g = lambda a, b: c.get(f'{a}|{b}', 0)
            w(f"| {t} | {g('all', 'absent'):,} | {g('all', 'present'):,} | {g('all', 'conflict'):,} | {g('in_labels', 'absent'):,} | {g('in_labels', 'present'):,} | "
              f"{g('photographed', 'absent'):,} | {g('photographed', 'present'):,} | {g('photographed', 'conflict'):,} | {g('photographed_2plus_lineages', 'absent'):,} | {g('photographed_2plus_lineages', 'present'):,} |")
        w('')
    w('Records skipped during the call: ' + ', '.join(f'{k} {v:,}' for k, v in S.get('absence_skipped_records', {}).items()) + '\n')
    (ctx.out / 'README.md').write_text('\n'.join(L) + '\n')
    print('README.md written')


STEPS = {'folds': folds, 'agreed': agreed, 'austraits': austraits, 'try7': try7, 'gift': gift, 'matrices': matrices, 'absence': absence, 'readme': readme}


def main(cmd, folder='local-corpora/trait-vision'):
    ctx = Ctx(folder)
    if cmd == 'all':
        for k in ('agreed', 'austraits', 'try7', 'gift', 'matrices', 'absence', 'folds', 'readme'):
            STEPS[k](ctx)
    else:
        STEPS[cmd](ctx)


if __name__ == '__main__':
    main(*sys.argv[1:])
