#!/bin/bash
# vLLM serving GLM-5.3-Flash (MIT; 320B mixture of experts, 18B active, FP8, 328 GB) on four H200
# of one ORIX node, as a second transcription model in tools/extraction_model_trial.py. Text only;
# the vLLM environment is the one of deepseek_flopo.sbatch (vLLM 0.32 has Glm5Next).
#   sbatch --partition=pi-hohndor --qos=pi-hohndor --gres=gpu:nvidia_h200:4 glm_flopo.sbatch
# The server listens on the node's network with a per-job random key (state/<job>.key, .endpoint);
# reach it from ws through an SSH tunnel via the login node. ORIX cancels jobs that keep a GPU
# below 75 % utilisation: the utilisation of every GPU is logged every 30 s to logs/gpu-<job>.csv,
# and the job ends when no request has been served for IDLE_MIN minutes (default 10).
#SBATCH --job-name=flopo-glm
#SBATCH --time=1-00:00:00
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=28
#SBATCH --mem=400G
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -uo pipefail
cd /mnt/data/u/hohndor/flopo-glm
export PATH=$HOME/.pixi/bin:$PATH HF_HOME=/mnt/data/u/hohndor/hf HF_HUB_OFFLINE=1
# TensorRT-LLM compiles kernels into ~/.tensorrt_llm; on the NFS home the renames fail (job 424406).
export RATTLER_CACHE_DIR=$HOME/.cache/rattler HOME=/mnt/data/u/hohndor/flopo-glm/home-$SLURM_JOB_ID
mkdir -p "$HOME"
export VLLM_ENGINE_READY_TIMEOUT_S=3600 VLLM_USE_RUST_FRONTEND=${VLLM_USE_RUST_FRONTEND:-1}
PORT=$((8400 + RANDOM % 100))
umask 077; mkdir -p state logs
KEYF=state/$SLURM_JOB_ID.key EPF=state/$SLURM_JOB_ID.endpoint
python3 -c "import secrets; print(secrets.token_hex(24))" > "$KEYF"
echo "[$(date -Is)] node=$(hostname) job=$SLURM_JOB_ID port=$PORT"
nvidia-smi --query-gpu=index,name,memory.total --format=csv
# Triton compiles the MXFP4 expert kernel when the engine starts and needs the driver library; on
# ORIX it is not in the linker cache. Checked here, before 15 minutes of loading.
CUDA_LIB=$(find /usr/lib /usr/lib64 /usr/local /run /opt /lib -name 'libcuda.so.1' 2>/dev/null | head -1)
[ -n "$CUDA_LIB" ] && export TRITON_LIBCUDA_PATH=$(dirname "$CUDA_LIB")
# flashinfer's FP8 block-scale GEMM compiles kernels with nvcc, which the env lacks: use vLLM's own kernel
export VLLM_BLOCKSCALE_FP8_GEMM_FLASHINFER=0
pixi run --manifest-path /mnt/data/u/hohndor/deepseek-serve/pixi.toml python -c "
from triton.backends.nvidia.driver import libcuda_dirs; print('libcuda in', libcuda_dirs())" || { echo "no libcuda.so.1 for Triton"; exit 1; }
nvidia-smi --query-gpu=timestamp,index,utilization.gpu,memory.used --format=csv,noheader -l 30 \
  > "logs/gpu-$SLURM_JOB_ID.csv" 2>&1 &
SMI=$!

VLLM_API_KEY="$(cat "$KEYF")" pixi run --manifest-path /mnt/data/u/hohndor/deepseek-serve/pixi.toml \
  vllm serve zai-org/GLM-5.3-Flash --served-model-name glm-5.3-flash \
  --host 0.0.0.0 --port "$PORT" --tensor-parallel-size 4 --reasoning-parser glm45 \
  --language-model-only --max-model-len ${MAX_MODEL_LEN:-65536} --max-num-seqs ${MAX_NUM_SEQS:-128} \
  > "logs/vllm-$SLURM_JOB_ID.log" 2>&1 &
VPID=$!
cleanup() { kill "$VPID" "$SMI" 2>/dev/null; rm -f "$KEYF" "$EPF"; echo "[$(date -Is)] stopped"; }
trap 'cleanup; exit 0' TERM INT HUP
trap 'cleanup' EXIT

for i in $(seq 1 360); do   # loading 328 GB takes a while
  curl -sf "http://127.0.0.1:$PORT/health" >/dev/null && break
  kill -0 "$VPID" 2>/dev/null || break
  sleep 10
done
if ! curl -sf "http://127.0.0.1:$PORT/health" >/dev/null; then
  echo "vllm did not start"; tail -80 "logs/vllm-$SLURM_JOB_ID.log"; exit 1
fi
echo "$(hostname) $PORT" > "$EPF"
echo "[$(date -Is)] vllm up"

served() { curl -sf "http://127.0.0.1:$PORT/metrics" | awk '/^vllm:request_success_total/ {s+=$NF} END {printf "%d", s}'; }
last=$(served); idle=0
while kill -0 "$VPID" 2>/dev/null; do
  sleep 60
  now=$(served)
  if [[ $now == "$last" ]]; then idle=$((idle + 1)); else idle=0; last=$now; fi
  if (( idle >= ${IDLE_MIN:-10} )); then echo "[$(date -Is)] no request for ${IDLE_MIN:-10} min; releasing the GPUs"; break; fi
done
echo "[$(date -Is)] served $(served) requests"
