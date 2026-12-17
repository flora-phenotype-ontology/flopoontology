"""Scorer of the frozen benchmark traitbench-v1 (plan 2026-12, Phase 0, "Measures").

    ~/.cache/flopo-venv/bin/python bench.py RUN_DIR [RUN_DIR ...] --refs DIR --out OUT_DIR [--boot 1000] [--compare BASELINE_RUN]

RUN_DIR holds ``species-pred.tsv.gz`` (taxon, trait, photographs, values), ``baseline-v2.json`` and optionally
``split.txt`` (``genus`` or ``family``, default genus). Several RUN_DIRs are the seeds of one arm (runs with different
split.txt are scored as separate arms). REFS holds ``*.tsv`` reference sets (taxon trait kind value source note) and
``folds.tsv``. Writes OUT_DIR/bench.json and OUT_DIR/bench.md. See bench_README.md.

Resampling is over species (all reference rows of a species move together); the same resampling is used for every run,
seed and baseline, so differences are paired.
"""
import argparse
import collections
import csv
import gzip
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

NBIN = 15
COVERAGES = list(range(10, 101, 10))

# trait names of the references -> trait names of the predictions
TRAIT_ALIAS = {
    'plant_height': 'height', 'height_of_plant': 'height', 'leaf_len': 'leaf_length', 'leaf_wid': 'leaf_width',
    'lifespan': 'life_span', 'life_cycle': 'life_span', 'life_form': 'habit', 'growth_form': 'habit',
    'flower_color': 'flower_colour', 'fruit_color': 'fruit_colour', 'seed_len': 'seed_length',
    'petal_len': 'petal_length', 'flower_size': 'flower_diameter', 'leaf_phyllotaxy': 'leaf_arrangement',
    'phyllotaxy': 'leaf_arrangement', 'leaf_pubescence': 'leaf_hair', 'stem_pubescence': 'stem_hair',
    'petal_number': 'n_petals', 'sepal_number': 'n_sepals', 'stamen_number': 'n_stamens', 'seed_number': 'n_seeds',
    'leaflet_number': 'n_leaflets', 'carpel_number': 'n_carpels', 'style_number': 'n_styles',
    'flower_number': 'n_flowers', 'number_of_petals': 'n_petals', 'number_of_stamens': 'n_stamens',
    'number_of_leaflets': 'n_leaflets', 'number_of_sepals': 'n_sepals', 'number_of_seeds': 'n_seeds',
}
CLASS_ALIAS = {}          # (trait, reference class) -> prediction class, filled when real mismatches are found
UNIT = {'mm': 1e-3, 'cm': 1e-2, 'm': 1.0}


def norm(s):
    return re.sub(r'[\s\-]+', '_', s.strip().lower())


# ---------------------------------------------------------------- predictions

class Pred:
    """Predictions of one run, restricted to the (taxon, trait) pairs the references ask for."""

    def __init__(self, folder, taxa_by_trait):
        self.folder = Path(folder)
        self.split = 'genus'
        f = self.folder / 'split.txt'
        self.split_recorded = f.exists()
        if f.exists():
            self.split = f.read_text().split()[0].strip().lower()
        self.cat, self.num, self.classes, self.kind = {}, {}, {}, {}
        self.traits_present = set()
        want = {t: set(v) for t, v in taxa_by_trait.items()}
        with gzip.open(self.folder / 'species-pred.tsv.gz', 'rt') as fh:
            fh.readline()
            for line in fh:
                t, tr, _n, v = line.rstrip('\n').split('\t', 3)
                if tr not in self.kind:
                    self.kind[tr] = 'cat' if '=' in v else 'num'
                    self.traits_present.add(tr)
                w = want.get(tr)
                if w is None or t not in w:
                    continue
                if self.kind[tr] == 'num':
                    self.num.setdefault(tr, {})[t] = float(v)
                else:
                    d = {}
                    for kv in v.split(';'):
                        k, _, x = kv.rpartition('=')
                        d[norm(k)] = float(x)
                    self.cat.setdefault(tr, {})[t] = d
        for tr, d in self.cat.items():
            cl = []
            for p in d.values():
                for k in p:
                    if k not in cl:
                        cl.append(k)
            self.classes[tr] = sorted(cl)
        meta = self.folder / 'baseline-v2.json'
        self.meta = json.load(open(meta)) if meta.exists() else {}


# ---------------------------------------------------------------- references

def load_refs(refs, log):
    sets = {}
    folds = {}
    for f in sorted(list(Path(refs).glob('*.tsv')) + list(Path(refs).glob('*.tsv.gz'))):
        op = (lambda: gzip.open(f, 'rt')) if f.suffix == '.gz' else (lambda: open(f))
        stem = f.name.split('.')[0]
        if stem == 'folds':
            for r in csv.DictReader(op(), delimiter='\t'):
                folds[r['taxon']] = r
            continue
        rows = list(csv.DictReader(op(), delimiter='\t', quoting=csv.QUOTE_NONE))
        sets[stem] = rows
    log.append(f'reference sets: {", ".join(f"{k} ({len(v)} rows)" for k, v in sets.items()) or "none"}; folds.tsv: {len(folds)} taxa')
    return sets, folds


def parse_num(value, trait, note):
    """Reference number -> log10 of the prediction's unit (metres for lengths, a count for n_*). None if unusable."""
    m = re.match(r'^\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*([a-zA-Z]*)\s*$', value)
    if not m:
        return None
    x, u = float(m.group(1)), m.group(2).lower()
    if not u:
        mu = re.search(r'unit\s*=\s*(mm|cm|m)\b', note or '')
        u = mu.group(1) if mu else ''
    return x, u


def map_set(name, rows, pred_traits_kind, log):
    """Rows of one reference set -> per-trait lists with mapped trait / class / unit; logs what was mapped and dropped."""
    out = collections.defaultdict(lambda: {'kind': None, 'rows': []})
    dropped = collections.Counter()
    mapped = collections.Counter()
    for r in rows:
        tr0, kind, val = r['trait'].strip(), r['kind'].strip().lower(), r['value'].strip()
        tr = norm(tr0)
        unit = None
        mu = re.match(r'^(.*)_(mm|cm|m)$', tr)
        if kind == 'num' and mu and mu.group(1) not in ('',):
            tr, unit = mu.group(1), mu.group(2)
        tr = TRAIT_ALIAS.get(tr, tr)
        if tr != norm(tr0):
            mapped[f'{tr0} -> {tr}'] += 1
        if kind == 'bin':
            key = tr if tr.startswith('absent_') else 'absent_' + tr
        else:
            key = tr
        pk = pred_traits_kind.get(key)
        if kind in ('cat', 'num') and pk is None:
            dropped[f'trait {tr0}: no prediction for {key}'] += 1
            continue
        if kind == 'cat' and pk != 'cat' or kind == 'num' and pk != 'num':
            dropped[f'trait {tr0}: kind {kind} but prediction is {pk}'] += 1
            continue
        e = out[key]
        e['kind'] = kind
        if kind == 'cat':
            vs = [CLASS_ALIAS.get((key, norm(v)), norm(v)) for v in val.split(';') if v.strip()]
            if vs:
                e['rows'].append((r['taxon'], vs))
        elif kind == 'num':
            pn = parse_num(val, tr, r.get('note'))
            if pn is None:
                dropped[f'trait {tr0}: unreadable number'] += 1
                continue
            x, u = pn
            if (r.get('note') or '').startswith('log10'):   # value already in log10 of the prediction's unit
                e['rows'].append((r['taxon'], x))
                continue
            u = u or unit or ''
            is_count = key.startswith('n_')
            if is_count:
                f = 1.0
            else:
                f = UNIT.get(u or 'm')
                if f is None:
                    dropped[f'trait {tr0}: unit {u}'] += 1
                    continue
                mapped[f'{tr0}: unit {u or "m (assumed)"}'] += 1
            if x * f <= 0:
                dropped[f'trait {tr0}: non-positive value'] += 1
                continue
            e['rows'].append((r['taxon'], float(np.log10(x * f))))
        elif kind == 'bin':
            v = val.lower()
            if v in ('present', '1', 'true', 'yes'):
                y = 1
            elif v in ('absent', '0', 'false', 'no'):
                y = 0
            else:
                dropped[f'trait {tr0}: unreadable bin value {val}'] += 1
                continue
            e['rows'].append((r['taxon'], y))
        else:
            dropped[f'kind {kind}'] += 1
    for k, v in mapped.items():
        log.append(f'[{name}] mapped {k} ({v} rows)')
    for k, v in dropped.items():
        log.append(f'[{name}] dropped {k} ({v} rows)')
    return out


# ---------------------------------------------------------------- bundles (arrays of one trait of one set under one run)

def bundle_cat(pred, trait, rows, log, setname):
    classes = pred.classes.get(trait)
    N = len(rows)
    if not classes:
        return None
    K = len(classes)
    cidx = {c: i for i, c in enumerate(classes)}
    P = np.zeros((N, K))
    T = np.zeros((N, K))
    eff = np.zeros(N, int)
    valid = np.zeros(N, bool)
    inset = np.zeros(N, bool)
    unk = collections.Counter()
    d = pred.cat[trait]
    keep = np.ones(N, bool)
    for i, (t, vs) in enumerate(rows):
        ok = [v for v in vs if v in cidx]
        for v in vs:
            if v not in cidx:
                unk[v] += 1
        if not ok:
            keep[i] = False
            continue
        p = d.get(t)
        for v in ok:
            T[i, cidx[v]] = 1.0 / len(ok)
        eff[i] = cidx[ok[0]]
        if p is None:
            continue
        valid[i] = True
        for k, x in p.items():
            P[i, cidx[k]] = x
        top = int(P[i].argmax())
        inset[i] = T[i, top] > 0
        eff[i] = top if inset[i] else cidx[ok[0]]
    top = P.argmax(1)
    return dict(kind='cat', K=K, P=P, T=T, eff=eff, top=top, conf=P.max(1), hit=inset, valid=valid & keep, keep=keep,
                classes=classes, unknown=unk)


def bundle_num(pred, trait, rows):
    d = pred.num.get(trait, {})
    x = np.array([d.get(t, np.nan) for t, _ in rows])
    y = np.array([v for _, v in rows])
    return dict(kind='num', x=x, y=y, valid=np.isfinite(x))


def bundle_bin(pred, trait, rows, number_is):
    """Probability of presence of the organ."""
    p = np.full(len(rows), np.nan)
    if pred.kind.get(trait) == 'num':
        d = pred.num.get(trait, {})
        for i, (t, _) in enumerate(rows):
            if t in d:
                p[i] = d[t] if number_is == 'presence' else 1 - d[t]
    else:
        d = pred.cat.get(trait, {})
        for i, (t, _) in enumerate(rows):
            if t in d:
                q = d[t]
                if 'present' in q:
                    p[i] = q['present']
                elif 'absent' in q:
                    p[i] = 1 - q['absent']
    y = np.array([v for _, v in rows], float)
    return dict(kind='bin', p=p, y=y, valid=np.isfinite(p))


# ---------------------------------------------------------------- metrics, vectorised over bootstrap weights

def _safe(a, b):
    with np.errstate(divide='ignore', invalid='ignore'):
        return np.where(b > 0, a / np.where(b > 0, b, 1), np.nan)


def m_cat(d, W):
    n = W.sum(1)
    K = d['K']
    E = np.zeros((len(d['eff']), K)); E[np.arange(len(E)), d['eff']] = 1
    Pc = np.zeros_like(E); Pc[np.arange(len(E)), d['top']] = 1
    corr = (d['top'] == d['eff'])
    den = W @ E
    rec = _safe(W @ (E * corr[:, None]), den)
    ba = np.nanmean(np.where(den > 0, rec, np.nan), axis=1)
    pden = W @ Pc
    f1 = _safe(2 * (W @ (E * corr[:, None])), den + pden)
    f1 = np.nanmean(np.where(den + pden > 0, f1, np.nan), axis=1)
    conf = d['conf']
    b = np.minimum((conf * NBIN).astype(int), NBIN - 1)
    Bm = np.zeros((len(conf), NBIN)); Bm[np.arange(len(conf)), b] = 1
    cnt = W @ Bm
    acc = W @ (Bm * d['hit'][:, None])
    cf = W @ (Bm * conf[:, None])
    ece = np.abs(acc - cf).sum(1) / n
    brier_row = ((d['P'] - d['T']) ** 2).sum(1)
    return {'balanced_accuracy': ba, 'hit_in_set': (W @ d['hit']) / n, 'macro_f1': f1, 'ece': ece,
            'brier': (W @ brier_row) / n}


def m_num(d, W):
    n = W.sum(1)
    m = np.flatnonzero(W.sum(0) >= 0)          # all columns; zero weight excluded below by caller mask
    x, y = d['x'], d['y']
    mk = W.max(0) > 0
    rx = np.zeros(len(x)); ry = np.zeros(len(x))
    ok = np.isfinite(x) & mk
    if ok.sum() > 1:
        rx[ok] = rankdata(x[ok]); ry[ok] = rankdata(y[ok])
    mx, my = W @ rx / n, W @ ry / n
    cov = W @ (rx * ry) / n - mx * my
    vx = W @ (rx * rx) / n - mx ** 2
    vy = W @ (ry * ry) / n - my ** 2
    with np.errstate(invalid='ignore', divide='ignore'):
        rho = cov / np.sqrt(vx * vy)
    e = np.abs(np.where(ok, x - y, 0))
    idx = np.flatnonzero(ok)
    order = idx[np.argsort(e[idx])]
    cs = np.cumsum(W[:, order], axis=1)
    pos = (cs >= 0.5 * n[:, None]).argmax(1)
    med = e[order][pos]
    return {'spearman': rho, 'median_abs_log10_error': med}


def m_bin(d, W):
    n = W.sum(1)
    p, y = d['p'], d['y']
    ok = np.isfinite(p) & (W.max(0) > 0)
    idx = np.flatnonzero(ok)
    # AUC with ties
    order = idx[np.argsort(p[idx], kind='stable')]
    ps = p[order]
    wp = W[:, order] * (y[order] == 1)
    wn = W[:, order] * (y[order] == 0)
    cn = np.cumsum(wn, axis=1)
    first = np.r_[0, np.flatnonzero(np.diff(ps) != 0) + 1]
    last = np.r_[first[1:] - 1, len(ps) - 1]
    gid = np.repeat(np.arange(len(first)), last - first + 1)
    below = np.where(first[gid] > 0, cn[:, np.maximum(first[gid] - 1, 0)], 0.0)
    tie = cn[:, last[gid]] - below
    num = (wp * (below + 0.5 * tie)).sum(1)
    P_, N_ = wp.sum(1), wn.sum(1)
    auc = _safe(num, P_ * N_)
    Y = (y == 1).astype(float); pr = (p >= 0.5).astype(float)
    pf = np.where(np.isfinite(p), p, 0.0)
    Wm = W * np.isfinite(p)
    tpr = _safe(Wm @ (Y * pr), Wm @ Y)
    tnr = _safe(Wm @ ((1 - Y) * (1 - pr)), Wm @ (1 - Y))
    bac = (tpr + tnr) / 2
    b = np.minimum((pf * NBIN).astype(int), NBIN - 1)
    Bm = np.zeros((len(p), NBIN)); Bm[np.arange(len(p)), b] = 1
    nn = Wm.sum(1)
    ece = np.abs(Wm @ (Bm * Y[:, None]) - Wm @ (Bm * pf[:, None])).sum(1) / nn
    out = {'auc': auc, 'balanced_accuracy': bac, 'ece': ece}
    # precision / NPV against coverage (most confident first, |p - 0.5|)
    o2 = idx[np.argsort(-np.abs(p[idx] - 0.5), kind='stable')]
    w2 = W[:, o2]
    cs = np.cumsum(w2, axis=1)
    pred1 = (p[o2] >= 0.5)
    ys = Y[o2]
    c_tp = np.cumsum(w2 * (pred1 & (ys == 1)), axis=1)
    c_pp = np.cumsum(w2 * pred1, axis=1)
    c_tn = np.cumsum(w2 * (~pred1 & (ys == 0)), axis=1)
    c_pn = np.cumsum(w2 * ~pred1, axis=1)
    tot = cs[:, -1]
    for c in COVERAGES:
        k = (cs >= (c / 100) * tot[:, None] - 1e-9).argmax(1)[:, None]
        g = lambda a: np.take_along_axis(a, k, 1)[:, 0]
        out[f'precision@{c}'] = _safe(g(c_tp), g(c_pp))
        out[f'npv@{c}'] = _safe(g(c_tn), g(c_pn))
    return out


METRICS = {'cat': m_cat, 'num': m_num, 'bin': m_bin}
MAIN = {'cat': ['balanced_accuracy', 'hit_in_set', 'macro_f1', 'ece', 'brier'],
        'num': ['spearman', 'median_abs_log10_error'],
        'bin': ['auc', 'balanced_accuracy', 'ece']}


def evaluate(bundles, masks, species_of_row, nspec, B, chunk=100):
    """Metrics of several bundles (same rows) under the same species resamples. Returns [dict metric -> array(B+1)]."""
    kind = bundles[0]['kind']
    fn = METRICS[kind]
    res = [collections.defaultdict(list) for _ in bundles]
    done = 0
    ci = 0
    while done < B + 1:
        c = min(chunk, B + 1 - done)
        rng = np.random.default_rng([20261207, ci])
        idx = rng.integers(0, nspec, (c, nspec))
        Wsp = np.bincount((idx + np.arange(c)[:, None] * nspec).ravel(), minlength=c * nspec).reshape(c, nspec).astype(float)
        if ci == 0:
            Wsp[0] = 1.0
        Wrow = Wsp[:, species_of_row]
        for b, m, r in zip(bundles, masks, res):
            for k, v in fn(b, Wrow * m).items():
                r[k].append(v)
        done += c
        ci += 1
    return [{k: np.concatenate(v) for k, v in r.items()} for r in res]


def summarise(arr_by_seed):
    """arr_by_seed: list over seeds of array(B+1). -> point, lo, hi, seed spread, per-seed points."""
    A = np.vstack(arr_by_seed)
    mean = A.mean(0)
    lo, hi = np.nanpercentile(mean[1:], [2.5, 97.5]) if len(mean) > 1 else (np.nan, np.nan)
    sd = float(A[:, 0].std(ddof=1)) if len(A) > 1 else None
    return {'value': float(mean[0]), 'lo': float(lo), 'hi': float(hi), 'seed_sd': sd,
            'seeds': [float(x) for x in A[:, 0]]}


def summarise_diff(a_by_seed, b_by_seed):
    D = np.vstack([a - b for a, b in zip(a_by_seed, b_by_seed)]).mean(0)
    lo, hi = np.nanpercentile(D[1:], [2.5, 97.5])
    return {'value': float(D[0]), 'lo': float(lo), 'hi': float(hi)}


# ---------------------------------------------------------------- main

def fmt(s, nd=3):
    if s is None or s['value'] != s['value']:
        return 'n/a'
    t = f"{s['value']:.{nd}f} [{s['lo']:.{nd}f}, {s['hi']:.{nd}f}]"
    if s.get('seed_sd') is not None:
        t += f" ±{s['seed_sd']:.{nd}f}"
    return t


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('runs', nargs='+')
    ap.add_argument('--refs', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--boot', type=int, default=1000)
    ap.add_argument('--compare', help='baseline run dir; adds differences with paired bootstrap intervals')
    ap.add_argument('--taxa', help='file with one taxon per line: every reference set is restricted to these taxa')
    ap.add_argument('--bin-number-is', choices=['presence', 'absence'], default='presence',
                    help='an absent_* prediction that is a single number: probability of presence (default) or of absence')
    a = ap.parse_args(argv)
    t0 = time.time()
    log = []
    sets, folds = load_refs(a.refs, log)
    if a.taxa:
        keep = {l.strip() for l in open(a.taxa) if l.strip()}
        sets = {k: [r for r in v if r['taxon'] in keep] for k, v in sets.items()}
        log.append(f'--taxa {a.taxa}: {len(keep)} taxa; rows kept: ' + ', '.join(f'{k} {len(v)}' for k, v in sets.items()))

    # mapping needs the kinds of the predictions: read them from the first run
    first = a.runs[0]
    # pass 1 over the first run (kinds only, cheap peek of the first line per trait)
    kinds = {}
    with gzip.open(Path(first) / 'species-pred.tsv.gz', 'rt') as fh:
        fh.readline()
        for line in fh:
            _t, tr, _n, v = line.rstrip('\n').split('\t', 3)
            if tr not in kinds:
                kinds[tr] = 'cat' if '=' in v else 'num'
    mapped = {s: map_set(s, rows, kinds, log) for s, rows in sets.items()}
    taxa_by_trait = collections.defaultdict(set)
    for s in mapped.values():
        for tr, e in s.items():
            taxa_by_trait[tr].update(t for t, _ in e['rows'])

    # runs: skip folders without predictions; group by split
    arms = collections.OrderedDict()
    skipped_runs = []
    runs = list(a.runs) + ([a.compare] if a.compare else [])
    cache = {}
    for r in runs:
        if r in cache:
            continue
        if not (Path(r) / 'species-pred.tsv.gz').exists():
            skipped_runs.append(r)
            log.append(f'run {r}: no species-pred.tsv.gz, skipped')
            continue
        cache[r] = Pred(r, taxa_by_trait)
    for r in a.runs:
        if r in cache:
            arms.setdefault(cache[r].split, []).append(r)
    if not arms:
        sys.exit('no run with species-pred.tsv.gz')
    base = cache.get(a.compare) if a.compare else None
    if a.compare and base is None:
        sys.exit('baseline run has no species-pred.tsv.gz')
    absent_skipped = set()

    result = {'bench': 'traitbench-v1', 'boot': a.boot, 'runs': {}, 'arms': {}, 'compare': a.compare, 'log': log,
              'skipped_runs': skipped_runs, 'taxa_file': a.taxa}
    for r, p in cache.items():
        result['runs'][r] = {'split': p.split, 'split_recorded': p.split_recorded,
                             'observers_and_identification': {
                                 'observers': {k: v.get('observers') for k, v in p.meta.get('traits', {}).items()
                                               if v.get('observers') is not None},
                                 'n_observers': {k: v.get('n_observers') for k, v in p.meta.get('traits', {}).items()
                                                 if v.get('n_observers')},
                                 'agreed': {k: {'agreed': v.get('agreed'), 'n_agreed': v.get('n_agreed')}
                                            for k, v in p.meta.get('traits', {}).items()},
                                 'identification': p.meta.get('identification')}}

    for split, rs in arms.items():
        arm = {'runs': rs, 'split': split, 'split_recorded': cache[rs[0]].split_recorded, 'sets': {}}
        result['arms'][split] = arm
        for sname, traits in mapped.items():
            sres = {}
            for tr in sorted(traits):
                e = traits[tr]
                if not e['rows']:
                    continue
                rows = e['rows']
                spec = {t: i for i, t in enumerate(dict.fromkeys(t for t, _ in rows))}
                sor = np.array([spec[t] for t, _ in rows])
                kind = e['kind']
                if kind == 'bin':
                    if not any(tr in cache[r].kind for r in rs):
                        absent_skipped.add(tr)
                        continue
                bl, ml = [], []
                for r in rs:
                    p = cache[r]
                    if kind == 'cat':
                        bd = bundle_cat(p, tr, rows, log, sname)
                    elif kind == 'num':
                        bd = bundle_num(p, tr, rows)
                    else:
                        bd = bundle_bin(p, tr, rows, a.bin_number_is)
                    if bd is None:
                        continue
                    bl.append(bd)
                if not bl or not any(b['valid'].any() for b in bl):
                    log.append(f'[{sname}] {tr}: no reference species with a prediction')
                    continue
                if kind == 'cat':
                    unk = bl[0]['unknown']
                    for k, v in unk.items():
                        log.append(f'[{sname}] {tr}: reference class "{k}" not in prediction classes (dropped, {v} rows)')
                    keep = bl[0]['keep']
                    if not keep.all():
                        pass
                masks = [b['valid'].astype(float) for b in bl]
                if kind == 'bin' and len(set(bl[0]['y'][bl[0]['valid']])) < 2:
                    log.append(f'[{sname}] {tr}: one reference class only, AUC undefined')
                ev = evaluate(bl, masks, sor, len(spec), a.boot)
                entry = {'kind': kind, 'n_ref_rows': len(rows), 'n_species_ref': len(spec),
                         'n_species_scored': int(len({rows[i][0] for i in np.flatnonzero(bl[0]['valid'])})),
                         'metrics': {}}
                if kind == 'cat':
                    entry['n_classes_ref'] = int(len({int(x) for x in bl[0]['eff'][bl[0]['valid']]}))
                for k in ev[0]:
                    entry['metrics'][k] = summarise([x[k] for x in ev])
                if kind == 'num':
                    v = bl[0]['valid']
                    entry['median_signed_log10_error'] = float(np.median(bl[0]['x'][v] - bl[0]['y'][v]))
                    if abs(entry['median_signed_log10_error']) > 1.0:
                        log.append(f'[{sname}] {tr}: median signed log10 error {entry["median_signed_log10_error"]:+.2f}: probable unit mismatch')
                if base is not None:
                    if kind == 'cat':
                        bb = bundle_cat(base, tr, rows, log, sname)
                    elif kind == 'num':
                        bb = bundle_num(base, tr, rows)
                    else:
                        bb = bundle_bin(base, tr, rows, a.bin_number_is)
                    if bb is not None and bb['valid'].any():
                        both = [(b['valid'] & bb['valid']).astype(float) for b in bl]
                        if sum(m.sum() for m in both) > 0:
                            evb = evaluate(bl + [bb] * len(bl), both + both, sor, len(spec), a.boot)
                            n = len(bl)
                            entry['diff'] = {k: summarise_diff([evb[i][k] for i in range(n)], [evb[n + i][k] for i in range(n)])
                                             for k in evb[0]}
                            entry['diff_n_species'] = int(len({rows[i][0] for i in np.flatnonzero(both[0] > 0)}))
                sres[tr] = entry
            arm['sets'][sname] = sres
    if absent_skipped:
        log.append('absence traits without any prediction in the run, skipped: ' + ', '.join(sorted(absent_skipped)))
    result['absent_skipped'] = sorted(absent_skipped)
    # folds: how many reference species lack a fold row (wrong taxon spelling)
    if folds:
        miss = {s: len({t for t, _ in sum((e['rows'] for e in tr.values()), [])} - set(folds)) for s, tr in mapped.items()}
        for s, n in miss.items():
            if n:
                log.append(f'[{s}] {n} reference taxa not in folds.tsv')
    result['log'] = list(dict.fromkeys(log))
    log[:] = result['log']
    result['seconds'] = round(time.time() - t0, 1)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    json.dump(result, open(out / 'bench.json', 'w'), indent=1)
    (out / 'bench.md').write_text(render(result, a))
    print(f'wrote {out}/bench.json and bench.md in {result["seconds"]} s')


# Traits listed apart from the mean of their reference set: too few positive species for a stable score
# (AusTraits spines: 16 spiny species of 436; the 95% interval of its balanced accuracy is about 0.46-0.70).
APART = {'austraits': ('spines',)}


def trait_mean(tr, col, keep=None, weighted=False):
    """Mean of one metric over the traits of a table; ``weighted``: each trait counts by its number of scored species."""
    ks = [k for k, v in tr.items() if (keep is None or k in keep) and v['metrics'][col]['value'] == v['metrics'][col]['value']]
    if not ks:
        return None
    w = [tr[k]['n_species_scored'] if weighted else 1 for k in ks]
    return float(np.average([tr[k]['metrics'][col]['value'] for k in ks], weights=w))


def summary_rows(sname, tr):
    """(label, traits, weighted) of the summary rows of one table."""
    rows = [('**mean over traits**', None, False), ('**mean weighted by species**', None, True)]
    apart = [t for t in APART.get(sname, ()) if t in tr]
    if apart and len(tr) > len(apart):
        rows.append((f'**mean without {", ".join(apart)}**', [k for k in tr if k not in apart], False))
    return rows


def render(res, a):
    L = ['# traitbench-v1 scores', '']
    L.append(f'Runs: {", ".join(a.runs)}; baseline: {a.compare or "none"}; bootstrap {res["boot"]} resamples over species; '
             'intervals are 95% percentile; `±` is the standard deviation over seeds (point estimates).')
    if res.get('taxa_file'):
        L.append(f'Restricted to the taxa in `{res["taxa_file"]}`.')
    for r in res['skipped_runs']:
        L.append(f'- skipped (no species-pred.tsv.gz): {r}')
    L.append('')
    for split, arm in res['arms'].items():
        L.append(f'## Arm: split = {split}' + ('' if arm['split_recorded'] else ' (default; no split.txt)') +
                 f', {len(arm["runs"])} run(s): {", ".join(arm["runs"])}')
        L.append('')
        for sname, sres in arm['sets'].items():
            if not sres:
                continue
            L.append(f'### Reference set {sname}')
            for kind in ('cat', 'num', 'bin'):
                tr = {k: v for k, v in sres.items() if v['kind'] == kind}
                if not tr:
                    continue
                cols = MAIN[kind]
                L.append('')
                L.append({'cat': '#### Categorical traits', 'num': '#### Sizes and counts (log10)', 'bin': '#### Absences (presence probability)'}[kind])
                L.append('')
                L.append('| trait | species (ref/scored) | ' + ' | '.join(cols) + ' |')
                L.append('|---|---|' + '---|' * len(cols))
                for k, v in tr.items():
                    L.append(f'| {k} | {v["n_species_ref"]}/{v["n_species_scored"]} | ' +
                             ' | '.join(fmt(v['metrics'].get(c)) for c in cols) + ' |')
                for label, keep, weighted in summary_rows(sname, tr):
                    means = [label, '']
                    for c in cols:
                        m = trait_mean(tr, c, keep, weighted)
                        means.append('n/a' if m is None else f'{m:.3f}')
                    L.append('| ' + ' | '.join(means) + ' |')
                if any('diff' in v for v in tr.values()):
                    L += ['', f'Difference to baseline (paired bootstrap, species in both):', '',
                          '| trait | species | ' + ' | '.join(cols) + ' |', '|---|---|' + '---|' * len(cols)]
                    for k, v in tr.items():
                        if 'diff' in v:
                            L.append(f'| {k} | {v["diff_n_species"]} | ' + ' | '.join(fmt(v['diff'].get(c)) if c in v['diff'] else 'n/a' for c in cols) + ' |')
                if kind == 'bin':
                    L += ['', 'Precision / negative predictive value against coverage (point estimates):', '',
                          '| trait | ' + ' | '.join(f'{c}%' for c in COVERAGES) + ' |', '|---|' + '---|' * len(COVERAGES)]
                    for k, v in tr.items():
                        L.append(f'| {k} (precision / NPV) | ' + ' | '.join(
                            f'{v["metrics"][f"precision@{c}"]["value"]:.2f} / {v["metrics"][f"npv@{c}"]["value"]:.2f}' for c in COVERAGES) + ' |')
                if kind == 'num':
                    L += ['', 'Median signed log10 error (prediction minus reference; large values hint at a unit mismatch): ' +
                          ', '.join(f'{k} {v["median_signed_log10_error"]:+.2f}' for k, v in tr.items())]
            L.append('')
    if res['absent_skipped']:
        L.append('Absence traits skipped (no prediction in the run): ' + ', '.join(res['absent_skipped']))
        L.append('')
    L.append('## Observers and identification (copied from baseline-v2.json of each run)')
    L.append('')
    for r, v in res['runs'].items():
        mi = v['observers_and_identification']
        L.append(f'### {r} (split {v["split"]})')
        L.append('')
        obs = mi['observers']
        L.append('observer agreement by trait: ' + (', '.join(f'{k} {json.dumps(x)}' for k, x in obs.items()) if obs else 'none recorded'))
        ident = mi['identification']
        L.append('')
        L.append('identification: `' + json.dumps(ident)[:1500] + '`' if ident else 'identification: none recorded')
        L.append('')
    L.append('## Mapping log')
    L.append('')
    L += [f'- {x}' for x in res['log']] or ['- nothing to report']
    L.append('')
    L.append(f'Runtime {res["seconds"]} s.')
    return '\n'.join(L) + '\n'


if __name__ == '__main__':
    main()
