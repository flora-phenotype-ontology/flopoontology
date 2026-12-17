"""Within-species shortcut slopes of the control traits, from the prediction files of a run (set I of traitbench-v1).

    python shortcut_check.py ARM=RUN,RUN,RUN [ARM=RUN,...] [--data local-corpora/trait-vision] [--out FILE.json] [--boot 100]

RUN is a run folder (``bench-v1/runs/<arm>-s<seed>``) with the ``pred-<trait>.npz`` files of the control traits (life_span, substrate, fruit_type,
leaf_arrangement, leaf_complexity, inflorescence, stem_shape): the photograph probabilities (calibrated) and the pooling weights ``chosen``.

Per observation the probabilities of its photographs are averaged with those weights (as ``obs_table.py``), the logit of the class is the signal. The
observations, species and their context are those of ``applications/obs-pred.npz`` and ``obs-context.npz`` (``within.py context``). As in ``within.py habitat``:
the species mean is removed from signal and covariates (species as fixed effect), the signal is divided by the standard deviation between species means,
and one regression within species has as covariates land cover (tree cover, urban, cultivated, shrubs; per 100% cover), temperature (per sd), log10
precipitation (per sd), elevation (per sd), log number of photographs and the season; species with at least ``min_obs`` = 30 observations.
Control traits cannot differ between plants of one species, so every slope is a shortcut: the head reads the surroundings, not the plant. The four
controls of the plan (annual, epiphytic, berry, opposite leaves) against temperature, precipitation, urban cover and tree cover are summarised as the mean absolute slope.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import within as W                                              # _groups, _demean, _fit

CONTROLS = [('annual', 'life_span', 'annual'), ('epiphytic', 'substrate', 'epiphytic'), ('berry', 'fruit_type', 'berry'), ('opposite leaves', 'leaf_arrangement', 'opposite'),
            ('compound leaves', 'leaf_complexity', 'compound'), ('capsule', 'fruit_type', 'capsule'), ('capitulum', 'inflorescence', 'capitulum'),
            ('quadrangular stem', 'stem_shape', 'quadrangular')]
HEADLINE = ('annual', 'epiphytic', 'berry', 'opposite leaves')
COV = ('tree cover', 'urban', 'cultivated', 'shrubs', 'temperature', 'precipitation', 'elevation')
SHOW = ('temperature', 'precipitation', 'urban', 'tree cover')


def context(data):
    A = Path(data) / 'applications'
    z, cx = np.load(A / 'obs-pred.npz'), np.load(A / 'obs-context.npz')
    cn = [str(c) for c in cx['cover_names']]
    cov = cx['cover'].astype(np.float64) / 100
    tree = sum(cov[:, cn.index(k)] for k in ('needleleaf trees', 'evergreen broadleaf trees', 'deciduous broadleaf trees', 'mixed trees'))
    L = np.stack([tree, cov[:, cn.index('urban')], cov[:, cn.index('cultivated')], cov[:, cn.index('shrubs')]], 1)
    X0 = np.stack([cx['mat'], cx['logmap'], cx['elev'] / 1000], 1).astype(np.float64)
    good = ~np.isnan(X0).any(1) & ~np.isnan(L).any(1)
    names, inv, use = W._groups(z['taxon'], good, 30)
    doy = cx['doy'].astype(np.float64)
    season = np.stack([np.sin(2 * np.pi * doy / 365), np.cos(2 * np.pi * doy / 365)], 1)
    season[np.isnan(season)] = 0
    season[z['lat'] < 0] *= -1
    cols = [L[:, j] for j in range(4)] + [X0[:, j] / X0[use, j].std() for j in range(3)] + [np.log(z['photos'].astype(np.float64)), season[:, 0], season[:, 1]]
    Xw = np.column_stack([W._demean(c, inv, use, len(names))[0][use] for c in cols])
    return {'obs': z['observation'], 'names': names, 'inv': inv, 'use': use, 'Xw': Xw, 'present': np.bincount(inv[use], minlength=len(names)) > 0}


def photo_obs(data, obs):
    """photo id -> row of ``obs`` (the observations of obs-pred.npz)."""
    row = {str(o): n for n, o in enumerate(obs)}
    out = {}
    for r in csv.DictReader(open(Path(data) / 'inat-photos-v3-all.tsv'), delimiter='\t'):
        out[int(r['photo_id'])] = row.get(r['observation_uuid'], -1)
    return out


def logits(run, trait, cls, p2o, n_obs):
    z = np.load(Path(run) / f'pred-{trait}.npz')
    o = np.array([p2o.get(int(i), -1) for i in z['photo_ids']])
    ok = o >= 0
    w = z['chosen'].astype(np.float64)[ok]
    classes = [str(c) for c in z['classes']]
    p = z['prob'][ok][:, classes.index(cls)].astype(np.float64)
    num = np.bincount(o[ok], weights=w * p, minlength=n_obs)
    den = np.bincount(o[ok], weights=w, minlength=n_obs)
    p = np.clip(num / np.maximum(den, 1e-6), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def slopes(run, C, p2o, boot, rng):
    out = {}
    inv, use, Xw, present = C['inv'], C['use'], C['Xw'], C['present']
    for name, trait, cls in CONTROLS:
        if not (Path(run) / f'pred-{trait}.npz').exists():
            continue
        y = logits(run, trait, cls, p2o, len(C['obs']))
        yw, ym = W._demean(y, inv, use, len(C['names']))
        s = ym[present].std()
        b, lo, hi = W._fit(Xw, yw[use] / s, inv[use], boot=boot, rng=rng)
        out[name] = {k: [float(b[j]), float(lo[j]), float(hi[j])] for j, k in enumerate(COV)}
    return out


def main():
    args = sys.argv[1:]
    data, out, boot = 'local-corpora/trait-vision', None, 100
    arms = {}
    while args:
        a = args.pop(0)
        if a == '--data':
            data = args.pop(0)
        elif a == '--out':
            out = args.pop(0)
        elif a == '--boot':
            boot = int(args.pop(0))
        else:
            n, r = a.split('=', 1)
            arms[n] = r.split(',')
    C = context(data)
    p2o = photo_obs(data, C['obs'])
    print('species', int(C['present'].sum()), 'observations', int(C['use'].sum()), flush=True)
    rng = np.random.default_rng(0)
    res = {}
    for arm, runs in arms.items():
        per = [slopes(r, C, p2o, boot, rng) for r in runs]
        mean = {sig: {k: [float(np.mean([p[sig][k][i] for p in per])) for i in range(3)] for k in COV} for sig in per[0]}
        head = [abs(mean[s][k][0]) for s in HEADLINE if s in mean for k in SHOW]
        res[arm] = {'runs': runs, 'mean over runs': mean, 'per run': per, 'mean absolute slope, headline controls x (temperature, precipitation, urban, tree cover)': float(np.mean(head)) if head else None}
        print(f'\n== {arm}  ({len(runs)} runs; slope per sd of the signal between species; interval of the mean over runs)')
        print('control\t' + '\t'.join(SHOW))
        for sig, v in mean.items():
            print(sig + ('*' if sig in HEADLINE else '') + '\t' + '\t'.join(f'{v[k][0]:+.3f} ({v[k][1]:+.3f} to {v[k][2]:+.3f})' for k in SHOW))
        print('mean absolute slope of the four headline controls (*):', None if not head else round(float(np.mean(head)), 4), flush=True)
    if out:
        Path(out).write_text(json.dumps(res, indent=1) + '\n')
    if len(arms) > 1:
        base = next(iter(arms))
        print(f'\nchange of the mean absolute slope against {base}:')
        b = res[base]['mean absolute slope, headline controls x (temperature, precipitation, urban, tree cover)']
        for arm in arms:
            m = res[arm]['mean absolute slope, headline controls x (temperature, precipitation, urban, tree cover)']
            print(f'  {arm}: {m:.4f} ({100 * (m / b - 1):+.0f}%)')
            for sig in HEADLINE:
                if sig in res[arm]['mean over runs'] and sig in res[base]['mean over runs']:
                    print('    ' + sig + ': ' + ', '.join(f"{k} {res[base]['mean over runs'][sig][k][0]:+.3f} -> {res[arm]['mean over runs'][sig][k][0]:+.3f}" for k in SHOW))


if __name__ == '__main__':
    main()
