#!/usr/bin/env bash
# Deploy the FLOPO Trait Atlas on ws with a QLever endpoint (docs/atlas-deploy.md).
#
#   tools/deploy_atlas.sh [--stamp S] [--skip-tests] [--web-only]   stage, check, switch, check live
#   tools/deploy_atlas.sh --stamp S --resume             a staged release whose checks failed for a
#                                                        reason outside it: rerun staging, browser
#                                                        and parity checks, then switch
#   tools/deploy_atlas.sh --rollback                     make the previous release live again
#   tools/deploy_atlas.sh --monitor                      check the live site (for cron)
#   tools/deploy_atlas.sh --status                       show what is live
#   tools/deploy_atlas.sh --feedback                     (re)start the service that receives votes,
#                                                        after a change of its code or feedback.env
#
# Set PUBLIC_URL (default https://flopo.phenomebrowser.net/) to also check the public address after
# the switch; PUBLIC_URL= skips that check. The script stops at the first failed check; a failure
# after the switch restores the previous release.
set -euo pipefail
cd "$(dirname "$0")/.."

PY=${PY:-$HOME/.cache/flopo-venv/bin/python}
REPO=$PWD
RELEASES=$REPO/local-corpora/saudi-flora/releases
STATE=$RELEASES/state
QLEVER_IMAGE=adfreiburg/qlever@sha256:73935fe83e361f01f64c85563d479dc279d168996adaac8d2531b1db11179e64
NGINX_IMAGE=nginx@sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10
NGINX=flopo-atlas-nginx
LIVE_URL=http://127.0.0.1:8778/
STAGING_URL=http://127.0.0.1:8779/
PUBLIC_URL=${PUBLIC_URL-https://flopo.phenomebrowser.net/}
PYTHON_IMAGE=python@sha256:07d4824036af339fa1b6ef769cc99d9c10a141769538b52b3b597c84f7a7b535  # 3.11-slim
FEEDBACK=flopo-atlas-feedback
FEEDBACK_DIR=$REPO/local-corpora/saudi-flora/feedback   # votes (feedback.sqlite) and feedback.env; not part of a release
declare -A PORT=([blue]=7001 [green]=7002)

log() { echo "== $(date +%T) $*" >&2; }
die() { echo "deploy_atlas: $*" >&2; exit 1; }
checks() { "$PY" -m tools.atlas_checks "$@"; }

mkdir -p "$STATE"
LIVE_STAMP="" LIVE_COLOUR="" PREV_STAMP="" PREV_COLOUR=""
[[ -f $STATE/live.env ]] && source "$STATE/live.env"

write_conf() {  # name stamp colour
  cat > "$STATE/$1.conf" <<EOF
set \$atlas_root /srv/atlas/$2/web;
set \$atlas_qlever 127.0.0.1:${PORT[$3]};
set \$atlas_release $2;
EOF
}

write_env() {
  cat > "$STATE/live.env" <<EOF
LIVE_STAMP=$LIVE_STAMP
LIVE_COLOUR=$LIVE_COLOUR
PREV_STAMP=$PREV_STAMP
PREV_COLOUR=$PREV_COLOUR
EOF
}

reload_nginx() {
  if [[ -z $(docker ps -q --filter "name=^$NGINX$") ]]; then
    docker rm -f "$NGINX" >/dev/null 2>&1 || true
    docker run -d --name "$NGINX" --restart unless-stopped --network host \
      -v "$REPO/deploy/atlas/nginx:/etc/nginx/conf.d:ro" -v "$RELEASES:/srv/atlas:ro" "$NGINX_IMAGE" >/dev/null
    sleep 2
  fi
  docker exec "$NGINX" nginx -t -q && docker exec "$NGINX" nginx -s reload
  sleep 1
}

# The service that receives votes on annotations (flopo2/saudi/feedback.py). One instance serves the
# live and the staging server; it is restarted when its code or its settings changed.
start_feedback() {
  mkdir -p "$FEEDBACK_DIR/service"
  if [[ ! -f $FEEDBACK_DIR/feedback.env ]]; then
    (umask 077; printf 'FEEDBACK_SECRET=%s\nFEEDBACK_PUBLIC_BASE=%s\n' "$(openssl rand -hex 32)" "${PUBLIC_URL:-}" > "$FEEDBACK_DIR/feedback.env")
  fi
  local want have
  want=$(cat "$REPO/flopo2/saudi/feedback.py" "$FEEDBACK_DIR/feedback.env" | sha256sum | cut -c1-16)
  have=$(docker inspect -f '{{index .Config.Labels "atlas.feedback"}}' "$FEEDBACK" 2>/dev/null || true)
  if [[ $want != "$have" || -z $(docker ps -q --filter "name=^$FEEDBACK$") ]]; then
    cp "$REPO/flopo2/saudi/feedback.py" "$FEEDBACK_DIR/service/feedback.py"
    docker rm -f "$FEEDBACK" >/dev/null 2>&1 || true
    docker run -d --name "$FEEDBACK" --restart unless-stopped --network host -u "$(id -u):$(id -g)" \
      --label "atlas.feedback=$want" --env-file "$FEEDBACK_DIR/feedback.env" -e PYTHONUNBUFFERED=1 \
      -v "$FEEDBACK_DIR/service:/app:ro" -v "$FEEDBACK_DIR:/data" "$PYTHON_IMAGE" \
      python /app/feedback.py serve --db /data/feedback.sqlite --host 127.0.0.1 --port 7010 >/dev/null
  fi
  for _ in $(seq 30); do
    curl -sf http://127.0.0.1:7010/feedback/health >/dev/null && return 0
    sleep 1
  done
  docker logs --tail 20 "$FEEDBACK" >&2
  die "the feedback service did not come up"
}

start_qlever() {  # colour stamp
  local name=flopo-atlas-qlever-$1 port=${PORT[$1]}
  docker rm -f "$name" >/dev/null 2>&1 || true
  docker run -d --name "$name" --restart unless-stopped -u "$(id -u):$(id -g)" \
    -p "127.0.0.1:$port:$port" -v "$RELEASES/$2/index:/data" -w /data \
    --entrypoint /qlever/qlever-server "$QLEVER_IMAGE" \
    -i atlas -p "$port" -j 8 -m 16G -c 4G -s 120s --index-description "FLOPO Trait Atlas $2" >/dev/null
  for _ in $(seq 120); do
    curl -sf "http://127.0.0.1:$port/?query=ASK%7B%3Fs%20%3Fp%20%3Fo%7D" -H 'Accept: application/sparql-results+json' \
      | grep -q true && return 0
    sleep 1
  done
  docker logs --tail 20 "$name" >&2
  die "QLever $name did not come up"
}

rollback() {
  [[ -n $PREV_STAMP ]] || die "no previous release to roll back to"
  [[ -n $(docker ps -q --filter "name=^flopo-atlas-qlever-$PREV_COLOUR$") ]] || start_qlever "$PREV_COLOUR" "$PREV_STAMP"
  log "rolling back: $LIVE_STAMP ($LIVE_COLOUR) -> $PREV_STAMP ($PREV_COLOUR)"
  write_conf live "$PREV_STAMP" "$PREV_COLOUR"
  local s=$LIVE_STAMP c=$LIVE_COLOUR
  LIVE_STAMP=$PREV_STAMP LIVE_COLOUR=$PREV_COLOUR PREV_STAMP=$s PREV_COLOUR=$c
  write_env
  reload_nginx
  checks smoke "$LIVE_URL" --release "$RELEASES/$LIVE_STAMP" --stage rollback
}

case "${1:-}" in
  --status)
    echo "live: ${LIVE_STAMP:-none} (${LIVE_COLOUR:-}), previous: ${PREV_STAMP:-none} (${PREV_COLOUR:-})"
    docker ps --filter name=flopo-atlas --format '{{.Names}}\t{{.Status}}\t{{.Ports}}'
    exit 0 ;;
  --rollback) rollback; exit $? ;;
  --feedback) start_feedback; reload_nginx; docker ps --filter "name=^$FEEDBACK$" --format '{{.Names}}\t{{.Status}}'; exit 0 ;;
  --monitor)
    [[ -n $LIVE_STAMP ]] || die "nothing is live"
    status=0
    checks smoke "$LIVE_URL" --release "$RELEASES/$LIVE_STAMP" --report "$STATE/monitor-last.json" --stage monitor || status=1
    if [[ -n $PUBLIC_URL ]]; then
      checks smoke "$PUBLIC_URL" --release "$RELEASES/$LIVE_STAMP" --report "$STATE/monitor-last.json" --stage monitor-public || status=1
    fi
    echo "$(date -Is) monitor $([[ $status == 0 ]] && echo ok || echo FAILED) $LIVE_STAMP" >> "$STATE/monitor.log"
    exit $status ;;
esac

STAMP=$(date +%Y%m%d-%H%M) SKIP_TESTS=0 WEB_ONLY=0 RESUME=0
while [[ $# -gt 0 ]]; do
  case $1 in
    --stamp) STAMP=$2; shift 2 ;;
    --skip-tests) SKIP_TESTS=1; shift ;;
    --web-only) WEB_ONLY=1; shift ;;
    --resume) RESUME=1; shift ;;
    *) die "unknown option $1" ;;
  esac
done
REL=$RELEASES/$STAMP
COLOUR=blue; [[ $LIVE_COLOUR == blue ]] && COLOUR=green
if [[ $WEB_ONLY == 1 ]]; then
  [[ -n $LIVE_STAMP ]] || die "--web-only needs a published RDF release"
  COLOUR=$LIVE_COLOUR
fi

if [[ $RESUME == 1 ]]; then
  grep -q "atlas_release $STAMP;" "$STATE/staging.conf" 2>/dev/null || die "--resume: $STAMP is not the staged release"
  curl -sf "http://127.0.0.1:${PORT[$COLOUR]}/?query=ASK%7B%3Fs%20%3Fp%20%3Fo%7D" -H 'Accept: application/sparql-results+json' \
    | grep -q true || die "--resume: QLever $COLOUR is not answering"
  log "resuming the staged release $STAMP ($COLOUR)"
else
# Stage 1: build and pre-flight.
if [[ $SKIP_TESTS == 0 ]]; then
  log "C1 tests"
  "$PY" -m pytest -q tests/test_atlas_patterns.py tests/test_saudi_flora.py tests/test_ncvc_annotate.py \
    tests/test_inaturalist.py tests/test_atlas_deploy.py tests/test_atlas_network.py tests/test_atlas_site_data.py tests/test_atlas_fair.py \
    || die "C1 tests failed"
fi
log "release $STAMP"
if [[ ${REUSE_RELEASE:-0} == 1 && -f $REL/release.json ]]; then
  # a release that was staged and failed its pre-flight for a reason outside the data: check it again
  log "the staged files of $STAMP are used again"
elif [[ $WEB_ONLY == 1 ]]; then
  "$PY" -m tools.atlas_release --stamp "$STAMP" --base-release "$RELEASES/$LIVE_STAMP"
else
  "$PY" -m tools.atlas_release --stamp "$STAMP"
fi
checks preflight "$REL" ${LIVE_STAMP:+--previous "$RELEASES/$LIVE_STAMP"} || die "pre-flight checks failed"

# Stage 2: QLever index, candidate endpoint on the idle colour, staging checks and parity.
if [[ $WEB_ONLY == 0 ]]; then
if [[ ${REUSE_INDEX:-0} == 1 && -f $REL/index/atlas.meta-data.json ]]; then
log "the QLever index of $STAMP is used again"
else
log "QLever index"
mkdir -p "$REL/index"
files=(); for f in "$REL"/rdf/*.nq; do files+=(-f "rdf/$(basename "$f")"); done
# Bounded memory: ws runs with strict overcommit (vm.overcommit_memory=2) next to other workloads,
# and QLever's defaults (every hardware thread with a 10M-triple batch) failed with std::bad_alloc
# once eFlora of China took the release to 24 GB of N-Quads (2026-11-10), even at 8 threads and
# 2M-triple batches. 2 threads, 1M-triple batches and 1 GB of sort memory indexed eFlora of China's
# 60M assertion triples in 6 min with 33 GB of commit.
echo '{"num-triples-per-batch": 1000000}' > "$REL/index/settings.json"
docker run --rm -u "$(id -u):$(id -g)" -v "$REL:/data" -w /data --entrypoint /qlever/qlever-index "$QLEVER_IMAGE" \
  -i index/atlas "${files[@]}" -F nq -s index/settings.json -j "${QLEVER_INDEX_THREADS:-2}" \
  -m "${QLEVER_INDEX_MEMORY:-6G}" > "$REL/index.log" 2>&1 || { tail -20 "$REL/index.log"; die "index build failed"; }
fi
log "QLever $COLOUR on port ${PORT[$COLOUR]}"
start_qlever "$COLOUR" "$STAMP"
fi
fi  # not --resume
if [[ ! -d $REL/web/precomputed ]]; then  # site-wide counts of the overview, Traits and Identify pages
  log "precomputed summary queries"
  "$PY" -m tools.atlas_precompute "http://127.0.0.1:${PORT[$COLOUR]}/" "$REL/web" || die "precomputed queries failed"
fi
if [[ ! -f $REL/downloads/downloads.json ]]; then  # gzipped N-Quads and TSV tables of this release's RDF
  log "download files"
  "$PY" -m tools.atlas_downloads "$REL" || die "download files could not be written"
fi
cp "$REL/downloads/downloads.json" "$REL/web/downloads.json"  # the list the Downloads page shows
# Licence, version, files and sources for programs: void.ttl, dataset.jsonld, the table schema
"$PY" -m tools.atlas_metadata "$REL" || die "the dataset description could not be written"
if [[ ! -f $REL/web/sitemap.xml ]]; then  # a page per taxon, the sitemap and robots.txt, for search engines
  log "static pages"
  "$PY" -m tools.atlas_pages "$REL" || die "static pages could not be written"
fi
start_feedback
write_conf staging "$STAMP" "$COLOUR"
[[ -f $STATE/live.conf ]] || write_conf live "$STAMP" "$COLOUR"   # first deployment: nothing live yet
reload_nginx
log "staging checks"
checks smoke "$STAGING_URL" --release "$REL" --stage staging || die "staging checks failed; live is unchanged"
checks crawl "$STAGING_URL" --out "$REL/queries.jsonl" --release "$REL" || die "browser checks failed; live is unchanged"
# A release too large for the in-memory reference store is compared on a cut-down copy with its
# own QLever (tools.atlas_checks.make_parity_sample); the copy is removed afterwards.
SAMPLE=$REL/parity-sample SAMPLE_NAME=flopo-atlas-qlever-parity SAMPLE_PORT=${PARITY_PORT:-7003} sample_args=() rc=0
rm -rf "$SAMPLE"
"$PY" -m tools.atlas_checks parity-sample "$REL" --out "$SAMPLE" || rc=$?
drop_sample() { docker rm -f "$SAMPLE_NAME" >/dev/null 2>&1 || true; rm -rf "$SAMPLE"; }
if [[ $rc == 0 ]]; then
  log "parity sample: index and QLever on port $SAMPLE_PORT"
  mkdir -p "$SAMPLE/index"
  files=(); for f in "$SAMPLE"/rdf/*.nq; do [[ -s $f ]] && files+=(-f "rdf/$(basename "$f")"); done
  echo '{"num-triples-per-batch": 1000000}' > "$SAMPLE/index/settings.json"
  docker run --rm -u "$(id -u):$(id -g)" -v "$SAMPLE:/data" -w /data --entrypoint /qlever/qlever-index "$QLEVER_IMAGE" \
    -i index/atlas "${files[@]}" -F nq -s index/settings.json -j 2 -m 1G > "$SAMPLE/index.log" 2>&1 \
    || { tail -20 "$SAMPLE/index.log"; drop_sample; die "parity sample: index build failed"; }
  docker rm -f "$SAMPLE_NAME" >/dev/null 2>&1 || true
  docker run -d --name "$SAMPLE_NAME" -u "$(id -u):$(id -g)" -p "127.0.0.1:$SAMPLE_PORT:$SAMPLE_PORT" \
    -v "$SAMPLE/index:/data" -w /data --entrypoint /qlever/qlever-server "$QLEVER_IMAGE" \
    -i atlas -p "$SAMPLE_PORT" -j 4 -m 4G -c 1G -s 60s >/dev/null
  for _ in $(seq 120); do
    curl -sf "http://127.0.0.1:$SAMPLE_PORT/?query=ASK%7B%3Fs%20%3Fp%20%3Fo%7D" -H 'Accept: application/sparql-results+json' \
      | grep -q true && break
    sleep 1
  done
  sample_args=(--sample "$SAMPLE" --sample-qlever "http://127.0.0.1:$SAMPLE_PORT/")
elif [[ $rc != 3 ]]; then
  drop_sample; die "parity sample could not be written"
fi
rc=0
checks parity "$REL" --qlever "http://127.0.0.1:${PORT[$COLOUR]}/" --queries "$REL/queries.jsonl" "${sample_args[@]}" || rc=$?
drop_sample
[[ $rc == 0 ]] || die "parity checks failed; live is unchanged"

# Stage 3: switch.
log "switch live to $STAMP ($COLOUR)"
PREV_STAMP=$LIVE_STAMP PREV_COLOUR=$LIVE_COLOUR LIVE_STAMP=$STAMP LIVE_COLOUR=$COLOUR
write_conf live "$STAMP" "$COLOUR"
write_env
reload_nginx

# Stage 4: checks on the live addresses; restore the previous release on failure.
ok=1
checks smoke "$LIVE_URL" --release "$REL" --stage live || ok=0
if [[ $ok == 1 && -n $PUBLIC_URL ]]; then
  checks smoke "$PUBLIC_URL" --release "$REL" --stage public || ok=0
fi
if [[ $ok == 0 ]]; then
  if [[ -n $PREV_STAMP ]]; then rollback; else log "no previous release; leaving $STAMP live"; fi
  die "live checks failed"
fi
log "deployed $STAMP; previous ${PREV_STAMP:-none} stays on ${PREV_COLOUR:-none} for --rollback"
