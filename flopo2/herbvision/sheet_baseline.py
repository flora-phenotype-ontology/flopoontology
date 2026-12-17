"""Baselines for traits from herbarium sheets: linear heads on frozen whole-sheet embeddings, and a family guess.

    sheet_baseline.py EMB_DIR PILOT.tsv LABELS.tsv MEASURES.tsv OUT_DIR [--epochs 8]

EMB_DIR: sheets-*.npy/.ids of embed_sheets.py (one or more folders, comma-separated).  LABELS: labels-v6.tsv of the
photograph model (taxon, genus, family, trait, allowed, ...); MEASURES: measure-labels-v4.tsv (taxon, trait, log10_m).
Genera are held out in the five folds of the photograph model (md5 of the genus name).  For each fold one linear layer
is trained on the sheets of the other four: per categorical trait a softmax whose loss is the probability mass outside
the values the floras allow, per size a regression of log10.  A species' prediction is the mean over its sheets.
Writes OUT_DIR/linear/species-pred.tsv.gz and OUT_DIR/family/species-pred.tsv.gz (taxon, trait, sheets, values) in the
format of the trait benchmark; the family run gives every held-out species the mean label of the training species of
its family (all training species if the family is not in training).
"""
import argparse, collections, csv, glob, gzip, hashlib, os, sys, time
import numpy as np
import torch


def fold_of(genus):
    return (int(hashlib.md5(genus.encode()).hexdigest()[:8], 16) % 10) // 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("emb"); ap.add_argument("pilot"); ap.add_argument("labels"); ap.add_argument("measures"); ap.add_argument("out")
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--wd", type=float, default=1e-4)
    a = ap.parse_args()
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    t0 = time.time()

    sheet_taxon = {}
    with open(a.pilot, newline="") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            sheet_taxon[int(r["gbifID"])] = r["taxon"]
    X, taxa = [], []
    for d in a.emb.split(","):
        for p in sorted(glob.glob(os.path.join(d, "sheets-*.npy"))):
            ids = [int(x) for x in open(p[:-4] + ".ids").read().split()]
            e = np.load(p)
            keep = [i for i, g in enumerate(ids) if g in sheet_taxon]
            X.append(e[keep]); taxa += [sheet_taxon[ids[i]] for i in keep]
    X = np.concatenate(X).astype(np.float32)
    print(f"sheets {len(taxa)} dim {X.shape[1]}  {time.time() - t0:.0f}s", flush=True)

    species = sorted(set(taxa)); sidx = {t: i for i, t in enumerate(species)}
    sp_of = np.array([sidx[t] for t in taxa])
    genus, family = {}, {}
    cat = collections.defaultdict(dict)                       # trait -> taxon -> set of values
    with open(a.labels, newline="") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r["taxon"] in sidx:
                genus[r["taxon"]] = r["genus"]; family[r["taxon"]] = r["family"]
                if r["allowed"]:
                    cat[r["trait"]][r["taxon"]] = set(r["allowed"].split("|"))
    num = collections.defaultdict(dict)
    with open(a.measures, newline="") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r["taxon"] in sidx:
                num[r["trait"]][r["taxon"]] = float(r["log10_m"])
    ctraits = sorted(cat); ntraits = sorted(num)
    classes = {t: sorted({v for s in cat[t].values() for v in s}) for t in ctraits}
    off, k = {}, 0
    for t in ctraits:
        off[t] = k; k += len(classes[t])
    S = len(species)
    A = np.zeros((S, k), np.bool_)                              # allowed values
    H = np.zeros((S, len(ctraits)), np.bool_)                   # has a label for the trait
    for j, t in enumerate(ctraits):
        ci = {c: i for i, c in enumerate(classes[t])}
        for tx, vals in cat[t].items():
            H[sidx[tx], j] = True
            for v in vals:
                A[sidx[tx], off[t] + ci[v]] = True
    Y = np.full((S, len(ntraits)), np.nan, np.float32)
    for j, t in enumerate(ntraits):
        for tx, v in num[t].items():
            Y[sidx[tx], j] = v
    mu, sd = np.nanmean(Y, 0), np.nanstd(Y, 0) + 1e-6
    fold = np.array([fold_of(genus.get(t, t.split()[0])) for t in species])
    fam = np.array([family.get(t, "") for t in species])
    print(f"species {S}; categorical traits {len(ctraits)} ({k} classes); sizes and counts {len(ntraits)}; folds {np.bincount(fold)}", flush=True)

    P = np.zeros((S, k), np.float32); R = np.zeros((S, len(ntraits)), np.float32)       # linear head
    FP = np.zeros((S, k), np.float32); FR = np.zeros((S, len(ntraits)), np.float32)     # family guess
    nsheet = np.bincount(sp_of, minlength=S)
    Xg = torch.from_numpy(X).to(dev); spg = torch.from_numpy(sp_of).to(dev)
    Ag = torch.from_numpy(A).to(dev); Hg = torch.from_numpy(H).to(dev)
    Yg = torch.from_numpy((Y - mu) / sd).to(dev)
    sl = [(off[t], off[t] + len(classes[t])) for t in ctraits]
    for f in range(5):
        tr = torch.from_numpy(np.flatnonzero(fold[sp_of] != f)).to(dev)
        te = torch.from_numpy(np.flatnonzero(fold[sp_of] == f)).to(dev)
        torch.manual_seed(f)
        net = torch.nn.Linear(X.shape[1], k + len(ntraits)).to(dev)
        opt = torch.optim.AdamW(net.parameters(), lr=a.lr, weight_decay=a.wd)
        steps = a.epochs * (len(tr) // 4096 + 1)
        sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=a.lr * 10, total_steps=steps)
        for ep in range(a.epochs):
            perm = tr[torch.randperm(len(tr), device=dev)]
            tot = 0.0
            for b in range(0, len(perm), 4096):
                i = perm[b:b + 4096]; s = spg[i]
                out = net(Xg[i])
                loss = 0.0
                for j, (lo, hi) in enumerate(sl):
                    h = Hg[s, j]
                    if h.any():
                        lg = out[h, lo:hi]
                        ok = torch.logsumexp(lg.masked_fill(~Ag[s[h], lo:hi], -1e9), 1)
                        loss = loss + (torch.logsumexp(lg, 1) - ok).mean()
                y = Yg[s]; m = ~torch.isnan(y)
                if m.any():
                    loss = loss + len(ntraits) * ((out[:, k:] - torch.nan_to_num(y)) ** 2)[m].mean()
                opt.zero_grad(); loss.backward(); opt.step(); sched.step()
                tot += float(loss)
            print(f"fold {f} epoch {ep} loss {tot / (len(perm) // 4096 + 1):.3f}  {time.time() - t0:.0f}s", flush=True)
        with torch.no_grad():
            out = torch.cat([net(Xg[te[b:b + 65536]]) for b in range(0, len(te), 65536)])
            pr = torch.cat([torch.softmax(out[:, lo:hi], 1) for lo, hi in sl], 1).cpu().numpy()
            rg = out[:, k:].cpu().numpy() * sd + mu
        s = sp_of[te.cpu().numpy()]
        np.add.at(P, s, pr); np.add.at(R, s, rg)
        # family guess from the training species
        trs = np.flatnonzero((fold != f) & (nsheet > 0)); tes = np.flatnonzero((fold == f) & (nsheet > 0))
        Af = A[trs] / np.maximum(1, np.stack([A[trs, lo:hi].sum(1) for lo, hi in sl for _ in range(hi - lo)], 1))
        byfam = collections.defaultdict(list)
        for i, x in enumerate(trs):
            byfam[fam[x]].append(i)
        def guess(rows):
            g = np.zeros(k, np.float32)
            for j, (lo, hi) in enumerate(sl):
                r = [x for x in rows if H[trs[x], j]]
                v = Af[r, lo:hi].mean(0) if r else np.zeros(hi - lo)
                g[lo:hi] = v / v.sum() if v.sum() > 0 else np.nan
            with np.errstate(all="ignore"):
                return g, np.nanmean(Y[trs[rows]], 0)
        allg = guess(list(range(len(trs))))
        cache = {}
        for x in tes:
            if fam[x] not in cache:
                g, y = guess(byfam[fam[x]]) if fam[x] in byfam else allg
                g = np.where(np.isnan(g), allg[0], g); y = np.where(np.isnan(y), allg[1], y)
                cache[fam[x]] = (g, y)
            FP[x], FR[x] = cache[fam[x]]
    n = np.maximum(1, nsheet)[:, None]
    P /= n; R /= n
    for name, pp, rr in (("linear", P, R), ("family", FP, FR)):
        os.makedirs(os.path.join(a.out, name), exist_ok=True)
        with gzip.open(os.path.join(a.out, name, "species-pred.tsv.gz"), "wt", compresslevel=3) as o:
            o.write("taxon\ttrait\tphotographs\tvalues\n")
            for i in np.flatnonzero(nsheet > 0):
                for j, t in enumerate(ctraits):
                    lo, hi = sl[j]
                    o.write(f"{species[i]}\t{t}\t{nsheet[i]}\t" + ";".join(f"{c}={pp[i, lo + q]:.3f}" for q, c in enumerate(classes[t])) + "\n")
                for j, t in enumerate(ntraits):
                    o.write(f"{species[i]}\t{t}\t{nsheet[i]}\t{rr[i, j]:.4f}\n")
        open(os.path.join(a.out, name, "split.txt"), "w").write("genus\n")
    print(f"done {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
