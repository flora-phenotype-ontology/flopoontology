"""Static pages of the atlas for search engines and dataset search: one page per taxon, a sitemap, robots.txt.

    python -m tools.atlas_pages RELEASE_DIR [--max-traits 80]

The website itself is one page whose views are ``#/`` addresses, which search engines do not read.
This writes, into ``RELEASE_DIR/web/``:

- ``page/taxon/<id>.html``: one plain HTML page per taxon (name, family, identifiers with links to
  IPNI, POWO and World Flora Online, its traits grouped by plant part, where the sources say it
  grows, the sources), with a schema.org ``Taxon`` block (Bioschemas Taxon profile) and a link to
  the interactive view. The taxon's IRI ``/taxon/<id>`` sends a browser here (303); a program that
  asks for RDF gets the RDF;
- ``sitemap.xml`` (a sitemap index) and ``sitemaps/taxa-<n>.xml`` (at most 50,000 addresses each);
- ``robots.txt``, which names the sitemap.

Read from the release's tables (``downloads/tsv``): run after ``tools.atlas_downloads``.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import html
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from flopo2.saudi.iris import BASE

PAGE_DIR = "page/taxon"
SITEMAP_SIZE = 50_000
BIOSCHEMAS_TAXON = "https://bioschemas.org/profiles/Taxon/1.0-RELEASE"


def _rows(path: Path):
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        yield from csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE)


def _local(taxon_iri: str) -> str:
    return taxon_iri.rsplit("/taxon/", 1)[-1]


def _rank(name: str) -> str:
    from tools.atlas_dwca import _rank as rank

    return rank(name)


def page(taxon: dict, traits: list[tuple[str, str, str]], places: list[str], sources: Counter, titles: dict,
         version: str, total: int) -> str:
    iri = taxon["taxon"]
    local = _local(iri)
    name, author = taxon["name"], taxon["authorship"]
    ipni, wfo = taxon["ipni_id"], taxon["wfo_id"]
    same = []
    if ipni:
        same += [f"https://www.ipni.org/n/{ipni}", f"https://powo.science.kew.org/taxon/urn:lsid:ipni.org:names:{ipni}"]
    if wfo and wfo.startswith("wfo-"):
        same.append(f"https://list.worldfloraonline.org/{wfo}")
    data = {
        "@context": "https://schema.org/",
        "@type": "Taxon",
        "@id": iri,
        "http://purl.org/dc/terms/conformsTo": {"@id": BIOSCHEMAS_TAXON, "@type": "CreativeWork"},
        "name": name,
        "url": f"{BASE}{PAGE_DIR}/{local}",
        "sameAs": same,
        "isPartOf": {"@type": "Dataset", "@id": f"{BASE}release/{version}", "name": "FLOPO Trait Atlas"},
    }
    if _rank(name):
        data["taxonRank"] = _rank(name)
    if author:
        data["alternateName"] = f"{name} {author}"
    if ipni:
        data["identifier"] = [{"@type": "PropertyValue", "propertyID": "IPNI", "value": ipni},
                              {"@type": "PropertyValue", "propertyID": "LSID", "value": f"urn:lsid:ipni.org:names:{ipni}"}]
    if taxon["family"]:
        data["parentTaxon"] = {"@type": "Taxon", "name": taxon["family"], "taxonRank": "family"}
    by_organ: dict[str, list[str]] = defaultdict(list)
    for organ, label, _source in traits:
        if label not in by_organ[organ]:
            by_organ[organ].append(label)
    trait_html = "\n".join(
        f"<h3>{html.escape(organ)}</h3><ul>" + "".join(f"<li>{html.escape(t)}</li>" for t in labels) + "</ul>"
        for organ, labels in sorted(by_organ.items()))
    more = total - len(traits)
    links = []
    if ipni:
        links += [f'<a href="https://www.ipni.org/n/{html.escape(ipni)}">IPNI {html.escape(ipni)}</a>',
                  f'<a href="https://powo.science.kew.org/taxon/urn:lsid:ipni.org:names:{html.escape(ipni)}">Plants of the World Online</a>']
    if wfo and wfo.startswith("wfo-"):
        links.append(f'<a href="https://list.worldfloraonline.org/{html.escape(wfo)}">World Flora Online {html.escape(wfo)}</a>')
    source_html = "".join(f"<li>{html.escape(titles.get(s, s))}: {n:,} record{'s' if n != 1 else ''}</li>"
                          for s, n in sources.most_common())
    place_html = ", ".join(html.escape(p) for p in places[:60]) + (" …" if len(places) > 60 else "")
    title = f"{name} – plant traits – FLOPO Trait Atlas"
    description = (f"{name}{' (' + taxon['family'] + ')' if taxon['family'] else ''}: {total:,} plant traits from "
                   f"{len(sources)} flora{'s' if len(sources) != 1 else ''}, annotated with the Flora Phenotype Ontology.")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(description)}">
<link rel="canonical" href="{BASE}{PAGE_DIR}/{html.escape(local)}">
<link rel="alternate" type="text/turtle" href="{html.escape(iri)}">
<link rel="license" href="https://creativecommons.org/licenses/by/4.0/">
<script type="application/ld+json">{json.dumps(data, ensure_ascii=False).replace("</", "<\\/")}</script>
<style>body{{font:16px/1.5 system-ui,sans-serif;max-width:900px;margin:2em auto;padding:0 1em;color:#222}}
h1 i{{font-weight:600}}h3{{margin:1em 0 .2em;font-size:1em;text-transform:capitalize}}ul{{margin:.2em 0}}
.open{{display:inline-block;margin:1em 0;padding:.5em 1em;background:#2f5d3a;color:#fff;border-radius:4px;text-decoration:none}}
small,.meta{{color:#555}}</style></head><body>
<p class="meta"><a href="{BASE}">FLOPO Trait Atlas</a> › taxa</p>
<h1><i>{html.escape(name)}</i> {html.escape(author)}</h1>
<p class="meta">{html.escape(taxon['family'])}{' · ' + html.escape(taxon['order']) if taxon['order'] else ''}</p>
<p><a class="open" href="{BASE}#/taxon/{html.escape(local)}">Open in the atlas</a> (traits with their sources, map, comparison)</p>
<p>{' · '.join(links)}</p>
<h2>Traits</h2>
<p class="meta">{total:,} trait records from the floras below, read automatically and annotated with the Plant Ontology,
PATO and the Flora Phenotype Ontology{f'; {len(traits)} shown here' if more > 0 else ''}.</p>
{trait_html or '<p>No trait records.</p>'}
{f'<h2>Where it grows</h2><p>{place_html}</p>' if places else ''}
<h2>Sources</h2><ul>{source_html}</ul>
<p class="meta">Identifier: <a href="{html.escape(iri)}">{html.escape(iri)}</a> (RDF for programs that ask for it) ·
Release {html.escape(version)} · Licence <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a></p>
</body></html>
"""


def build(release: Path, max_traits: int = 80) -> dict:
    tsv = release / "downloads" / "tsv"
    listing = json.loads((release / "downloads" / "downloads.json").read_text())
    from tools.atlas_metadata import data_version

    version = data_version(listing["release"])
    titles = {k: (v.get("title") or v.get("label") or k) for k, v in listing.get("sources", {}).items()}
    traits: dict[str, list] = defaultdict(list)
    totals: Counter = Counter()
    sources: dict[str, Counter] = defaultdict(Counter)
    for row in _rows(tsv / "traits-all.tsv.gz"):
        if row["status"] == "blocked":
            continue
        taxon = row["taxon"]
        totals[taxon] += 1
        sources[taxon][row["source"]] += 1
        if len(traits[taxon]) < max_traits:
            organ = (row["organ_group"] or "organ-other").removeprefix("organ-").replace("-", " ")
            traits[taxon].append((organ, row["annotation"], row["source"]))
    places: dict[str, list] = defaultdict(list)
    for row in _rows(tsv / "occurrences.tsv.gz"):
        place = row["locality"] or row["verbatim_locality"]
        if place and place not in places[row["taxon"]]:
            places[row["taxon"]].append(place)
    out = release / "web" / PAGE_DIR
    out.mkdir(parents=True, exist_ok=True)
    urls = []
    for taxon in _rows(tsv / "taxa.tsv.gz"):
        iri = taxon["taxon"]
        if not totals[iri] and not places.get(iri):
            continue  # a taxon with nothing to show
        local = _local(iri)
        if not re.fullmatch(r"[A-Za-z0-9._~-]+", local):
            continue  # taxon/name/<name> (no IPNI match): no page route in nginx; the IRI opens the atlas view
        (out / f"{local}.html").write_text(
            page(taxon, traits[iri], places.get(iri, []), sources[iri], titles, version, totals[iri]), encoding="utf-8")
        urls.append(f"{BASE}{PAGE_DIR}/{local}")
    web = release / "web"
    (web / "sitemaps").mkdir(exist_ok=True)
    fixed = [BASE, f"{BASE}vocabulary"]
    parts = []
    everything = fixed + urls
    for n, start in enumerate(range(0, len(everything), SITEMAP_SIZE), 1):
        chunk = everything[start:start + SITEMAP_SIZE]
        name = f"sitemaps/taxa-{n}.xml"
        (web / name).write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"<url><loc>{html.escape(u)}</loc></url>\n" for u in chunk) + "</urlset>\n", encoding="utf-8")
        parts.append(f"{BASE}{name}")
    (web / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<sitemap><loc>{html.escape(p)}</loc></sitemap>\n" for p in parts) + "</sitemapindex>\n", encoding="utf-8")
    (web / "robots.txt").write_text(
        "User-agent: *\nDisallow: /sparql\nDisallow: /feedback/\nAllow: /\n\n"
        f"Sitemap: {BASE}sitemap.xml\n", encoding="utf-8")
    return {"pages": len(urls), "sitemaps": len(parts)}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("release", type=Path)
    parser.add_argument("--max-traits", type=int, default=80)
    args = parser.parse_args(argv)
    print(json.dumps(build(args.release, args.max_traits)))


if __name__ == "__main__":
    main()
