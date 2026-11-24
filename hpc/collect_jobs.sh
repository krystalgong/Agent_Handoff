#!/bin/bash
# Pull SLURM accounting for all handoff jobs into data/verification/jobs.csv (for the report).
mkdir -p "$(dirname "$0")/../data/verification"
ssh -n zaratan "sacct -n -X -P -u rtomal -S 2026-11-21 -o JobID,JobName,State,Elapsed,ElapsedRaw,AllocTRES,Start,End" \
  | grep -E '\|(gen-|smoke-|handoff-)' > "$(dirname "$0")/../data/verification/jobs.psv"
echo "jobid|name|state|elapsed|elapsed_s|alloc_tres|start|end" | cat - "$(dirname "$0")/../data/verification/jobs.psv" \
  > "$(dirname "$0")/../data/verification/jobs.csv.tmp" && mv "$(dirname "$0")/../data/verification/jobs.csv.tmp" "$(dirname "$0")/../data/verification/jobs.psv"
wc -l "$(dirname "$0")/../data/verification/jobs.psv"
