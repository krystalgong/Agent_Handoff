#!/bin/bash
# Cross-model `none`, `dialogue`, `transcript` for every writer x receiver (sample `cross`, seed 311).
# Run on the Zaratan login node from the repo:   bash hpc/submit_cross_types.sh [ACCOUNT]
# Finished runs are skipped, so it is safe to re-submit after a timeout. GLM->GLM is already done.
# Estimated cost: ~2 kSU in total (gpt-oss-20b ~0.4, GLM ~0.3, Qwen3.6 ~0.6, Qwen3.5 ~0.7).
set -e
cd "$(dirname "$0")/.."
ACCOUNT=${1:-cmsc848n-class}
S=/scratch/zt1/project/cmsc848n/user/rtomal/handoff-v2
C="--sample cross --conditions none dialogue transcript --grace --stop-check --seed 311 --workers 32"

sub() {  # receiver  gpus  time
  sbatch --parsable -A "$ACCOUNT" --gres=gpu:h100:$2 --time=$3 \
    --export=ALL,SHARED_BASE=$S,MODELS="$1 gpt-oss-120b",CMD="resume --b-model $1 $C" hpc/llm.sbatch
}
echo "gpt-oss-20b       $(sub gpt-oss-20b 2 02:30:00)"
echo "glm-4.7-flash     $(sub glm-4.7-flash 2 02:30:00)"
echo "qwen3.6-27b       $(sub qwen3.6-27b 2 05:00:00)"
echo "qwen3.5-122b-a10b $(sub qwen3.5-122b-a10b 3 04:00:00)"
squeue -u "$USER" -o "%i %T %M %l %E"
