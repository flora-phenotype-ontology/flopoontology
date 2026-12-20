"""Helpers for agent `winners`: units with status and groups; regression with absorbed fixed effects and group-specific
slopes (Frisch-Waugh by sparse least squares); errors clustered two-way by species and by 6-degree block x season year."""
import numpy as np, pandas as pd, scipy.sparse as sp_, scipy.sparse.linalg as sla
SENS = '/mnt/data1/leechuck/paper-e/sens/data/'; R = '/mnt/data2/leechuck/flopoontology/'
def load():
    g = pd.read_parquet(SENS + 'units.parquet'); g['anomT'] = g.anomT_fix; g['anomP'] = g.anomP_fix
    g = g.dropna(subset=['anomT', 'anomP']); g = g[(g.eff > 0) & (g.conc >= .5)].copy()                    # as in sens/lib.py, seasonal species
    g['gid'] = pd.factorize(g.sp.astype(str) + '_' + g.cy.astype(str) + '_' + g.cx.astype(str))[0]
    g['by'] = pd.factorize((np.floor(g.lat / 6) * 1000 + np.floor(g.lon / 6)).astype(int).astype(str) + '_' + g.py.astype(str))[0]
    g['cyid'] = pd.factorize(g.cy.astype(str) + '_' + g.cx.astype(str) + '_' + g.py.astype(str))[0]
    g['cell'] = pd.factorize(g.cy.astype(str) + '_' + g.cx.astype(str))[0]
    s = pd.read_csv('species.tsv', sep='\t', low_memory=False); g = g.merge(s[['sp', 'taxon', 'plant_name_id', 'family', 'genus', 'lifeform_description', 'n_native_regions', 'n_intro_regions', 'glonaf_regions', 'category', 'observed_threat', 'bachman_p']], on='sp', how='left')
    a = pd.read_parquet('spcell.parquet'); g = g.merge(a, on=['sp', 'cy', 'cx'], how='left')
    g['family'] = g.family.fillna('?'); g['genus'] = g.genus.fillna(g.taxon.astype(str).str.split().str[0])
    listed = g.nat + g.intro; g['intro_cell'] = np.where((listed >= .5 * g.n_all) & (g.intro >= .8 * listed), 1., np.where((listed >= .5 * g.n_all) & (g.nat >= .8 * listed), 0., np.nan))
    g['sdT'] = g.groupby('gid').anomT.transform('std')
    g['dcls'] = np.digitize(g.cen, [90, 120, 150, 180, 210])                                                # six flowering-date classes (season centre)
    g['cont'] = np.where(g.lon < -30, 'NAm', np.where(g.lon < 60, 'EurWAs', 'EAs'))
    return g
def north(g): return g[(g.lat >= 30) & (g.lat < 65)].copy()
def south(g): return g[g.lat <= -23].copy()
def dummies(ids, x=None):
    """Sparse indicator matrix of integer-coded ids (NaN/-1 rows get no column), optionally multiplied by x (group-specific slopes)."""
    ids = np.asarray(ids); ok = ids >= 0; u, inv = np.unique(ids[ok], return_inverse=True); v = np.ones(ok.sum()) if x is None else np.asarray(x, float)[ok]
    return sp_.csr_matrix((v, (np.where(ok)[0], inv)), shape=(len(ids), len(u)))
def code(s): return pd.factorize(s)[0]                                                                      # NaN -> -1
def fit(z, y, xs, fe=('gid', 'cyid'), slopes=(), T='anomT', clusters=('sp', 'by'), dense=()):
    """OLS of y on xs after absorbing the fixed effects `fe`, group-specific slopes of T for the columns in `slopes`
    and the dense nuisance covariates `dense`. Returns estimates with two-way clustered errors."""
    z = z.dropna(subset=[y] + list(xs) + list(dense)); blocks = [dummies(code(z[f])) for f in fe] + [dummies(code(z[s]), z[T].values) for s in slopes]
    if dense: blocks.append(sp_.csr_matrix(z[list(dense)].values.astype(float)))
    Z = sp_.hstack(blocks).tocsr(); nrm = np.sqrt(np.asarray(Z.multiply(Z).sum(0)).ravel()); nrm[nrm == 0] = 1; Z = Z @ sp_.diags(1 / nrm)
    def res(v):
        v = np.asarray(v, float); v = v - v.mean(); return v - Z @ sla.lsmr(Z, v, atol=1e-10, btol=1e-10, maxiter=20000)[0]
    Y = res(z[y].values); X = np.column_stack([res(z[c].values) for c in xs]); XtX = X.T @ X; bi = np.linalg.pinv(XtX); b = bi @ (X.T @ Y); u = Y - X @ b
    def meat(ids):
        k = pd.factorize(ids)[0]; G = k.max() + 1; s = np.zeros((G, X.shape[1])); np.add.at(s, k, X * u[:, None]); return s.T @ s * (G / (G - 1)), G
    if len(clusters) == 2:
        a, Ga = meat(z[clusters[0]].values); c, Gc = meat(z[clusters[1]].values); ac, _ = meat(z[clusters[0]].astype(str).values + '_' + z[clusters[1]].astype(str).values); M = a + c - ac; Gm = min(Ga, Gc)
    else: M, Gm = meat(z[clusters[0]].values)
    V = bi @ M @ bi; se = np.sqrt(np.maximum(np.diag(V), 0))
    if len(clusters) == 2:                                                                                  # guard: never below the larger of the two one-way errors
        se = np.maximum(se, np.maximum(np.sqrt(np.diag(bi @ a @ bi)), np.sqrt(np.diag(bi @ c @ bi))))
    return dict(b=dict(zip(xs, b)), se=dict(zip(xs, se)), units=len(z), species=z.sp.nunique(), clusters=Gm, sdx=dict(zip(xs, X.std(0))))
def row(tag, r, term, **kw):
    b = r['b'][term]; s = r['se'][term]; return dict(test=tag, term=term, est=b, lo=b - 1.96 * s, hi=b + 1.96 * s, se=s, species=r['species'], units=r['units'], **kw)
def shuffle_years(z, cols, rng):
    """Permute the climate columns jointly among the years of each species x cell (placebo)."""
    z = z.copy(); o = np.lexsort((rng.random(len(z)), z.gid.values)); s = np.argsort(z.gid.values, kind='stable'); z.iloc[s, [z.columns.get_loc(c) for c in cols]] = z.iloc[o][cols].values; return z
