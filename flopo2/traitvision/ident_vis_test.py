"""Synthetic CPU check of ident_vis.py and of the invariance penalty of vis_pool.fit_vis."""
import numpy as np
import torch

import ident_vis as IV
import vis_pool as V

rng = np.random.default_rng(0)
torch.manual_seed(0)
DEV = 'cpu'
# ---- invariance: a species' class is told by the first features; a "climate" feature in the second block leaks the class within a species
S, per, d, nu, C = 200, 24, 16, 3, 2
cls = rng.integers(0, C, S)
x = rng.normal(size=(S * per, d)).astype(np.float32)
env = rng.integers(0, 2, S * per)
inv = np.repeat(np.arange(S), per)
x[:, 0] += 1.5 * (cls[inv] * 2 - 1) * 0.3                          # weak real signal
x[:, 1] += 2.0 * (env * 2 - 1) * (cls[inv] * 2 - 1)                 # shortcut: environment, with the sign of the class (class-dependent shift)
u = rng.random((S * per, nu)).astype(np.float32)
xt, ut = torch.from_numpy(x), torch.from_numpy(u)
bags = [np.arange(s * per, (s + 1) * per) for s in range(S)]
tgt = torch.from_numpy(np.eye(C, dtype=np.float32)[cls])
et = torch.from_numpy(env.astype(np.int64))


def gap(head):
    p, _ = V.predict_vis(head, xt, ut)
    lz = torch.log(p + 1e-9).numpy()
    g = []
    for s in range(S):
        z = lz[s * per:(s + 1) * per]; e = env[s * per:(s + 1) * per]
        g.append(((z[e == 0].mean(0) - z[e == 1].mean(0)) ** 2).mean())
    return float(np.mean(g))


h0 = V.fit_vis(xt, ut, ut[:, 0], bags, tgt, torch.ones(S), seed=0, epochs=6, passes=2)
h1 = V.fit_vis(xt, ut, ut[:, 0], bags, tgt, torch.ones(S), seed=0, epochs=6, passes=2, env=et, inv_lambda=5.0, n_species=S, inv_k=4)
print('between-stratum gap of the mean log-probabilities: without', round(gap(h0), 4), 'with penalty', round(gap(h1), 4))
assert gap(h1) < gap(h0)
# default arguments leave the fit unchanged
h2 = V.fit_vis(xt, ut, ut[:, 0], bags, tgt, torch.ones(S), seed=0, epochs=6, passes=2, env=et, inv_lambda=0.0)
assert abs(gap(h2) - gap(h0)) < 1e-6

# ---- identification
K, ncand, nobs = 6, 60, 80
cy = rng.normal(size=(ncand, K)); cy[rng.random(cy.shape) < 0.4] = np.nan
cy[:, 0] = np.where(np.isnan(cy[:, 0]), rng.normal(size=ncand), cy[:, 0])
true = rng.integers(0, ncand, nobs)
Z = np.where(np.isnan(cy[true]), 0, cy[true])
pred = Z + 0.4 * rng.normal(size=(nobs, 1)) + 0.2 * rng.normal(size=(nobs, K))       # correlated errors
osize = np.concatenate([pred] * 5); oy = np.concatenate([cy[true]] * 5); ofold = np.repeat(np.arange(5), nobs)
J = IV.joint_stats(osize, oy, ofold, 0, pred, cy, DEV)
print('shrinkage (residual, population)', J['shrinkage'])
for kind in ('full', 'diag'):
    s = IV.joint_score(J, kind, None)
    print(kind, 'top1', float((s.argmax(1).numpy() == true).mean()), 'top10', float(((s.argsort(1, descending=True)[:, :10].numpy() == true[:, None]).any(1)).mean()))
assert float(J['full']['P'][np.flatnonzero(J['mask'].numpy().sum(1) == 0)[:1]].abs().sum()) == 0 if (J['mask'].numpy().sum(1) == 0).any() else True
store = {}
for f in range(5):
    cats = {'t': (['a', 'b', 'c'], None, None)}
    P = torch.softmax(torch.randn(nobs, 3), 1)
    M = torch.zeros(ncand, 3); M[torch.arange(ncand), torch.randint(0, 3, (ncand,))] = 1
    store[f] = {'P': {'t': P}, 'M': {'t': M}, 'D': {'t': torch.ones(ncand, dtype=torch.bool)}, 'S': {}, 'X': {},
                'true': torch.from_numpy(true), 'fam': torch.zeros(ncand, dtype=torch.long), 'V': torch.rand(nobs, 5),
                'J': IV.joint_stats(osize, oy, ofold, f, pred, cy, DEV)}
labels_ = {'t': {f'sp{i}': {'abc'[int(M[i].argmax())]} for i in range(ncand)}}
res = IV.learn_identification_vis(store, {'t': (['a', 'b', 'c'], None, None)}, labels_, [f's{k}' for k in range(K)], steps=40)
assert res['categorical + all sizes + counts | static weights + value table + joint sizes (shrunk covariance) | all']['top1'] > 0.2
print('ok')
res = IV.learn_identification_vis(store, {'t': (['a', 'b', 'c'], None, None)}, labels_, [f's{k}' for k in range(K)], steps=20, modes='vis-corr')
print({k: v for k, v in res.items() if k.endswith('| all')})
