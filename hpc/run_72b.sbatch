#!/usr/bin/env bash
#SBATCH --job-name=airline72b
#SBATCH --account=cmsc848n-class
#SBATCH --partition=gpu
#SBATCH --gpus=h100:1
#SBATCH --cpus-per-task=16
#SBATCH --mem=120G
#SBATCH --tmp=100G
#SBATCH --time=12:00:00
#SBATCH --output=logs/airline72b-%j.out
# Submit from project root after creating logs/. Adjust allocation directives
# to match `sacctmgr show assoc user=$USER` / your cluster entitlement.
set -euo pipefail
PROJECT_DIR=${SLURM_SUBMIT_DIR:?Submit this job from the project root}
CLUSTER_BASE=${CLUSTER_BASE:-/scratch/zt1/project/cmsc848n/user/$USER/handoff_72b}
export HF_HOME=${HF_HOME:-$CLUSTER_BASE/hf_cache}
export UV_CACHE_DIR=${UV_CACHE_DIR:-$CLUSTER_BASE/uv_cache}
export OPENAI_API_KEY=cluster-local
export TAU_API_BASE=http://127.0.0.1:8137/v1
export PYTHONPATH="$PROJECT_DIR:$PROJECT_DIR/tau2-bench/src"
export LITELLM_LOCAL_MODEL_COST_MAP=True
export LOGURU_LEVEL=ERROR
export VLLM_USE_V1=0
export PYTHONUNBUFFERED=1
export VLLM_LOGGING_LEVEL=DEBUG
MODEL=Qwen/Qwen2.5-72B-Instruct-AWQ
cd "$PROJECT_DIR"
mkdir -p logs
LOCAL_BASE=${SLURM_TMPDIR:-/tmp/$USER-airline-$SLURM_JOB_ID}
export PYTHONPYCACHEPREFIX="$LOCAL_BASE/pycache"
if [[ ! -f "$CLUSTER_BASE/runtime/manifest.json" ]]; then
 echo 'Missing runtime archives. Run on the login node:'
 echo "  $CLUSTER_BASE/vllm-env/bin/python hpc/runtime.py pack --base $CLUSTER_BASE"
 exit 1
fi
"$CLUSTER_BASE/vllm-env/bin/python" -u hpc/runtime.py stage --base "$CLUSTER_BASE" --target "$LOCAL_BASE/runtime"
SERVE_PYTHON="$LOCAL_BASE/runtime/serving/bin/python"
HARNESS_PYTHON="$LOCAL_BASE/runtime/harness/bin/python"
"$SERVE_PYTHON" -u hpc/runtime.py probe --target "$LOCAL_BASE/runtime"
SNAPSHOT=$("$SERVE_PYTHON" - <<'PY'
from huggingface_hub import snapshot_download
print(snapshot_download('Qwen/Qwen2.5-72B-Instruct-AWQ', local_files_only=True))
PY
)
LOCAL_MODEL=$LOCAL_BASE/qwen72b
echo "Staging model weights to $LOCAL_MODEL ..."
mkdir -p "$LOCAL_MODEL"
cp -rL "$SNAPSHOT"/. "$LOCAL_MODEL"/
mkdir -p outputs/airline_72b/research
export SNAPSHOT
"$HARNESS_PYTHON" - <<'PY'
import json,os,platform,subprocess,sys
from pathlib import Path
meta={'slurm_job_id':os.environ['SLURM_JOB_ID'],'snapshot':os.environ['SNAPSHOT'],
      'model_revision':Path(os.environ['SNAPSHOT']).name,'host':platform.node(),
      'gpu':subprocess.check_output(['nvidia-smi','--query-gpu=name,memory.total','--format=csv,noheader'],text=True)}
meta['runtime_manifest']=json.loads((Path(sys.prefix).parent/'runtime_manifest.json').read_text())
Path('outputs/airline_72b/research/cluster_environment.json').write_text(json.dumps(meta,indent=2)+'\n')
PY
"$SERVE_PYTHON" -u -X faulthandler -m vllm.entrypoints.openai.api_server \
 --host 127.0.0.1 --port 8137 --model "$LOCAL_MODEL" --served-model-name "$MODEL" \
 --quantization awq_marlin --max-model-len 16384 --gpu-memory-utilization 0.92 \
 --enable-auto-tool-choice --tool-call-parser hermes --api-key "$OPENAI_API_KEY" \
 > "logs/vllm-$SLURM_JOB_ID.log" 2>&1 &
SERVER_PID=$!
trap 'kill "$SERVER_PID" 2>/dev/null || true' EXIT
READY=false
for ((i=0; i<120; i++)); do
 if curl -fsS --max-time 5 -H "Authorization: Bearer $OPENAI_API_KEY" "$TAU_API_BASE/models" > /dev/null 2>&1; then READY=true; break; fi
 if ! kill -0 "$SERVER_PID" 2>/dev/null; then tail -40 "logs/vllm-$SLURM_JOB_ID.log"; exit 1; fi
 if (( i % 4 == 0 )); then echo "Waiting for 72B server; see logs/vllm-$SLURM_JOB_ID.log"; fi
 sleep 15
done
[[ $READY == true ]] || { echo 'Server startup timed out'; exit 1; }
PYTHON="$HARNESS_PYTHON"
"$PYTHON" -m flight_data.cluster_study --preflight
# Finish all full baselines first. An interrupted job resumes saved results.
"$PYTHON" -m flight_data.cluster_study --regenerate-intake --baseline-only
# All eligible single-item ablations. Set MAX_ABLATIONS for an explicit smoke
# budget; unset means all eligible items, not an outcome-selected subset.
if [[ -n ${MAX_ABLATIONS:-} ]]; then
 "$PYTHON" -m flight_data.cluster_study --regenerate-intake --max-ablations "$MAX_ABLATIONS"
else
 "$PYTHON" -m flight_data.cluster_study --regenerate-intake
fi
"$PYTHON" -m flight_data.verify_cluster_study
echo '72B full-handoff and ablation run finished.'
