#!/bin/bash
# Driver on ws for tools/second_transcription.py: keeps one GLM-5.3-Flash job (4 H200, ORIX
# freecycle, preemptible, at most a day) alive, tunnels to it and transcribes until every finished
# flora has a GLM answer. A preempted job is requeued by Slurm under the same id; a job that ended
# (time limit, idle) is replaced by a new one. Run in the background from the repository root:
#   setsid nohup tools/orix/glm_second_run.sh > local-corpora/run-logs/glm-second.log 2>&1 &
# Stop: touch ~/tmp/glm-second.stop (the job then idles out after IDLE_MIN minutes).
set -uo pipefail
cd "$(git rev-parse --show-toplevel)" || exit 9
export PATH=$HOME/.cache/flopo-venv/bin:$PATH PYTHONPATH=.
# A thinking cap of 3,000 tokens: 2.4 times fewer tokens than 8,000, trial quality 60 % vs 62 % (4 Dec 2026)
export FLOPO_LLM_EXTRA_BODY='{"thinking_token_budget": 3000, "max_tokens": 12000}'
RDIR=/mnt/data/u/hohndor/flopo-glm PORT=8402 JOBF=$HOME/tmp/glm-second.job STOP=$HOME/tmp/glm-second.stop
say() { echo "== $(date '+%m-%d %H:%M') $*"; }
while [ ! -e "$STOP" ]; do
  J=$(cat "$JOBF" 2>/dev/null)
  state=$([ -n "$J" ] && ssh -o BatchMode=yes -o ConnectTimeout=20 orix "squeue -h -j $J -o %T" 2>/dev/null)
  if [ -z "$state" ]; then
    J=$(ssh -o BatchMode=yes orix "cd $RDIR && IDLE_MIN=20 sbatch --parsable --export=ALL --partition=freecycle-h200 \
          --qos=freecycle --gres=gpu:nvidia_h200:4 --requeue glm_flopo.sbatch") || { say "submit failed"; sleep 600; continue; }
    echo "$J" > "$JOBF"; say "submitted job $J"
  fi
  tools/orix/attach_and_run.sh "$RDIR" "$J" "$PORT" -- \
    python -m tools.second_transcription run --base-url "http://127.0.0.1:$PORT/v1" --key-file "$HOME/tmp/orix-$J.key" --workers 128
  rc=$?
  say "pass exit $rc; $(python -m tools.second_transcription status | tail -1)"
  [ $rc -eq 0 ] && { say "all floras transcribed"; touch "$STOP"; break; }
  sleep 120
done
