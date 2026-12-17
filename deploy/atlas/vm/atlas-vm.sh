#!/bin/bash
# FLOPO Trait Atlas on its VM (cbrc-flopo, 10.254.146.154). Runs on the VM as a-hohndor (docker group).
# tools/deploy_atlas_vm.sh on ws copies a release here and calls this script.
#
#   atlas-vm.sh activate STAMP   QLever on the release's index (the other colour), nginx switched to it
#   atlas-vm.sh rollback         the previous release back
#   atlas-vm.sh status           what is live
#   atlas-vm.sh feedback         (re)start the votes service
#   atlas-vm.sh vision           (re)build and start the image service of /vision/ (vision/up.sh)
#   atlas-vm.sh prune KEEP       delete releases except the live, the previous and KEEP newest
#
# Layout under /srv/flopo: releases/<stamp>/{web,downloads,index,release.json}, releases/state/
# ({live,staging}.conf, live.env), conf/ (atlas.conf, atlas-common.inc), feedback/ (feedback.py,
# feedback.env, feedback.sqlite).
set -euo pipefail
ROOT=/srv/flopo; REL=$ROOT/releases; STATE=$REL/state
QLEVER_IMAGE=adfreiburg/qlever@sha256:73935fe83e361f01f64c85563d479dc279d168996adaac8d2531b1db11179e64
NGINX_IMAGE=nginx@sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10
PYTHON_IMAGE=python@sha256:07d4824036af339fa1b6ef769cc99d9c10a141769538b52b3b597c84f7a7b535
declare -A PORT=([blue]=7001 [green]=7002)
QLEVER_MEM=${QLEVER_MEM:-8G}; QLEVER_CACHE=${QLEVER_CACHE:-2G}
die() { echo "atlas-vm: $*" >&2; exit 1; }
mkdir -p "$STATE"
LIVE_STAMP=""; LIVE_COLOUR=""; PREV_STAMP=""; PREV_COLOUR=""
[[ -f $STATE/live.env ]] && source "$STATE/live.env"

write_conf() {  # file stamp colour
  printf 'set $atlas_root /srv/atlas/%s/web;\nset $atlas_qlever 127.0.0.1:%s;\nset $atlas_release %s;\n' "$2" "${PORT[$3]}" "$2" > "$1"
}

start_qlever() {  # colour stamp
  local name=flopo-atlas-qlever-$1 port=${PORT[$1]}
  [[ -f $REL/$2/index/atlas.index.pso || -n $(ls "$REL/$2/index" 2>/dev/null) ]] || die "no index in $REL/$2/index"
  docker rm -f "$name" >/dev/null 2>&1 || true
  docker run -d --name "$name" --restart unless-stopped -u "$(id -u):$(id -g)" \
    -p "127.0.0.1:$port:$port" -v "$REL/$2/index:/data" -w /data \
    --entrypoint /qlever/qlever-server "$QLEVER_IMAGE" \
    -i atlas -p "$port" -j 4 -m "$QLEVER_MEM" -c "$QLEVER_CACHE" -s 120s --index-description "FLOPO Trait Atlas $2" >/dev/null
  for _ in $(seq 180); do
    curl -sf "http://127.0.0.1:$port/?query=ASK%7B%3Fs%20%3Fp%20%3Fo%7D" -H 'Accept: application/sparql-results+json' | grep -q true && return 0
    sleep 1
  done
  docker logs --tail 20 "$name" >&2; die "QLever $name did not come up"
}

nginx_up() {
  if [[ -z $(docker ps -q --filter name=^flopo-atlas-nginx$) ]]; then
    docker rm -f flopo-atlas-nginx >/dev/null 2>&1 || true
    docker run -d --name flopo-atlas-nginx --restart unless-stopped --network host \
      -v "$ROOT/conf:/etc/nginx/conf.d:ro" -v "$REL:/srv/atlas:ro" "$NGINX_IMAGE" >/dev/null
    sleep 2
  fi
  docker exec flopo-atlas-nginx nginx -t -q && docker exec flopo-atlas-nginx nginx -s reload
  sleep 1
}

feedback_up() {
  local d=$ROOT/feedback
  [[ -f $d/feedback.py && -f $d/feedback.env ]] || { echo "atlas-vm: no feedback service files; votes are off" >&2; return 0; }
  mkdir -p "$d/service"; cp "$d/feedback.py" "$d/service/feedback.py"
  docker rm -f flopo-atlas-feedback >/dev/null 2>&1 || true
  docker run -d --name flopo-atlas-feedback --restart unless-stopped --network host -u "$(id -u):$(id -g)" \
    --env-file "$d/feedback.env" -e PYTHONUNBUFFERED=1 -v "$d/service:/app:ro" -v "$d:/data" "$PYTHON_IMAGE" \
    python /app/feedback.py serve --db /data/feedback.sqlite --host 127.0.0.1 --port 7010 >/dev/null
  for _ in $(seq 30); do curl -sf http://127.0.0.1:7010/feedback/health >/dev/null && return 0; sleep 1; done
  docker logs --tail 20 flopo-atlas-feedback >&2; die "the feedback service did not come up"
}

check() {  # port: the pages and the endpoint answer
  local base=http://127.0.0.1:$1
  for u in / app.js summary.json taxa.json regions.json downloads.json predicted/traits.json; do
    curl -sf -o /dev/null --compressed "$base/$u" || die "$base/$u does not answer"
  done
  curl -sf "$base/sparql?query=SELECT%20%3Fs%20WHERE%20%7B%3Fs%20a%20%3Chttps%3A%2F%2Fflopo.phenomebrowser.net%2Fbrowse%23TraitRecord%3E%7D%20LIMIT%201" \
    -H 'Accept: application/sparql-results+json' | grep -q '"value"' || die "$base/sparql does not answer"
}

case ${1:-status} in
  activate)
    S=${2:?stamp}; [[ -d $REL/$S/web ]] || die "no release $S"
    if [[ $S == "$LIVE_STAMP" ]]; then C=$LIVE_COLOUR; [[ -n $(docker ps -q --filter name=^flopo-atlas-qlever-$C$) ]] || start_qlever "$C" "$S"
    else C=$([[ $LIVE_COLOUR == blue ]] && echo green || echo blue); start_qlever "$C" "$S"; fi
    write_conf "$STATE/staging.conf" "$S" "$C"
    [[ -f $STATE/live.conf ]] || write_conf "$STATE/live.conf" "$S" "$C"
    nginx_up; check 8779
    write_conf "$STATE/live.conf" "$S" "$C"; nginx_up; check 8778
    if [[ $S != "$LIVE_STAMP" ]]; then
      printf 'LIVE_STAMP=%s\nLIVE_COLOUR=%s\nPREV_STAMP=%s\nPREV_COLOUR=%s\n' "$S" "$C" "$LIVE_STAMP" "$LIVE_COLOUR" > "$STATE/live.env"
    fi
    echo "live: $S ($C)";;
  rollback)
    [[ -n $PREV_STAMP && -d $REL/$PREV_STAMP/web ]] || die "no previous release"
    [[ -n $(docker ps -q --filter name=^flopo-atlas-qlever-$PREV_COLOUR$) ]] || start_qlever "$PREV_COLOUR" "$PREV_STAMP"
    write_conf "$STATE/live.conf" "$PREV_STAMP" "$PREV_COLOUR"; nginx_up; check 8778
    printf 'LIVE_STAMP=%s\nLIVE_COLOUR=%s\nPREV_STAMP=%s\nPREV_COLOUR=%s\n' "$PREV_STAMP" "$PREV_COLOUR" "$LIVE_STAMP" "$LIVE_COLOUR" > "$STATE/live.env"
    echo "live: $PREV_STAMP";;
  feedback) feedback_up;;
  vision) "$ROOT/vision/up.sh" "$ROOT/vision";;
  status)
    echo "live: ${LIVE_STAMP:-none} (${LIVE_COLOUR:-}), previous: ${PREV_STAMP:-none}"
    docker ps --format '{{.Names}}\t{{.Status}}' | grep flopo || true
    df -h "$ROOT/" | tail -1;;
  prune)
    K=${2:-1}
    ls -1 "$REL" | grep -E '^[0-9]{8}-[0-9]{4}$' | sort -r | tail -n +$((K + 1)) | while read -r s; do
      [[ $s == "$LIVE_STAMP" || $s == "$PREV_STAMP" ]] && continue
      echo "removing $s"; rm -rf "${REL:?}/$s"
    done;;
  *) die "unknown command $1";;
esac
