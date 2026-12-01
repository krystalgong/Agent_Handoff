#!/bin/bash
#SBATCH --job-name=handoff-llm
#SBATCH --account=cmsc848n-class
#SBATCH --partition=gpu-h100
#SBATCH --gres=gpu:h100:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --time=04:00:00
#SBATCH --output=/scratch/zt1/project/cmsc848n/user/%u/handoff-v2/logs/%x-%j.out
#
# Generic Stage-2 job: serve the models in MODELS (space-separated keys from configs/models.yaml, GPUs assigned in
# order; request enough GPUs with --gres) and run CMD (a ./run.sh command line) in the repo. Resumable: every
# pipeline step skips outputs that already exist, so resubmitting the same command continues it.
#   sbatch --export=ALL,MODELS=gpt-oss-120b,CMD="fact_survival --judge gpt-oss-120b" hpc/llm.sbatch
#   sbatch --export=ALL,MODELS=gpt-oss-120b,CMD="ablate_facts --editor gpt-oss-120b --sample u_candidates" hpc/llm.sbatch
#   sbatch --export=ALL,MODELS=gpt-oss-20b,CMD="write_handoffs --writer gpt-oss-20b --crosswrite" hpc/llm.sbatch
#   sbatch --gres=gpu:h100:2 --export=ALL,MODELS="qwen3.6-27b gpt-oss-120b",CMD="resume --b-model qwen3.6-27b \
#          --sample validity --conditions full --repeats 3 --grace" hpc/llm.sbatch
# Billing: 1xH100 ~ 144 SU/h, 2xH100 ~ 288 SU/h, 3xH100 ~ 432 SU/h.
set -euo pipefail
: "${MODELS:?set MODELS}"; : "${CMD:?set CMD}"
# BASE = your own work dir (repo, logs). ASSETS = where model weights and the vLLM env already are; point it at a
# teammate's setup instead of downloading a second copy (class rule: no duplicate model copies), e.g.
#   --export=ALL,ASSETS=/scratch/zt1/project/cmsc848n/user/rtomal/handoff-v2,...
BASE=${BASE:-/scratch/zt1/project/cmsc848n/user/$USER/handoff-v2}
ASSETS=${ASSETS:-${SHARED_BASE:-$BASE}}   # SHARED_BASE = the name used in Raas's gen.sbatch
REPO=$BASE/repo
export HF_HOME=$ASSETS/hf_cache UV_CACHE_DIR=$BASE/uv_cache PATH=$HOME/.local/bin:$PATH
export VLLM_ENABLE_V1_MULTIPROCESSING=0
mkdir -p $BASE/logs

# ---- stage the vLLM env + its Python onto node-local NVMe ----------------------------------
# Importing vLLM/torch (60k small files) from BeeGFS took >15 min on 2026-11-21; one sequential
# tar read + local imports takes ~1 min. Tarballs are built once by setup_zaratan.sh.
NODE=/tmp/$USER/job-$SLURM_JOB_ID; mkdir -p $NODE/env   # per job: two of our jobs can share a node (24195749 collided)
if [ ! -x $NODE/env/vllm-env/bin/python ]; then
  t0=$SECONDS
  tar xf $ASSETS/uvpython.tar -C $NODE/env && tar xf $ASSETS/vllm-env.tar -C $NODE/env
  PYBIN=$(ls -d $NODE/env/python/cpython-3.12.*-gnu | head -1)/bin/python3.12
  ln -sfn $PYBIN $NODE/env/vllm-env/bin/python
  sed -i "s|^home = .*|home = $(dirname $PYBIN)|" $NODE/env/vllm-env/pyvenv.cfg
  echo "staged vLLM env in $((SECONDS - t0))s"
fi
VPY=$NODE/env/vllm-env/bin/python
export VLLM_CACHE_ROOT=$NODE/vllm-cache TRITON_CACHE_DIR=$NODE/triton-cache XDG_CACHE_HOME=$NODE/cache
export PATH=$NODE/env/vllm-env/bin:$PATH   # ninja etc. for any JIT build
export VLLM_USE_FLASHINFER_SAMPLER=0       # flashinfer's sampler JIT-builds with ninja/nvcc on first use (job 24193312 died on it)
export VLLM_USE_DEEP_GEMM=0 VLLM_MOE_USE_DEEP_GEMM=0  # DeepGEMM FP8 kernels JIT-compile with nvcc (122B job 24195775 died)
# compute nodes have NO internet: everything must be local
export TIKTOKEN_ENCODINGS_BASE=$ASSETS/tiktoken        # gpt-oss harmony vocab (job 24193818 died fetching it)
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 LITELLM_LOCAL_MODEL_COST_MAP=True

field() { $VPY - "$1" "$2" <<PY
import sys, yaml
m = yaml.safe_load(open("${MODELS_YAML:-$REPO/configs/models.yaml}"))["models"][sys.argv[1]]
print(m.get(sys.argv[2], ""))
PY
}

serve() {  # serve <model-key> <first-gpu>
  local key=$1 g0=$2 repo flags port n src local_dir gpus log pid
  repo=$(field $key hf_repo); flags=$(field $key vllm_flags); port=$(field $key port); n=$(field $key gpus)
  gpus=$(seq -s, $g0 $((g0 + n - 1)))
  src=$(ls -d $HF_HOME/hub/models--${repo//\//--}/snapshots/*/ | head -1)
  local_dir=$NODE/weights/$key
  mkdir -p $local_dir
  for f in "$src"*; do   # skip gpt-oss's duplicate original/ and metal/ checkpoints (~120 GB)
    case "$(basename "$f")" in original|metal) ;; *) cp -rL "$f" $local_dir/ ;; esac
  done
  echo "staged $key ($(du -sh $local_dir | cut -f1)) on GPUs $gpus"
  log=$BASE/logs/vllm-$key-$SLURM_JOB_ID.log
  # optional per-model package overlay (e.g. GLM-4.7-Flash needs transformers 5; the shared env has 4.57)
  local ov pp=""
  ov=$(field $key overlay)
  if [ -n "$ov" ]; then
    mkdir -p $NODE/overlays && ls -d $NODE/overlays/*-$ov >/dev/null 2>&1 || tar xf $ASSETS/overlays/$ov.tar -C $NODE/overlays
    pp=$(ls -d $NODE/overlays/*-$ov | head -1); echo "$key uses overlay $ov ($pp)"   # tar holds <builder>-<ov>/
  fi
  if curl -s -m 3 localhost:$port/v1/models >/dev/null 2>&1; then
    echo "port $port already serves something else on $(hostname): refusing to share it"; exit 1; fi
  PYTHONPATH=$pp CUDA_VISIBLE_DEVICES=$gpus $VPY -m vllm.entrypoints.openai.api_server \
      --model $local_dir --served-model-name $repo --port $port --tensor-parallel-size $n \
      --gpu-memory-utilization 0.90 $flags > $log 2>&1 &
  pid=$!
  for i in $(seq 1 180); do   # up to 45 min (first start compiles kernels)
    if curl -s localhost:$port/v1/models | grep -q "$repo"; then
      sleep 5   # the answering server must be OUR process (job 24250703: ours died on "address in use" while
                # another job's GLM answered on the same port)
      kill -0 $pid 2>/dev/null && grep -q "Application startup complete" $log || {
        echo "vLLM $key: port $port answered but our server is not running"; tail -20 $log; exit 1; }
      echo "$key up on :$port after $((i*15))s (pid $pid)"; NEXT_GPU=$((g0 + n)); return 0
    fi
    kill -0 $pid 2>/dev/null || { echo "vLLM $key died"; tail -40 $log; exit 1; }
    sleep 15
  done
  echo "vLLM $key never became healthy"; tail -40 $log; exit 1
}
# fail in seconds, not after loading models, if the code on scratch does not know an option (job 24249510)
if [ "${CMD%% *}" = "resume" ]; then (cd $REPO && ./run.sh $CMD --check-args) || { echo "bad CMD for this code version"; exit 2; }; fi
trap 'pkill -P $$ || true; rm -rf $NODE' EXIT
nvidia-smi --query-gpu=index,name,memory.total --format=csv
# job-local model registry: every served model gets a FREE port on this node (fixed ports collide when two jobs
# share a node; job 24250703). Everything in this job (serve, ./run.sh) reads it through MODELS_YAML.
export MODELS_YAML=$NODE/models.yaml
$VPY - "$REPO/configs/models.yaml" "$MODELS_YAML" $MODELS <<'PY'
import random, socket, sys, yaml
src, dst, keys = sys.argv[1], sys.argv[2], sys.argv[3:]
cfg = yaml.safe_load(open(src))
used = set()
def free():
    while True:
        p = random.randint(20000, 60000)
        if p in used:
            continue
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", p)); used.add(p); return p
            except OSError:
                pass
for k in keys:
    m = cfg["models"][k]; old = m["port"]; p = free()
    m["port"] = p
    m.setdefault("args", {})["api_base"] = f"http://localhost:{p}/v1"
    print(f"port {k}: {p} (config default {old})")
yaml.safe_dump(cfg, open(dst, "w"), sort_keys=False)
PY
NEXT_GPU=0
for m in $MODELS; do serve $m $NEXT_GPU; done
cd $REPO
./run.sh $CMD
echo LLM-JOB-COMPLETE
