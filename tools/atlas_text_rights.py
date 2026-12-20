"""Which sources' own words a public release of the atlas may carry, and a release without the others.

    python -m tools.atlas_text_rights stream BASE_RELEASE            N-Quads of every graph, redacted, on stdout
    python -m tools.atlas_text_rights build BASE_RELEASE --stamp S   release S: downloads and website of BASE, redacted

Every flora is under copyright. What differs is the licence. A source whose licence allows its text to
be passed on (``TEXT_LICENCE``) keeps its words in the release, under that licence, which the release
names per source. For every other source (no licence stated, or all rights reserved, or a licence that
could not be established per record) the release carries the annotations, the position of each statement
in the source document (character offsets) and the link or citation of the document, and an empty string
in place of the words. The triples stay, so counts, shapes and queries are those of the full release.

``build`` works from the compressed graphs and tables of ``BASE/downloads`` and never needs the
uncompressed graphs on disk; the QLever index is built from ``stream`` (``qlever-index -f -``).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

CC0 = ("CC0 1.0", "https://creativecommons.org/publicdomain/zero/1.0/")
PD = ("public domain (work of the United States government)", "https://creativecommons.org/publicdomain/mark/1.0/")
BY4 = ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/")
BY3 = ("CC BY 3.0", "https://creativecommons.org/licenses/by/3.0/")
BYSA3 = ("CC BY-SA 3.0", "https://creativecommons.org/licenses/by-sa/3.0/")
BYNC3 = ("CC BY-NC 3.0", "https://creativecommons.org/licenses/by-nc/3.0/")
BYNCSA3 = ("CC BY-NC-SA 3.0", "https://creativecommons.org/licenses/by-nc-sa/3.0/")
POWO = ("CC BY 3.0 (as given by Plants of the World Online)", "https://creativecommons.org/licenses/by/3.0/")

# source key -> (licence of its text, address of the licence). A source that is not listed keeps no words.
TEXT_LICENCE: dict[str, tuple[str, str]] = {
    "plazi": CC0,
    "phytokeys": BY3,
    "flora-malesiana": BY4,
    "africa-tree-db": BYSA3,
    "feis-plants": PD,
    "usda-plants": PD,
    "silvics-na": PD,
    "nybg-naf": BYNCSA3,
    "fdac": BYNCSA3,
    "flora-zimbabwe": BYNC3,
    "illinois-wildflowers": BYNC3,
    "plants-tibet": BYNC3,
    "korup-flora": BYNC3,
    **{k: POWO for k in ("powo-fz", "powo-ftea", "powo-fsom", "powo-fwta", "powo-fiq", "powo-cayman", "powo-tong",
                         "powo-neotropical", "powo-kew", "powo-grassbase", "powo-ildis", "powo-cate")},
}

NOT_INCLUDED = "not included (the source states no licence that allows its text to be passed on)"
GRAPH = "https://flopo.phenomebrowser.net/saudi-flora/graph/"
SOURCE = "https://flopo.phenomebrowser.net/saudi-flora/source/"
LICENSE_P = "http://purl.org/dc/terms/license"
LINKS_GRAPH = "https://flopo.phenomebrowser.net/graph/links"

# Properties whose value is words of the source.
_PREDICATES = (r"https://flopo\.phenomebrowser\.net/annotation/([a-z_]*_text|modality_cue)"
               r"|http://semanticscience\.org/resource/SIO_000300"
               r"|https://flopo\.phenomebrowser\.net/browse#(text|context|connector|comparison|[A-Za-z]*Text)")
SED = r's~^([^ ]+ <(' + _PREDICATES + r')> )"([^"\\]|\\.)*"~\1""~'
TEXT_COLUMNS = ("source_text", "context", "comparison")


def source_of(graph: str) -> tuple[str, str]:
    """(source key, kind) of a graph IRI; ('', name) for a shared graph."""

    name = graph.rsplit("/graph/", 1)[-1]
    return tuple(name.rsplit("/", 1)) if "/" in name else ("", name)  # type: ignore[return-value]


def redacted(graph: str) -> bool:
    source, kind = source_of(graph)
    return bool(source) and source not in TEXT_LICENCE and kind in ("assertions", "index")


def licence_quads() -> str:
    return "".join(f"<{SOURCE}{key}> <{LICENSE_P}> <{url}> <{LINKS_GRAPH}> .\n"
                   for key, (_, url) in sorted(TEXT_LICENCE.items()))


def _command(gz: Path, graph: str) -> str:
    """Shell command that prints the graph file ``gz`` as it stands in the redacted release."""

    q = f"'{gz}'"
    if redacted(graph):
        return f"pigz -dc {q} | LC_ALL=C sed -E '{SED}'"
    if graph == LINKS_GRAPH:  # licences of the sources: those of TEXT_LICENCE, and no other
        return f"pigz -dc {q} | LC_ALL=C grep -v -F '> <{LICENSE_P}> '; cat '{gz.parent.parent}/.licences.nq'"
    return f"pigz -dc {q}"


def _graphs(base: Path) -> list[dict]:
    return json.loads((base / "release.json").read_text())["graphs"]


def _gz(base: Path, graph: dict) -> Path:
    return base / "downloads" / "rdf" / (Path(graph["file"]).name + ".gz")


def stream(base: Path) -> None:
    licences = base / "downloads" / ".licences.nq"
    made = not licences.exists()
    if made:
        licences.write_text(licence_quads())
    try:
        for g in _graphs(base):
            gz = _gz(base, g)
            if not gz.exists() or not gz.stat().st_size:
                continue
            subprocess.run(["bash", "-o", "pipefail", "-c", _command(gz, g["graph"])], check=True)
    finally:
        if made:
            licences.unlink()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _link(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)


def _rewrite_graph(job: tuple[str, str, str]) -> tuple[str, int, str]:
    """Write one changed graph compressed; (file name, lines, SHA-256 of the uncompressed text)."""

    command, target, name = job
    script = (f"{{ {command}; }} | tee >(sha256sum | cut -d' ' -f1 > '{target}.sha') >(wc -l > '{target}.n') "
              f"| pigz -6 -p 4 > '{target}'")
    subprocess.run(["bash", "-o", "pipefail", "-c", script], check=True)
    for _ in range(100):
        if all(Path(target + s).exists() and Path(target + s).read_text().strip() for s in (".sha", ".n")):
            break
        time.sleep(0.1)
    sha, n = Path(target + ".sha").read_text().strip(), int(Path(target + ".n").read_text().strip())
    Path(target + ".sha").unlink()
    Path(target + ".n").unlink()
    return name, n, sha


def _blank_columns(source: Path, target: Path) -> None:
    """A trait table with the columns of source words emptied."""

    header = subprocess.run(f"pigz -dc '{source}' | head -n 1", shell=True, capture_output=True, text=True).stdout
    names = header.rstrip("\n").split("\t")
    cols = [names.index(c) + 1 for c in TEXT_COLUMNS if c in names]
    blank = " ".join(f'${c}="";' for c in cols)
    script = (f"pigz -dc '{source}' | LC_ALL=C awk 'BEGIN{{FS=OFS=\"\\t\"}} NR>1{{{blank}}} {{print}}' "
              f"| pigz -6 -p 4 > '{target}'")
    subprocess.run(["bash", "-o", "pipefail", "-c", script], check=True)


def rights_text() -> list[str]:
    lines = [
        "Words of the sources",
        "--------------------",
        "",
        "Every flora is under copyright; the licences differ. The words of a source (columns source_text,",
        "context and comparison of the tables; fb:text, fb:context and the other text properties and the",
        "source statements of the RDF) are in this release only where the licence of the source allows",
        "them to be passed on, and they stay under that licence:",
        "",
    ]
    lines += [f"  {key}: {name}, {url}" for key, (name, url) in sorted(TEXT_LICENCE.items())]
    lines += [
        "",
        "For every other source these fields are empty. Each of its statements still has its place in the",
        "source document (character offsets source_start and source_end, document_start and document_end in",
        "the assertions graph) and the link or the citation of the document (graph links), so that the",
        "sentence can be read at the source.",
        "",
    ]
    return lines


def build(base: Path, stamp: str, jobs: int = 6) -> Path:
    from tools import atlas_downloads, atlas_dwca
    from tools.atlas_metadata import citation_text, data_version, version_date

    release = base.parent / stamp
    if release.exists():
        raise SystemExit(f"{release} exists; choose another stamp")
    meta = json.loads((base / "release.json").read_text())
    listing = json.loads((base / "downloads" / "downloads.json").read_text())
    by_path = {f["path"]: f for f in listing["files"]}
    out = release / "downloads"
    (out / "rdf").mkdir(parents=True)
    (out / "tsv").mkdir()
    (out / ".licences.nq").write_text(licence_quads())
    started = time.time()

    # RDF: changed graphs are written anew, the others are the files of the base release.
    work = []
    for g in meta["graphs"]:
        gz = _gz(base, g)
        if not gz.exists():
            continue
        target = out / "rdf" / gz.name
        if redacted(g["graph"]) or g["graph"] == LINKS_GRAPH:
            command = _command(gz, g["graph"]).replace(f"'{gz.parent.parent}/.licences.nq'", f"'{out}/.licences.nq'")
            work.append((command, str(target), Path(g["file"]).name))
        else:
            _link(gz, target)
    work.sort(key=lambda w: -os.path.getsize(base / "downloads" / "rdf" / (w[2] + ".gz")))
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        done = {name: (n, sha) for name, n, sha in pool.map(_rewrite_graph, work)}
    (out / ".licences.nq").unlink()
    for g in meta["graphs"]:
        name = Path(g["file"]).name
        if name in done:
            n, sha = done[name]
            if redacted(g["graph"]) and n != g["triples"]:
                raise SystemExit(f"{name}: {n} lines, the base release has {g['triples']}")
            g["triples"], g["sha256"] = n, sha
    meta["triples"] = sum(g["triples"] for g in meta["graphs"])
    print(f"rdf: {len(done)} graphs rewritten ({time.time() - started:.0f}s)", file=sys.stderr)

    # The flat records as plain triples, from the new graph files.
    plain = out / "rdf" / atlas_downloads.PLAIN_NAME
    paths = [str(out / "rdf" / (Path(g["file"]).name + ".gz")) for g in meta["graphs"]
             if g["graph"].rsplit("/", 1)[-1] in atlas_downloads.PLAIN_KINDS and g["triples"]
             and (out / "rdf" / (Path(g["file"]).name + ".gz")).exists()]
    script = (f"pigz -dc \"$@\" | LC_ALL=C grep -v -E '{atlas_downloads._BLANK}' | LC_ALL=C sed -E 's/ <[^ >]+> \\.$/ ./' "
              f"| tee >(wc -l > \"$OUT.count\") | pigz -6 -p 6 > \"$OUT\"")
    subprocess.run(["bash", "-o", "pipefail", "-c", script, "plain", *paths], check=True, env=dict(os.environ, OUT=str(plain)))
    count = Path(str(plain) + ".count")
    for _ in range(100):
        if count.exists() and count.read_text().strip():
            break
        time.sleep(0.1)
    plain_count = int(count.read_text().strip())
    count.unlink()
    if plain_count != by_path[f"rdf/{atlas_downloads.PLAIN_NAME}"]["triples"]:
        raise SystemExit(f"plain triples: {plain_count}, the base release has {by_path[f'rdf/{atlas_downloads.PLAIN_NAME}']['triples']}")
    print(f"rdf: {plain_count} plain triples ({time.time() - started:.0f}s)", file=sys.stderr)

    # Tables: the trait table of a source without a text licence loses its words; traits-all is put together again.
    sources = listing["sources"]
    for key, info in sources.items():
        licence = TEXT_LICENCE.get(key)
        info["text"] = "included" if licence else NOT_INCLUDED
        if licence:
            info["text_licence"], info["text_licence_url"] = licence
        else:
            info.pop("text_licence", None)
            info.pop("text_licence_url", None)
    tsv_jobs = []
    for f in listing["files"]:
        if f["format"] != "tsv":
            continue
        source, target = base / "downloads" / f["path"], out / f["path"]
        if f["path"] == "tsv/traits-all.tsv.gz":
            continue
        if f.get("table") == "traits" and f["source"] and f["source"] not in TEXT_LICENCE:
            tsv_jobs.append((source, target))
        else:
            _link(source, target)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        list(pool.map(lambda job: _blank_columns(*job), tsv_jobs))
    parts = sorted(p for p in (out / "tsv").glob("traits-*.tsv.gz"))
    order = sorted(f["source"] for f in listing["files"] if f["format"] == "tsv" and f.get("table") == "traits" and f["source"])
    parts = [out / "tsv" / f"traits-{s}.tsv.gz" for s in order]
    atlas_downloads._concatenate(parts, out / "tsv" / "traits-all.tsv.gz")
    print(f"tsv: {len(tsv_jobs)} tables rewritten ({time.time() - started:.0f}s)", file=sys.stderr)

    # Darwin Core Archive from the new tables.
    stamp_meta = {**meta, "stamp": stamp}
    version = data_version(stamp)
    (out / "dwca").mkdir()
    dwca_counts = atlas_dwca.build(out, out / atlas_downloads.DWCA_PATH, sources,
                                   {"version": version, "date": version_date(version), "citation": citation_text(version)})
    print(f"dwca: {dwca_counts} ({time.time() - started:.0f}s)", file=sys.stderr)

    # The list of files.
    files = []
    triples = {Path(g["file"]).name + ".gz": g["triples"] for g in meta["graphs"]}
    for f in listing["files"]:
        path = out / f["path"]
        entry = dict(f)
        if not path.exists():
            raise SystemExit(f"{f['path']} was not written")
        if path.stat().st_ino != (base / "downloads" / f["path"]).stat().st_ino:
            entry["bytes"], entry["sha256"] = path.stat().st_size, _sha256(path)
        if f["format"] == "nquads":
            entry["triples"] = triples[path.name]
        if f["format"] == "dwca":
            entry.update(rows=dwca_counts["facts"], taxa=dwca_counts["taxa"], places=dwca_counts["places"])
        files.append(entry)
    readme = atlas_downloads.readme(stamp_meta, files, sources)
    marker = "RDF (rdf/)\n----------\n"
    readme = readme.replace(marker, "\n".join(rights_text()) + marker, 1)
    for old, new in (
        ("the source text is kept with every record so\nthat each annotation can be checked.",
         "the source text is kept with every record of a\nsource whose licence allows it (see below), so that the annotation can be checked."),
        ("quoted source text (text, context, and the source statements in the RDF) is not covered: it\n"
         "remains under the rights of the floras it comes from.",
         "words of the sources are not covered: where they are included they are under the licence of\n"
         "their source, listed below."),
    ):
        if old not in readme:
            raise SystemExit("README text to replace was not found")
        readme = readme.replace(old, new)
    (out / "README.txt").write_text(readme, encoding="utf-8")
    (out / "SHA256SUMS.txt").write_text("".join(f"{f['sha256']}  {f['path']}\n" for f in files))
    manifest = {**listing, "release": stamp, "sources": sources, "files": files,
                "text_rights": {"included": {k: {"licence": n, "url": u} for k, (n, u) in sorted(TEXT_LICENCE.items())},
                                "not_included": sorted(k for k in sources if k not in TEXT_LICENCE)}}
    manifest.pop("supplements", None)
    (out / "downloads.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    # The website of the base release (hard links), without what is written anew for this release.
    for source in (base / "web").rglob("*"):
        rel = source.relative_to(base / "web")
        if rel.parts[0] in ("page", "sitemaps") or rel.name in ("sitemap.xml", "robots.txt"):
            continue
        target = release / "web" / rel
        if source.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            _link(source, target)
    for name in ("release.json", "downloads.json", "versions.json", "void.ttl", "dataset.jsonld", "index.html", "app.js"):
        target = release / "web" / name  # rewritten for this release: break the hard link
        if target.exists():
            data = target.read_bytes()
            target.unlink()
            target.write_bytes(data)
    meta.update({"stamp": stamp, "text_redacted_from": base.name, "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "text_not_included": sorted(k for k in sources if k not in TEXT_LICENCE)})
    meta.pop("supplements", None)
    for target in (release / "release.json", release / "web" / "release.json"):
        target.write_text(json.dumps(meta, indent=1) + "\n")
    print(f"release {stamp}: {sum(f['bytes'] for f in files) / 1e9:.1f} GB of downloads ({time.time() - started:.0f}s)", file=sys.stderr)
    return release


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("stream")
    s.add_argument("base", type=Path)
    b = sub.add_parser("build")
    b.add_argument("base", type=Path)
    b.add_argument("--stamp", default=datetime.now().strftime("%Y%m%d-%H%M"))
    b.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args(argv)
    if args.command == "stream":
        stream(args.base)
    else:
        print(build(args.base, args.stamp, args.jobs))


if __name__ == "__main__":
    main()
