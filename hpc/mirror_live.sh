#!/bin/bash
# Mirror live generation output from Zaratan into this workstation's data/ every N seconds,
# so VS Code shows data/live/<domain>/<run>/{LIVE_STATUS.md,running/,done/} updating in place.
#   bash hpc/mirror_live.sh [interval=20] [hours=8]
R=zaratan:/scratch/zt1/project/cmsc848n/user/rtomal/handoff-v2
cd "$(dirname "$0")/.."
end=$(( $(date +%s) + ${2:-8} * 3600 ))
while [ $(date +%s) -lt $end ]; do
  rsync -az --delete $R/repo/data/live/ data/live/ 2>/dev/null
  rsync -az $R/repo/data/probes/ data/probes/ 2>/dev/null
  mkdir -p data/live/_joblogs && rsync -az --include='*.out' --exclude='*' $R/logs/ data/live/_joblogs/ 2>/dev/null
  sleep ${1:-20}
done
