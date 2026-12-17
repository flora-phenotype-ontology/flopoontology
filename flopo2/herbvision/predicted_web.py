"""Files for the "Predicted from images" block of a species page of the atlas.

Reads the two tables of predicted_layer.py and writes, like the photograph maps
(stored gzip-compressed only, served with gzip_static):

  OUT/predicted/traits.json.gz        labels, kinds, counts, date
  OUT/predicted/g/<Genus>.json.gz     {species: {"n": [photographs, sheets],
                                                 "c": [[trait, value, evidence, expected accuracy, photo value, sheet value]],
                                                 "s": [[trait, log10 value, evidence, typical error factor]]}}

Evidence: a = both models agree, d = both models differ, s = sheets only, p = photographs only,
b = both (sizes: mean of the two).

  python predicted_web.py LAYER_DIR OUT_DIR
"""
import collections, csv, datetime, gzip, json, sys
from pathlib import Path

EV = {"agree": "a", "differ": "d", "sheets": "s", "photos": "p", "both": "b"}


def label(t):
    return ("number of " + t[2:] if t.startswith("n_") else t).replace("_", " ")


def kind(t):
    return "count" if t.startswith("n_") else "area" if t.endswith("_area") else "length"


def main():
    layer, out = Path(sys.argv[1]), Path(sys.argv[2]) / "predicted"
    (out / "g").mkdir(parents=True, exist_ok=True)
    num = lambda x: int(x) if x else 0
    doc = collections.defaultdict(dict)
    labels, kinds, count = {}, {}, collections.Counter()
    with gzip.open(layer / "predicted-traits.tsv.gz", "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            e = doc[r["taxon"].split()[0]].setdefault(r["taxon"], {"n": [num(r["photographs"]), num(r["sheets"])], "c": [], "s": []})
            e["c"].append([r["trait"], r["value"], EV[r["evidence"]], round(float(r["expected_accuracy"]), 2),
                           r["photo_value"] or None, r["sheet_value"] or None])
            labels[r["trait"]] = label(r["trait"])
            count["c" + EV[r["evidence"]]] += 1
    with gzip.open(layer / "predicted-sizes.tsv.gz", "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            e = doc[r["taxon"].split()[0]].setdefault(r["taxon"], {"n": [num(r["photographs"]), num(r["sheets"])], "c": [], "s": []})
            e["s"].append([r["trait"], round(float(r["log10_value"]), 3), EV[r["evidence"]], float(r["typical_error_factor"])])
            labels[r["trait"]] = label(r["trait"])
            kinds[r["trait"]] = kind(r["trait"])
            count["s" + EV[r["evidence"]]] += 1
    for genus, d in doc.items():
        if "/" in genus or genus.startswith("."):
            continue
        with gzip.open(out / "g" / f"{genus}.json.gz", "wt", compresslevel=9) as o:
            json.dump(d, o, separators=(",", ":"), ensure_ascii=False)
    meta = {"generated": datetime.date.today().isoformat(), "labels": labels, "kinds": kinds, "counts": dict(count),
            "species": sum(len(d) for d in doc.values()), "genera": len(doc),
            "models": {"photographs": "FLOPOVision photograph model (BioCLIP 2 frozen, genus held out)",
                       "sheets": "herbarium sheet model (BioCLIP 2 frozen, whole sheet and tiles, genus held out)"}}
    with gzip.open(out / "traits.json.gz", "wt") as o:
        json.dump(meta, o, indent=1)
    print(json.dumps({k: v for k, v in meta.items() if k not in ("labels", "kinds")}, indent=1))


if __name__ == "__main__":
    main()
