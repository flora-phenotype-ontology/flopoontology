#!/bin/bash
# Wait for a vLLM job on ORIX to come up, open an SSH tunnel to it, then run a command on ws.
# The job writes state/<job>.endpoint ("node port") and state/<job>.key in its folder; the key is
# copied to ~/tmp/orix-<job>.key (mode 600) and the server is at http://127.0.0.1:<local port>/v1.
#   tools/orix/attach_and_run.sh /mnt/data/u/hohndor/flopo-qwen 424399 8401 -- python -m ... --key-file ~/tmp/orix-424399.key
# Exits 2 when the job ends before it is up. The tunnel is closed when the command ends.
set -uo pipefail
RDIR=$1 JOB=$2 PORT=$3; shift 3; [ "${1:-}" = "--" ] && shift
KEY=$HOME/tmp/orix-$JOB.key SOCK=$HOME/tmp/orix-$JOB.sock
say() { echo "== $(date '+%m-%d %H:%M') [attach $JOB] $*"; }
for _ in $(seq 1 1440); do
  ep=$(ssh -o BatchMode=yes -o ConnectTimeout=20 orix "cat $RDIR/state/$JOB.endpoint 2>/dev/null; squeue -h -j $JOB -o %T 2>/dev/null")
  node=$(echo "$ep" | awk 'NF==2{print $1; exit}'); rport=$(echo "$ep" | awk 'NF==2{print $2; exit}')
  [ -n "$node" ] && break
  echo "$ep" | grep -q -E "RUNNING|PENDING|CONFIGURING" || { say "job is gone before its server came up"; exit 2; }
  sleep 60
done
[ -n "${node:-}" ] || { say "gave up waiting"; exit 2; }
ip=$(ssh -o BatchMode=yes orix "getent hosts $node" | awk '{print $1; exit}')
umask 077; ssh -o BatchMode=yes orix "cat $RDIR/state/$JOB.key" > "$KEY"
ssh -o BatchMode=yes -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -o ServerAliveCountMax=3 \
  -M -S "$SOCK" -f -N -L "127.0.0.1:$PORT:${ip:-$node}:$rport" orix || { say "tunnel failed"; exit 3; }
trap 'ssh -S "$SOCK" -O exit orix 2>/dev/null' EXIT
for _ in $(seq 1 30); do
  curl -sf -m 10 -H "Authorization: Bearer $(cat "$KEY")" "http://127.0.0.1:$PORT/v1/models" >/dev/null && break
  sleep 10
done
say "up on $node:$rport, local port $PORT; running: $*"
"$@"; rc=$?
say "command exit $rc"
exit $rc
