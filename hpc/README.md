# Zaratan (UMD HPC) workflow

The cluster requires password + Duo, so key-only automation cannot log in. Log in once per session
from this workstation and the SSH ControlMaster (`~/.ssh/config`, host `zaratan`, `ControlPersist 8h`)
keeps that connection open for every later `ssh`, `rsync` or `sbatch`:

```bash
ssh zaratan            # in the Claude prompt type:  ! ssh zaratan   (then exit; the socket stays open)
```

## Accounts
The Oct-2026 jobs used `--account=cmsc848n-class`. The Feb-2026 welcome email grants access under PI
**Franz Klein**. Check which allocations you have and their balances:
```bash
ssh zaratan 'sacctmgr -nP show assoc user=$USER format=account; sbalance 2>/dev/null'
```
Change `#SBATCH --account` in `gen.sbatch` if the class account has expired.

## One-time setup
```bash
# from the workstation: push code (not data) to scratch
rsync -az --exclude /data --exclude '.venv' --exclude 'external/tau2-bench/data/simulations' \
  ./ zaratan:/scratch/zt1/project/cmsc848n/user/rtomal/handoff-v2/repo/
ssh zaratan 'bash /scratch/zt1/project/cmsc848n/user/rtomal/handoff-v2/repo/hpc/setup_zaratan.sh'
# no API keys needed: agent, user simulator and judges are all open-weight models served by vLLM
```

## Generate
```bash
# smoke: 5 tasks, 1 trial  (agent on GPU0, user-sim/judge gpt-oss-120b on GPU1)
sbatch --export=ALL,AGENT=qwen3.6-27b,DOMAIN=airline,EXTRA="--num-tasks 5 --num-trials 1" hpc/gen.sbatch
# full roster
for d in airline retail telecom; do for a in qwen3.6-27b gpt-oss-20b; do
  sbatch --export=ALL,AGENT=$a,DOMAIN=$d hpc/gen.sbatch; done
  sbatch --gres=gpu:h100:3 --export=ALL,AGENT=qwen3.5-122b-a10b,DOMAIN=$d hpc/gen.sbatch; done
```
`--auto-resume` is on, so resubmitting a timed-out job continues the same run.

## Tool-calling gate
Every job first runs `handoff/probe_tools.py` against the served agent with the real domain tools.
It exits with code 2 and generates nothing if tool-selection accuracy is below `MIN_TOOL_ACC`
(default 0.8), if any tool call leaks as plain text, or if any request errors.
Results go to `data/probes/<model>.json`.

## Pull results back
```bash
rsync -az zaratan:/scratch/zt1/project/cmsc848n/user/rtomal/handoff-v2/repo/data/ ./data/
./run.sh verify          # re-verify locally after merging
```

## Fallback if vLLM hangs at startup
In October the H100 nodes left vLLM's engine-core subprocess as a zombie. `gen.sbatch` sets
`VLLM_ENABLE_V1_MULTIPROCESSING=0` to keep the engine in-process. If it still hangs, check
`logs/vllm-*.log` and try `--enforce-eager`, or pin an older vLLM in `vllm-env`.
