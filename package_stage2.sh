#!/bin/bash
# Bundle everything the Agent-B ablations need into dist/handoff_stage2_<date>.tar.gz (see docs/STAGE2_DATA.md).
#   code:  handoff/ configs/ hpc/ docs/ run.sh README.md PROGRESS.md   (tau2-bench is NOT bundled: clone v2.0 @ 768f3d8)
#   data:  manifest.csv, truncated/ (cuts), handoffs/ (8 conditions), facts/ (labels + audit sheet), probes/,
#          verification/SUMMARY.md, resume/ example runs from the Zaratan smoke test (no local Ollama runs)
# Full conversations (data/full, 440 MB) and raw tau2 output are left out; add FULL=1 to include data/full.
set -euo pipefail
cd "$(dirname "$0")"
./run.sh write_handoffs --summary > /dev/null
./run.sh resume --table > /dev/null
STAMP=$(date +%Y%m%d)
OUT=dist/handoff_stage2_$STAMP.tar.gz
mkdir -p dist
LIST=$(mktemp)
{
  printf '%s\n' handoff configs hpc docs tests run.sh README.md PROGRESS.md package_stage2.sh
  printf '%s\n' data/manifest.csv data/truncated data/handoffs data/facts data/probes data/verification/SUMMARY.md data/samples
  for d in data/ablations data/crosswrite data/annotation reports; do [ -d $d ] && echo $d; done
  find data/resume -mindepth 2 -maxdepth 2 -type d ! -name '*__to__local-*'
  [ -f data/resume/results.csv ] && echo data/resume/results.csv
  [ "${FULL:-0}" = 1 ] && echo data/full
} > "$LIST"
cat > dist/TAU2_VERSION.txt <<EOF
tau2-bench v2.0, commit 768f3d8 (unmodified). Clone into external/tau2-bench and run 'uv sync' there:
  git clone https://github.com/sierra-research/tau2-bench external/tau2-bench && git -C external/tau2-bench checkout 768f3d8
EOF
echo dist/TAU2_VERSION.txt >> "$LIST"
tar czf "$OUT" --exclude='__pycache__' --exclude='*.pyc' --exclude='data/resume/*/*__to__local-*' -T "$LIST"
rm -f "$LIST"
sha256sum "$OUT" > "$OUT.sha256"
echo "$OUT  $(du -h "$OUT" | cut -f1)"
tar tzf "$OUT" | awk -F/ '{print $1"/"$2}' | sort | uniq -c | sort -rn | head -15
