"""Visibility-conditioned attention pooling over species bags, and heteroscedastic / ordinal heads for sizes and counts.

Used by ``baseline_v2.py`` through ``--pool vis``, ``--sizes hetero`` and ``--counts ordinal`` (step 2 of phase 1 of
docs/flopo-trait-vision-plan-2026-12.md; design: paper/trait-vision/reviews/2026-12-07-agy-model-improvements.md, "Rank 2").

* GatedVisHead: MLP trunk on the frozen BioCLIP 2 embedding, class logits per photograph, and a gated attention score
  a_i = w^T (tanh(V [h_i; u_i]) * sigmoid(U [h_i; u_i])) + beta^T u_i  (Ilse et al. 2018), u_i the organ-visibility features of
  ``organ_vis.py``. The species probability is sum_i softmax(a)_i p_i over the bag. Every photograph stays in the bag.
* fit_vis: training with up to K=24 photographs of a species per step (half uniform, half drawn with probability proportional to the
  visibility of the trait's organ), attention dropout 0.1 and an entropy bonus on the attention; inference uses full bags
  (``species_weights``: the attention logits of all photographs of a species, softmax over them).
* fit_sizes: one net for sizes and counts on species bags. Continuous columns: per-photograph mean and log-variance (variance head also
  reads u) under the beta-NLL (Seitzer et al. 2022, beta 0.5), or Smooth-L1 without ``hetero``. Count columns in ``ordinal``: ordered classes
  0,1,2,3,4,5,6,7-10,>10, CORAL loss (Cao et al. 2020), expected log10 value as the prediction. Returns the prediction and the log pooling
  weight of every photograph and column (inverse variance; 0 where uniform), used by ``pool``.
"""
import numpy as np
import torch

ORDINAL = ('n_petals', 'n_sepals', 'n_styles', 'n_carpels')
BINS = 9                                                  # 0 1 2 3 4 5 6 7-10 >10
BIN_VALUE = np.log10(np.array([0.5, 1, 2, 3, 4, 5, 6, 8.5, 15]))
ORGAN_OF = {}
for _t in ('flower_colour', 'corolla_shape', 'flower_position', 'inflorescence'):
    ORGAN_OF[_t] = 'flower'
for _t in ('fruit_colour', 'fruit_shape', 'fruit_type'):
    ORGAN_OF[_t] = 'fruit'
for _t in ('leaf_apex', 'leaf_arrangement', 'leaf_attachment', 'leaf_base', 'leaf_complexity', 'leaf_hair', 'leaf_margin', 'leaf_persistence',
           'leaf_position', 'leaf_shape', 'leaf_texture'):
    ORGAN_OF[_t] = 'leaf'
for _t in ('spines', 'stem_hair', 'stem_shape', 'branching'):
    ORGAN_OF[_t] = 'stem'
ORGAN_WORDS = {'flower': ('flower',), 'fruit': ('fruit',), 'leaf': ('leaf', 'leaves'), 'stem': ('bark', 'stem', 'thorn')}


def load_vis(D, ids, fids):
    """(columns, train features (len(ids), U) float16, field features) of organ_vis.py; asserts the rows are those of the embeddings."""
    import json
    cols = json.loads((D / 'organ-vis-v1.cols.json').read_text())['columns']
    out = []
    for name, want in (('organ-vis-v1', ids), ('organ-vis-v1-field', fids)):
        got = np.load(D / f'{name}.ids.npy')
        assert got.shape == want.shape and (got == want).all(), f'{name}: rows are not in the order of the embeddings'
        u = np.load(D / f'{name}.npy')
        assert u.shape == (len(want), len(cols)), (name, u.shape)
        out.append(u)
    return cols, out[0], out[1]


def target_vis(u, cols, trait):
    """Visibility of the trait's organ per row of u (tensor (n, U)): mean of the organ's score columns; zeros for traits of no organ."""
    organ = ORGAN_OF.get(trait)
    if organ is None:
        return torch.zeros(len(u), device=u.device)
    pick = [i for i, c in enumerate(cols) if not c.endswith(':area') and 'bud' not in c and any(w in c.split(':', 1)[1] for w in ORGAN_WORDS[organ])]
    return u[:, pick].float().mean(1)


ORGAN4 = {'flower': ('flower',), 'fruit': ('fruit',), 'leaf': ('leaf', 'leaves'), 'bark': ('bark',)}


def organ_scores(u, cols):
    """(n, 4) visibility of flower, fruit, leaf and bark per row of u (tensor (n, U)): the mean of the organ's score columns (as ``target_vis``)."""
    out = []
    for organ in ('flower', 'fruit', 'leaf', 'bark'):
        pick = [i for i, c in enumerate(cols) if not c.endswith(':area') and 'bud' not in c and any(w in c.split(':', 1)[1] for w in ORGAN4[organ])]
        out.append(u[:, pick].float().mean(1))
    return torch.stack(out, 1)


class GatedVisHead(torch.nn.Module):
    def __init__(self, dim, nu, n, hid=1024, att=128):
        super().__init__()
        self.trunk = torch.nn.Sequential(torch.nn.Linear(dim, hid), torch.nn.GELU(), torch.nn.Dropout(0.2))
        self.out = torch.nn.Linear(hid, n)
        self.V, self.U = torch.nn.Linear(hid + nu, att), torch.nn.Linear(hid + nu, att)
        self.w = torch.nn.Linear(att, 1, bias=False)
        self.beta = torch.nn.Linear(nu, 1, bias=False)
        torch.nn.init.normal_(self.w.weight, std=0.01)
        torch.nn.init.zeros_(self.beta.weight)                 # starts as the uniform mean

    def forward(self, x, u):
        h = self.trunk(x)
        hu = torch.cat([h, u], -1)
        a = self.w(torch.tanh(self.V(hu)) * torch.sigmoid(self.U(hu))).squeeze(-1) + self.beta(u).squeeze(-1)
        return self.out(h), a


def ragged(bags, K, DEV):
    L = np.array([len(b) for b in bags])
    mem = np.zeros((len(bags), max(int(L.max()), K)), np.int64)
    for i, b in enumerate(bags):
        mem[i, :len(b)] = b
    return torch.from_numpy(mem).to(DEV), torch.from_numpy(L).to(DEV)


def draw(mem, L, vw, b, K):
    """K positions per bag of the batch b: all photographs of a bag with at most K, else K/2 uniform and K/2 by weight vw (None: uniform)."""
    B = len(b)
    Lb = L[b]
    pu = (torch.rand(B, K // 2, device=mem.device) * Lb[:, None]).long()
    pw = torch.multinomial(vw[b], K - K // 2, replacement=True) if vw is not None else (torch.rand(B, K - K // 2, device=mem.device) * Lb[:, None]).long()
    pos = torch.where((Lb > K)[:, None], torch.cat([pu, pw], 1), torch.arange(K, device=mem.device)[None].expand(B, K))
    return mem[b].gather(1, pos), pos < Lb[:, None]


def fit_vis(x, u, tv, bags, target, weight, seed=0, epochs=30, passes=4, K=24, ent=0.05, adrop=0.1, batch=512, head=None,
            env=None, inv_lambda=0.0, n_species=None, inv_k=6):
    """x (rows, d), u (rows, U), tv (rows,) target-organ visibility, bags: list of row-index arrays, target (S, C) allowed values,
    weight (S,). Set-valued loss -log sum_{v allowed} p_v on the attention-pooled bag probability.

    ``inv_lambda`` > 0 with ``env`` (rows,) long, the environment stratum of the photograph's observation within its species (-1: unknown;
    ``env_strata.py``): a penalty on the variance across strata of a species' mean predicted logits (``--invariance``, step 6 of the plan). Per step,
    for each of the first ``n_species`` bags with photographs of at least two strata: two strata at random, ``inv_k`` photographs of each, class
    log-probabilities averaged within the stratum; penalty inv_lambda * mean over species and classes of the variance of the two means."""
    DEV = x.device
    torch.manual_seed(seed)
    if head is None:                                           # head given: a token head (tokenhead.py), x is then the row index
        head = GatedVisHead(x.shape[1], u.shape[1], target.shape[1]).to(DEV)
    opt = torch.optim.AdamW(head.parameters(), lr=5e-4, weight_decay=1e-4)
    S = len(bags)
    steps = epochs * passes * ((S + batch - 1) // batch)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 5e-4, total_steps=steps)
    mem, L = ragged(bags, K, DEV)
    vw = (tv[mem].float() + 0.02) * (torch.arange(mem.shape[1], device=DEV)[None] < L[:, None])
    head.train()
    ns = S if n_species is None else n_species
    inv_on = env is not None and inv_lambda > 0
    if inv_on:                                                 # species bags with photographs of at least two strata
        em = torch.where(torch.arange(mem.shape[1], device=DEV)[None] < L[:ns, None], env[mem[:ns]], torch.full_like(mem[:ns], -1))
        big = 1 << 30
        has2 = (em.max(1).values >= 0) & (torch.where(em >= 0, em, torch.full_like(em, big)).min(1).values != em.max(1).values)
        print('invariance: species bags with photographs of two strata or more', int(has2.sum()), 'of', ns, 'lambda', inv_lambda, flush=True)
        inv_on = bool(has2.any())
    for _ in range(epochs * passes):
        order = torch.randperm(S, device=DEV)
        for i in range(0, S, batch):
            b = order[i:i + batch]
            pick, valid = draw(mem, L, vw, b, K)
            logits, a = head(x[pick], u[pick])
            keep = valid & (torch.rand_like(a) >= adrop)
            keep[:, 0] |= ~keep.any(1)                          # position 0 is always a photograph of the bag
            alpha = torch.softmax(a.masked_fill(~keep, -1e9), 1)
            p = (torch.softmax(logits, 2) * alpha[..., None]).sum(1)
            mass = torch.logsumexp(torch.log(p + 1e-12) + torch.log(target[b] + 1e-12), 1)
            loss = (-mass * weight[b]).sum() / weight[b].sum()
            H = -(alpha * torch.log(alpha + 1e-12)).sum(1) / torch.log(keep.sum(1).clamp(min=2).float())
            loss = loss - ent * H.mean()
            if inv_on:
                bs = b[b < ns]
                bs = bs[has2[bs]]
                if len(bs) > 1:
                    eb = em[bs]
                    ok = (eb >= 0).float()
                    e1 = eb.gather(1, torch.multinomial(ok, 1))
                    e2 = eb.gather(1, torch.multinomial(((eb >= 0) & (eb != e1)).float(), 1))
                    pos = torch.cat([torch.multinomial((eb == e1).float(), inv_k, replacement=True), torch.multinomial((eb == e2).float(), inv_k, replacement=True)], 1)
                    rr = mem[bs].gather(1, pos)
                    lz = torch.log_softmax(head(x[rr], u[rr])[0], -1)
                    z1, z2 = lz[:, :inv_k].mean(1), lz[:, inv_k:].mean(1)
                    loss = loss + inv_lambda * ((z1 - z2) ** 2 / 4).mean()        # variance of two values
            opt.zero_grad(); loss.backward(); opt.step()
            if sched.last_epoch < steps - 1:
                sched.step()
    head.eval()
    return head


def predict_vis(head, x, u, chunk=65536):
    """Photograph probabilities (n, C) and attention logits (n,)."""
    P, A = [], []
    with torch.no_grad():
        for i in range(0, len(x), chunk):
            lg, a = head(x[i:i + chunk], u[i:i + chunk])
            P.append(torch.softmax(lg, 1)); A.append(a)
    return torch.cat(P), torch.cat(A)


def species_weights(a, groups):
    """Attention logits a (n,) of photographs, groups (n,) names (all photographs of each name present): softmax over the group times its
    size, i.e. weights with mean 1 in every group; a weighted mean with them is the attention-pooled value. Also the effective fraction
    of photographs, (sum w)^2 / (n sum w^2), averaged over the groups."""
    names, inv = np.unique(groups, return_inverse=True)
    a = np.asarray(a, np.float64)
    mx = np.full(len(names), -np.inf)
    np.maximum.at(mx, inv, a)
    e = np.exp(a - mx[inv])
    n = np.bincount(inv)
    w = e / np.bincount(inv, weights=e)[inv] * n[inv]
    eff = (np.bincount(inv, weights=w) ** 2) / (n * np.bincount(inv, weights=w ** 2))
    return w.astype(np.float32), float(eff.mean())


def pool(values, logw, groups_inv, n_groups):
    """Weighted mean of values (N, K) by exp(logw) (N, K) over the groups given by integer codes (zeros: the plain mean)."""
    out = np.zeros((n_groups, values.shape[1]))
    for k in range(values.shape[1]):
        w = np.exp(logw[:, k].astype(np.float64))
        out[:, k] = np.bincount(groups_inv, weights=w * values[:, k], minlength=n_groups) / np.maximum(np.bincount(groups_inv, weights=w, minlength=n_groups), 1e-12)
    return out


class SizeNet(torch.nn.Module):
    def __init__(self, dim, nu, kc, no):
        super().__init__()
        self.body = torch.nn.Sequential(torch.nn.Linear(dim, 2048), torch.nn.GELU(), torch.nn.Dropout(0.3), torch.nn.Linear(2048, 512), torch.nn.GELU())
        self.mu = torch.nn.Linear(512, kc)
        self.lv = torch.nn.Linear(512 + nu, kc)
        self.f = torch.nn.Linear(512, max(no, 1))
        self.b0 = torch.nn.Parameter(torch.full((max(no, 1),), 3.0))
        self.d = torch.nn.Parameter(torch.zeros(max(no, 1), BINS - 2))
        torch.nn.init.zeros_(self.lv.weight); torch.nn.init.zeros_(self.lv.bias)

    def forward(self, x, u):
        h = self.body(x)
        lv = 4 * torch.tanh(self.lv(torch.cat([h, u], -1)) / 4)             # log-variance in [-4, 4]
        thr = self.b0[:, None] - torch.cat([torch.zeros_like(self.d[:, :1]), torch.cumsum(torch.nn.functional.softplus(self.d), 1)], 1)   # decreasing
        return self.mu(h), lv, self.f(h)[..., None] + thr                   # CORAL logits of P(y > k), k = 0 ... BINS-2


def count_bin(v):
    c = np.rint(10 ** np.asarray(v, np.float64))
    return np.where(c <= 0, 0, np.where(c <= 6, c, np.where(c <= 10, 7, 8))).astype(np.int64)


def ordinal_stats(logits):
    """Class probabilities (n, no, BINS) of CORAL logits (n, no, BINS-1)."""
    cum = torch.sigmoid(logits)
    one, zero = torch.ones_like(cum[..., :1]), torch.zeros_like(cum[..., :1])
    pc = (torch.cat([one, cum], -1) - torch.cat([cum, zero], -1)).clamp(min=0)
    return pc / pc.sum(-1, keepdim=True).clamp(min=1e-9)


def fit_sizes(x, u, inv, gb, y, mu, sd, cols, hetero, ordinal, seed=0, beta=0.5, passes=20, K=24, batch=512):
    """x (N, d) and u (N, U) of the training photographs, inv (N,) species index, gb (N,) fold bucket, y (S, len(cols)) species values in
    log10 with NaN, mu and sd their column mean and sd. Returns predictions (N, len(cols)) in log10 made by the net that never saw the
    photograph's genus (five folds), and the log pooling weights (zeros where the plain mean is used)."""
    DEV = x.device
    N, S = len(x), len(y)
    cont = [n for n, k in enumerate(cols) if not (ordinal and k in ORDINAL)]
    orde = [n for n, k in enumerate(cols) if ordinal and k in ORDINAL]
    yz = (y - mu) / sd
    yc = torch.from_numpy(np.nan_to_num(yz[:, cont]).astype(np.float32)).to(DEV)
    mc = torch.from_numpy(~np.isnan(yz[:, cont])).to(DEV)
    if orde:
        yo = np.where(np.isnan(y[:, orde]), -1, count_bin(np.nan_to_num(y[:, orde])))
        yo_t = torch.from_numpy(yo).to(DEV)
    order = np.argsort(inv, kind='stable')
    starts = np.r_[0, np.cumsum(np.bincount(inv, minlength=S))]
    rows = [order[starts[s]:starts[s + 1]] for s in range(S)]
    sp_bk = gb[order[starts[:-1]]]
    has_any = (~np.isnan(y)).any(1)
    spred = np.zeros((N, len(cols)), np.float32)
    logw = np.zeros((N, len(cols)), np.float32)
    thr_k = torch.arange(BINS - 1, device=DEV)
    bv = torch.from_numpy(BIN_VALUE.astype(np.float32)).to(DEV)
    for fold in range(5):
        tr = np.flatnonzero(has_any & ((sp_bk - 2 * fold) % 10 >= 2))
        mem, L = ragged([rows[s] for s in tr], K, DEV)
        trt = torch.from_numpy(tr).to(DEV)
        torch.manual_seed(seed)
        net = SizeNet(x.shape[1], u.shape[1], len(cont), len(orde)).to(DEV)
        opt = torch.optim.AdamW(net.parameters(), lr=1e-3, weight_decay=1e-2)
        steps = passes * ((len(tr) + batch - 1) // batch)
        sched = torch.optim.lr_scheduler.OneCycleLR(opt, 1e-3, total_steps=steps)
        net.train()
        for _ in range(passes):
            perm = torch.randperm(len(tr), device=DEV)
            for i in range(0, len(tr), batch):
                b = perm[i:i + batch]
                pick, valid = draw(mem, L, None, b, K)
                spb = trt[b]
                m, lv, lo = net(x[pick], u[pick])
                vm = valid[..., None] & mc[spb][:, None, :]
                yt = yc[spb][:, None, :]
                if hetero:                                              # beta-NLL: the gradient of the Gaussian NLL scaled by sg(var^beta)
                    nll = 0.5 * (lv + (yt - m) ** 2 / torch.exp(lv))
                    err = nll * torch.exp(lv.detach()) ** beta
                else:
                    err = torch.nn.functional.smooth_l1_loss(m, yt.expand_as(m), reduction='none')
                loss = (err * vm).sum() / vm.sum().clamp(min=1)
                if orde:
                    yb = yo_t[spb][:, None, :].expand(-1, K, -1)           # (B, K, no)
                    om = valid[..., None] & (yb >= 0)
                    tgt = (yb[..., None] > thr_k).float()                  # (B, K, no, BINS-1)
                    bce = torch.nn.functional.binary_cross_entropy_with_logits(lo, tgt, reduction='none').sum(-1)
                    loss = loss + (bce * om).sum() / om.sum().clamp(min=1)
                opt.zero_grad(); loss.backward(); opt.step(); sched.step()
        net.eval()
        te = np.flatnonzero((gb - 2 * fold) % 10 < 2)
        with torch.no_grad():
            for i in range(0, len(te), 65536):
                r = torch.from_numpy(te[i:i + 65536]).to(DEV)
                m, lv, lo = net(x[r], u[r])
                rr = te[i:i + 65536]
                spred[np.ix_(rr, cont)] = m.cpu().numpy() * sd[cont] + mu[cont]
                if hetero:
                    logw[np.ix_(rr, cont)] = (-lv).clamp(-8, 8).cpu().numpy()
                if orde:
                    pc = ordinal_stats(lo)
                    ev = (pc * bv).sum(-1)
                    spred[np.ix_(rr, orde)] = ev.cpu().numpy()
                    if hetero:
                        var = (pc * bv ** 2).sum(-1) - ev ** 2
                        logw[np.ix_(rr, orde)] = (-torch.log(var.clamp(min=0) + 0.02)).clamp(-8, 8).cpu().numpy()
        print('sizes (new) fold', fold, 'species', len(tr), flush=True)
    return spred, logw
