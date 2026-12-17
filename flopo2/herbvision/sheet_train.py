"""Training tests for traits from herbarium sheets: heads on frozen sheet embeddings, several arms in one process.

    sheet_train.py fit --emb DIR[,DIR] --pilot PILOT.tsv --labels LABELS.tsv --measures MEASURES.tsv --out ROOT --arms FILE
                       [--tiles DIR[,DIR]] [--emb-extra DIR[,DIR]] [--tiles-extra DIR[,DIR]] [--photos EMB_DIR --photo-table TSV] [--part I/N]
    sheet_train.py write ROOT [NAME ...]         (CPU: ROOT/NAME/pred.npz -> ROOT/NAME/species-pred.tsv.gz, benchmark format)

The data are loaded once and stay on the GPU; the arms of FILE are fitted one after the other (one line per arm:
``NAME [options]``; an arm whose pred.npz exists is skipped; --part I/N takes every N-th arm, for several processes on
one GPU).  Genera are held out in the five folds of the photograph model (md5 of the genus name); every sheet is
predicted by the head that saw no species of its genus.

Arm options
    --head linear|mlp       one linear layer, or one hidden layer (--hidden, --drop)
    --feat whole|cat|mil    whole-sheet embedding; whole + mean of the tile embeddings; attention pooling over whole + tiles
    --loss set|bag          per sheet: mass outside the allowed values; bag: the mean probability of --bag sheets of a species
    --weight species|sheet|sqrt   what counts once in the loss
    --photos                photographs of the training genera are added to the training rows (needs --photos/--photo-table)
    --photo-weight W        weight of the photographs against the sheets (default 1: a species counts once per domain)
    --calib                 per trait and fold, from the held-out predictions of the other folds: temperature and pooling
                            (mean or geometric) with the lowest set-valued NLL of the species, then the strength of the
                            logit adjustment (Menon et al. 2021) with the best balanced accuracy.  The uncalibrated species
                            means are kept as ``raw``.
    --epochs --lr --wd --batch --seed
"""
import argparse, collections, csv, glob, gzip, hashlib, json, os, shlex, sys, time
import numpy as np


def fold_of(genus):
    return (int(hashlib.md5(genus.encode()).hexdigest()[:8], 16) % 10) // 2


def arm_parser():
    p = argparse.ArgumentParser(prog="arm")
    p.add_argument("name")
    p.add_argument("--head", default="linear", choices=("linear", "mlp"))
    p.add_argument("--hidden", type=int, default=1024)
    p.add_argument("--drop", type=float, default=0.1)
    p.add_argument("--feat", default="whole", choices=("whole", "cat", "mil"))
    p.add_argument("--att", type=int, default=4, help="--feat mil: attention heads")
    p.add_argument("--loss", default="set", choices=("set", "bag"))
    p.add_argument("--bag", type=int, default=8)
    p.add_argument("--weight", default="species", choices=("species", "sheet", "sqrt"))
    p.add_argument("--photos", action="store_true")
    p.add_argument("--photo-weight", type=float, default=1.0)
    p.add_argument("--calib", action="store_true")
    p.add_argument("--test-inst", action="store_true", help="a species is predicted from the sheets of the institutions of its fold's institution group only")
    p.add_argument("--inst-split", action="store_true", help="--test-inst, and those institutions are also left out of training (institution and genus both unseen)")
    p.add_argument("--epochs", type=int, default=8)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--wd", type=float, default=1e-4)
    p.add_argument("--batch", type=int, default=4096)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--save", action="store_true", help="save the five genus-fold heads, a sixth head fitted on all folds, and "
                   "release.json (traits, classes, size scaling, calibration) to ROOT/NAME/heads/")
    return p


def load_emb(dirs, prefix="sheets"):
    X, ids = [], []
    for d in dirs.split(","):
        for p in sorted(glob.glob(os.path.join(d, prefix + "-*.npy"))):
            X.append(np.load(p)); ids += [int(x) for x in open(p[:-4] + ".ids").read().split()]
    return np.concatenate(X), np.array(ids, np.int64)


def fit(a):
    import torch
    dev = "cuda"
    t0 = time.time()
    arms = []
    for line in open(a.arms):
        line = line.split("#")[0].strip()
        if line:
            arms.append(arm_parser().parse_args(shlex.split(line)))
    if a.part:
        i, n = (int(x) for x in a.part.split("/"))
        arms = [m for q, m in enumerate(arms) if q % n == i]
    arms = [m for m in arms if not os.path.exists(os.path.join(a.out, m.name, "pred.npz"))]
    if not arms:
        print("nothing to do"); return
    need_photos = any(m.photos for m in arms); need_tiles = any(m.feat != "whole" for m in arms)

    sheet_taxon, sheet_inst = {}, {}
    with open(a.pilot, newline="") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            sheet_taxon[int(r["gbifID"])] = r["taxon"]; sheet_inst[int(r["gbifID"])] = r["institutionCode"]
    X, ids = load_emb(a.emb)
    if a.emb_extra:
        X2, ids2 = load_emb(a.emb_extra)
        pos = {g: i for i, g in enumerate(ids2.tolist())}
        k_ = np.array([g in pos for g in ids.tolist()])
        X, ids = X[k_], ids[k_]
        X = np.concatenate([X, X2[[pos[g] for g in ids.tolist()]]], 1)
    Tl = None
    if need_tiles:
        Tl, tid = load_emb(a.tiles, "tiles")                    # (n, tiles, d)
        pos = {g: i for i, g in enumerate(tid.tolist())}
        k_ = np.array([g in pos for g in ids.tolist()])
        X, ids = X[k_], ids[k_]
        Tl = Tl[[pos[g] for g in ids.tolist()]]
        if a.tiles_extra:                                        # a second encoder's tile vectors, joined by sheet id
            T2, tid2 = load_emb(a.tiles_extra, "tiles")
            pos = {g: i for i, g in enumerate(tid2.tolist())}
            k_ = np.array([g in pos for g in ids.tolist()])
            X, ids, Tl = X[k_], ids[k_], Tl[k_]
            d1 = Tl.shape[2]
            both = np.empty((len(ids), Tl.shape[1], d1 + T2.shape[2]), Tl.dtype)
            both[:, :, :d1] = Tl
            del Tl
            order = np.array([pos[g] for g in ids.tolist()])
            for i in range(0, len(order), 100000):
                both[i:i + 100000, :, d1:] = T2[order[i:i + 100000]]
            del T2
            Tl = both
    k_ = np.array([g in sheet_taxon for g in ids.tolist()])
    X, ids = X[k_], ids[k_]
    if Tl is not None:
        Tl = Tl[k_]
    taxa = [sheet_taxon[g] for g in ids.tolist()]
    ibucket = np.array([int(hashlib.md5(sheet_inst[g].encode()).hexdigest()[:8], 16) % 5 for g in ids.tolist()])
    del sheet_taxon, sheet_inst
    ptaxa, XP = [], None
    if need_photos:
        ptax = {}
        with open(a.photo_table, newline="") as f:
            for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
                ptax[int(r["photo_id"])] = r["taxon"]
        XP, pid = load_emb(a.photos, "emb")
        k_ = np.array([g in ptax for g in pid.tolist()])
        XP, pid = XP[k_], pid[k_]
        ptaxa = [ptax[g] for g in pid.tolist()]
        del ptax
    N = len(taxa)
    print(f"sheets {N} dim {X.shape[1]} tiles {None if Tl is None else Tl.shape[1]} photographs {len(ptaxa)}  {time.time() - t0:.0f}s", flush=True)

    species = sorted(set(taxa) | set(ptaxa)); sidx = {t: i for i, t in enumerate(species)}; S = len(species)
    sp_sheet = np.array([sidx[t] for t in taxa]); sp_photo = np.array([sidx[t] for t in ptaxa], np.int64)
    genus, family, cat, num = {}, {}, collections.defaultdict(dict), collections.defaultdict(dict)
    with open(a.labels, newline="") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r["taxon"] in sidx:
                genus[r["taxon"]] = r["genus"]; family[r["taxon"]] = r["family"]
                if r["allowed"]:
                    cat[r["trait"]][r["taxon"]] = set(r["allowed"].split("|"))
    with open(a.measures, newline="") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r["taxon"] in sidx:
                num[r["trait"]][r["taxon"]] = float(r["log10_m"])
    ctraits, ntraits = sorted(cat), sorted(num)
    classes = {t: sorted({v for s in cat[t].values() for v in s}) for t in ctraits}
    J, Cm, R = len(ctraits), max(len(c) for c in classes.values()), len(ntraits)
    off, k = [], 0
    for t in ctraits:
        off.append(k); k += len(classes[t])
    cls_idx = np.full((J, Cm), k, np.int64)                     # index of the class in the output; k = padding column
    A = np.zeros((S, J, Cm), np.bool_); H = np.zeros((S, J), np.bool_)
    for j, t in enumerate(ctraits):
        cls_idx[j, :len(classes[t])] = off[j] + np.arange(len(classes[t]))
        ci = {c: i for i, c in enumerate(classes[t])}
        for tx, vals in cat[t].items():
            H[sidx[tx], j] = True
            for v in vals:
                A[sidx[tx], j, ci[v]] = True
    Y = np.full((S, R), np.nan, np.float32)
    for j, t in enumerate(ntraits):
        for tx, v in num[t].items():
            Y[sidx[tx], j] = v
    mu, sd = np.nanmean(Y, 0), np.nanstd(Y, 0) + 1e-6
    fold = np.array([fold_of(genus.get(t, t.split()[0])) for t in species])
    nsheet = np.bincount(sp_sheet, minlength=S); nphoto = np.bincount(sp_photo, minlength=S)
    print(f"species {S} (with sheets {(nsheet > 0).sum()}); categorical traits {J} ({k} classes, at most {Cm}); sizes and counts {R}", flush=True)
    os.makedirs(a.out, exist_ok=True)
    json.dump({"species": species, "ctraits": ctraits, "classes": classes, "ntraits": ntraits, "nsheet": nsheet.tolist()},
              open(os.path.join(a.out, f"meta-{os.getpid()}.json"), "w"))
    meta_name = f"meta-{os.getpid()}.json"

    Xg = torch.from_numpy(X).to(dev); del X
    Tg = torch.from_numpy(Tl).to(dev) if Tl is not None else None; del Tl
    XPg = torch.from_numpy(XP).to(dev) if XP is not None else None; del XP
    spg = torch.from_numpy(np.concatenate([sp_sheet, sp_photo])).to(dev)
    Ag, Hg = torch.from_numpy(A).to(dev), torch.from_numpy(H).to(dev)
    Yg = torch.from_numpy((Y - mu) / sd).to(dev)
    cig = torch.from_numpy(cls_idx).to(dev)
    foldg = torch.from_numpy(fold).to(dev)
    validg = cig < k
    ibg = torch.from_numpy(ibucket).to(dev)
    d0 = Xg.shape[1]

    def feats(rows, m):
        """Input of the head for the rows (sheets first, then photographs)."""
        if m.feat == "whole":
            if XPg is None or int(rows.max()) < N:
                return Xg[rows].float()
            out = torch.empty(len(rows), d0, device=dev)
            sh = rows < N
            out[sh] = Xg[rows[sh]].float(); out[~sh] = XPg[rows[~sh] - N].float()
            return out
        if m.feat == "cat":
            return torch.cat([Xg[rows].float(), Tg[rows].float().mean(1)], 1)
        return torch.cat([Xg[rows].float()[:, None], Tg[rows].float()], 1)

    class Head(torch.nn.Module):
        def __init__(self, m):
            super().__init__()
            self.m = m
            d = d0 + Tg.shape[2] if m.feat == "cat" else d0
            if m.feat == "mil":
                self.inp = torch.nn.Sequential(torch.nn.Linear(d, m.hidden), torch.nn.GELU(), torch.nn.Dropout(m.drop))
                self.att = torch.nn.Sequential(torch.nn.Linear(m.hidden, 128), torch.nn.Tanh(), torch.nn.Linear(128, m.att))
                self.out = torch.nn.Linear(m.hidden * m.att, k + R)
            elif m.head == "mlp":
                self.out = torch.nn.Sequential(torch.nn.Linear(d, m.hidden), torch.nn.GELU(), torch.nn.Dropout(m.drop), torch.nn.Linear(m.hidden, k + R))
            else:
                self.out = torch.nn.Linear(d, k + R)

        def forward(self, x):
            if self.m.feat == "mil":
                h = self.inp(x)                                  # (B, V, hidden)
                w = torch.softmax(self.att(h), 1)                # (B, V, heads)
                x = torch.einsum("bvh,bvg->bgh", h, w).flatten(1)
            return self.out(x)

    def pad(out):                                              # (B, k + R) -> (B, J, Cm) logits, padding -1e9
        z = torch.cat([out[:, :k], out.new_full((len(out), 1), -1e9)], 1)
        return z[:, cig]

    for m in arms:
        ta = time.time()
        torch.manual_seed(m.seed)
        L = torch.zeros(N, k + R, device=dev, dtype=torch.float16)       # held-out outputs of every sheet
        rows_all = torch.arange(N + (len(sp_photo) if m.photos else 0), device=dev)
        cnt = torch.from_numpy(np.concatenate([nsheet[sp_sheet], nphoto[sp_photo]])).to(dev).float()
        w_all = {"species": 1.0 / cnt, "sheet": torch.ones_like(cnt), "sqrt": cnt ** -0.5}[m.weight]
        if m.photos:
            w_all = w_all.clone(); w_all[N:] *= m.photo_weight
        od = os.path.join(a.out, m.name); hd = os.path.join(od, "heads")
        if m.save:
            os.makedirs(hd, exist_ok=True)
        for f in range(6 if m.save else 5):                     # fold 5 = all genera (release head; predicts nothing here)
            tr = rows_all[foldg[spg[rows_all]] != f]
            if m.inst_split:
                tr = tr[(tr >= N) | (ibg[tr.clamp(max=N - 1)] != f)]
            te = torch.arange(N, device=dev); te = te[foldg[spg[te]] == f]
            net = Head(m).to(dev)
            opt = torch.optim.AdamW(net.parameters(), lr=m.lr, weight_decay=m.wd)
            if m.loss == "bag":                                 # species of the training folds with sheets, their rows in order
                srt = tr[tr < N][torch.argsort(spg[tr[tr < N]], stable=True)]
                us, uc = torch.unique_consecutive(spg[srt], return_counts=True)
                ustart = torch.cumsum(uc, 0) - uc
                nb = len(us) // (m.batch // m.bag) + 1
            else:
                nb = len(tr) // m.batch + 1
            sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=m.lr * 10, total_steps=m.epochs * nb)
            for ep in range(m.epochs):
                net.train(); tot = 0.0
                perm = torch.randperm(len(us) if m.loss == "bag" else len(tr), device=dev)
                for b in range(nb):
                    if m.loss == "bag":
                        q = perm[b * (m.batch // m.bag):(b + 1) * (m.batch // m.bag)]
                        if not len(q):
                            continue
                        pick = ustart[q][:, None] + (torch.rand(len(q), m.bag, device=dev) * uc[q][:, None]).long()
                        i = srt[pick.flatten()]; s = us[q]
                        out = net(feats(i, m))
                        p = torch.softmax(pad(out), 2).view(len(q), m.bag, J, Cm).mean(1)
                        h = Hg[s].float()
                        lc = -torch.log((p * Ag[s]).sum(2).clamp(min=1e-8)) * h
                        loss = (lc.sum(0) / h.sum(0).clamp(min=1.0)).sum()
                        reg = out[:, k:].view(len(q), m.bag, R).mean(1); w = torch.ones(len(q), device=dev)
                    else:
                        i = tr[perm[b * m.batch:(b + 1) * m.batch]]
                        if not len(i):
                            continue
                        s = spg[i]; w = w_all[i]
                        out = net(feats(i, m))
                        z = pad(out)
                        h = Hg[s].float() * w[:, None]
                        lc = (torch.logsumexp(z, 2) - torch.logsumexp(z.masked_fill(~Ag[s], -1e9), 2)) * h
                        loss = (lc.sum(0) / h.sum(0).clamp(min=1e-8)).sum()
                        reg = out[:, k:]
                    y = Yg[s]; mk = (~torch.isnan(y)).float() * w[:, None]
                    loss = loss + (((reg - torch.nan_to_num(y)) ** 2 * mk).sum(0) / mk.sum(0).clamp(min=1e-8)).sum()
                    opt.zero_grad(set_to_none=True); loss.backward(); opt.step(); sched.step()
                    tot += float(loss.detach())
                print(f"{m.name} fold {f} epoch {ep} loss {tot / nb:.3f}  {time.time() - ta:.0f}s", flush=True)
            net.eval()
            with torch.no_grad():
                for b in range(0, len(te), 16384):
                    i = te[b:b + 16384]
                    L[i] = net(feats(i, m)).half()
            if m.save:
                torch.save({k_: v.detach().cpu() for k_, v in net.state_dict().items()}, os.path.join(hd, f"head-{f}.pt"))
            del net, opt

        # species level
        with torch.no_grad():
            sps = torch.from_numpy(sp_sheet).to(dev)
            kept = (ibg == foldg[sps]).float() if (m.test_inst or m.inst_split) else torch.ones(N, device=dev)
            nk_t = torch.zeros(S, device=dev).index_add_(0, sps, kept)
            nk = nk_t.cpu().numpy().astype(np.int64)                # sheets a species is predicted from
            n_sp = nk_t.clamp(min=1.0)
            Rm = (torch.zeros(S, R, device=dev).index_add_(0, sps, L[:, k:].float() * kept[:, None]) / n_sp[:, None]).cpu().numpy() * sd + mu

            def agg(T, geo):
                acc = torch.zeros(S, J, Cm, device=dev)
                for b in range(0, N, 65536):
                    z = pad(L[b:b + 65536].float()) / T
                    acc.index_add_(0, sps[b:b + 65536], (torch.log_softmax(z, 2) if geo else torch.softmax(z, 2)) * kept[b:b + 65536, None, None])
                acc /= n_sp[:, None, None]
                return torch.softmax(acc, 2) if geo else acc
            Praw = agg(1.0, False)
            P = Praw.clone(); log = {}
            if m.calib:
                has = nk_t > 0
                grid = [(float(T), g) for g in (False, True) for T in np.exp(np.linspace(np.log(0.4), np.log(4.0), 31))]
                other = torch.stack([(foldg != f) & has for f in range(5)]).float()          # (5, S)
                den = (other[:, :, None] * Hg.float()[None]).sum(1).clamp(min=1.0)         # (5, J)
                best = torch.full((5, J), 1e9, device=dev); arg = torch.zeros(5, J, dtype=torch.long, device=dev)
                for q, (T, g) in enumerate(grid):
                    nll = -torch.log((agg(T, g) * Ag).sum(2).clamp(min=1e-12)) * Hg.float()  # (S, J)
                    v = (other @ nll) / den
                    better = v < best
                    best[better] = v[better]; arg[better] = q
                for q, (T, g) in enumerate(grid):
                    use = arg == q                               # (5, J)
                    if not bool(use.any()):
                        continue
                    Pq = agg(T, g)
                    for f in range(5):
                        if bool(use[f].any()):
                            rows = (foldg == f).nonzero()[:, 0]; cols = use[f].nonzero()[:, 0]
                            P[rows[:, None], cols[None, :]] = Pq[rows[:, None], cols[None, :]]
                # logit adjustment: per fold and trait, fitted on the other folds' species with one allowed value.  The other
                # folds' probabilities at the chosen temperature are needed, so one more pass per fold.
                taus = np.zeros((5, J)); single = (Ag.sum(2) == 1) & Hg
                An = Ag.float() / Ag.float().sum(2, keepdim=True).clamp(min=1.0)
                tau_grid = np.arange(0.0, 1.21, 0.1)
                for f in range(5):
                    Pf = Praw.clone()
                    for q in torch.unique(arg[f]).tolist():
                        cols = (arg[f] == q).nonzero()[:, 0]
                        Pf[:, cols] = agg(*grid[q])[:, cols]
                    o = other[f].bool()
                    pi = (An * (o[:, None] & Hg)[:, :, None]).sum(0); pi = (pi / pi.sum(1, keepdim=True).clamp(min=1e-8)).clamp(min=1e-6)   # (J, Cm)
                    lp = torch.log(Pf.clamp(min=1e-9)).masked_fill(~validg[None], -1e9)      # padding never wins
                    lpi = torch.log(pi).masked_fill(~validg, 0.0)
                    yv = Ag.float().argmax(2)
                    for j in range(J):
                        r = (o & single[:, j]).nonzero()[:, 0]
                        if len(r) < 20:
                            continue
                        y = yv[r, j]; nc = torch.bincount(y, minlength=Cm).float(); ok = nc >= 5
                        bb, bt = -1.0, 0.0
                        for tau in tau_grid:
                            hit = ((lp[r, j] - tau * lpi[j]).argmax(1) == y).float()
                            rec = torch.zeros(Cm, device=dev).index_add_(0, y, hit) / nc.clamp(min=1.0)
                            v = float(rec[ok].mean()) if bool(ok.any()) else 0.0
                            if v > bb + 1e-9:
                                bb, bt = v, float(tau)
                        taus[f, j] = bt
                    rows = (foldg == f).nonzero()[:, 0]
                    tt = torch.from_numpy(taus[f]).to(dev).float()
                    P[rows] = torch.softmax((torch.log(P[rows].clamp(min=1e-9)) - tt[None, :, None] * lpi[None]).masked_fill(~validg[None], -1e9), 2)
                    del Pf
                log = {"T": [[grid[q][0] for q in row] for row in arg.tolist()], "geo": [[grid[q][1] for q in row] for row in arg.tolist()], "tau": taus.tolist()}

            # quick scores against the flora labels of the held-out species (the benchmark is the real test)
            def quick(Pm):
                has_t = nk_t > 0
                single = (Ag.sum(2) == 1) & Hg & has_t[:, None]
                yv, pr = Ag.float().argmax(2), Pm.argmax(2)
                inset = float(((Ag.gather(2, pr[:, :, None])[:, :, 0] & Hg & has_t[:, None]).float().sum(0) / (Hg & has_t[:, None]).float().sum(0).clamp(min=1.0)).mean())
                ba = []
                for j in range(J):
                    r = single[:, j].nonzero()[:, 0]
                    if len(r) < 20:
                        continue
                    y = yv[r, j]; nc = torch.bincount(y, minlength=Cm).float(); ok = nc >= 5
                    rec = torch.zeros(Cm, device=dev).index_add_(0, y, (pr[r, j] == y).float()) / nc.clamp(min=1.0)
                    if bool(ok.any()):
                        ba.append(float(rec[ok].mean()))
                return float(np.mean(ba)), inset
            ba, inset = quick(P); ba0, inset0 = quick(Praw)
            rs = []
            for j in range(R):
                ok = ~np.isnan(Y[:, j]) & (nk > 0)
                if ok.sum() > 20:
                    rs.append(float(np.corrcoef(Y[ok, j], Rm[ok, j])[0, 1]))
        res = {"arm": vars(m), "balanced_accuracy": ba, "in_set": inset, "balanced_accuracy_raw": ba0, "in_set_raw": inset0,
               "size_r": float(np.mean(rs)) if rs else None, "seconds": time.time() - ta, "calibration": log}
        os.makedirs(od, exist_ok=True)
        json.dump(res, open(os.path.join(od, "quick.json"), "w"))
        if m.save:
            prior = (Ag.float() / Ag.float().sum(2, keepdim=True).clamp(min=1.0) * Hg[:, :, None]).sum(0)
            prior = (prior / prior.sum(1, keepdim=True).clamp(min=1e-8)).clamp(min=1e-6).cpu().numpy()
            json.dump({"arm": vars(m), "encoder": "BioCLIP 2 (imageomics/bioclip-2), image embedding",
                       "input_dim": int(d0), "tile_dim": None if Tg is None else int(Tg.shape[2]),
                       "categorical_traits": ctraits, "classes": classes, "output_index": cls_idx.tolist(), "n_class_outputs": int(k),
                       "size_traits": ntraits, "size_unit": "log10 metres (lengths) or log10 count", "size_mean": mu.tolist(), "size_sd": sd.tolist(),
                       "class_prior": prior.tolist(),
                       "fold_rule": "fold = (int(md5(genus).hexdigest()[:8], 16) % 10) // 2; head-f never saw a genus of fold f; head-5 saw all genera",
                       "calibration": log, "species": S, "sheets": int(N), "balanced_accuracy_internal": ba},
                      open(os.path.join(hd, "release.json"), "w"))
        Pc = torch.zeros(S, k, device=dev); Pr = torch.zeros(S, k, device=dev)
        valid = cig < k
        Pc[:, cig[valid]] = P[:, valid]; Pr[:, cig[valid]] = Praw[:, valid]
        np.savez(os.path.join(od, "pred.tmp.npz"), P=Pc.cpu().numpy().astype(np.float16), Praw=Pr.cpu().numpy().astype(np.float16), R=Rm.astype(np.float32), n=nk, meta=meta_name)
        os.replace(os.path.join(od, "pred.tmp.npz"), os.path.join(od, "pred.npz"))
        print(f"ARM {m.name}: balanced accuracy {ba:.4f} (raw {ba0:.4f}), in set {inset:.4f} (raw {inset0:.4f}), sizes r {res['size_r']:.4f}, {time.time() - ta:.0f}s", flush=True)
        del L, P, Praw
    print(f"done {time.time() - t0:.0f}s", flush=True)


def write(root, names):
    names = names or sorted(n for n in os.listdir(root) if os.path.exists(os.path.join(root, n, "pred.npz")))
    metas = {}
    for name in names:
        od = os.path.join(root, name)
        z = np.load(os.path.join(od, "pred.npz"))
        mn = str(z["meta"])
        if mn not in metas:
            metas[mn] = json.load(open(os.path.join(root, mn)))
        mt = metas[mn]
        species, ctraits, classes, ntraits, nsheet = mt["species"], mt["ctraits"], mt["classes"], mt["ntraits"], mt["nsheet"]
        for key, sub in (("P", ""), ("Praw", "raw")):
            dst = os.path.join(od, sub); os.makedirs(dst, exist_ok=True)
            if os.path.exists(os.path.join(dst, "species-pred.tsv.gz")):
                continue
            if sub and not json.load(open(os.path.join(od, "quick.json")))["arm"]["calib"]:
                continue
            P = z[key].astype(np.float32); R = z["R"]
            if "n" in z.files:
                nsheet = z["n"].tolist()
            with gzip.open(os.path.join(dst, "species-pred.tmp.gz"), "wt", compresslevel=3) as o:
                o.write("taxon\ttrait\tphotographs\tvalues\n")
                for i in np.flatnonzero(np.array(nsheet) > 0):
                    lo = 0
                    for t in ctraits:
                        c = classes[t]
                        o.write(f"{species[i]}\t{t}\t{nsheet[i]}\t" + ";".join(f"{v}={P[i, lo + q]:.3f}" for q, v in enumerate(c)) + "\n")
                        lo += len(c)
                    for j, t in enumerate(ntraits):
                        o.write(f"{species[i]}\t{t}\t{nsheet[i]}\t{R[i, j]:.4f}\n")
            os.replace(os.path.join(dst, "species-pred.tmp.gz"), os.path.join(dst, "species-pred.tsv.gz"))
            open(os.path.join(dst, "split.txt"), "w").write("genus\n")
        print("written", name, flush=True)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "write":
        return write(sys.argv[2], sys.argv[3:])
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("fit",))
    ap.add_argument("--emb", required=True); ap.add_argument("--emb-extra", default=""); ap.add_argument("--tiles-extra", default=""); ap.add_argument("--tiles", default="")
    ap.add_argument("--pilot", required=True); ap.add_argument("--labels", required=True); ap.add_argument("--measures", required=True)
    ap.add_argument("--photos", default=""); ap.add_argument("--photo-table", default="")
    ap.add_argument("--out", required=True); ap.add_argument("--arms", required=True); ap.add_argument("--part", default="")
    fit(ap.parse_args())


if __name__ == "__main__":
    main()
