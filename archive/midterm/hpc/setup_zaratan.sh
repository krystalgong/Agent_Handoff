#!/usr/bin/env bash
# Run on the Zaratan login node from the copied project root.
set -euo pipefail
PROJECT_DIR=$(pwd)
CLUSTER_BASE=${CLUSTER_BASE:-/scratch/zt1/project/cmsc848n/user/$USER/handoff_72b}
export HF_HOME=${HF_HOME:-$CLUSTER_BASE/hf_cache}
export UV_CACHE_DIR=${UV_CACHE_DIR:-$CLUSTER_BASE/uv_cache}
mkdir -p "$CLUSTER_BASE" "$HF_HOME"
export PATH="$HOME/.local/bin:$PATH"
if ! command -v uv >/dev/null; then
    echo 'Install uv with its official standalone installer, then rerun setup:'
    echo 'curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="$HOME/.local/bin" UV_NO_MODIFY_PATH=1 sh'
    exit 1
fi
uv venv "$CLUSTER_BASE/harness-env" --python 3.12
uv pip install --python "$CLUSTER_BASE/harness-env/bin/python" -r "$PROJECT_DIR/requirements.txt"
# Reuse the compatible serving stack recorded by the supplied cluster project.
# This is a reproducibility pin, not a claim these are the newest versions.
uv venv "$CLUSTER_BASE/vllm-env" --python 3.12
uv pip install --python "$CLUSTER_BASE/vllm-env/bin/python" --only-binary llguidance 'vllm==0.8.5.post1' 'transformers==4.51.3'
"$CLUSTER_BASE/vllm-env/bin/python" - <<'PY'
from huggingface_hub import snapshot_download
print(snapshot_download('Qwen/Qwen2.5-72B-Instruct-AWQ', max_workers=8))
PY
uv pip freeze --python "$CLUSTER_BASE/harness-env/bin/python" > "$CLUSTER_BASE/harness-freeze.txt"
uv pip freeze --python "$CLUSTER_BASE/vllm-env/bin/python" > "$CLUSTER_BASE/serving-freeze.txt"
"$CLUSTER_BASE/vllm-env/bin/python" -u "$PROJECT_DIR/hpc/runtime.py" pack --base "$CLUSTER_BASE"
echo 'Setup complete. See hpc/README.md before submitting.'
