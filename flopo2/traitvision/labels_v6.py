"""Training labels of the trait-vision models rebuilt from the atlas release 20261202-0900 (plan: docs/flopo-trait-vision-plan-2026-12.md,
Phase 1 step 5 and the label part of Phase 2).

Writes, next to ``labels-v5.tsv`` in ``local-corpora/trait-vision``:

* ``labels-v6.tsv``          taxon genus family trait allowed rare sources reliability (the columns of labels-v5 plus ``reliability``)
* ``measure-labels-v4.tsv``  the format of measure-labels-v3.tsv (sizes, leaflet sizes, counts, leaf and leaflet area)
* ``counts-all-v4.tsv``      the format of counts-all.tsv (every counted plant part)
* ``labels-v6-report.json``  counts, fixes, the comparison with labels-v5

The statements are the per-statement records of the release (``downloads/tsv/traits-<source>.tsv.gz``; status ``accepted``, species rank,
no moss flora, vascular plants only per ``scope.py``; copies of descriptions are already left out of the release). The mapping from
statement to trait class is that of ``labels_extra.py`` and ``labels.py`` (copied here: same 26 traits, same classes), with these changes:

* the release has one record per statement with all its values (``quality_id`` joined by ``|``), a stage, a bearer state, a position or a
  region of the part as separate columns: a statement with any of them is a "context" statement and not general, as the position pass of
  ``scope.py`` did (``:ctx``); alternatives and continua count every value, a temporal transition ("green becoming red") its last value;
  a value with its own rare frequency (``alternative_frequencies``) is rare.
* fixes of the Opus audit (``extraction-judge-summary.json``, training-tests section 15): ``leaf_attachment`` drops statements of upper, lower,
  basal or cauline leaves; ``leaf_hair`` and ``fruit_colour`` drop young, immature, juvenile, unripe or caducous states; ``fruit_colour`` needs the
  fruit as the part and no other part (anther, hair, margin, ...) in the words, ``leaf_apex`` needs the leaf or its lamina (not the leaflet) and no
  lobe, tooth, stipule, bract, perianth part ... in the words. ``--no-fixes`` writes the labels without them (to measure what they remove).
* ``reliability`` (see ``reliability()``), in [0.4, 1.0].
* ``absent_<organ>`` traits (spines, petals, stipules, petiole, bracts, pappus, leaves) with the values ``present`` / ``absent``, from the explicit
  statements and with the rules of ``bench_refs.absence`` (called as it is); conflicts are left out.

    ~/.cache/flopo-venv/bin/python -m flopo2.traitvision.labels_v6 all local-corpora/trait-vision [--no-fixes] [--apex-leaflet]
    ... labels_v6 {scan,build,report} local-corpora/trait-vision

Scratch files: ``~/tmp/labels-v6/``.
"""
import collections
import csv
import gzip
import json
import math
import os
import re
import statistics
import sys
from multiprocessing import Pool
from pathlib import Path

from flopo2.traitvision import labels as L
from flopo2.traitvision import scope

csv.field_size_limit(10 ** 9)
REL = Path(os.environ.get('ATLAS_TSV', 'local-corpora/saudi-flora/releases/20261220-1900/downloads/tsv'))   # the tables of a release
SCR = Path(os.environ.get('LABELS_SCRATCH', os.path.expanduser('~/tmp/labels-v6')))
SKIP_SOURCES = {'all', 'fdac-genera', 'eflora-mfoc'}              # the sum, genus-level descriptions, the moss flora (scope.py)
RARE = {'rarely', 'sometimes', 'occasionally', 'seldom', 'rare'}
SPECIES = re.compile(r'^[A-Z][a-z-]+ [a-z-]+( (subsp|var|subvar|f|nothosubsp)\. [a-z-]+)?$')    # species, or infraspecific: folded to the binomial (names.py)
# ---------------------------------------------------------------------------------------------------------------- maps (copied from labels_extra.py)
LEAF = {'leaf', 'leaf lamina', 'leaflet'}
TEXTURE = {'coriaceous': 'coriaceous', 'subcoriaceous': 'coriaceous', 'increased thickness': 'coriaceous',
           'papyraceous': 'papery', 'chartaceous': 'papery',
           'membranous': 'membranous', 'herbaceous': 'membranous', 'decreased thickness': 'membranous',
           'fleshy': 'fleshy', 'succulent': 'fleshy'}
SPAN = {'annual life span': 'annual', 'biennial life span': 'biennial', 'perennial life span': 'perennial'}
PERSIST = {('whole plant', 'evergreen (plant)'): 'evergreen', ('whole plant', 'deciduous (plant)'): 'deciduous',
           ('leaf', 'deciduous (generic)'): 'deciduous', ('leaf', 'non-deciduous (any body part)'): 'evergreen'}
SHAPE = {'linear': 'linear', 'lanceolate': 'lanceolate', 'oblanceolate': 'lanceolate', 'elliptic': 'elliptic',
         'ovate': 'ovate', 'oblong': 'oblong', 'obovate': 'obovate', 'heart shaped': 'cordate',
         'orbicular': 'round', 'circular': 'round', 'round': 'round'}
HAIRY = {'pubescent hair', 'hairy', 'puberulous', 'tomentose', 'pilose', 'villous', 'hirsute', 'strigose', 'scabrous'}
APEX = {'acute (sensu botany)': 'acute', 'acuminate': 'acuminate', 'obtuse': 'obtuse', 'rounded': 'obtuse',
        'mucronate': 'mucronate', 'emarginate': 'emarginate'}
BASE = {'cuneate': 'cuneate', 'attenuate': 'cuneate', 'tapered': 'cuneate', 'heart shaped': 'cordate', 'rounded': 'rounded',
        'obtuse': 'rounded', 'truncated': 'truncate', 'decurrent': 'decurrent', 'clasping': 'clasping'}
ATTACH = {'sessile (sensu botany)': 'sessile', 'petiolate': 'petiolate'}
POSITION = {'basal': 'basal', 'rosulate': 'basal', 'cauline': 'cauline'}
POSTURE = {'erect': 'erect', 'ascending': 'ascending', 'decumbent': 'ascending', 'prostrate': 'prostrate',
           'procumbent': 'prostrate', 'creeping': 'prostrate', 'climbing': 'climbing'}
BRANCHING = {'branched': 'branched', 'unbranched': 'unbranched', 'simple': 'unbranched'}
STEM_SHAPE = {'terete': 'terete', 'cylindrical': 'terete', 'quadrangular': 'quadrangular', 'angular': 'angular',
              'trigonous': 'angular', 'ribbed': 'angular'}
FRUIT_SHAPE = {'spherical': 'globose', 'spheroid': 'globose', 'ovate': 'ovoid', 'obovoid': 'ovoid', 'elliptic': 'ovoid',
               'oblong': 'elongate', 'prolate': 'elongate', 'cylindrical': 'elongate', 'linear': 'elongate',
               'fusiform': 'elongate', 'flattened': 'flattened'}
FRUIT_TYPE = {'capsule', 'achene', 'legume', 'nut', 'berry', 'drupe', 'utricle capsule', 'follicle', 'caryopsis',
              'schizocarp', 'samara', 'silique'}
COROLLA = {'funnel-shaped': 'funnel', 'tubular': 'tubular', 'campanulate': 'bell', 'rotate': 'rotate',
           'salverform': 'salverform', 'urceolate': 'urn', 'bilabiate': 'two-lipped'}
INFL_POS = {'terminal': 'terminal', 'subterminal': 'terminal', 'axillary': 'axillary'}
SUBSTRATE = {'epiphytic': 'epiphytic', 'terrestrial': 'terrestrial'}
COUNTS = {'flower': 'n_flowers', 'stamen': 'n_stamens', 'petal': 'n_petals', 'corolla lobe': 'n_petals', 'tepal': 'n_petals',
          'perianth lobe': 'n_petals', 'sepal': 'n_sepals', 'calyx lobe': 'n_sepals', 'leaflet': 'n_leaflets', 'seed': 'n_seeds',
          'ray flower': 'n_ray_flowers', 'secondary leaf vein': 'n_veins',
          'lateral leaf vein': 'n_veins', 'style': 'n_styles', 'stigma': 'n_styles', 'carpel': 'n_carpels'}
FACTOR = {'linear': 0.85, 'lanceolate': 0.66, 'elliptic': 0.75, 'ovate': 0.68, 'oblong': 0.85, 'obovate': 0.68,
          'cordate': 0.70, 'round': 0.79}
# sizes (baseline_v2.RULES, with the corolla length left out as in labels_extra.RULES, plus leaflet sizes)
RULES = {('whole plant', 'height'): ('height', 'high'), ('stem', 'height'): ('height', 'high'),
         ('leaf lamina', 'length'): ('leaf_length', 'mid'), ('leaf', 'length'): ('leaf_length', 'mid'),
         ('leaf lamina', 'width'): ('leaf_width', 'mid'), ('leaf', 'width'): ('leaf_width', 'mid'),
         ('fruit', 'length'): ('fruit_length', 'mid'), ('fruit', 'width'): ('fruit_width', 'mid'), ('fruit', 'diameter'): ('fruit_width', 'mid'),
         ('seed', 'length'): ('seed_length', 'mid'), ('seed', 'diameter'): ('seed_length', 'mid'),
         ('petal', 'length'): ('petal_length', 'mid'),
         ('flower', 'diameter'): ('flower_diameter', 'mid'), ('corolla', 'diameter'): ('flower_diameter', 'mid'),
         ('leaflet', 'length'): ('leaflet_length', 'mid'), ('leaflet', 'width'): ('leaflet_width', 'mid')}
METRES = {'mm': 1e-3, 'cm': 1e-2, 'dm': 0.1, 'm': 1.0, 'µm': 1e-6, 'um': 1e-6, 'μm': 1e-6, 'in': 0.0254, 'ft': 0.3048}
ENT = re.compile(r'^(whole plant|leaf|leaf lamina|leaf margin|leaflet|flower|corolla|corolla lobe|petal|tepal|'     # extract.py
                 r'perianth|fruit|inflorescence|thorn|spine|prickle|leaf spine|stem)$|inflorescence$|fruit$')
ENT_M = re.compile(r'^(whole plant|stem|trunk|leaf|leaf lamina|leaflet|flower|corolla|petal|fruit|seed)$')            # extract_measures.py
# ---------------------------------------------------------------------------------------------------------------- fixes of the audit
POSITIONED = re.compile(r'\b(upper|lower|uppermost|lowermost|basal|cauline|caulinar|radical|stem[- ]leaves|rosette)\b', re.I)
YOUNG = re.compile(r'\b(young|immature|juvenile|unripe|caducous|early)\b', re.I)
FRUITWORD = re.compile(r'fruit|berr|drupe|capsule|pod\b|pods\b|legume|achene|akene|nut\b|nuts\b|nutlet|samara|follicle|silique|silicle|cone\b|utricle|pome|'
                       r'schizocarp|caryopsis|grain|mericarp|cypsela|loment|syncarp|infructescence|hip\b|fruiting', re.I)
OTHERPART = re.compile(r'\b(anther|stamen|filament|petal|sepal|calyx|corolla|perianth|tepal|leaf|leaves|stem|branch|twig|flower|inflorescence|bract|bracteole|'
                       r'hair|hairs|trichome|pedicel|peduncle|margin|margins|wing|wings|style|stigma|spathe|glume|lemma|palea|scale|scales|stipe|stalk)\b', re.I)
APEXOTHER = re.compile(r'\b(lobe|lobes|lobed|leaflet|leaflets|stipule|stipules|bract|bracts|spathe|sepal|sepals|petal|petals|calyx|corolla|segment|segments|'
                       r'pinna|pinnae|tooth|teeth|midrib|vein|veins|sheath|ligule|auricle|auricles)\b', re.I)


def strict_fruit(ent, text):
    if not (ent == 'fruit' or ent.endswith(' fruit')):
        return False
    return bool(FRUITWORD.search(text)) or not OTHERPART.search(text)


APEX_LEAFLET = False                                                       # --apex-leaflet: the apex of a leaflet counts (the audit's strict entity match: leaf or lamina only)


def strict_apex(ent, text):
    """Returns None when the statement passes, else the reason."""
    if ent not in ('leaf', 'leaf lamina') and not (APEX_LEAFLET and ent == 'leaflet'):
        return 'leaf_apex: entity is not the leaf or its lamina (leaflet)'
    return 'leaf_apex: words name another part (lobe, tooth, bract, ...)' if APEXOTHER.search(text) else None


def classes(ent, q, text, ctx, neg):
    """(trait, class) pairs of the statements of labels_extra.classes for one value label ``q`` (FINE variants dropped)."""
    if neg or ctx:
        return []
    out = []
    for part in q.split(' to ') if ' to ' in q else q.split(' - '):
        part = part.strip()
        part = L.FINER.get(part, part)
        if ent in LEAF and part in TEXTURE:
            out.append(('leaf_texture', TEXTURE[part]))
        if ent in ('leaf', 'leaf lamina') and part in SHAPE:
            out.append(('leaf_shape', SHAPE[part]))
        if ent == 'leaflet' and part in SHAPE:
            out.append(('leaflet_shape', SHAPE[part]))
        if ent == 'whole plant' and part in SPAN:
            out.append(('life_span', SPAN[part]))
        if (ent, part) in PERSIST:
            out.append(('leaf_persistence', PERSIST[ent, part]))
        if ent in LEAF or ent == 'stem':
            organ = 'stem' if ent == 'stem' else 'leaf'
            if part == 'glabrous' or part in HAIRY:
                out.append((organ + '_hair', 'glabrous' if part == 'glabrous' else 'hairy'))
        t80 = text[:80]                                                      # as in extract.py (80 characters)
        if ent in LEAF:
            if part in APEX and not re.search(r'\bbas', t80) and (part != 'rounded' or re.search(r'apex|apic|tip', t80)):
                out.append(('leaf_apex', APEX[part]))
            if part in BASE and not re.search(r'apex|apic|tip', t80) and (part not in ('rounded', 'obtuse', 'heart shaped') or re.search(r'\bbas', t80)):
                out.append(('leaf_base', BASE[part]))
        if ent in ('leaf', 'leaf lamina'):
            if part in ATTACH:
                out.append(('leaf_attachment', ATTACH[part]))
            if part in POSITION:
                out.append(('leaf_position', POSITION[part]))
        if ent in ('stem', 'whole plant') and part in POSTURE:
            out.append(('posture', POSTURE[part]))
        if ent == 'stem' and part in BRANCHING:
            out.append(('branching', BRANCHING[part]))
        if ent == 'stem' and part in STEM_SHAPE:
            out.append(('stem_shape', STEM_SHAPE[part]))
        if ent == 'whole plant' and part in SUBSTRATE:
            out.append(('substrate', SUBSTRATE[part]))
        if ent.endswith('fruit') and part in FRUIT_SHAPE:
            out.append(('fruit_shape', FRUIT_SHAPE[part]))
        if ent in ('corolla', 'flower', 'perianth') and part in COROLLA:
            out.append(('corolla_shape', COROLLA[part]))
        if (ent.endswith('inflorescence') or ent == 'flower') and part in INFL_POS:
            out.append(('flower_position', INFL_POS[part]))
    if ent.endswith(' fruit') and ent[:-6] in FRUIT_TYPE:
        out.append(('fruit_type', ent[:-6].replace('utricle capsule', 'utricle')))
    return out


# ---------------------------------------------------------------------------------------------------------------- scan
KEEP = ['taxon_name', 'family', 'entity_id', 'entity_label', 'quality_id', 'quality_label', 'value_operator', 'attribute_id', 'relation', 'from_value_id',
        'to_value_id', 'to_value_label', 'negated', 'frequency', 'alternative_frequencies', 'qualifier', 'stage_label', 'bearer_state_label',
        'positioned_part_id', 'scope_id', 'whole_id', 'specimen_condition', 'presence', 'container_label', 'low', 'high', 'unit_symbol', 'source_text']


def scan(path):
    """One release table -> ~/tmp/labels-v6/scan/<source>.tsv.gz: accepted species-rank records of the plant parts the labels use
    (non-numeric ones; numeric sizes; counts)."""
    src = path.name[len('traits-'):-len('.tsv.gz')]
    out = SCR / 'scan' / f'{src}.tsv.gz'
    if out.exists():
        return src, None
    n, kept = collections.Counter(), 0
    with gzip.open(path, 'rt') as f, gzip.open(str(out) + '.part', 'wt') as o:
        head = f.readline().rstrip('\n').split('\t')
        ix = {h: i for i, h in enumerate(head)}
        cols = [ix[k] for k in KEEP] + [ix['status'], ix['record']]
        o.write('\t'.join(KEEP) + '\n')
        for line in f:
            v = line.rstrip('\n').split('\t')
            if len(v) < len(head):
                v += [''] * (len(head) - len(v))
            n['rows'] += 1
            if v[ix['status']] != 'accepted':
                continue
            name = v[ix['taxon_name']]
            if not SPECIES.match(name):
                n['not species rank'] += 1
                continue
            ent = v[ix['entity_label']]
            numeric = bool(v[ix['low']] or v[ix['high']])
            if numeric:
                if not ((ENT_M.match(ent) and v[ix['quality_label']] in ('length', 'width', 'height', 'diameter') and v[ix['unit_symbol']] in METRES)
                        or v[ix['unit_symbol']] == 'count'):
                    continue
            elif not (ENT.search(ent) and v[ix['quality_id']]):
                continue
            if scope.skip({'taxon': name, 'taxon_family': v[ix['family']]}, src):
                n['out of scope'] += 1
                continue
            o.write('\t'.join(v[i] for i in cols[:len(KEEP)]) + '\n')
            kept += 1
    os.rename(str(out) + '.part', out)
    return src, kept


def scan_all():
    (SCR / 'scan').mkdir(parents=True, exist_ok=True)
    files = [p for p in sorted(REL.glob('traits-*.tsv.gz')) if p.name[len('traits-'):-len('.tsv.gz')] not in SKIP_SOURCES]
    with Pool(12) as pool:
        for src, kept in pool.imap_unordered(scan, sorted(files, key=lambda p: -p.stat().st_size)):
            print('scanned', src, kept, flush=True)


# ---------------------------------------------------------------------------------------------------------------- build
def reliability(lineages, aggregator, agreement=None):
    """Reliability of a species-trait label in [0.4, 1.0].

    n = number of independent flora lineages that state it (bench_refs.lineage: WFO and powo-* are aggregators and are not counted;
    Flora of China, Flora Zambesiaca and USDA families, Plazi and PhytoKeys count once each), plus 0.5 when an aggregator also states it.
    rel = 1 - 0.6 * 0.5 ** n   (n = 0.5: 0.58; 1: 0.70; 1.5: 0.79; 2: 0.85; 3: 0.925; many: 1.0).
    ``agreement`` (share of the species-trait's statements that the second model, GLM-5.3-Flash, also finds; None when there is no such mark, as in
    this release): rel *= 0.6 + 0.4 * agreement, clipped to [0.4, 1.0]."""
    n = lineages + (0.5 if aggregator else 0.0)
    rel = 1 - 0.6 * 0.5 ** n
    if agreement is not None:
        rel *= 0.6 + 0.4 * agreement
    return min(1.0, max(0.4, rel))


def rows_of(src):
    with gzip.open(SCR / 'scan' / f'{src}.tsv.gz', 'rt') as f:
        head = f.readline().rstrip('\n').split('\t')
        for line in f:
            v = line.rstrip('\n').split('\t')
            v += [''] * (len(head) - len(v))
            yield dict(zip(head, v))


def aliases(folder, photo):
    """Release name -> the name the photographs carry, for species the release names differently from WCVP at the time of the photograph names
    (``taxon-names-v3.tsv``, ``inat-names-v3.tsv``): through the names each flora printed for the taxon (``taxon-names.tsv.gz``). Only when the release
    binomial is not a photographed species and exactly one printed name leads to a photographed one."""
    v3 = {r['taxon']: r['accepted'] for r in csv.DictReader(open(folder / 'taxon-names-v3.tsv'), delimiter='\t')}
    iri = {r['taxon']: r['name'] for r in csv.DictReader(gzip.open(REL / 'taxa.tsv.gz', 'rt'), delimiter='\t', quoting=csv.QUOTE_NONE)}
    cand = collections.defaultdict(set)
    for r in csv.DictReader(gzip.open(REL / 'taxon-names.tsv.gz', 'rt'), delimiter='\t', quoting=csv.QUOTE_NONE):
        name = iri.get(r['taxon'])
        if not name or len(name.split()) < 2 or ' '.join(name.split()[:2]) in photo:
            continue
        p = r['printed_name']
        for x in (p, ' '.join(p.split()[:2])):
            if v3.get(x) in photo:
                cand[name].add(v3[x])
    out = {n: next(iter(c)) for n, c in cand.items() if len(c) == 1}
    out.update({' '.join(n.split()[:2]): c for n, c in list(out.items()) if len(n.split()) > 2 and ' '.join(n.split()[:2]) not in out})
    return out


def build(folder, fixes=True):
    from flopo2.traitvision import bench_refs as B
    folder = Path(folder)
    sup = L.ontology()
    photo = {l.split('\t', 1)[0] for l in gzip.open(folder / 'baseline-v6' / 's0' / 'species-pred.tsv.gz', 'rt') if l.split('\t', 2)[1] == 'height'}
    alias = aliases(folder, photo)
    print('aliases to the photograph names', len(alias), flush=True)

    def acc(raw):                                                          # (name, tier): tier 1 = a non-autonym infraspecific record, used only where the species has no own
        w = raw.split()
        name = alias.get(raw) or alias.get(' '.join(w[:2])) or ' '.join(w[:2])
        return name, (0 if len(w) == 2 or w[-1] == w[1] else 1)
    allowed, rare, by_src, family = (collections.defaultdict(set), collections.defaultdict(set),
                                     collections.defaultdict(lambda: collections.defaultdict(set)), {})
    nofix = collections.defaultdict(set)                                   # (taxon, trait) -> classes without the fixes (to count what they remove)
    stat = collections.Counter()
    vals, srcs = collections.defaultdict(list), collections.defaultdict(set)
    ends = collections.defaultdict(lambda: ([], []))
    cnt_rows = []
    srclist = sorted(p.name[:-len('.tsv.gz')] for p in (SCR / 'scan').glob('*.tsv.gz'))
    for src in srclist:
        for r in rows_of(src):
            t, tier = acc(r['taxon_name'])
            tk = t + '\0' if tier else t                                   # key of the tier
            ent = r['entity_label']
            neg = r['negated'] == 'true'
            ctx = bool(r['stage_label'] or r['bearer_state_label'] or r['positioned_part_id'] or r['scope_id'] or r['whole_id'] or r['specimen_condition'])
            freq = r['frequency'] if r['frequency'] else 'unspecified'
            text = r['source_text'][:200]
            if r['low'] or r['high']:
                lo = float(r['low']) if r['low'] else None
                hi = float(r['high']) if r['high'] else None
                if r['unit_symbol'] == 'count':                           # counts-all-v4.tsv and the count labels
                    if neg:
                        continue
                    cnt_rows.append((t, r['family'], 'species', src, r['entity_id'].replace(':', '_'), ent, r['low'].rstrip('0').rstrip('.') if r['low'] else '',
                                     r['high'].rstrip('0').rstrip('.') if r['high'] else '', r['qualifier'] or 'exact', freq, 'ctx' if ctx else '', text[:60]))
                    k = COUNTS.get(ent)
                    if not k or ctx or r['frequency'] in RARE:
                        continue
                    if k == 'n_ray_flowers' and r['family'] not in ('Asteraceae', 'Compositae'):
                        continue
                    v = (lo + hi) / 2 if lo is not None and hi is not None else (hi if hi is not None else lo)
                    if 0.5 <= v <= 2000:
                        vals[tk, k].append(math.log10(v)); srcs[tk, k].add(src)
                        a, b = (lo, hi) if lo is not None and hi is not None and 0.5 <= lo <= hi else (v, v)
                        ends[tk, k][0].append(math.log10(a)); ends[tk, k][1].append(math.log10(b))
                    continue
                rule = RULES.get((ent, r['quality_label']))
                if not rule or neg or ctx:
                    continue
                m = METRES[r['unit_symbol']]
                lo = lo * m if lo is not None else None
                hi = hi * m if hi is not None else None
                if rule[1] == 'high':
                    v = hi if hi is not None else lo
                else:
                    v = math.sqrt(lo * hi) if lo and hi else (hi if hi is not None else lo)
                if v and 1e-4 <= v <= (130 if rule[0] == 'height' else 6):
                    vals[tk, rule[0]].append(math.log10(v)); srcs[tk, rule[0]].add(src)
                    a, b = (lo, hi) if rule[1] == 'mid' and lo and hi and lo <= hi else (v, v)
                    ends[tk, rule[0]][0].append(math.log10(a)); ends[tk, rule[0]][1].append(math.log10(b))
                continue
            # ---- categorical statement: one (id, label) per value
            ids, labs = r['quality_id'].split('|'), r['quality_label'].split('|')
            if r['relation'] == 'temporal_transition':                    # "green becoming red": the state the part ends in
                ids, labs = [r['to_value_id']], [r['to_value_label']]
            if len(ids) != len(labs):
                labs = (labs + [''] * len(ids))[:len(ids)]
            alt = dict(p.split('=', 1) for p in r['alternative_frequencies'].split('|') if '=' in p)
            attr = r['attribute_id'].replace(':', '_')
            if L.PRESENT in [i.replace(':', '_') for i in ids]:
                attr = L.PRESENT
            for qid, ql in zip(ids, labs):
                qid_ = qid.replace(':', '_')
                is_rare = r['frequency'] in RARE or alt.get(qid) in RARE
                row = {'entity': ent, 'attr': attr or qid_, 'values': qid_, 'text': text[:80].lower(), 'negated': '1' if neg else '0',
                       'operator': 'atomic:ctx' if ctx else 'atomic'}
                found = classes(ent, ql, text, ctx, neg) + L.classes(row, sup)
                tl = text.lower()
                for trait, c in found:
                    nofix[t, trait].add(c) if not is_rare else None
                    if fixes:
                        why = None
                        if trait == 'leaf_attachment' and POSITIONED.search(text):
                            why = 'leaf_attachment: upper/lower/basal/cauline leaves'
                        elif trait in ('leaf_hair', 'fruit_colour') and YOUNG.search(text):
                            why = f'{trait}: young/immature/caducous'
                        elif trait == 'fruit_colour' and not strict_fruit(ent, text):
                            why = 'fruit_colour: not the fruit'
                        elif trait == 'leaf_apex' and strict_apex(ent, text):
                            why = strict_apex(ent, text)
                        if why:
                            stat[why] += 1
                            continue
                    family.setdefault(t, r['family'])
                    if is_rare:
                        rare[tk, trait].add(c)
                    else:
                        allowed[tk, trait].add(c); by_src[tk, trait][src].add(c)
    for d in (allowed, vals):                                              # tier 1 (non-autonym infraspecific records) only where the species has nothing of its own
        for k in [k for k in d if k[0].endswith('\0')]:
            b = (k[0][:-1], k[1])
            stat['tier-1 sets ' + ('not needed' if b in d else 'used')] += 1
            if b not in d:
                d[b] = d[k]
                for e in ((by_src, rare) if d is allowed else (srcs, ends)):
                    if k in e:
                        e[b] = e[k]
            del d[k]
    # ---- absence (bench_refs.absence, as it is)
    absrows = []

    class FakeCtx:
        out = SCR / 'absence-out'
        stats = {}
        label_taxa = photo_taxa = set()
        acc = staticmethod(lambda t: alias.get(t) or t)

        def write(self, fname, rows, notes=None):
            absrows.extend(rows)
    FakeCtx.out.mkdir(parents=True, exist_ok=True)
    B.absence(FakeCtx())
    # ---- family override: the folds of the benchmark (bench-v1/refs/folds.tsv.gz) fix the family of every taxon they list
    fam_fold = {}
    with gzip.open(folder / 'bench-v1' / 'refs' / 'folds.tsv.gz', 'rt') as f:
        for r in csv.DictReader(f, delimiter='\t'):
            fam_fold[r['taxon']] = r['family']
    gfam = collections.defaultdict(collections.Counter)
    for t, fa in fam_fold.items():
        if fa:
            gfam[t.split()[0]][fa] += 1
    for t in list(family):
        if t in fam_fold:
            family[t] = fam_fold[t]
    # ---- labels
    out_rows = []
    count = collections.Counter()
    for (t, trait), cls in sorted(allowed.items()):
        if trait == 'leaflet_shape' or (trait == 'spines' and cls == {'present', 'absent'}):
            continue
        s = by_src[t, trait]
        lins = {B.lineage(x) for x in s if not B.is_aggregator(x)}
        agg = any(B.is_aggregator(x) for x in s)
        out_rows.append((t, t.split()[0], family[t], trait, '|'.join(sorted(cls)), '|'.join(sorted(rare.get((t, trait), set()) - cls)),
                         '|'.join(sorted(s)), f'{reliability(len(lins), agg):.3f}'))
    for t, trait, _, value, _, note in absrows:
        if value == 'conflict':
            continue
        srcs_ = set()
        for m in re.finditer(r'(?:absent in|present in) \d+ (?:source\(s\) )?\[([^\]]*)\]', note):
            srcs_ |= set(filter(None, m.group(1).split('|')))
        fa = fam_fold[t] if t in fam_fold else (family.get(t) or (gfam[t.split()[0]].most_common(1)[0][0] if gfam.get(t.split()[0]) else ''))   # folds.tsv fixes the family (also an empty one) of its taxa
        lins = {B.lineage(x) for x in srcs_ if not B.is_aggregator(x)}
        out_rows.append((t, t.split()[0], fa, trait, value, '', '|'.join(sorted(srcs_)), f"{reliability(len(lins), any(B.is_aggregator(x) for x in srcs_)):.3f}"))
    out_rows.sort(key=lambda r: (r[0], r[3]))
    with open(folder / 'labels-v6.tsv', 'w') as f:
        f.write('taxon\tgenus\tfamily\ttrait\tallowed\trare\tsources\treliability\n')
        for r in out_rows:
            f.write('\t'.join(r) + '\n')
    # ---- sizes and counts
    med = {k: statistics.median(v) for k, v in vals.items()}
    factor = lambda t, trait: math.log10(statistics.mean(FACTOR[c] for c in allowed[t, trait]) if allowed.get((t, trait)) else 0.7)
    for t in {t for t, _ in med}:
        for part, shape in (('leaf', 'leaf_shape'), ('leaflet', 'leaflet_shape')):
            if (t, part + '_length') in med and (t, part + '_width') in med:
                med[t, part + '_area'] = med[t, part + '_length'] + med[t, part + '_width'] + factor(t, shape)
                vals[t, part + '_area'] = [0]; srcs[t, part + '_area'] = srcs[t, part + '_length'] | srcs[t, part + '_width']
    with open(folder / 'measure-labels-v4.tsv', 'w') as f:
        f.write('taxon\ttrait\tlog10_m\tstatements\tsources\tlow\thigh\n')
        for (t, k), v in sorted(med.items()):
            a, b = (statistics.median(ends[t, k][0]), statistics.median(ends[t, k][1])) if (t, k) in ends else (v, v)
            f.write(f'{t}\t{k}\t{v:.4f}\t{len(vals[t, k])}\t{len(srcs[t, k])}\t{min(a, v):.4f}\t{max(b, v):.4f}\n')
    with open(folder / 'counts-all-v4.tsv', 'w') as f:
        f.write('taxon\tfamily\trank\tsource\tpo_id\tentity\tlow\thigh\tqualifier\tfrequency\tctx\ttext\n')
        for r in cnt_rows:
            f.write('\t'.join(x.replace('\t', ' ') for x in r) + '\n')
    lost = collections.Counter()                                          # species-trait labels and classes that exist only without the fixes
    if fixes:
        for (t, trait), cls in nofix.items():
            have = allowed.get((t, trait), set())
            if cls and not have:
                lost[trait, 'species-trait labels lost'] += 1
            lost[trait, 'classes lost'] += len(cls - have)
    (SCR / 'build-stats.json').write_text(json.dumps({'fix_statements_dropped': dict(stat), 'lost': {f'{a}|{b}': n for (a, b), n in lost.items()},
                                                      'rows': len(out_rows), 'measure_keys': len(med), 'count_rows': len(cnt_rows), 'fixes': fixes}, indent=1))
    print('labels-v6 rows', len(out_rows), 'measure rows', len(med), 'count statements', len(cnt_rows), 'fix drops', dict(stat))


# ---------------------------------------------------------------------------------------------------------------- report
def report(folder, new='labels-v6.tsv', old='labels-v5.tsv'):
    folder = Path(folder)

    def read(name):
        d = collections.defaultdict(dict)
        for r in csv.DictReader(open(folder / name), delimiter='\t'):
            d[r['trait']][r['taxon']] = set(r['allowed'].split('|'))
        return d
    a, b = read(old), read(new)
    photo = {l.split('\t', 1)[0] for l in gzip.open(folder / 'baseline-v6' / 's0' / 'species-pred.tsv.gz', 'rt') if l.split('\t', 2)[1] == 'height'}
    rep = {}
    for trait in sorted(set(a) | set(b)):
        x, y = a.get(trait, {}), b.get(trait, {})
        cx, cy = collections.Counter(c for s in x.values() for c in s), collections.Counter(c for s in y.values() for c in s)
        common = set(x) & set(y)
        rep[trait] = {'v5_species': len(x), 'v6_species': len(y), 'gained': len(set(y) - set(x)), 'lost': len(set(x) - set(y)),
                      'v5_photographed': len(set(x) & photo), 'v6_photographed': len(set(y) & photo), 'same_set': sum(x[t] == y[t] for t in common),
                      'changed_set': sum(x[t] != y[t] for t in common), 'classes_v5': dict(cx), 'classes_v6': dict(cy)}
    old_ = json.loads((SCR / 'build-stats.json').read_text()) if (SCR / 'build-stats.json').exists() else {}
    rep['_build'] = old_
    (folder / 'labels-v6-report.json').write_text(json.dumps(rep, indent=1) + '\n')
    print(f"{'trait':20s} {'v5':>8s} {'v6':>8s} {'gain':>7s} {'lost':>7s} {'v5 ph':>7s} {'v6 ph':>7s} {'chg':>7s}")
    for t, r in rep.items():
        if t != '_build':
            print(f"{t:20s} {r['v5_species']:8d} {r['v6_species']:8d} {r['gained']:7d} {r['lost']:7d} {r['v5_photographed']:7d} {r['v6_photographed']:7d} {r['changed_set']:7d}")


def main(cmd, folder='local-corpora/trait-vision', *flags):
    global APEX_LEAFLET
    fixes = '--no-fixes' not in flags
    APEX_LEAFLET = '--apex-leaflet' in flags
    if cmd in ('scan', 'all'):
        scan_all()
    if cmd in ('build', 'all'):
        build(folder, fixes)
    if cmd in ('report', 'all'):
        report(folder)


if __name__ == '__main__':
    main(*sys.argv[1:])
