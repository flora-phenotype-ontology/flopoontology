"""Check of the estimators on planted effects: share ratio 1.10 per degree, group fixed effects, unequal n."""
import numpy as np, pandas as pd, lib
rng = np.random.default_rng(1); G = 3000; Y = 10; g = np.repeat(np.arange(G), Y); T = rng.normal(0, 1, G * Y); n = rng.poisson(rng.gamma(1, 20, G)[g]) + 5
base = rng.beta(2, 8, G)[g]; p = np.clip(base * 1.10 ** T, 0, 1); k = rng.binomial(n, p); yr = np.tile(np.arange(Y) - 4.5, G)
b, se, nu, ng = lib.cpois(k, n, np.column_stack([T, yr]), g, g); print('planted ratio 1.10; conditional Poisson', np.exp(b[0]).round(4), 'se', se[0].round(4), 'trend', b[1].round(4))
b, se = lib.lpm(k, n, np.column_stack([T, yr]), g, g); print('linear model, points per degree', (100 * b[0]).round(3), 'expected about', (100 * (base * np.log(1.1) * n).sum() / n.sum()).round(3))
k0 = rng.binomial(n, base); b, se, _, _ = lib.cpois(k0, n, np.column_stack([T, yr]), g, g); print('no effect: ratio', np.exp(b[0]).round(4), 'z', (b[0] / se[0]).round(2))
# season window
doy = np.r_[rng.normal(120, 12, 900).astype(int) % 365 + 1, rng.integers(1, 366, 100)]; s, L, n_ = lib.windows(np.zeros(1000, int), doy, 1, 0.9); print('window start', s, 'length', L, '(expected about 100 to 140)')
doy = np.r_[(rng.normal(360, 12, 900).astype(int) % 365) + 1]; s, L, n_ = lib.windows(np.zeros(900, int), doy, 1, 0.9); print('window across new year: start', s, 'length', L)
py, ph, af, be = lib.position(np.array([350, 10, 60, 200, 330]), np.array([2020] * 5), s[[0] * 5], L[[0] * 5]); print(py, ph, af, be)
