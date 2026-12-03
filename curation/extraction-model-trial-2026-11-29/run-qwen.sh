#!/bin/bash
# Runs on ws once the ORIX Qwen job is up (tools/orix/attach_and_run.sh): moves the WFO relations
# step from unimatrix (4 requests at a time) to the ORIX server, transcribes the trial sample with
# Qwen, then runs WFO's last, deterministic step on ws.
#   $1 local port of the tunnel, $2 key file
set -uo pipefail
cd /mnt/data2/leechuck/flopoontology
export PATH=$HOME/.cache/flopo-venv/bin:$PATH PYTHONPATH=.
URL=http://127.0.0.1:$1/v1 KEY=$2 LOG=local-corpora/run-logs/wfo.log
for pid in $(pgrep -f "flopo2.ingest.pipeline wfo --steps llm --workers 4"); do kill "$pid"; done
sleep 5
python -m tools.extraction_model_trial transcribe --name qwen --model qwen3.8-27b --base-url "$URL" \
  --key-file "$KEY" --workers 24 > curation/extraction-model-trial-2026-11-29/qwen.log 2>&1 &
echo "== $(date -Is) wfo relations on ORIX Qwen, 96 workers" >> $LOG
python -m flopo2.ingest.pipeline wfo --steps llm --workers 96 --base-url "$URL" --key-file "$KEY" >> $LOG 2>&1
rc=$?
wait
echo "== $(date -Is) wfo llm steps exit $rc; deterministic steps on ws" >> $LOG
[ $rc -eq 11 ] || [ $rc -eq 0 ] && python -m flopo2.ingest.pipeline wfo --steps cpu >> $LOG 2>&1
echo "== $(date -Is) wfo cpu steps exit $?" >> $LOG
