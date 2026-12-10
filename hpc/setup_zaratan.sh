#!/bin/bash
# One-time setup on a Zaratan LOGIN node:   bash hpc/setup_zaratan.sh [model-key ...]
# Creates: tau2 env (via uv), a vLLM serving env, and downloads model weights to scratch.
#
# Lessons carried over from the Oct-2026 run (~/Desktop/CMSC848N_Project/agent-handoff-848n/hpc):
#  * vLLM's separate engine-core process could hang at spawn on the H100 nodes ->
#    we set VLLM_ENABLE_V1_MULTIPROCESSING=0 in the job (in-process engine) instead of pinning 0.8.5,
#    because Qwen3.6 / gpt-oss need a recent vLLM.  If it still hangs, see README.md "Running on Zaratan".
#  * llguidance has no RHEL8 wheel -> --only-binary llguidance
#  * BeeGFS stalls safetensors reads -> jobs copy weights to $SLURM_TMPDIR first
set -euo pipefail
BASE=${BASE:-/scratch/zt1/project/cmsc848n/user/$USER/handoff-v2}
REPO=$BASE/repo
export HF_HOME=$BASE/hf_cache UV_CACHE_DIR=$BASE/uv_cache
mkdir -p $BASE/logs
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH=$HOME/.local/bin:$PATH

# 1) tau2 harness env (repo must already be rsynced to $REPO, see README.md)
cd $REPO/external/tau2-bench && uv sync

# 2) vLLM serving env
cd $BASE
[ -d vllm-env ] || uv venv vllm-env --python 3.12
. vllm-env/bin/activate
uv pip install --only-binary llguidance "vllm>=0.11" huggingface_hub
python -c "import vllm; print('vllm', vllm.__version__)"

# 3) weights for the requested models (default: the core open roster)
MODELS=${@:-"qwen3.6-27b gpt-oss-20b gpt-oss-120b"}
for key in $MODELS; do
  repo=$(python - "$key" <<'PY'
import sys, yaml
print(yaml.safe_load(open("repo/configs/models.yaml"))["models"][sys.argv[1]]["hf_repo"])
PY
)
  echo "downloading $key -> $repo"
  python -c "from huggingface_hub import snapshot_download as s; print(s('$repo', max_workers=8))"
done
deactivate

# 4) gpt-oss tokenizer vocab (compute nodes are offline)
mkdir -p $BASE/tiktoken && for f in o200k_base cl100k_base; do
  curl -sSfL -o $BASE/tiktoken/$f.tiktoken https://openaipublic.blob.core.windows.net/encodings/$f.tiktoken; done

# 5) per-model overlays: GLM-4.7-Flash (glm4_moe_lite) needs transformers 5 (vLLM 0.21 allows >=5.5.1)
mkdir -p $BASE/overlays && ~/.local/bin/uv pip install --python $BASE/vllm-env/bin/python --target /tmp/$USER-tf5 --no-deps \
    transformers==5.24.0 huggingface-hub==2.4.0 tokenizers==0.23.3 && tar cf $BASE/overlays/tf5.tar -C /tmp $USER-tf5

# 6) tarballs that jobs unpack onto node-local NVMe (BeeGFS imports are very slow)
cd $BASE && tar cf vllm-env.tar vllm-env && tar cf uvpython.tar -C ~/.local/share/uv python
echo SETUP-OK
