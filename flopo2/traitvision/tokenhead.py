"""Token-set photo encoder on frozen image features (step 7-9 of phase 3 of docs/flopo-trait-vision-plan-2026-12.md).

Used by ``baseline_v2.py --feat {cls,bc2grid,bc2tiles,dinov3grid,bc2grid+tiles,bc2+dinov3}``.

A photograph is a set of tokens: the standard BioCLIP 2 embedding ``emb`` (768, one token) plus the extra tokens of the
chosen feature, each projected to a common width W with a learned token-type (and position) embedding:

    emb       1 x 768     the standard embedding (row of ``xa`` in baseline_v2; also the rows of region crops)
    bc2cls    1 x 1024    CLS of the last four BioCLIP 2 blocks (emb-bc2grid/cls.npy)
    bc2grid  16 x 128     4 x 4 patch tokens (emb-bc2grid/grid.npy)
    tiles     4 x 768     BioCLIP 2 embedding of four quadrants of a 448 px crop (emb-bc2tiles/tiles.npy); shares the projection of emb
    dcls      1 x 1024    DINOv3 ViT-L/16 CLS of the last four blocks (emb-dinov3grid/cls.npy)
    dgrid    16 x 128     DINOv3 patch tokens (emb-dinov3grid/grid.npy)

Per head (one per trait) a few learned queries cross-attend over the tokens (Query2Label style, 2 heads, width 256, 4 queries);
the queries' outputs go through an MLP to the logits. Patch and tile tokens are dropped with probability 0.2 during training
(the CLS-type tokens never), so the whole-photograph path stays usable; a row without extra tokens (a region crop, a photograph
that could not be decoded) is read from ``emb`` alone. ``bc2+dinov3``: one token set per encoder and a learned gate per head and
query between the two attention outputs. ``dinov3grid`` has no ``emb`` token (the BioCLIP-free control).

A "row" is a row of ``xa`` of baseline_v2 (training photographs, then observers' photographs, then region crops); the extra
tokens exist for the first N + F rows only. The heads take LongTensors of rows instead of feature vectors, so ``regime_tests.prob``
and ``vis_pool.predict_vis`` work on them unchanged.
"""
import json
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as Fn

# group name -> (folder, file, tokens, dim, droppable, projection key)
GROUPS = {'emb': (None, None, 1, 768, False, 'emb'),
          'bc2cls': ('emb-bc2grid', 'cls.npy', 1, 1024, False, 'bc2cls'),
          'bc2grid': ('emb-bc2grid', 'grid.npy', 16, 128, True, 'bc2grid'),
          'tiles': ('emb-bc2tiles', 'tiles.npy', 4, 768, True, 'emb'),
          'dcls': ('emb-dinov3grid', 'cls.npy', 1, 1024, False, 'dcls'),
          'dgrid': ('emb-dinov3grid', 'grid.npy', 16, 128, True, 'dgrid')}
FEATS = {'cls': [['emb']], 'bc2grid': [['emb', 'bc2cls', 'bc2grid']], 'bc2tiles': [['emb', 'tiles']], 'dinov3grid': [['dcls', 'dgrid']],
         'bc2grid+tiles': [['emb', 'bc2cls', 'bc2grid', 'tiles']], 'bc2+dinov3': [['emb', 'bc2cls', 'bc2grid'], ['dcls', 'dgrid']]}
WIDTH, NQ, HEADS, HID = 256, 4, 2, 512
GATE_SCALE = 8.0


class Ctx:
    """The feature store: ``xa`` (rows, 768) float on the device, ``store[name] = (tensor (NF, tokens, dim) float16, ok (NF,) bool)``."""
    def __init__(self, feat, xa, store, nf):
        self.feat, self.xa, self.store, self.nf, self.sets = feat, xa, store, nf, FEATS[feat]

    def names(self):
        return sorted({n for s in self.sets for n in s})


def load(D, feat, ids, fids, row_of, pid, xa, DEV):
    """Read the feature folders of ``feat`` (asserting their ids are those of emb and emb-field) into device memory in the row order of xa."""
    D = Path(D)
    N, nf = len(pid), len(pid) + len(fids)
    trow = np.array([row_of[int(i)] for i in pid])
    store = {}
    for name in sorted({n for s in FEATS[feat] for n in s}):
        folder, fn, k, dim, _, _ = GROUPS[name]
        if folder is None:
            continue
        t = torch.empty((nf, k, dim), dtype=torch.float16, device=DEV)
        ok = torch.zeros(nf, dtype=torch.bool, device=DEV)
        for suffix, want, lo, rows in (('', ids, 0, trow), ('-field', fids, N, None)):
            f = D / (folder + suffix)
            got = np.array([int(x) for x in (f / 'ids.txt').read_text().split()])
            assert got.shape == np.asarray(want).shape and (got == np.asarray(want)).all(), f'{f}: ids are not those of the embeddings'
            arr = np.load(f / fn).reshape(len(got), k, dim)
            okf = np.load(f / 'ok.npy')
            if rows is None:
                rows = np.arange(len(got))
            for i in range(0, len(rows), 100000):
                r = rows[i:i + 100000]
                t[lo + i:lo + i + len(r)] = torch.from_numpy(np.ascontiguousarray(arr[r])).to(DEV)
                ok[lo + i:lo + i + len(r)] = torch.from_numpy(okf[r]).to(DEV)
            del arr
        store[name] = (t, ok)
        print('tokens', name, tuple(t.shape), 'rows not ok', int((~ok).sum()), flush=True)
    return Ctx(feat, xa, store, nf)


class SetEncoder(torch.nn.Module):
    """Projects the tokens of one set of groups and lets NQ learned queries attend over them -> (M, NQ, WIDTH)."""
    def __init__(self, names):
        super().__init__()
        self.names = names
        proj = {GROUPS[n][5]: GROUPS[n][3] for n in names}
        self.proj = torch.nn.ModuleDict({k: torch.nn.Linear(d, WIDTH) for k, d in proj.items()})
        self.pos = torch.nn.ParameterDict({n: torch.nn.Parameter(torch.randn(GROUPS[n][2], WIDTH) * 0.02) for n in names})
        self.ln = torch.nn.LayerNorm(WIDTH)
        self.q = torch.nn.Parameter(torch.randn(NQ, WIDTH) * 0.02)
        self.wq, self.wk, self.wv, self.wo = (torch.nn.Linear(WIDTH, WIDTH) for _ in range(4))
        self.lo = torch.nn.LayerNorm(WIDTH)

    def tokens(self, ctx, rows):
        toks, masks = [], []
        inside = rows < ctx.nf
        r = rows.clamp(max=ctx.nf - 1)
        for n in self.names:
            _, _, k, dim, drop, pk = GROUPS[n]
            if n == 'emb':
                z, ok = ctx.xa[rows].float()[:, None], torch.ones(len(rows), 1, dtype=torch.bool, device=rows.device)
            else:
                t, okt = ctx.store[n]
                z, ok = t[r].float(), (okt[r] & inside)[:, None].expand(-1, k)
            z = self.ln(self.proj[pk](z) + self.pos[n])
            if drop and self.training:
                ok = ok & (torch.rand(ok.shape, device=ok.device) >= 0.2)
            toks.append(z); masks.append(ok)
        z, m = torch.cat(toks, 1), torch.cat(masks, 1)
        m = m.clone(); m[:, 0] = True                           # a row with no token at all reads its first (zero) token
        return z, m

    def forward(self, ctx, rows):
        z, m = self.tokens(ctx, rows)
        M, T, _ = z.shape
        h, dh = HEADS, WIDTH // HEADS
        q = self.wq(self.q).view(1, NQ, h, dh).transpose(1, 2).expand(M, -1, -1, -1)
        k = self.wk(z).view(M, T, h, dh).transpose(1, 2)
        v = self.wv(z).view(M, T, h, dh).transpose(1, 2)
        o = Fn.scaled_dot_product_attention(q, k, v, attn_mask=m[:, None, None, :])
        o = self.wo(o.transpose(1, 2).reshape(M, NQ, WIDTH))
        return self.lo(o + self.q)


class TokenHead(torch.nn.Module):
    """forward(rows) -> logits (..., n); rows is a LongTensor of any shape. With ``nu`` > 0 also the gated attention score of
    ``vis_pool.GatedVisHead`` (forward(rows, u) -> (logits, a)), for --pool vis."""
    def __init__(self, ctx, n, nu=0, att=128):
        super().__init__()
        object.__setattr__(self, 'ctx', ctx)                    # not a module: the feature store is shared, not saved
        self.enc = torch.nn.ModuleList([SetEncoder(s) for s in ctx.sets])
        self.gate = torch.nn.Parameter(torch.zeros(NQ, 1)) if len(ctx.sets) == 2 else None
        self.trunk = torch.nn.Sequential(torch.nn.LayerNorm(NQ * WIDTH), torch.nn.Linear(NQ * WIDTH, HID), torch.nn.GELU(), torch.nn.Dropout(0.2))
        self.out = torch.nn.Linear(HID, n)
        self.nu = nu
        if nu:
            self.V, self.U = torch.nn.Linear(HID + nu, att), torch.nn.Linear(HID + nu, att)
            self.w = torch.nn.Linear(att, 1, bias=False)
            self.beta = torch.nn.Linear(nu, 1, bias=False)
            torch.nn.init.normal_(self.w.weight, std=0.01)
            torch.nn.init.zeros_(self.beta.weight)

    def hidden(self, rows):
        shape = rows.shape
        flat = rows.reshape(-1)
        with torch.autocast('cuda', dtype=torch.bfloat16):
            zs = [e(self.ctx, flat) for e in self.enc]
            g = None if self.gate is None else torch.sigmoid(GATE_SCALE * self.gate)       # the scale makes the gate move at the speed of the heads
            z = zs[0] if g is None else g * zs[0] + (1 - g) * zs[1]
            h = self.trunk(z.flatten(1))
        return h.float(), shape

    def forward(self, rows, u=None):
        h, shape = self.hidden(rows)
        logits = self.out(h).view(*shape, -1)
        if not self.nu:
            return logits
        hu = torch.cat([h, u.reshape(-1, u.shape[-1]).float()], -1)
        a = self.w(torch.tanh(self.V(hu)) * torch.sigmoid(self.U(hu))).squeeze(-1) + self.beta(u.reshape(-1, u.shape[-1]).float()).squeeze(-1)
        return logits, a.view(shape)

    def gates(self):
        return None if self.gate is None else torch.sigmoid(GATE_SCALE * self.gate).mean().item()    # mean weight of the first (BioCLIP 2) token set


def fit_bags(ctx, target, weight, member, seed=0, epochs=30, lr=5e-4):
    """The bag training of ``regime_tests.fit`` (8 photographs per species and step, set-valued loss) with a TokenHead on rows."""
    import regime_tests as R
    DEV = member.device
    torch.manual_seed(seed)
    head = TokenHead(ctx, target.shape[1]).to(DEV)
    opt = torch.optim.AdamW(head.parameters(), lr=lr, weight_decay=1e-4)
    steps = epochs * (len(member) * member.shape[1] // 8 // 512 + 1)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, lr, total_steps=steps)
    head.train()
    m = member.shape[1]
    for _ in range(epochs):
        for _rep in range(max(m // 8, 1)):
            pick = member.gather(1, torch.randint(0, m, (len(member), 8), device=DEV))
            order = torch.randperm(len(member), device=DEV)
            for i in range(0, len(order), 512):
                b = order[i:i + 512]
                p = torch.softmax(head(pick[b]), 2).mean(1)
                l = R.loss_of(torch.log(p + 1e-12), target[b], weight[b], 'set')
                opt.zero_grad(); l.backward(); opt.step()
                if sched.last_epoch < steps - 1:
                    sched.step()
    head.eval()
    return head


def predict(head, rows, chunk=16384):
    """Photograph probabilities for a LongTensor of rows (``regime_tests.prob`` with a smaller chunk for the token memory)."""
    with torch.no_grad():
        return torch.cat([torch.softmax(head(rows[i:i + chunk]), 1) for i in range(0, len(rows), chunk)])
