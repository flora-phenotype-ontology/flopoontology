#!/bin/bash
# Publish an atlas release from ws on its VM (cbrc-flopo, 10.254.146.154), which phenomebrowser.net/flopo/ proxies.
#
#   tools/deploy_atlas_vm.sh [STAMP]          copy release STAMP (default: the release live on ws) and switch to it
#   tools/deploy_atlas_vm.sh --web-only       copy only web/ of the VM's live release again (text and page fixes)
#   tools/deploy_atlas_vm.sh --vision         copy the image service of /vision/ and (re)start it, with nginx's routes
#   tools/deploy_atlas_vm.sh --feedback       copy the votes database and settings once (moving the service from ws)
#   tools/deploy_atlas_vm.sh --status | --rollback | --prune N
#
# The release is built and checked on ws first (tools/deploy_atlas.sh: data, index, downloads, all checks; see
# docs/atlas-deploy.md). This script copies web/, downloads/, index/ and release.json; unchanged files are hard links
# to the VM's live release (rsync --link-dest), so a release that changes only the website costs little space.
# On the VM, deploy/atlas/vm/atlas-vm.sh starts QLever on the new index, checks the staging server and switches.
set -euo pipefail
REPO=$(cd "$(dirname "$0")/.." && pwd)
RELEASES=$REPO/local-corpora/saudi-flora/releases
VM=${ATLAS_VM:-a-hohndor@10.254.146.154}
PUBLIC_URL=${PUBLIC_URL-https://flopo.phenomebrowser.net/}
SSH=(ssh -o BatchMode=yes "$VM")
die() { echo "deploy_atlas_vm: $*" >&2; exit 1; }
vm() { "${SSH[@]}" "$@" 2> >(grep -v arcfour >&2); }

push_conf() {
  vm 'mkdir -p /srv/flopo/conf /srv/flopo/bin /srv/flopo/feedback /srv/flopo/releases/state'
  rsync -a "$REPO/deploy/atlas/nginx/atlas.conf" "$REPO/deploy/atlas/nginx/atlas-common.inc" "$VM:/srv/flopo/conf/"
  rsync -a "$REPO/deploy/atlas/vm/atlas-vm.sh" "$VM:/srv/flopo/bin/"
  rsync -a "$REPO/flopo2/saudi/feedback.py" "$VM:/srv/flopo/feedback/"
  vm 'mkdir -p /srv/flopo/vision'
  rsync -a --exclude cache "$REPO/deploy/atlas/vision/" "$VM:/srv/flopo/vision/"
}

public_check() {
  [[ -n $PUBLIC_URL ]] || return 0
  local want=$1 got
  got=$(curl -s -A research-client/1.0 -D - -o /dev/null "${PUBLIC_URL}release.json" | tr -d '\r' | awk -F': ' 'tolower($1)=="x-atlas-release"{print $2}')
  [[ $got == "$want" ]] && echo "public: $PUBLIC_URL serves $want" || echo "public: $PUBLIC_URL serves '${got:-?}', expected $want (frontends still proxy elsewhere?)" >&2
}

case ${1:-} in
  --status) vm /srv/flopo/bin/atlas-vm.sh status; exit;;
  --rollback) vm /srv/flopo/bin/atlas-vm.sh rollback; exit;;
  --prune) vm /srv/flopo/bin/atlas-vm.sh prune "${2:-1}"; exit;;
  --vision)
    push_conf
    vm '/srv/flopo/vision/up.sh /srv/flopo/vision && docker exec flopo-atlas-nginx nginx -t && docker exec flopo-atlas-nginx nginx -s reload'
    exit 0 ;;
  --feedback)
    push_conf
    F=$REPO/local-corpora/saudi-flora/feedback
    # since the move (2026-12-16) the VM's database is the one in use: never overwrite it with ws's older copy
    if vm 'test -s /srv/flopo/feedback/feedback.sqlite' && [[ ${FORCE:-} != 1 ]]; then
      die "the VM already has the votes database; FORCE=1 overwrites it with ws's copy (votes cast since the move are lost)"
    fi
    python3 -c 'import sqlite3, sys; a = sqlite3.connect(sys.argv[1]); b = sqlite3.connect(sys.argv[2]); a.backup(b); b.close()' \
      "$F/feedback.sqlite" "$HOME/tmp/feedback-for-vm.sqlite"
    rsync -a "$F/feedback.env" "$VM:/srv/flopo/feedback/feedback.env"
    rsync -a "$HOME/tmp/feedback-for-vm.sqlite" "$VM:/srv/flopo/feedback/feedback.sqlite"
    rm -f "$HOME/tmp/feedback-for-vm.sqlite"
    vm 'chmod 600 /srv/flopo/feedback/feedback.env; /srv/flopo/bin/atlas-vm.sh feedback'
    echo "feedback service running on the VM"; exit;;
  --web-only)
    push_conf
    S=$(vm 'source /srv/flopo/releases/state/live.env; echo $LIVE_STAMP')
    [[ -n $S && -d $RELEASES/$S/web ]] || die "VM live release '$S' is not on ws"
    rsync -a --delete "$RELEASES/$S/web/" "$VM:/srv/flopo/releases/$S/web/"
    vm "/srv/flopo/bin/atlas-vm.sh activate $S"
    public_check "$S"; exit;;
esac

S=${1:-$(sed -n 's/^LIVE_STAMP=//p' "$RELEASES/state/live.env")}
R=$RELEASES/$S
[[ -d $R/web && -d $R/downloads && -e $R/index ]] || die "release $S is incomplete on ws"
push_conf
LIVE=$(vm 'source /srv/flopo/releases/state/live.env 2>/dev/null; echo ${LIVE_STAMP:-}')
LINK=(); [[ -n $LIVE && $LIVE != "$S" ]] && LINK=(--link-dest="/srv/flopo/releases/$LIVE")
vm "mkdir -p /srv/flopo/releases/$S"
echo "copying $S to the VM${LIVE:+ (hard links to $LIVE)}"
# index: the release may point at the index of its base release (a website-only release); copy the files
rsync -a --copy-links ${LIVE:+--link-dest="/srv/flopo/releases/$LIVE/index"} "$R/index/" "$VM:/srv/flopo/releases/$S/index/"
rsync -a --delete "${LINK[@]}" "$R/web" "$R/downloads" "$R/release.json" "$VM:/srv/flopo/releases/$S/"
vm "/srv/flopo/bin/atlas-vm.sh activate $S"
public_check "$S"
