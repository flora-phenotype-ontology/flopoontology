import numpy as np, pandas as pd
BIN = ['branching', 'flower_position', 'leaf_attachment', 'leaf_hair', 'stem_hair', 'leaf_persistence', 'leaf_complexity',
       'spines', 'substrate', 'leaf_position']
ORGAN = {'flower_colour': 'flower', 'corolla_shape': 'flower', 'inflorescence': 'flower', 'flower_position': 'flower',
         'fruit_type': 'fruit', 'fruit_colour': 'fruit', 'fruit_shape': 'fruit',
         'leaf_shape': 'leaf', 'leaf_margin': 'leaf', 'leaf_apex': 'leaf', 'leaf_base': 'leaf', 'leaf_hair': 'leaf',
         'leaf_complexity': 'leaf', 'leaf_texture': 'leaf', 'leaf_arrangement': 'leaf', 'leaf_attachment': 'leaf',
         'leaf_position': 'leaf', 'leaf_persistence': 'leaf', 'stem_hair': 'stem', 'stem_shape': 'stem', 'branching': 'plant',
         'spines': 'stem', 'habit': 'plant', 'posture': 'plant', 'substrate': 'plant', 'life_span': 'plant'}
SETS = ['indep', 'austraits', 'gift', 'try', 'westafrica']

def load_cat(cols=None):
    c = pd.read_parquet('data/cat.parquet', columns=cols)
    return c

def species():
    s = pd.read_parquet('data/species.parquet')
    fo = pd.read_csv('data/family-order.tsv', sep='\t')
    s = s.merge(fo, on='family', how='left')
    def clade(r):
        c, o = r['class'], r['order']
        if c == 'Liliopsida': return 'monocots'
        if c in ('Polypodiopsida', 'Lycopodiopsida'): return 'ferns and lycophytes'
        if c in ('Pinopsida', 'Cycadopsida', 'Gnetopsida', 'Ginkgoopsida'): return 'gymnosperms'
        if c == 'Magnoliopsida': return 'dicots'
        return 'unknown'
    s['clade'] = s.apply(clade, axis=1)
    return s

def eff_class(ref, top):
    """Class a reference row counts for: the predicted class if it is in the reference set, else the first class of the set."""
    out = []
    for r, t in zip(ref, top):
        rs = r.split(';')
        out.append(t if t in rs else rs[0])
    return np.array(out, dtype=object)

def bacc(ref, top, min_n=1):
    """Balanced accuracy as in bench.py (any-of sets)."""
    ref = np.asarray(ref, dtype=object); top = np.asarray(top, dtype=object)
    if len(ref) == 0: return np.nan
    e = eff_class(ref, top); hit = (e == top)
    d = pd.DataFrame({'e': e, 'h': hit}).groupby('e').h.agg(['mean', 'size'])
    d = d[d['size'] >= min_n]
    return d['mean'].mean() if len(d) else np.nan

def boot_species(df, fn, B=200, seed=0, key='taxon'):
    """Percentile interval of fn(df) with resampling of species."""
    rng = np.random.default_rng(seed)
    codes, uniq = pd.factorize(df[key]); order = np.argsort(codes, kind='stable')
    starts = np.r_[0, np.cumsum(np.bincount(codes))]
    est = []
    for b in range(B):
        pick = rng.integers(0, len(uniq), len(uniq))
        idx = np.concatenate([order[starts[i]:starts[i + 1]] for i in pick])
        est.append(fn(df.iloc[idx]))
    est = np.array(est, float)
    return np.nanpercentile(est, [2.5, 97.5], axis=0)


class Scorer:
    """Fast balanced accuracy (bench.py definition) per trait with species weights, for bootstrap over species."""
    def __init__(self, df, model='photo'):
        d = df[df[model + '_top'].notna()].copy()
        d['e'] = eff_class(d.ref.values, d[model + '_top'].values)
        d['hit'] = (d.e == d[model + '_top']).astype(float)
        d['inset'] = d[model + '_hit']
        self.d = d.reset_index(drop=True)
        self.sp, self.spu = pd.factorize(self.d.taxon)
        self.tr, self.tru = pd.factorize(self.d.trait)
        self.cl, clu = pd.factorize(self.d.trait + '|' + self.d.e)
        self.cl_tr = pd.Series(self.tr).groupby(self.cl).first().values
        self.ncl = len(clu)

    def ba(self, mask=None, w=None, min_class=5, min_trait=30, traits=None):
        """dict trait -> balanced accuracy on the rows of mask; w = weight per species code."""
        m = np.ones(len(self.d), bool) if mask is None else np.asarray(mask)
        ww = np.ones(m.sum()) if w is None else w[self.sp[m]]
        den = np.bincount(self.cl[m], ww, self.ncl); numr = np.bincount(self.cl[m], ww * self.d.hit.values[m], self.ncl)
        ok = den >= min_class
        rec = np.where(ok, numr / np.where(den > 0, den, 1), np.nan)
        out = {}
        for t in range(len(self.tru)):
            c = (self.cl_tr == t) & ok
            if c.sum() >= 2 and den[self.cl_tr == t].sum() >= min_trait:
                if traits is None or self.tru[t] in traits:
                    out[self.tru[t]] = float(np.nanmean(rec[c]))
        return out

    def boot(self, fn, B=200, seed=0):
        rng = np.random.default_rng(seed); n = len(self.spu); est = []
        for b in range(B):
            w = np.bincount(rng.integers(0, n, n), minlength=n).astype(float)
            est.append(fn(w))
        return np.array(est, float)
