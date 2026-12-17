"""Zero-shot baseline for sheet traits: BioCLIP 2 text prompts against the frozen sheet embeddings, no training.

    zero_shot.py text  --model MODEL_DIR --labels LABELS.tsv --out text.npz      (needs open_clip; one minute on CPU)
    zero_shot.py score --emb DIR[,DIR] --pilot PILOT.tsv --labels LABELS.tsv --text text.npz --out RUN_DIR [--tiles DIR]

Classes are the values of each categorical trait in the label table.  A class embedding is the normalised mean over
the prompt templates below.  A sheet gives softmax(100 * cosine) over the classes of a trait; a species is the mean
over its sheets (with --tiles: sheet = mean of the whole view and its tiles).  Output: RUN_DIR/species-pred.tsv.gz in
the benchmark format, categorical traits only.
"""
import argparse, csv, glob, gzip, json, os
from pathlib import Path
import numpy as np

TEMPLATES = ["a herbarium specimen of a plant with {}.", "a pressed and dried plant with {}.", "a plant with {}."]
WORDS = {"habit": "growth habit", "posture": "stem posture", "substrate": "growth substrate", "branching": "stem",
         "inflorescence": "inflorescence type", "spines": "spines"}


def phrase(trait, value):
    if trait.startswith("absent_"):
        part = trait[7:].replace("_", " ")
        return f"{part} {value}" if value == "present" else f"no {part}"
    if trait == "spines":
        return "spines" if value == "present" else "no spines"
    if trait in ("habit", "life_span"):
        return f"the {WORDS.get(trait, trait.replace('_', ' '))} {value}"
    if trait.endswith("_hair"):
        return f"{value} {trait[:-5]}"
    return f"{WORDS.get(trait, trait.replace('_', ' '))} {value}"


def read_classes(labels):
    cl = {}
    with open(labels, newline="") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r["allowed"]:
                cl.setdefault(r["trait"], set()).update(r["allowed"].split("|"))
    return {t: sorted(v) for t, v in sorted(cl.items())}


def text(a):
    import open_clip, torch
    model, _, _ = open_clip.create_model_and_transforms("ViT-L-14", pretrained=str(a.model / "open_clip_model.safetensors"))
    tok = open_clip.get_tokenizer("ViT-L-14"); model.eval()
    out, prompts = {}, {}
    with torch.no_grad():
        for t, vals in read_classes(a.labels).items():
            E = []
            for v in vals:
                ps = [tp.format(phrase(t, v)) for tp in TEMPLATES]; prompts[f"{t}={v}"] = ps
                z = torch.nn.functional.normalize(model.encode_text(tok(ps)).float(), dim=-1).mean(0)
                E.append(torch.nn.functional.normalize(z, dim=-1).numpy())
            out[t] = np.stack(E)
    np.savez(a.out, **out)
    Path(str(a.out) + ".prompts.json").write_text(json.dumps(prompts, indent=1))
    print("traits", len(out), "classes", sum(len(v) for v in out.values()))


def score(a):
    """One shard at a time, so memory stays at one shard (2,000 sheets and their tiles)."""
    classes = read_classes(a.labels); T = np.load(a.text)
    E = np.concatenate([T[t] for t in classes]).astype(np.float32); cut = np.cumsum([len(v) for v in classes.values()])[:-1]
    tax = {}
    with open(a.pilot, newline="") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            tax[int(r["gbifID"])] = r["taxon"]
    S, n, nsheet = {}, {}, 0
    for d in a.emb.split(","):
        for p in sorted(glob.glob(os.path.join(d, "sheets-*.npy"))):
            ids = [int(x) for x in open(p[:-4] + ".ids").read().split()]
            V = np.load(p).astype(np.float32)[:, None]                                  # (n, 1, d)
            if a.tiles:
                q = os.path.join(a.tiles, "tiles-" + os.path.basename(p)[7:])
                if not os.path.exists(q):
                    continue
                pos = {int(g): i for i, g in enumerate(open(q[:-4] + ".ids").read().split())}   # same sheets, other order
                keep = [i for i, g in enumerate(ids) if g in pos]
                ids = [ids[i] for i in keep]
                V = np.concatenate([V[keep], np.load(q).astype(np.float32)[[pos[g] for g in ids]]], 1)   # (n, 1 + tiles, d)
            Z = 100.0 * (V @ E.T); P = []
            for z in np.split(Z, cut, axis=2):
                z = z - z.max(2, keepdims=True); e = np.exp(z); P.append((e / e.sum(2, keepdims=True)).mean(1))
            P = np.concatenate(P, 1)
            for g, row in zip(ids, P):
                t = tax.get(g)
                if t is not None:
                    S[t] = S.get(t, 0) + row; n[t] = n.get(t, 0) + 1; nsheet += 1
    a.out.mkdir(parents=True, exist_ok=True)
    with gzip.open(a.out / "species-pred.tsv.gz", "wt", compresslevel=3) as o:
        o.write("taxon\ttrait\tphotographs\tvalues\n")
        for s in sorted(S):
            lo = 0
            for t, vals in classes.items():
                o.write(f"{s}\t{t}\t{n[s]}\t" + ";".join(f"{v}={S[s][lo + q] / n[s]:.3f}" for q, v in enumerate(vals)) + "\n")
                lo += len(vals)
    (a.out / "split.txt").write_text("genus\n")
    print("species", len(S), "sheets", nsheet, "views", V.shape[1])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("text"); p.add_argument("--model", type=Path, required=True); p.add_argument("--labels", required=True); p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("score"); p.add_argument("--emb", required=True); p.add_argument("--tiles"); p.add_argument("--pilot", required=True)
    p.add_argument("--labels", required=True); p.add_argument("--text", required=True); p.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(); {"text": text, "score": score}[a.cmd](a)
