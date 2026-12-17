"""Traits predicted from photographs and herbarium sheets, for species-trait pairs
without a flora statement, each with an expected accuracy.

Both inputs are benchmark run files (species-pred.tsv.gz) whose predictions come
from models that never saw the genus of the species. Use the files without the
balanced-accuracy decision shift (they are right more often in plain terms). Organ
absence traits (absent_*) are left out by default. The expected accuracy of a
prediction is the share of right predictions among pairs of the same trait, the
same predicted value, the same evidence class and a similar confidence, measured
where a flora statement exists.

Evidence classes: agree (both models, same top value), differ (both models,
different top values; the value shown is the top of the averaged probabilities),
sheets (sheet model only), photos (photograph model only).

  python predicted_layer.py --photo RUN/species-pred.tsv.gz --sheet RUN/species-pred.tsv.gz \
      --labels labels-v6.tsv --measures measure-labels-v4.tsv --out DIR [--families TSV] [--all]

--families: taxon, family (and IPNI id) for species the floras do not describe (WCVP accepted species); without it such
species have no family and are left out.  A trait is predicted in a family that no flora describes.
--all: the release table: every predicted pair, also where a flora statement exists; columns flora_value (the allowed
values, or the log10 size) and flora_agrees.  The expected accuracy is then measured on the same pairs for those rows.
"""
import argparse, bisect, collections, csv, gzip, json, statistics

MIN_BIN, MAX_BINS, MIN_CELL = 200, 5, 50


def read(path):
    cat, num, n = {}, {}, {}
    with gzip.open(path, "rt") as f:
        next(f)
        for line in f:
            t, tr, k, v = line.rstrip("\n").split("\t")
            n[t] = int(float(k))
            if "=" in v:
                cat[t, tr] = {a: float(b) for a, b in (x.rsplit("=", 1) for x in v.split(";"))}
            else:
                num[t, tr] = float(v)
    return cat, num, n


def top(d):
    return max(d.items(), key=lambda x: x[1])


def fused(p, s):
    return top({v: (p.get(v, 0.0) + s.get(v, 0.0)) / 2 for v in p.keys() | s.keys()})


def main():
    ap = argparse.ArgumentParser()
    for x in ("photo", "sheet", "labels", "measures", "out"):
        ap.add_argument("--" + x, required=True)
    ap.add_argument("--min-family", type=int, default=3, help="flora statements of the trait needed in the family")
    ap.add_argument("--min-share", type=float, default=0.02, help="... and as a share of the family's described species")
    ap.add_argument("--skip-prefix", default="absent_", help="leave out traits whose name starts with this")
    ap.add_argument("--families", help="TSV taxon, family[, ipni] for species without flora labels")
    ap.add_argument("--all", action="store_true", help="also pairs with a flora statement (release table)")
    a = ap.parse_args()
    Pc, Pn, Pk = read(a.photo)
    Sc, Sn, Sk = read(a.sheet)
    truth, fam, ipni = {}, {}, {}
    if a.families:
        for line in open(a.families):
            x = line.rstrip("\n").split("\t")
            fam[x[0]] = x[1]
            if len(x) > 2:
                ipni[x[0]] = x[2]
    with open(a.labels) as f:
        for r in csv.DictReader(f, delimiter="\t"):
            truth[r["taxon"], r["trait"]] = set(r["allowed"].split("|")) | set(filter(None, r["rare"].split("|")))
            fam[r["taxon"]] = r["family"]
    size = {}
    with open(a.measures) as f:
        for r in csv.DictReader(f, delimiter="\t"):
            size[r["taxon"], r["trait"]] = float(r["log10_m"])
    # A trait is predicted for a species only where floras state it for the family at all
    # (no petal number for grasses, no fruit colour for ferns).
    described = {t for t, _ in truth} | {t for t, _ in size}
    in_fam, fam_n = collections.Counter(), collections.Counter(fam[t] for t in described if t in fam)
    for t, tr in list(truth) + list(size):
        in_fam[fam.get(t), tr] += 1

    def applies(k):
        f = fam.get(k[0])
        if f is None:
            return False
        if fam_n[f] == 0:                                  # a family no flora describes
            return True
        return in_fam[f, k[1]] >= a.min_family and in_fam[f, k[1]] >= a.min_share * fam_n[f]

    # categorical traits ------------------------------------------------------
    def rows():
        for k in Pc.keys() | Sc.keys():
            if a.skip_prefix and k[1].startswith(a.skip_prefix):
                continue
            p, s = Pc.get(k), Sc.get(k)
            if p and s:
                (pv, pp), (sv, sp) = top(p), top(s)
                v, c = fused(p, s)
                yield k, ("agree" if pv == sv else "differ"), v, c, pv, pp, sv, sp
            elif s:
                sv, sp = top(s)
                yield k, "sheets", sv, sp, "", "", sv, sp
            else:
                pv, pp = top(p)
                yield k, "photos", pv, pp, pv, pp, "", ""

    cal = collections.defaultdict(list)       # (trait, value, class) -> [(confidence, right)]
    coarse = collections.defaultdict(list)    # (trait, class) -> [right]
    todo = []
    for k, cls, v, c, pv, pp, sv, sp in rows():
        if k in truth:
            ok = v in truth[k]
            cal[k[1], v, cls].append((c, ok))
            coarse[k[1], cls].append(ok)
            if a.all:
                todo.append((k, cls, v, c, pv, pp, sv, sp))
        elif applies(k):
            todo.append((k, cls, v, c, pv, pp, sv, sp))
    table = {}
    for key, xs in cal.items():
        if len(xs) < MIN_CELL:
            continue
        xs.sort()
        nb = max(1, min(MAX_BINS, len(xs) // MIN_BIN))
        cut = [xs[len(xs) * i // nb][0] for i in range(1, nb)]
        hit = [[] for _ in range(nb)]
        for c, ok in xs:
            hit[bisect.bisect_right(cut, c)].append(ok)
        table[key] = (cut, [(sum(h) / len(h), len(h)) for h in hit])

    def expect(trait, v, cls, c):
        if (trait, v, cls) in table:
            cut, acc = table[trait, v, cls]
            return acc[bisect.bisect_right(cut, c)]
        h = coarse.get((trait, cls))
        return (sum(h) / len(h), len(h)) if h else ("", 0)

    summ = collections.defaultdict(lambda: [0, 0.0])
    with gzip.open(f"{a.out}/predicted-traits.tsv.gz", "wt") as o:
        o.write("taxon\t" + ("ipni_id\t" if a.all else "") + "family\ttrait\tvalue\tevidence\texpected_accuracy\tcalibration_pairs\tconfidence\t"
                "photo_value\tphoto_p\tsheet_value\tsheet_p\tphotographs\tsheets" + ("\tflora_value\tflora_agrees" if a.all else "") + "\n")
        for k, cls, v, c, pv, pp, sv, sp in sorted(todo):
            e, n = expect(k[1], v, cls, c)
            if e == "":
                continue
            summ[cls][0] += 1
            summ[cls][1] += e
            f3 = lambda x: "" if x == "" else f"{x:.3f}"
            extra = []
            if a.all:
                fl = truth.get(k)
                extra = ["|".join(sorted(fl)) if fl else "", "" if fl is None else str(int(v in fl))]
            o.write("\t".join([k[0]] + ([ipni.get(k[0], "")] if a.all else []) + [fam.get(k[0], ""), k[1], v, cls, f"{e:.3f}", str(n), f3(c), pv, f3(pp),
                               sv, f3(sp), str(Pk.get(k[0], "")), str(Sk.get(k[0], ""))] + extra) + "\n")

    # sizes and counts (log10) -------------------------------------------------
    def nrows():
        for k in Pn.keys() | Sn.keys():
            p, s = Pn.get(k), Sn.get(k)
            if p is not None and s is not None:
                yield k, "both", (p + s) / 2, abs(p - s), p, s
            elif s is not None:
                yield k, "sheets", s, 0.0, "", s
            else:
                yield k, "photos", p, 0.0, p, ""

    ncal, ntodo = collections.defaultdict(list), []
    for k, cls, v, d, p, s in nrows():
        if k in size:
            ncal[k[1], cls].append((d, abs(v - size[k])))
            if a.all:
                ntodo.append((k, cls, v, d, p, s))
        elif applies(k):
            ntodo.append((k, cls, v, d, p, s))
    ntable = {}
    for key, xs in ncal.items():
        if len(xs) < MIN_CELL:
            continue
        xs.sort()
        nb = 3 if key[1] == "both" and len(xs) >= 3 * MIN_BIN else 1
        cut = [xs[len(xs) * i // nb][0] for i in range(1, nb)]
        err = [[] for _ in range(nb)]
        for d, e in xs:
            err[bisect.bisect_right(cut, d)].append(e)
        ntable[key] = (cut, [(statistics.median(e), len(e)) for e in err])
    nsumm = collections.Counter()
    with gzip.open(f"{a.out}/predicted-sizes.tsv.gz", "wt") as o:
        o.write("taxon\t" + ("ipni_id\t" if a.all else "") + "family\ttrait\tlog10_value\tevidence\ttypical_error_factor\tcalibration_pairs\t"
                "photo_log10\tsheet_log10\tphotographs\tsheets" + ("\tflora_log10" if a.all else "") + "\n")
        for k, cls, v, d, p, s in sorted(ntodo):
            if (k[1], cls) not in ntable:
                continue
            cut, err = ntable[k[1], cls]
            e, n = err[bisect.bisect_right(cut, d)]
            nsumm[cls] += 1
            f4 = lambda x: "" if x == "" else f"{x:.4f}"
            o.write("\t".join([k[0]] + ([ipni.get(k[0], "")] if a.all else []) + [fam.get(k[0], ""), k[1], f"{v:.4f}", cls, f"{10 ** e:.2f}", str(n), f4(p), f4(s),
                               str(Pk.get(k[0], "")), str(Sk.get(k[0], ""))] + ([f4(size[k]) if k in size else ""] if a.all else [])) + "\n")
    out = {"categorical": {c: {"pairs": n, "mean_expected_accuracy": round(s / n, 3)} for c, (n, s) in summ.items()},
           "sizes": dict(nsumm),
           "calibration_cells": len(table),
           "size_error_factor": {f"{t}|{c}": [round(10 ** e, 2) for e, _ in v[1]] for (t, c), v in sorted(ntable.items())}}
    json.dump(out, open(f"{a.out}/summary.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
