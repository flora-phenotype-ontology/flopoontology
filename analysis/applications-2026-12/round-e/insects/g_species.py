"""Tasks 3 and 4. Heterogeneity of the interval change among insect x plant pairs and among insect species, after accounting for sampling error,
and the relation between the interval change and the consumer's own sensitivity across species (split halves of years as instrument).
Usage: g_species.py TAG -> g_results_TAG.tsv, pair_slopes_TAG.tsv.gz, species_slopes_TAG.tsv"""
import sys, numpy as np, pandas as pd
from scipy.stats import norm
from lib import anomaly
tag = sys.argv[1]; rng = np.random.default_rng(5); out = []; COV = ['yr', 'logn', 'logpn', 'logeff', 'p_logeff']
P = pd.read_parquet(f'pairs_{tag}.parquet', columns=['species', 'family', 'plant', 'edge', 'pair', 'cy', 'cx', 'py', 'gap', 'i_rel', 'p_rel', 'p_anom', 'mgap', 'p_mon'] + COV)
def resid(z, ys, fe):
    gid = pd.factorize(fe)[0]; X = z[ys + COV].astype(float); X = X - X.groupby(gid).transform('mean'); C = X[COV].values; b = np.linalg.lstsq(C, X[ys].values, rcond=None)[0]; return pd.DataFrame(X[ys].values - C @ b, columns=ys, index=z.index)
def slopes(r, key, fe, ys, minn=25, mindf=15):
    """per-key OLS slope of each y on p_anom (all residualised), se with df = n - number of fixed effects in the key - 1"""
    d = pd.DataFrame({'k': key.values, 'x': r.p_anom.values}); 
    for y in ys: d[y] = r[y].values
    d['xx'] = d.x ** 2; g = d.groupby('k'); o = pd.DataFrame({'n': g.size(), 'sxx': g.xx.sum()}); o['nfe'] = pd.DataFrame({'k': key.values, 'f': fe.values}).groupby('k').f.nunique(); o['df'] = o.n - o.nfe - 1
    for y in ys:
        d['xy'] = d.x * d[y]; d['yy'] = d[y] ** 2; sxy = d.groupby('k').xy.sum(); syy = d.groupby('k').yy.sum(); o[y] = sxy / o.sxx; o[y + '_se'] = np.sqrt(np.maximum(syy - sxy ** 2 / o.sxx, 0) / o.df.clip(lower=1) / o.sxx)
    return o[(o.n >= minn) & (o.df >= mindf) & (o.sxx > 0)]
def null_resid(z, fe):
    """placebo that keeps the spatial structure of weather: every unit gets the temperature anomaly of another year, the same permutation of years everywhere"""
    yrs = np.arange(2007, 2027); perm = rng.permutation(yrs)
    while (perm == yrs).any(): perm = rng.permutation(yrs)
    zz = z.copy(); zz['p_anom'] = anomaly(z.cy.values, z.cx.values, pd.Series(perm, index=yrs).reindex(z.py.values).values, z.p_mon.values); zz['p_anom'] = zz.p_anom.fillna(zz.p_anom.mean()); return resid(zz, YS, fe)
def shuffle_x(x, grp):
    pid = pd.factorize(grp)[0]; o0 = np.argsort(pid, kind='stable'); o1 = np.lexsort((rng.random(len(x)), pid)); new = np.empty(len(x)); new[o0] = x[o1]; return new
GRID = np.arange(-20, 20.01, 0.25)
import os
def npmle(s, se, iters=int(os.environ.get('NPIT', 400))):
    L = norm.pdf(s[:, None], GRID[None, :], se[:, None]) + 1e-300; w = np.full(len(GRID), 1 / len(GRID))
    for _ in range(iters): post = L * w; post /= post.sum(1, keepdims=True); w = post.mean(0)
    return w
def tails(s, se):
    w = npmle(s, se); mu = np.sum(s / se ** 2) / np.sum(1 / se ** 2); tau2 = max(np.mean((s - mu) ** 2 - se ** 2 * 1.0), 0)
    wt = 1 / (se ** 2 + tau2); mu = np.sum(wt * s) / wt.sum(); tau2 = max(np.sum(wt * ((s - mu) ** 2 - se ** 2)) / wt.sum(), 0); tau = np.sqrt(tau2)
    return dict(mean=mu, tau=tau, share_abs_gt2=w[np.abs(GRID) > 2].sum(), share_gt2=w[GRID > 2].sum(), share_lt_m2=w[GRID < -2].sum(), share_abs_gt5=w[np.abs(GRID) > 5].sum(), normal_share_abs_gt2=(norm.sf((2 - mu) / tau) + norm.cdf((-2 - mu) / tau)) if tau > 0 else 0.0)
def hetero(sl, y, label, level, clusters, nullsl=None, B=int(os.environ.get('NPB', 40))):
    s = sl[y].values; se = sl[y + '_se'].values; ok = np.isfinite(s) & np.isfinite(se) & (se > 0); s, se, cl = s[ok], se[ok], np.asarray(clusters)[ok]; cal = 1.0
    if nullsl is not None:
        zn = (nullsl[y] / nullsl[y + '_se']).replace([np.inf, -np.inf], np.nan).dropna().values; cal = max(1.0, np.std(zn)); tn = tails(nullsl[y].values[np.isfinite(nullsl[y + '_se'].values)], nullsl[y + '_se'].values[np.isfinite(nullsl[y + '_se'].values)] * cal)
    se = se * cal; t = tails(s, se); u = np.unique(cl); idx = {c: np.flatnonzero(cl == c) for c in u}; bs = []
    for _ in range(B):
        ii = np.concatenate([idx[c] for c in rng.choice(u, len(u))]); bs.append(tails(s[ii], se[ii]))
    r = dict(data=tag, group=label, level=level, y=y, n=len(s), n_clusters=len(u), se_calibration=cal, median_se=np.median(se), raw_sd=np.std(s), raw_share_abs_gt2=np.mean(np.abs(s) > 2))
    for k in t: r[k] = t[k]; r[k + '_lo'] = np.percentile([b[k] for b in bs], 2.5); r[k + '_hi'] = np.percentile([b[k] for b in bs], 97.5)
    if nullsl is not None: r.update({'null_' + k: tn[k] for k in ('tau', 'share_abs_gt2')})
    out.append(r); print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()}, flush=True)
def iv(a, b, yA, xA, xB, B=500):
    """slope of y on x across species with x measured twice (independent halves): cov(yA, xB) / cov(xA, xB)"""
    m = a.join(b, lsuffix='_A', rsuffix='_B', how='inner').dropna(subset=[yA + '_A', xA + '_A', xB + '_B'])
    f = lambda z: np.cov(z[yA + '_A'], z[xB + '_B'])[0, 1] / np.cov(z[xA + '_A'], z[xB + '_B'])[0, 1]; e = f(m); bs = [f(m.sample(len(m), replace=True, random_state=int(rng.integers(1e9)))) for _ in range(B)]
    return e, np.percentile(bs, 2.5), np.percentile(bs, 97.5), len(m), np.corrcoef(m[xA + '_A'], m[xB + '_B'])[0, 1]
YS = ['gap', 'i_rel', 'p_rel', 'p_anom']; allp = []; allsp = []
groups = [(e, P[P.edge == e]) for e in P.edge.unique()] if tag == 'lep' else [('bees, flower visit', P[P.family != 'Syrphidae']), ('hoverflies, flower visit', P[P.family == 'Syrphidae'])]
for label, z in groups:
    if tag == 'lep': label = 'Lepidoptera, ' + label
    if z.species.nunique() < 15: continue
    z = z.reset_index(drop=True); r = resid(z, YS, z.pair); key = z.species + '|' + z.plant
    # ---- pair level (insect species x plant species, pooled over cells)
    sl = slopes(r, key, z.pair, ['gap', 'i_rel', 'p_rel']); RN = [null_resid(z, z.pair) for _ in range(3)]; nsl = pd.concat([slopes(rn, key, z.pair, ['gap']) for rn in RN])
    mg = z.groupby(key).gap.mean(); sl['mean_gap'] = mg.reindex(sl.index); sl['species'] = sl.index.str.split('|').str[0]; sl['group'] = label; allp.append(sl)
    hetero(sl, 'gap', label, 'insect x plant pair', sl.species.values, nsl)
    for nm, sub in [('insect earlier than flower', sl.mean_gap < 0), ('insect later than flower', sl.mean_gap >= 0), ('mean interval within 30 d', sl.mean_gap.abs() <= 30)]:
        hetero(sl[sub], 'gap', label + '; ' + nm, 'insect x plant pair', sl.species.values[sub.values], nsl)
    # asymmetry: does the interval change depend on who is first? weighted regression of the pair slope on the mean interval (per 30 d), bootstrap over insects
    w = 1 / (sl.gap_se ** 2 + sl.gap_se.median() ** 2); f = lambda q: np.polyfit(q.mean_gap / 30, q.gap, 1, w=np.sqrt(q.w))[0]; q = sl.assign(w=w); spp = q.species.unique(); gi = {s: v for s, v in q.groupby('species')}
    bs = [f(pd.concat([gi[s] for s in rng.choice(spp, len(spp))])) for _ in range(200)]; e = f(q)
    out.append(dict(data=tag, group=label, level='pair slope on mean interval (d/C per 30 d)', y='gap', n=len(q), mean=e, mean_lo=np.percentile(bs, 2.5), mean_hi=np.percentile(bs, 97.5))); print('slope on mean interval', label, e, np.percentile(bs, [2.5, 97.5]), flush=True)
    # change of the absolute interval: sign(mean interval) x slope, pairs at least 10 d apart
    for nm, sub in [('|mean interval| >= 10 d', q.mean_gap.abs() >= 10), ('insect earlier by >= 10 d', q.mean_gap <= -10), ('insect later by >= 10 d', q.mean_gap >= 10)]:
        qq = q[sub]; f2 = lambda x: np.average(np.sign(x.mean_gap) * x.gap, weights=x.w); spp2 = qq.species.unique(); gi2 = {s: v for s, v in qq.groupby('species')}; bs = [f2(pd.concat([gi2[s] for s in rng.choice(spp2, len(spp2))])) for _ in range(200)]
        out.append(dict(data=tag, group=label + '; ' + nm, level='change of absolute interval (d/C; positive = widening)', y='gap', n=len(qq), n_clusters=len(spp2), mean=f2(qq), mean_lo=np.percentile(bs, 2.5), mean_hi=np.percentile(bs, 97.5)))
    # ---- insect species level: mean over its plants within an insect unit
    c = pd.concat([z[['species', 'cy', 'cx', 'py', 'mgap']], r], axis=1).groupby(['species', 'cy', 'cx', 'py'], as_index=False).mean(); c['sc'] = c.species + c.cy.astype(str) + '_' + c.cx.astype(str)
    S = slopes(c, c.species, c.sc, ['gap', 'i_rel', 'p_rel'], minn=30, mindf=20); CN = [pd.concat([z[['species', 'cy', 'cx', 'py']], rn], axis=1).groupby(['species', 'cy', 'cx', 'py'], as_index=False).mean() for rn in RN]; nS = pd.concat([slopes(cn, cn.species, cn.species + cn.cy.astype(str) + '_' + cn.cx.astype(str), ['gap'], minn=30, mindf=20) for cn in CN]); del RN, CN
    S['mean_gap'] = c.groupby('species').mgap.mean().reindex(S.index); S['group'] = label; allsp.append(S); hetero(S, 'gap', label, 'insect species', S.index.values, nS); hetero(S, 'i_rel', label, 'insect species', S.index.values); hetero(S, 'p_rel', label, 'insect species', S.index.values)
    A = slopes(c[c.py % 2 == 0], c.species[c.py % 2 == 0], c.sc[c.py % 2 == 0], ['gap', 'i_rel', 'p_rel'], minn=15, mindf=8); Bh = slopes(c[c.py % 2 == 1], c.species[c.py % 2 == 1], c.sc[c.py % 2 == 1], ['gap', 'i_rel', 'p_rel'], minn=15, mindf=8)
    for y, nm in [('gap', 'interval change on insect sensitivity'), ('p_rel', 'plant sensitivity on insect sensitivity')]:
        e1 = iv(A, Bh, y, 'i_rel', 'i_rel'); e2 = iv(Bh, A, y, 'i_rel', 'i_rel')
        out.append(dict(data=tag, group=label, level='across species, split halves: ' + nm, y=y, n=e1[3], mean=(e1[0] + e2[0]) / 2, mean_lo=min(e1[1], e2[1]), mean_hi=max(e1[2], e2[2]), tau=(e1[4] + e2[4]) / 2)); print(nm, label, e1, e2, flush=True)
    m = S.dropna(subset=['gap', 'i_rel']); out.append(dict(data=tag, group=label, level='across species, same data (shared error): interval change on insect sensitivity', y='gap', n=len(m), mean=np.polyfit(m.i_rel, m.gap, 1)[0], tau=np.corrcoef(m.i_rel, m.gap)[0, 1]))
pd.DataFrame(out).to_csv(f'g_results_{tag}.tsv', sep='\t', index=False); pd.concat(allp).to_csv(f'pair_slopes_{tag}.tsv.gz', sep='\t'); pd.concat(allsp).to_csv(f'species_slopes_{tag}.tsv', sep='\t')
