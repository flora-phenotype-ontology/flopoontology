"""Shared functions: fixed-effect logistic model with cluster-robust errors; stratified (Mantel-Haenszel) contrast."""
import numpy as np, pandas as pd, statsmodels.api as sm
def fit_logit(d, y, xs, fes, cluster='region', min_fe=20):
    """Logit of y on xs with dummies for fes; families without variation in y dropped; SE clustered by `cluster` and by genus.
    Returns list of dicts (one per term in xs)."""
    d = d.dropna(subset=[y] + xs + [cluster]).copy()
    fam = d.groupby('family')[y].mean(); d = d[d.family.isin(fam.index[(fam > 0) & (fam < 1)])]
    if len(d) < 300: return []
    X = d[xs].astype(float).copy()
    for fe in fes:
        v = d[fe].astype(str); keep = v.map(v.value_counts()) >= min_fe
        X = pd.concat([X, pd.get_dummies(v.where(keep, '_other'), prefix=fe, drop_first=True, dtype=float)], axis=1)
    X = X.loc[:, X.std() > 0].assign(const=1.0)
    m = sm.Logit(d[y].values, X).fit(disp=0, maxiter=300, method='lbfgs')
    Xv = X.values; ph = np.asarray(m.predict(X)); sc = Xv * (d[y].values - ph)[:, None]; bread = np.linalg.pinv(Xv.T @ (Xv * (ph * (1 - ph))[:, None]))
    def cl(groups):
        g = pd.factorize(groups)[0]; S = np.zeros((g.max() + 1, Xv.shape[1])); np.add.at(S, g, sc)
        return pd.Series(np.sqrt(np.diag(bread @ (S.T @ S) @ bread)), index=X.columns)
    s1, s2 = cl(d[cluster]), cl(d.genus)
    return [dict(outcome=y, term=x, n=len(d), n_pos=int(d[y].sum()), families=d.family.nunique(), clusters=d[cluster].nunique(), coef=m.params[x], se=s1[x], se_genus=s2[x],
                 OR=np.exp(m.params[x]), OR_lo=np.exp(m.params[x] - 1.96 * s1[x]), OR_hi=np.exp(m.params[x] + 1.96 * s1[x])) for x in xs]
def strat(d, y, stratum, binary, rng, nboot=1000, nperm=1000):
    """rows with y, 'isl' (1/0), stratum: Mantel-Haenszel weighted difference and odds ratio; bootstrap over strata; permutation within strata"""
    d = d[[y, 'isl', stratum]].dropna()
    g = d.groupby(stratum).isl.agg(['sum', 'count']); keep = g.index[(g['sum'] > 0) & (g['sum'] < g['count'])]
    d = d[d[stratum].isin(keep)]
    if len(keep) < 5: return None
    codes, _ = pd.factorize(d[stratum]); k = codes.max() + 1; yv = d[y].values.astype(float); iv = d.isl.values.astype(int)
    def tabs(iv_):
        return np.bincount(codes, iv_, k), np.bincount(codes, 1 - iv_, k), np.bincount(codes, yv * iv_, k), np.bincount(codes, yv * (1 - iv_), k)
    def est(n1, n0, s1, s0, w=None):
        if w is None: w = np.ones(len(n1))
        ok = (n1 > 0) & (n0 > 0); n = n1 + n0; wt = w * np.where(ok, n1 * n0 / np.maximum(n, 1), 0)
        diff = np.sum(wt * (s1 / np.maximum(n1, 1) - s0 / np.maximum(n0, 1))) / wt.sum()
        if not binary: return diff, np.nan
        a, b, c, e = s1, n1 - s1, s0, n0 - s0
        num = np.sum(w * np.where(ok, a * e / np.maximum(n, 1), 0)); den = np.sum(w * np.where(ok, b * c / np.maximum(n, 1), 0))
        return diff, (num / den if den > 0 else np.nan)
    T = tabs(iv); diff, orr = est(*T); bd, bo = [], []
    for _ in range(nboot):
        w = np.bincount(rng.integers(0, k, k), minlength=k).astype(float); a, b = est(*T, w); bd.append(a); bo.append(b)
    order = np.argsort(codes, kind='stable'); pd_ = []
    for _ in range(nperm):
        iv2 = iv.copy(); o2 = np.lexsort((rng.random(len(iv)), codes)); iv2[o2] = iv[order]; pd_.append(est(*tabs(iv2))[0])
    n1, n0, s1, s0 = T
    return dict(strata=int(k), n_1=int(n1.sum()), n_0=int(n0.sum()), mean_1=float(s1.sum() / n1.sum()), mean_0=float(s0.sum() / n0.sum()), diff=diff, diff_lo=np.nanpercentile(bd, 2.5),
                diff_hi=np.nanpercentile(bd, 97.5), OR=orr, OR_lo=np.nanpercentile(bo, 2.5) if binary else np.nan, OR_hi=np.nanpercentile(bo, 97.5) if binary else np.nan,
                p_perm=(np.sum(np.abs(pd_) >= abs(diff)) + 1) / (nperm + 1))
