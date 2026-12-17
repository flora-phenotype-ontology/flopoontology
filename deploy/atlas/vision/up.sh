#!/bin/bash
# (Re)build and start the vision service (traits from an uploaded image) on 127.0.0.1:8790, on ws or the VM.
#   deploy/atlas/vision/up.sh [DIR]    DIR holds Dockerfile, requirements.txt, flopovision.py, service.py, page.html
# The model weights (BioCLIP 2, FLOPOVision, FLOPOVision-Sheet; about 2 GB) are downloaded on first start into
# DIR/cache. Bounded so that it cannot starve QLever: 4 GB of memory, 4 CPUs.
set -euo pipefail
DIR=$(cd "${1:-$(dirname "$0")}" && pwd)
NAME=flopo-atlas-vision
mkdir -p "$DIR/cache"
docker build -q -t flopo-atlas-vision:latest "$DIR" >/dev/null
docker rm -f "$NAME" >/dev/null 2>&1 || true
docker run -d --name "$NAME" --restart unless-stopped --network host -u "$(id -u):$(id -g)" \
  --memory 4g --cpus 4 -e VISION_THREADS=4 -e HOME=/tmp -v "$DIR/cache:/cache" flopo-atlas-vision:latest >/dev/null
for _ in $(seq 300); do
  curl -sf http://127.0.0.1:8790/vision/api/health >/dev/null && { echo "vision service up"; exit 0; }
  sleep 2
done
docker logs --tail 30 "$NAME" >&2
echo "the vision service did not come up" >&2
exit 1
