"""Where the taxa of the atlas grow, by botanical country: data for the Map page.

The distribution of each taxon comes from Kew's World Checklist of Vascular Plants (WCVP,
``wcvp_distribution.csv``), which records for every accepted species and infraspecific taxon the
botanical countries of the World Geographical Scheme for Recording Plant Distributions (WGSRPD,
level 3, 369 areas) where it is native or introduced. Atlas taxa are keyed by IPNI identifier
(``taxa.json``); a key whose WCVP name is a synonym takes the distribution of its accepted name.
Records marked doubtful are left out; extinct ones are kept and counted as native.

Writes into the web directory of a release:

- ``regions.json``: per area its name, the number of atlas taxa native and introduced there, and
  the number of those taxa per source (which floras describe the plants of the area);
- ``regions/<AREA>.json``: the taxa of one area as two lists of row numbers of ``taxa.json``
  (native, introduced), loaded when an area is chosen;
- ``regions/taxa/<0-15>.json``: the areas of each taxon (native, introduced), for its page;
- ``data/wgsrpd-l3.geojson``: the outlines of the areas (TDWG WGSRPD, github.com/tdwg/wgsrpd).

    python -m tools.atlas_regions WEB_DIR [--wcvp local-corpora/wcvp/raw] [--outlines level3.geojson]
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path


def read_json(path: Path):
    if path.exists():
        return json.loads(path.read_text())
    return json.loads(gzip.open(str(path) + ".gz", "rt").read())


def bucket(key: str) -> int:
    """The file of a taxon key "ipni-<number>-<version>" (the same rule as taxonRange in web/saudi/app.js)."""
    digits = key[5:].split("-")[0]
    return int(digits) % 16 if digits.isdigit() else 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("web", type=Path)
    ap.add_argument("--wcvp", type=Path, default=Path("local-corpora/wcvp/raw"))
    ap.add_argument("--outlines", type=Path, default=Path("config/wgsrpd-level3.geojson"))
    a = ap.parse_args()
    csv.field_size_limit(1 << 24)

    index = read_json(a.web / "taxa.json")
    row_of = {r[0]: i for i, r in enumerate(index["taxa"])}  # key "ipni-<id>" -> row
    want = {k[5:]: i for k, i in row_of.items() if k.startswith("ipni-")}

    by_ipni, accepted = {}, {}
    with open(a.wcvp / "wcvp_names.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="|"):
            accepted[r["plant_name_id"]] = r["accepted_plant_name_id"] or r["plant_name_id"]
            if r["ipni_id"] in want:
                # an accepted record wins over a synonym with the same IPNI identifier
                if r["ipni_id"] not in by_ipni or r["taxon_status"] == "Accepted":
                    by_ipni[r["ipni_id"]] = r["plant_name_id"]
    rows_of_name = defaultdict(list)  # accepted WCVP id -> atlas rows
    for ipni, pid in by_ipni.items():
        rows_of_name[accepted.get(pid, pid)].append(want[ipni])

    native, introduced, names = defaultdict(set), defaultdict(set), {}
    with open(a.wcvp / "wcvp_distribution.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="|"):
            rows = rows_of_name.get(r["plant_name_id"])
            if not rows or r["location_doubtful"] == "1" or not r["area_code_l3"]:
                continue
            names[r["area_code_l3"]] = r["area"]
            (introduced if r["introduced"] == "1" else native)[r["area_code_l3"]].update(rows)

    out = a.web / "regions"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    placed = set()
    areas = {}
    for code in sorted(set(native) | set(introduced)):
        nat, intro = sorted(native[code]), sorted(introduced[code] - native[code])
        placed.update(nat, intro)
        per_source = Counter(s for i in nat + intro for s in index["taxa"][i][5])
        areas[code] = {"name": names[code], "native": len(nat), "introduced": len(intro),
                       "sources": {index["sources"][s]: c for s, c in per_source.most_common()}}
        (out / f"{code}.json").write_text(json.dumps([nat, intro], separators=(",", ":")))
    # the areas of each taxon, for its page: 16 files keyed by the IPNI number modulo 16
    by_taxon = [dict() for _ in range(16)]
    for code in areas:
        for kind, rows in ((0, native[code]), (1, introduced[code] - native[code])):
            for i in rows:
                key = index["taxa"][i][0]
                by_taxon[bucket(key)].setdefault(key, [[], []])[kind].append(code)
    (out / "taxa").mkdir()
    for b, d in enumerate(by_taxon):
        (out / "taxa" / f"{b}.json").write_text(json.dumps(d, separators=(",", ":")))
    species_rows = sum(1 for r in index["taxa"] if r[0].startswith("ipni-"))
    doc = {"source": "Kew World Checklist of Vascular Plants (WCVP), distribution by WGSRPD level 3",
           "areas": areas, "taxa_placed": len(placed), "taxa_with_ipni": species_rows,
           "taxa_matched": len(by_ipni)}
    (a.web / "regions.json").write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False))
    (a.web / "data").mkdir(exist_ok=True)
    shutil.copyfile(a.outlines, a.web / "data" / "wgsrpd-l3.geojson")
    print(json.dumps({k: v for k, v in doc.items() if k != "areas"} | {"areas": len(areas)}))


if __name__ == "__main__":
    main()
