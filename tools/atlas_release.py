"""Build a self-contained, deployable release of the Saudi Flora Trait Atlas.

    python -m tools.atlas_release [--stamp 20261023-1200]

Writes ``local-corpora/saudi-flora/releases/<stamp>/`` with

- ``rdf/<name>.nq``: every graph of ``manifest.json`` plus ``ontology/flopo-inferred.owl``, as
  N-Quads in its named graph. Blank-node labels are prefixed per input file, so labels that two
  files happen to share stay distinct in the index;
- ``web/``: the browser (``web/saudi/``) and ``summary.json``;
- ``downloads/``: the bulk downloads, written afterwards by ``tools.atlas_downloads`` (a
  website-only release links the files of its base release);
- ``release.json``: git commit, triple count and SHA-256 per graph, which the checks compare
  against the loaded endpoint.

The QLever index is built from ``rdf/`` by ``tools/deploy_atlas.sh``.

Every IRI is written in the public namespace ``https://flopo.phenomebrowser.net/``
(``flopo2/saudi/iris.py``); the flora pipeline's ``http://phenomebrowser.net/flopo/`` IRIs are mapped
on export. ``--rebase S`` writes a release from release ``S`` with its graph files mapped the same way
(for a release built before the change of namespace); the index and downloads are then built anew.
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
from datetime import datetime, timezone
from pathlib import Path

import pyoxigraph as ox

from flopo2.saudi.iris import BASE as IRI_BASE, public_iri, public_nquads_line
from flopo2.saudi.server import DATA, WEB, _inputs

RELEASES = DATA / "releases"


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=False).stdout.strip()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def export_graph(source: Path, graph: str, target: Path, tag: str) -> int:
    """Write ``source`` into ``graph`` as N-Quads; returns the number of triples."""

    fmt = ox.RdfFormat.RDF_XML if source.suffix == ".owl" else ox.RdfFormat.from_extension(source.suffix.lstrip("."))
    name = ox.NamedNode(public_iri(graph))
    count = 0

    def term(t):
        if isinstance(t, ox.BlankNode):
            return ox.BlankNode(f"{tag}{t.value}")
        if isinstance(t, ox.NamedNode):
            mapped = public_iri(t.value)
            return t if mapped == t.value else ox.NamedNode(mapped)
        return t

    def quads():
        nonlocal count
        for q in ox.parse(path=str(source), format=fmt, lenient=True):
            count += 1
            yield ox.Quad(term(q.subject), term(q.predicate), term(q.object), name)

    ox.serialize(quads(), output=str(target), format=ox.RdfFormat.N_QUADS)
    return count


def _places(release: Path, data: Path) -> None:
    """Generated web files: places.json (Map), taxa.json and country-taxa.json (Taxa, Map), patterns.json,
    attributes.json (Compare)."""

    from tools.atlas_places import aggregate
    from tools.atlas_taxa_index import write

    places = aggregate(data / "rdf")
    country_taxa = places.pop("_taxa")
    (release / "web" / "places.json").write_text(
        json.dumps(places, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    write(data / "rdf", release / "web", country_taxa)  # taxa.json and country-taxa.json
    from tools.atlas_patterns import build as pattern_docs

    (release / "web" / "patterns.json").write_text(json.dumps(pattern_docs(), ensure_ascii=False), encoding="utf-8")
    from tools.atlas_attributes import build as attribute_table

    # the attribute of each quality value: what the Compare page may set side by side
    (release / "web" / "attributes.json").write_text(
        json.dumps(attribute_table(), ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )


def _regions(release: Path) -> None:
    """Taxa per botanical country for the Map page (tools/atlas_regions.py, from WCVP), after taxa.json."""
    if not Path("local-corpora/wcvp/raw/wcvp_distribution.csv").exists():
        print("atlas_release: no WCVP distribution file; the Map page will be empty", file=sys.stderr)
        return
    subprocess.run([sys.executable, "-m", "tools.atlas_regions", str(release / "web")], check=True)


def _photomap(release: Path, data: Path) -> None:
    """Photo-trait maps (``data/photomap``, built on IBEX by flopo2/traitvision/bulk/bulk_map.py), linked into web/."""
    _link_tree(release, data, "photomap")


def _predicted(release: Path, data: Path) -> None:
    """Traits predicted from images (``data/predicted``, built by flopo2/herbvision/predicted_web.py), linked into web/."""
    _link_tree(release, data, "predicted")


def _link_tree(release: Path, data: Path, name: str) -> None:
    src = data / name
    if not src.is_dir():
        return
    for source in src.rglob("*"):
        target = release / "web" / name / source.relative_to(src)
        if source.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(source, target)
        except OSError:
            shutil.copy2(source, target)


def build(stamp: str, out: Path = RELEASES, data: Path = DATA, web: Path = WEB) -> Path:
    release = out / stamp
    if release.exists():
        raise SystemExit(f"{release} exists; choose another stamp")
    (release / "rdf").mkdir(parents=True)
    graphs = []
    for i, (graph, source) in enumerate(_inputs(data, with_flopo=True)):
        started = time.time()
        target = release / "rdf" / f"{i:02d}-{graph.rstrip('/').rsplit('/graph/', 1)[-1].replace('/', '-')}.nq"
        triples = export_graph(source, graph, target, tag=f"g{i}x")
        graphs.append({"graph": public_iri(graph), "source": str(source), "file": f"rdf/{target.name}", "triples": triples,
                       "sha256": _sha256(target)})
        print(f"{graph}: {triples} triples ({time.time() - started:.1f}s)", file=sys.stderr)
    shutil.copytree(web, release / "web")
    shutil.copy2(data / "summary.json", release / "web" / "summary.json")
    _places(release, release)  # from the exported graphs, in the public namespace
    _regions(release)
    _photomap(release, data)
    _predicted(release, data)
    inat = data / "inaturalist.json"
    if inat.exists():
        shutil.copy2(inat, release / "web" / "inaturalist.json")
    else:
        (release / "web" / "inaturalist.json").write_text('{"taxa":{}}\n')
    meta = {
        "stamp": stamp,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "commit": _git("rev-parse", "HEAD"),
        "dirty": bool(_git("status", "--porcelain", "--untracked-files=no")),
        "iri_base": IRI_BASE,
        "triples": sum(g["triples"] for g in graphs),
        "graphs": graphs,
        "inaturalist_sha256": _sha256(release / "web" / "inaturalist.json"),
    }
    for target in (release / "release.json", release / "web" / "release.json"):
        target.write_text(json.dumps(meta, indent=1) + "\n")
    return release


def build_web(stamp: str, base: Path, out: Path = RELEASES, data: Path = DATA, web: Path = WEB) -> Path:
    """Stage new website assets against an immutable, previously checked RDF release.

    Reuse its graph files and index; the deployment may keep its existing QLever process.
    Copy its summary too, so unshipped flora data cannot leak into displayed coverage.
    """
    release = out / stamp
    if release.exists():
        raise SystemExit(f"{release} exists; choose another stamp")
    meta = json.loads((base / "release.json").read_text())
    if meta.get("iri_base") != IRI_BASE:
        raise SystemExit(f"{base} names its resources under the old namespace; build with --rebase {base.name}")
    (release / "rdf").mkdir(parents=True)
    for graph in meta["graphs"]:
        source, target = base / graph["file"], release / graph["file"]
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(source, target)
        except OSError:
            shutil.copy2(source, target)
    if (base / "index").exists():
        (release / "index").symlink_to((base / "index").resolve(), target_is_directory=True)
    if (base / "downloads" / "downloads.json").exists():  # the same RDF: the same download files
        for source in (base / "downloads").rglob("*"):
            target = release / "downloads" / source.relative_to(base / "downloads")
            if source.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.link(source, target)
            except OSError:
                shutil.copy2(source, target)
    shutil.copytree(web, release / "web")
    shutil.copy2(base / "web" / "summary.json", release / "web" / "summary.json")
    _places(release, base if (base / "rdf").is_dir() else data)
    _regions(release)
    _photomap(release, data)
    _predicted(release, data)
    inat = data / "inaturalist.json"
    if inat.exists():
        shutil.copy2(inat, release / "web" / "inaturalist.json")
    else:
        (release / "web" / "inaturalist.json").write_text('{"taxa":{}}\n')
    meta.update({"stamp": stamp, "base_release": meta["stamp"], "base_commit": meta.get("commit"),
                 "commit": _git("rev-parse", "HEAD"),
                 "dirty": bool(_git("status", "--porcelain", "--untracked-files=no")),
                 "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "inaturalist_sha256": _sha256(release / "web" / "inaturalist.json")})
    for target in (release / "release.json", release / "web" / "release.json"):
        target.write_text(json.dumps(meta, indent=1) + "\n")
    return release


def _rebase_file(job: tuple[str, str]) -> tuple[str, int, str]:
    source, target = Path(job[0]), Path(job[1])
    lines = 0
    with source.open(encoding="utf-8") as handle, target.open("w", encoding="utf-8") as out:
        for line in handle:
            lines += 1
            out.write(public_nquads_line(line))
    return target.name, lines, _sha256(target)


def rebase(stamp: str, base: Path, out: Path = RELEASES, data: Path = DATA, web: Path = WEB, workers: int = 16) -> Path:
    """A release with the graphs of ``base`` in the public namespace, and the current website.

    The index and the downloads are built from the new graph files by ``tools/deploy_atlas.sh``."""

    from multiprocessing import Pool

    release = out / stamp
    if release.exists():
        raise SystemExit(f"{release} exists; choose another stamp")
    meta = json.loads((base / "release.json").read_text())
    (release / "rdf").mkdir(parents=True)
    jobs = [(str(base / g["file"]), str(release / g["file"])) for g in meta["graphs"]]
    with Pool(workers) as pool:
        done = {name: (lines, digest) for name, lines, digest in pool.imap_unordered(_rebase_file, jobs)}
    for g in meta["graphs"]:
        g["graph"] = public_iri(g["graph"])
        g["sha256"] = done[Path(g["file"]).name][1]
    shutil.copytree(web, release / "web")
    shutil.copy2(base / "web" / "summary.json", release / "web" / "summary.json")
    _places(release, release)
    _regions(release)
    _photomap(release, data)
    _predicted(release, data)
    inat = data / "inaturalist.json"
    if inat.exists():
        shutil.copy2(inat, release / "web" / "inaturalist.json")
    else:
        (release / "web" / "inaturalist.json").write_text('{"taxa":{}}\n')
    meta.update({"stamp": stamp, "rebased_from": meta["stamp"], "iri_base": IRI_BASE,
                 "commit": _git("rev-parse", "HEAD"),
                 "dirty": bool(_git("status", "--porcelain", "--untracked-files=no")),
                 "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "inaturalist_sha256": _sha256(release / "web" / "inaturalist.json")})
    for target in (release / "release.json", release / "web" / "release.json"):
        target.write_text(json.dumps(meta, indent=1) + "\n")
    return release


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stamp", default=datetime.now().strftime("%Y%m%d-%H%M"))
    parser.add_argument("--out", type=Path, default=RELEASES)
    parser.add_argument("--base-release", type=Path, help="update website assets, preserving this release's RDF and summary")
    parser.add_argument("--rebase", type=Path, help="a release built before 2026-12-16: map its graphs to the public namespace")
    args = parser.parse_args(argv)
    if args.rebase:
        print(rebase(args.stamp, args.rebase, args.out))
    else:
        print(build_web(args.stamp, args.base_release, args.out) if args.base_release else build(args.stamp, args.out))


if __name__ == "__main__":
    main()
