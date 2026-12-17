# Deploying the FLOPO Trait Atlas

The browser in `web/saudi/` runs live SPARQL queries against a QLever endpoint. Since 16 December 2026
the public atlas runs on its own VM, **cbrc-flopo** (10.254.146.154, Ubuntu 24.04, 8 cores, 15 GB,
196 GB data disk at `/var/lib/docker`, linked as `/srv/flopo`). Releases are still built and
checked on ws, which keeps its own copy at `http://10.73.11.158:8778/` for staging and fallback.

The public address is **https://flopo.phenomebrowser.net/** (since 16 December 2026). The old address
`http://phenomebrowser.net/flopo/` still answers with the same site and is not advertised; it does not
redirect yet (see "The public route").

```
https://flopo.phenomebrowser.net/…  (borg-server 157.180.118.170: nginx, Let's Encrypt certificate,
   │                                  sends X-Atlas-Via: flopo-subdomain)
   ▼
http://phenomebrowser.net:27004/flopo/…  (KAUST firewall, then frontend and frontend1: nginx,
   │  strips /flopo                        deploy/atlas/frontend-phenomebrowser.conf)
   ▼
cbrc-flopo :8778  flopo-atlas-nginx (live)       127.0.0.1:8779 (staging: the release being switched to)
   │  /            browser of the live release
   │  /sparql      → QLever (read-only, CORS, 10 req/s per client, ?format=csv|tsv|json|xml)
   │  /feedback/   → votes service (127.0.0.1:7010, feedback.sqlite)
   │  /<ns>/<id>   data IRIs: Turtle/N-Triples by Accept (DESCRIBE), otherwise 303 to the browser
   ▼
127.0.0.1:7001 flopo-atlas-qlever-blue   127.0.0.1:7002 flopo-atlas-qlever-green
```

## The whole workflow

1. **Data.** Rebuild the floras that changed (`tools/build_saudi_flora.sh`; a full-WFO build runs
   on onto, see the memory note on atlas builds). Data layers made elsewhere are picked up from the
   atlas data directory `local-corpora/saudi-flora/`:
   - `photomap/`: photo-trait maps (`flopo2/traitvision/bulk/bulk_map.py`, on IBEX);
   - `predicted/g`, `predicted/traits.json.gz`: predictions on species pages
     (`flopo2/herbvision/predicted_web.py`, from the rows of the prediction tables without a flora value);
   - `predicted/download/predicted-{traits,sizes}.tsv.gz`: the full prediction tables
     (`flopo2/herbvision/predicted_layer.py --all`), published under Downloads;
   - `inaturalist.json`; and from `local-corpora/wcvp/raw/` the WCVP distribution, from which
     `tools/atlas_regions.py` writes the Map page data (botanical countries, WGSRPD level 3).
2. **Release and checks on ws.** `tools/deploy_atlas.sh` (or `--web-only` when only the website or
   these layers changed) builds the release, its QLever index and downloads, runs every check and
   switches ws's own server. Look at `http://10.73.11.158:8778/`.
3. **Publish on the VM.** `tools/deploy_atlas_vm.sh` copies that release (web, downloads, index;
   unchanged files become hard links to the VM's live release), starts QLever on it with the other
   colour, checks the VM's staging server, switches and checks again. `--web-only` copies only the
   web files of the VM's live release; `--status`, `--rollback`, `--prune N` act on the VM.
   On the VM, `deploy/atlas/vm/atlas-vm.sh` (installed as `/srv/flopo/bin/atlas-vm.sh`) does the work.

Access: `ssh a-hohndor@10.254.146.154` (key from ws; the account is in the docker group). Root
only through `sudo /usr/local/bin/rootsh` (the remote-connect skill). The votes database moved
with `tools/deploy_atlas_vm.sh --feedback`; it lives in `/srv/flopo/feedback/` and is the one in use.

The data IRIs of the knowledge graph are `https://flopo.phenomebrowser.net/…` since release
20261216-1441 (FLOPO keeps its own identifier space; there is no w3id redirect), and they resolve:
`curl -H 'Accept: text/turtle' https://flopo.phenomebrowser.net/annotation-class/FAC_…`.
The build pipeline still writes `http://phenomebrowser.net/flopo/…`; `tools/atlas_release.py --rebase`
rewrites every IRI when the release is made (`flopo2/saudi/iris.py`: `public_iri`), and a release
records its `iri_base` in `release.json`. Fourteen annotation properties that the published ontology
defines keep `http://phenomebrowser.net/flopo/annotation/…` (`ONTOLOGY_TERMS`), because the ontology
itself is unchanged. Ontology terms stay OBO PURLs.

The Oxigraph server (`flopo2.saudi.server`, port 8777) stays the development server. The checks
prove that QLever gives the browser the same answers.

## Deploying

```bash
tools/build_saudi_flora.sh            # rebuild the data, when it changed
tools/deploy_atlas.sh                 # release, index, check, switch, check
tools/deploy_atlas.sh --web-only      # new browser/catalogue, keep the published RDF and QLever
tools/deploy_atlas.sh --status        # what is live
tools/deploy_atlas.sh --rollback      # previous release back (its QLever is kept running)
```

`PUBLIC_URL` (default `https://flopo.phenomebrowser.net/`) is checked after the switch. That address
is served by the VM, which still holds the previous release while ws deploys, so on ws the "public"
stage always fails and ws switches back to its previous release. This is expected: the gate for a
release is that preflight, staging, crawl, parity and live pass on ws. Then run
`tools/deploy_atlas_vm.sh <stamp>`, which checks the public address against the release it has just
switched to. `PUBLIC_URL= tools/deploy_atlas.sh` skips the public stage and leaves ws on the new release.

A release is `local-corpora/saudi-flora/releases/<stamp>/` (git-ignored):

- `rdf/*.nq`: one N-Quads file per named graph (the manifest graphs and `flopo-inferred.owl`), with
  blank-node labels prefixed per file;
- `index/`: the QLever index;
- `web/`: the browser, `summary.json`, `release.json`;
- `downloads/`: the bulk downloads served at `/downloads/` and listed on the Downloads page
  (`tools.atlas_downloads`): every graph as gzipped N-Quads, TSV tables (trait records per source
  and together, places, flowering and growth, taxa, printed names, terms), `README.txt` with every
  column, `SHA256SUMS.txt` and `downloads.json`. The column lists in `tools/atlas_downloads.py`
  are the one description of the tables: the files, the README and the web page are written from
  them. A website-only release hard-links the files of its base release;
- the description of the data (`tools.atlas_metadata`, written after the downloads): `void.ttl`
  (VoID and DCAT 3: licence, creator, version and previous version, endpoint, one subset per
  graph, one distribution per file with size and checksum, sources) and `dataset.jsonld`
  (schema.org, also embedded in `index.html`), both in `web/` and `downloads/`;
  `downloads/tsv/csv-metadata.json` (the columns as CSV on the Web), `downloads/CITATION.cff`,
  `downloads/LICENSE.txt`, and `web/versions.json` for the Downloads page;
- `release.json`: commit, triple count and SHA-256 per graph;
- `queries.jsonl`: every query the browser sent during the crawl;
- `checks.json`: the result of every check, per stage.

The optional `web/inaturalist.json` catalogue is copied from the atlas data directory and its
SHA-256 is recorded in `release.json`. Its private audit and API/model caches are not published.
`--web-only` copies the published summary and reuses its immutable RDF files and index; it runs
the same preflight, browser, parity and smoke checks while leaving the QLever process in place.
The new release records `base_release` and links to its resolved index, so retain the base
release and the original release owning that index when cleaning old deployments. This mode is useful when unrelated flora/ontology work
is not yet ready to publish. Rollback switches the website back against the same RDF.

`releases/state/` holds what is live (`live.env`) and the nginx includes that point the live and
staging servers at a release and its QLever container.

The browser uses relative URLs (`sparql`, `summary.json`), so the same files work at `/` and under
`/flopo/`. It adds the PREFIX declarations a query does not make (QLever predefines none).

## Checks

The script stops at the first failed check. Before the switch nothing live changes. After the
switch, a failure restores the previous release. Warnings are recorded and do not stop a deployment.

| Stage | Check | What it verifies |
|---|---|---|
| pre-flight | C1 | atlas, flora annotation, iNaturalist, deployment and browser request-recovery tests pass |
| | C2 | no local paths, hostnames or API keys in literals |
| | C3 | every N-Quads file matches its SHA-256 and triple count |
| | C4 | data IRIs are under the release's `iri_base` (`https://flopo.phenomebrowser.net/`), none on w3id, `file:` or localhost; every FLOPO class used exists (obsolete ones: warning) |
| | C5 | provisional value terms carry IAO:0000114 'pending final vetting'; every FLOPO:0991xxx used is in the spec |
| | C6 | accepted statements and taxa are not more than 1% below the live release |
| staging | C13–C17 | below, against the staging server |
| | C18 | headless Chromium opens the overview, 10 taxa, every trait group, identify, coverage, about, downloads, a comparison of two taxa and every example query, without console errors, failed requests or error messages |
| | C7 | QLever's triple count per graph equals `release.json` |
| | C8 | OWL class expressions are complete: the counts of intersectionOf, unionOf, complementOf, restrictions and list cells equal Oxigraph's |
| | C9 | every query from C18 runs on QLever and gives the same number of rows as Oxigraph on the same files; values are compared too, except for a LIMIT without ORDER BY (any rows are right) and language tags (QLever's `SAMPLE()` drops them). `SAMPLE()` may pick another label: a warning below 5% of cells |
| | C10 | every browser query answers within 2 s (warning), 5 s (failure) |
| | C11 | `DESCRIBE` of 40 annotation classes, records and taxa equals the development server's description (literals by value: QLever writes integers as `xsd:int`) |
| live, public | C13 | page and static files load, and the page is the expected release (`X-Atlas-Release`) |
| | C13d | `downloads.json` is the release's, the README, checksums and three files are served with their listed sizes, and the terms table matches its checksum |
| | C13f | `void.ttl` is served as Turtle, names the current version with the CC BY 4.0 licence and agrees with `versions.json`; `/dataset` returns it to a program; the licence, citation and table-schema files are served; the page embeds the schema.org description |
| | C13e | `attributes.json` (the attribute of each quality value, `tools.atlas_attributes`; the Compare page) is served as built |
| | C14 | the endpoint answers with the release's quad count (the union default graph counts a triple stated in two graphs once) |
| | C15 | `?format=csv`, Turtle for CONSTRUCT, CORS, a malformed query is a 400 |
| | C16 | an annotation-class IRI returns Turtle with its OWL definition; with `Accept: text/html` it redirects to the browser; a taxon IRI opens the taxon page |
| | C17 | updates are refused and nothing is written |

Oxigraph accepts `(SAMPLE(?x) AS ?x)`; SPARQL and QLever do not, so a browser query must not
name an aggregate after a variable of its body. The first deployment found five such queries.

The reference for C8, C9 and C11 is an in-memory Oxigraph store loaded from the release's own
N-Quads, so both engines read identical data.

A release above `ATLAS_PARITY_MAX_TRIPLES` (30 M) does not fit in that store beside QLever: at
241 M triples it ran out of memory once and took 17 h the next time. For such a release the deploy
writes a cut-down copy (`tools.atlas_checks parity-sample`: every graph, the small ones whole, each
larger one cut to an equal share of `ATLAS_PARITY_SAMPLE_TRIPLES`, 12 M), indexes it with a second
QLever on port 7003 and runs C8, C9b, C9c and C11 on that pair; C7, C9a and C10 still run on the
release's own endpoint. Queries about a crawled taxon are asked about the sample's best-described
taxa instead, and C9b fails if fewer than half of the queries that return rows on the release
return rows on the sample. C7s checks that the sample's QLever holds the sample. This takes about
four minutes; the copy and its QLever are removed afterwards.

## Monitoring

`tools/deploy_atlas.sh --monitor` runs C13–C17 against the live and public addresses. It appends
one line to `releases/state/monitor.log` and keeps the details in `state/monitor-last.json`.
ws's crontab runs it every 15 minutes. Its public line compares the public address with the release
live on ws, so it reports a failure whenever the VM is ahead of ws; read the `live` line for ws and
use `tools/deploy_atlas_vm.sh --status` for the VM. It writes to the log only and does not send mail.

## The public route

`flopo.phenomebrowser.net` is an A record to borg-server (157.180.118.170), the same route PAVS uses:
KAUST's frontends cannot obtain a certificate for a subdomain, so borg-server holds the Let's Encrypt
certificate (renewed by certbot; current one valid to 16 March 2027) and proxies to
`http://phenomebrowser.net:27004/flopo/`, which the frontends pass to the VM. borg-server adds
`X-Atlas-Via: flopo-subdomain`, so the VM knows the request came through the new address and builds
links and redirects without the `/flopo` prefix.

`deploy/atlas/frontend-phenomebrowser.conf` is the location block for the phenomebrowser.net server
on `frontend` and `frontend1` (borg-infrastructure: `/etc/nginx/sites-available/phenomebrowser.net`,
root via `sudo rootsh`). The copy in this repository also holds a redirect of
`http://phenomebrowser.net/flopo/` to the new address for browsers. **It is not applied on the
frontends** (decision of 17 December 2026: the old address is left as it is for now).

## Review by readers

On a taxon page each annotation can be marked right or wrong, and "Report a problem" opens a
GitHub issue with the record filled in. Votes go to a small service, `flopo2/saudi/feedback.py`
(standard library only; container `flopo-atlas-feedback` on 127.0.0.1:7010, behind `/feedback/`
of the live and the staging server). A vote never changes the atlas data.

- **Two kinds of vote, kept apart** in the table, the counts and the export: `anonymous` (the
  voter is a keyed hash of the address; the address is not stored; one vote per record per
  address, 200 a day) and `named` (signed in with GitHub or ORCID; stored as `github:<login>` or
  `orcid:<iD>` with the displayed name).
- **Data:** `/srv/flopo/feedback/feedback.sqlite` on the VM, outside the releases, so it
  survives deployments and rollbacks. It is not in git and has no backup yet.
  `python -m flopo2.saudi.feedback export --db <copy of feedback.sqlite>`
  writes all votes as TSV (record, taxon, source, vote, reason, comment, release).
- **Settings:** `local-corpora/saudi-flora/feedback/feedback.env` (created by the deploy script
  with a random `FEEDBACK_SECRET`). Sign-in is offered for a provider once its client is set:
  `GITHUB_CLIENT_ID`/`GITHUB_CLIENT_SECRET` (OAuth app with homepage
  `https://flopo.phenomebrowser.net/` and callback
  `https://flopo.phenomebrowser.net/feedback/callback/github`; updated on GitHub on 17 December 2026),
  `ORCID_CLIENT_ID`/`ORCID_CLIENT_SECRET` (callback `…/feedback/callback/orcid`; ORCID accepts only
  https callbacks, which the new address now provides; no ORCID client is registered yet).
  `FEEDBACK_PUBLIC_BASE` is the public address used in sign-in redirects. The service, its database
  and these settings live on the VM in `/srv/flopo/feedback/`; ws's copy is no longer in use.
- **The voter's address** is taken from `Incap-Client-IP`, which the firewall in front of
  phenomebrowser.net sets, for requests that come from the two frontends; `X-Forwarded-For` can
  be sent by the reader and is not used (`deploy/atlas/nginx/atlas.conf`).
- **Checks:** C19a (the service answers) and C19b (a malformed vote and a vote on an unknown
  record are refused, which also shows that the service reaches the endpoint) run with the other
  smoke checks and in the monitor. They write nothing.

## Provisional terms

FLOPO:0991026–0991045 are not yet reviewed. They carry IAO:0000114 'pending final vetting'
(IAO:0000125), and their editor note says "Provisional: not yet reviewed by the curator". They
are set by the `status` column of `config/flopo_flora_value_terms.tsv`. C5 checks the marking.

## Pinned images

`tools/deploy_atlas.sh` pins `adfreiburg/qlever` and `nginx:1.27-alpine` by digest. To upgrade,
pull the new image, put its digest in the script and deploy; C7–C11 show whether the new QLever
answers like the old one.

## Licence, versions and metadata

The annotations are CC BY 4.0 (`LICENSE-data.txt`); FLOPO stays CC0, and the quoted sentences of
the floras are not relicensed. The statement is in every release (`downloads/LICENSE.txt`,
`void.ttl`, the README, the About and Downloads pages).

A **data version** is one build of the RDF, named by its build time (`20261119-1826`); a release
that changes only the website keeps the version of the release it is built on. Addresses:

| Address | Answers |
|---|---|
| `https://flopo.phenomebrowser.net/dataset` | the dataset, whatever its version |
| `https://flopo.phenomebrowser.net/release/<version>` | one version |
| `https://flopo.phenomebrowser.net/void.ttl` | the description both addresses lead to |

Both addresses return `void.ttl` to a program that asks for RDF and forward a browser to the
Downloads page. Only the files of the current version are served; earlier versions stay in the
description with their date and note.

`deploy/atlas/data-releases.tsv` lists the versions (`version`, `date`, `triples`, `changes`).
**Before a data release, add its line with a note of what changed**; a version that is not listed
is added to the description without a note. Not done: a DOI (deposit a version at Zenodo),
registration in FAIRsharing or re3data, and `/.well-known/void` at the root of the host, which
this site does not control.

Evidence and provenance are separate in the data: `obo:RO_0002558` (has evidence) links a record
to its source sentence, which is typed `obo:ECO_0007319` (author statement used in automatic
assertion); `fb:evidence` gives the class on the flat record. PROV-O (`prov:wasDerivedFrom`,
`prov:wasGeneratedBy`) says how the record was made.

## FAIR additions (December 2026)

Every release now has two more graphs, built by `tools/atlas_release.py`: `graph/vocabulary`
(`tools/atlas_vocabulary.py`: label, definition and mappings of every fb: and annotation: term, also at
`/vocabulary` and `/browse`) and `graph/links` (`tools/atlas_links.py`: source documents to the web page of
their treatment or a page citation, sources to publisher and licence, extractions to their software agent).
`tools/atlas_downloads.py` adds a Darwin Core Archive (`tools/atlas_dwca.py`); `tools/deploy_atlas.sh` writes one
static page per taxon with Bioschemas JSON-LD, the sitemap and robots.txt (`tools/atlas_pages.py`), and taxon
IRIs send browsers to that page.

To add these to a live release without rebuilding its data:
`python -m tools.atlas_release --stamp S --supplement local-corpora/saudi-flora/releases/LIVE`, then
`REUSE_RELEASE=1 PUBLIC_URL= tools/deploy_atlas.sh --stamp S` and `tools/deploy_atlas_vm.sh S`. The downloads
of the supplement hard-link the live release's files; only the new graphs and the archive are written.

A DOI per version: `python -m tools.atlas_zenodo draft RELEASE` makes a Zenodo draft (token with deposit:write
only, in `~/.config/zenodo/token`); a person publishes it on zenodo.org; `python -m tools.atlas_zenodo record
RELEASE` writes the DOI to `deploy/atlas/dois.tsv`, and the next deploy puts it into VoID, JSON-LD and
CITATION.cff. Registry entries are prepared in `docs/atlas-registrations.md`.

## Traits from an uploaded image (/vision/)

`deploy/atlas/vision/` is a small CPU service (FastAPI, port 8790, 4 GB and 4 CPUs at most) that reads traits
from a photograph (FLOPOVision 0.1) or a herbarium sheet (FLOPOVision-Sheet, release head) and serves the page
`/vision/`. Start or update it with `tools/deploy_atlas_vm.sh --vision` (VM) or `deploy/atlas/vision/up.sh DIR`
(ws, for the staging crawl). The weights are downloaded from Hugging Face on first start into `DIR/cache`.

The KAUST front-end proxies refuse request bodies of 64 KB or more (seen 17 Dec 2026; borg-server allows 1 MB),
so the page shrinks each image (photographs to 448 px on the short side, sheets to 1,400 px on the long side;
predictions within 0.02 of full size) and sends it in pieces of 48 KB to `/vision/api/part`, then asks
`/vision/api/assembled` to read them. Imperva caches responses that allow it: the page is sent with
`Cache-Control: no-cache`. Hugging Face would host the demo only on a paid plan (Team for the organisation, PRO
for a personal account).
