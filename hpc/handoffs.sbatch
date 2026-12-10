#!/bin/bash
#SBATCH --job-name=handoff-notes
#SBATCH --account=cmsc848n-class
#SBATCH --partition=gpu-h100
#SBATCH --gres=gpu:h100:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --time=02:00:00
#SBATCH --output=/scratch/zt1/project/cmsc848n/user/%u/handoff-v2/logs/%x-%j.out
#
# Handoff inputs: Agent A's own model writes the `note` and `struct` handoffs for every usable cut it produced
# (handoff/write_handoffs.py). One job per writer model; GPUs = models.yaml `gpus` (122B needs 2).
#   sbatch --export=ALL,WRITER=qwen3.6-27b hpc/handoffs.sbatch
#   sbatch --gres=gpu:h100:2 --export=ALL,WRITER=qwen3.5-122b-a10b hpc/handoffs.sbatch
# Notes from an older PROMPT_VERSION are rewritten automatically; NOTES_ARGS="--force" rewrites everything.
# SMOKE=N additionally serves the user simulator (needs one more GPU) and resumes the first N main-set cuts
# of this writer under all 8 conditions with B = the writer model (handoff/resume.py):
#   sbatch --gres=gpu:h100:2 --export=ALL,WRITER=qwen3.6-27b,SMOKE=3 hpc/handoffs.sbatch
# Serving/staging code below is copied from gen.sbatch (lines after its header).
set -euo pipefail
: "${WRITER:?set WRITER}"
SMOKE=${SMOKE:-0}
USER_MODEL=${USER_MODEL:-gpt-oss-120b}
BASE=/scratch/zt1/project/cmsc848n/user/$USER/handoff-v2
REPO=$BASE/repo
export HF_HOME=$BASE/hf_cache UV_CACHE_DIR=$BASE/uv_cache PATH=$HOME/.local/bin:$PATH
export VLLM_ENABLE_V1_MULTIPROCESSING=0
mkdir -p $BASE/logs

# ---- stage the vLLM env + its Python onto node-local NVMe ----------------------------------
# Importing vLLM/torch (60k small files) from BeeGFS took >15 min on 2026-11-21; one sequential
# tar read + local imports takes ~1 min. Tarballs are built once by setup_zaratan.sh.
NODE=/tmp/$USER/job-$SLURM_JOB_ID; mkdir -p $NODE/env   # per job: two of our jobs can share a node (24195749 collided)
if [ ! -x $NODE/env/vllm-env/bin/python ]; then
  t0=$SECONDS
  tar xf $BASE/uvpython.tar -C $NODE/env && tar xf $BASE/vllm-env.tar -C $NODE/env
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
export TIKTOKEN_ENCODINGS_BASE=$BASE/tiktoken        # gpt-oss harmony vocab (job 24193818 died fetching it)
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 LITELLM_LOCAL_MODEL_COST_MAP=True

field() { $VPY - "$1" "$2" <<PY
import sys, yaml
m = yaml.safe_load(open("$REPO/configs/models.yaml"))["models"][sys.argv[1]]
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
    mkdir -p $NODE/overlays && [ -d $NODE/overlays/$USER-$ov ] || tar xf $BASE/overlays/$ov.tar -C $NODE/overlays
    pp=$NODE/overlays/$USER-$ov; echo "$key uses overlay $ov"
  fi
  PYTHONPATH=$pp CUDA_VISIBLE_DEVICES=$gpus $VPY -m vllm.entrypoints.openai.api_server \
      --model $local_dir --served-model-name $repo --port $port --tensor-parallel-size $n \
      --gpu-memory-utilization 0.90 $flags > $log 2>&1 &
  pid=$!
  for i in $(seq 1 180); do   # up to 45 min (first start compiles kernels)
    curl -s localhost:$port/v1/models | grep -q "$repo" && { echo "$key up on :$port after $((i*15))s"; NEXT_GPU=$((g0 + n)); return 0; }
    kill -0 $pid 2>/dev/null || { echo "vLLM $key died"; tail -40 $log; exit 1; }
    sleep 15
  done
  echo "vLLM $key never became healthy"; tail -40 $log; exit 1
}
trap 'pkill -P $$ || true; rm -rf $NODE' EXIT
nvidia-smi --query-gpu=index,name,memory.total --format=csv
NEXT_GPU=0
serve $WRITER 0
cd $REPO
./run.sh write_handoffs --writer $WRITER --workers 32 ${NOTES_ARGS:-}
if [ "$SMOKE" -gt 0 ]; then
  [ "$USER_MODEL" != "$WRITER" ] && serve $USER_MODEL $NEXT_GPU
  ./run.sh resume --b-model $WRITER --a-model $WRITER --set main --limit $SMOKE --conditions all --workers 16
fi
echo NOTES-COMPLETE
