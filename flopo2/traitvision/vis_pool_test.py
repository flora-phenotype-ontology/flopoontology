"""Synthetic CPU check of vis_pool.py: attention should find the informative photograph, sizes/ordinal heads should run and learn."""
import numpy as np
import torch

import vis_pool as V

rng = np.random.default_rng(0)
torch.manual_seed(0)
S, per, d, nu, C = 300, 40, 32, 4, 3
cls = rng.integers(0, C, S)
x = rng.normal(size=(S * per, d)).astype(np.float32)
u = rng.random((S * per, nu)).astype(np.float32)
inv = np.repeat(np.arange(S), per)
# photograph 0 of 5 carries the class signal, flagged by u[:, 0] > 0.8
flag = u[:, 0] > 0.8
for i in np.flatnonzero(flag):
    x[i, cls[inv[i]]] += 3.0
for s in range(S):                                           # every species has at least one flagged photograph
    u[s * per, 0] = 0.95; x[s * per, :C] = rng.normal(size=C); x[s * per, cls[s]] += 3.0
xt, ut = torch.from_numpy(x), torch.from_numpy(u)
tv = ut[:, 0]
bags = [np.arange(s * per, (s + 1) * per) for s in range(S)]
tgt = torch.from_numpy(np.eye(C, dtype=np.float32)[cls])
head = V.fit_vis(xt, ut, tv, bags, tgt, torch.ones(S), seed=0, epochs=4, passes=2)
p, a = V.predict_vis(head, xt, ut)
w, eff = V.species_weights(a.numpy(), inv)
pooled = np.zeros((S, C)); np.add.at(pooled, inv, p.numpy() * w[:, None]); pooled /= per
plain = np.zeros((S, C)); np.add.at(plain, inv, p.numpy()); plain /= per
print('accuracy attention', (pooled.argmax(1) == cls).mean(), 'plain mean', (plain.argmax(1) == cls).mean(), 'effective fraction', round(eff, 3))
print('mean attention weight of flagged photographs', float(w[flag].mean()), 'of others', float(w[~flag].mean()))
assert w[flag].mean() > w[~flag].mean()
assert abs(np.bincount(inv, weights=w)[0] - per) < 1e-3
# sizes
cols = ['height', 'n_petals', 'n_sepals', 'leaf_length']
val = rng.normal(size=S)
y = np.stack([val, np.log10(np.clip(np.rint(5 + 2 * val), 1, 12)), np.full(S, np.nan), val * 0.5], 1).astype(np.float32)
for s in range(S):
    x[s * per:(s + 1) * per, 5] += val[s]
xt = torch.from_numpy(x)
gb = np.array([s % 10 for s in inv])
mu, sd = np.nanmean(y, 0), np.nanstd(y, 0)
for het, orde in ((True, True), (False, True), (True, False)):
    sp, lw = V.fit_sizes(xt, ut, inv, gb, y, mu, sd, cols, het, orde, seed=0, passes=3)
    rho = [float(np.corrcoef(V.pool(sp, lw, inv, S)[:, k], y[:, k])[0, 1]) for k in (0, 1, 3)]
    print('hetero', het, 'ordinal', orde, 'species correlation height / n_petals / leaf_length', [round(r, 2) for r in rho], 'logw range', float(lw.min()), float(lw.max()))
    assert rho[0] > 0.3
print('vis_pool_test ok')
