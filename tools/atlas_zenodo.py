"""Archive a release of the atlas on Zenodo, for a DOI per version.

    python -m tools.atlas_zenodo draft RELEASE_DIR [--sandbox]    a draft deposit with every download file
    python -m tools.atlas_zenodo record RELEASE_DIR               after it was published by hand: write its DOI

``draft`` never publishes. The deposit is created as a new version of the earlier deposit when
``deploy/atlas/dois.tsv`` has one, otherwise as a new record. Zenodo takes at most 100 files and refused
an 8.3 GB file, so the compressed graphs (rdf/) and the tables (tsv/) are packed into tar files of at most 2 GB; the rest
(Darwin Core Archive, README, checksums, VoID, JSON-LD, CITATION.cff, licence) are uploaded as they are.
The person publishes the draft on zenodo.org; ``record`` then reads the DOI from Zenodo and appends it to
``deploy/atlas/dois.tsv``, from which ``tools/atlas_metadata.py`` puts it into the VoID, the JSON-LD and
CITATION.cff of the next deploy.

The access token (scope deposit:write, not deposit:actions) is read from ~/.config/zenodo/token
(~/.config/zenodo/token-sandbox for --sandbox).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import tarfile
from pathlib import Path

import requests

from tools.atlas_metadata import (CREATOR, DESCRIPTION, DOIS, KEYWORDS, PUBLISHER, REFERENCES, REPOSITORY, RIGHTS,
                                  SITE, TITLE, data_version, release_iri, version_date)

HOSTS = {False: "https://zenodo.org", True: "https://sandbox.zenodo.org"}
STATE = "zenodo.json"  # in the release directory: the deposit id and its links


def _token(sandbox: bool) -> str:
    return (Path.home() / ".config" / "zenodo" / ("token-sandbox" if sandbox else "token")).read_text().strip()


def metadata(version: str) -> dict:
    description = (
        f"<p>{DESCRIPTION}</p>"
        f"<p>Version {version} of the dataset served at <a href=\"{SITE}\">{SITE}</a>, where every record, taxon and "
        f"term has its own IRI (<a href=\"{release_iri(version)}\">{release_iri(version)}</a>), with a SPARQL endpoint.</p>"
        "<p>Files: <code>flopo-trait-atlas-rdf-1.tar</code>, <code>-2</code>, ... hold one gzipped N-Quads file per named graph (records, "
        "their OWL definitions, provenance and places for each source flora; taxa; vocabulary; links to the source "
        "treatments; unpack all of them into one folder); <code>flopo-trait-atlas-tsv-1.tar</code> holds the same records as gzipped tab-separated tables; "
        "<code>flopo-trait-atlas-dwca.zip</code> is a Darwin Core Archive (Taxon core with MeasurementOrFact and "
        "Distribution extensions). README.txt describes every file and column; SHA256SUMS.txt gives the checksums of the "
        "files inside the tar files.</p>"
        f"<p>{RIGHTS}</p>"
    )
    return {
        "title": f"{TITLE}, version {version}",
        "upload_type": "dataset",
        "publication_date": version_date(version),
        "version": version,
        "description": description,
        "creators": [{"name": f"{CREATOR[3]}, {CREATOR[2]}", "orcid": CREATOR[0].rsplit("/", 1)[-1],
                      "affiliation": "King Abdullah University of Science and Technology (KAUST)"}],
        "access_right": "open",
        "license": "cc-by-4.0",
        "keywords": KEYWORDS,
        "related_identifiers": [
            {"identifier": release_iri(version), "relation": "isIdenticalTo", "resource_type": "dataset", "scheme": "url"},
            {"identifier": SITE, "relation": "isPartOf", "scheme": "url"},
            {"identifier": REPOSITORY, "relation": "isCompiledBy", "resource_type": "software", "scheme": "url"},
            *({"identifier": r.removeprefix("https://doi.org/"), "relation": "references", "resource_type": "publication-article",
               "scheme": "doi"} for r in REFERENCES),
        ],
        "notes": f"Published by the {PUBLISHER}.",
    }


PART_BYTES = 2_000_000_000  # Zenodo's front server refused an 8.3 GB file (HTTP 500, 2026-12-17)


def bundle(release: Path) -> list[Path]:
    """The files to upload. The compressed graphs (rdf/) and the tables (tsv/) are packed into uncompressed tar files
    of at most 2 GB, flopo-trait-atlas-rdf-1.tar, -2, ... (largest files first, each into the first tar it fits),
    written into RELEASE/zenodo/; the other files are uploaded as they are."""

    downloads = release / "downloads"
    folder = release / "zenodo"
    folder.mkdir(exist_ok=True)
    out = []
    for sub in ("rdf", "tsv"):
        parts: list[list[Path]] = []
        for path in sorted((downloads / sub).iterdir(), key=lambda p: -p.stat().st_size):
            for part in parts:
                if sum(p.stat().st_size for p in part) + path.stat().st_size <= PART_BYTES:
                    part.append(path)
                    break
            else:
                parts.append([path])
        for k, part in enumerate(parts, 1):
            target = folder / f"flopo-trait-atlas-{sub}-{k}.tar"
            if not target.exists():
                partial = target.with_name(target.name + ".partial")
                with tarfile.open(partial, "w", format=tarfile.PAX_FORMAT) as tar:
                    for path in sorted(part):
                        tar.add(path, arcname=f"{sub}/{path.name}")
                partial.rename(target)
            out.append(target)
    out += sorted(p for p in downloads.rglob("*") if p.is_file() and p.parent.name not in ("rdf", "tsv"))
    return out


def draft(release: Path, sandbox: bool = False) -> dict:
    meta = json.loads((release / "release.json").read_text())
    version = data_version(meta["stamp"])
    host, token = HOSTS[sandbox], _token(sandbox)
    session = requests.Session()
    session.headers["Authorization"] = f"Bearer {token}"
    state_file = release / STATE
    state = json.loads(state_file.read_text()) if state_file.exists() else {}
    if not state.get("id"):
        previous = [row for row in _dois() if row.get("record")] if not sandbox else []
        if previous:  # a new version of the last published record
            r = session.post(f"{host}/api/deposit/depositions/{previous[-1]['record']}/actions/newversion")
            r.raise_for_status()
            r = session.get(r.json()["links"]["latest_draft"])
            r.raise_for_status()
            for f in r.json().get("files", []):  # the files of the earlier version are not carried over
                session.delete(f["links"]["self"]).raise_for_status()
        else:
            r = session.post(f"{host}/api/deposit/depositions", json={})
            r.raise_for_status()
        deposit = r.json()
        state = {"id": deposit["id"], "host": host, "bucket": deposit["links"]["bucket"],
                 "html": deposit["links"]["html"], "uploaded": []}
        state_file.write_text(json.dumps(state, indent=1) + "\n")
    r = session.put(f"{host}/api/deposit/depositions/{state['id']}", json={"metadata": metadata(version)})
    if not r.ok:
        raise SystemExit(f"metadata refused: {r.status_code} {r.text[:2000]}")
    for path in bundle(release):
        if path.name in state["uploaded"]:
            continue
        print(f"upload {path.name} ({path.stat().st_size / 1e9:.2f} GB)", file=sys.stderr, flush=True)
        _upload(session, host, state["id"], path)
        state["uploaded"].append(path.name)
        state_file.write_text(json.dumps(state, indent=1) + "\n")
    r = session.get(f"{host}/api/deposit/depositions/{state['id']}")
    r.raise_for_status()
    deposit = r.json()
    return {"draft": state["html"], "files": len(deposit.get("files", [])),
            "bytes": sum(f["filesize"] for f in deposit.get("files", [])),
            "reserved_doi": deposit["metadata"].get("prereserve_doi", {}).get("doi"), "state": deposit["state"]}


def _upload(session: requests.Session, host: str, record: int, path: Path, tries: int = 3) -> None:
    """One file into the draft with the records API (start, content, commit), which takes large files better
    than the legacy bucket PUT (an 8.3 GB PUT ended in HTTP 500 on 2026-12-17)."""

    files = f"{host}/api/records/{record}/draft/files"
    for attempt in range(1, tries + 1):
        session.delete(f"{files}/{path.name}")  # a half-finished earlier try
        r = session.post(files, json=[{"key": path.name}])
        if not r.ok:
            raise SystemExit(f"start of {path.name} refused: {r.status_code} {r.text[:500]}")
        with path.open("rb") as handle:
            r = session.put(f"{files}/{path.name}/content", data=handle, headers={"Content-Type": "application/octet-stream"})
        if r.ok:
            r = session.post(f"{files}/{path.name}/commit")
        if r.ok:
            return
        print(f"  try {attempt}: {r.status_code} {r.text[:300]}", file=sys.stderr, flush=True)
    raise SystemExit(f"{path.name} could not be uploaded")


def _dois() -> list[dict]:
    if not DOIS.exists():
        return []
    with DOIS.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def record(release: Path) -> dict:
    meta = json.loads((release / "release.json").read_text())
    version = data_version(meta["stamp"])
    state = json.loads((release / STATE).read_text())
    r = requests.get(f"{state['host']}/api/records/{state['id']}")
    if r.status_code != 200:
        raise SystemExit(f"record {state['id']} is not published yet ({r.status_code})")
    rec = r.json()
    doi, concept = rec["doi"], rec.get("conceptdoi", "")
    rows = [row for row in _dois() if row["version"] != version]
    rows.append({"version": version, "doi": doi, "concept_doi": concept, "record": str(state["id"])})
    DOIS.parent.mkdir(parents=True, exist_ok=True)
    with DOIS.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, ["version", "doi", "concept_doi", "record"], delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return {"version": version, "doi": doi, "concept_doi": concept}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("draft", "record", "metadata"))
    parser.add_argument("release", type=Path)
    parser.add_argument("--sandbox", action="store_true")
    args = parser.parse_args(argv)
    if args.action == "metadata":
        meta = json.loads((args.release / "release.json").read_text())
        print(json.dumps(metadata(data_version(meta["stamp"])), indent=1))
    elif args.action == "draft":
        print(json.dumps(draft(args.release, args.sandbox), indent=1))
    else:
        print(json.dumps(record(args.release), indent=1))


if __name__ == "__main__":
    main()
