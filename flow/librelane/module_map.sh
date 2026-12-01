#!/usr/bin/env bash
# Module map of a placed LibreLane run:  bash flow/librelane/module_map.sh <triad_bisr_top|triad_multi_top|triad_life_top> <run tag>
# Output: build/export/demo/<tag>/{module_map.json,module_map.png,labels.tsv,instances.tsv}; prints the per-module totals and
# the placed standard-cell area they add up to.  See tools/demo/module_map.py for how ownership is recovered.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
source tools/env.sh
design="${1:?design}"; tag="${2:?run tag}"
odb="flow/librelane/$design/runs/$tag/final/odb/$design.odb"
[ -f "$odb" ] || { echo "no $odb"; exit 1; }
out="build/export/demo/$tag"; mkdir -p "$out"
ODB="$odb" OUT="$out/instances.tsv" openroad -no_splash -exit tools/demo/instdump.tcl </dev/null > "$out/instdump.log" 2>&1
python tools/demo/module_map.py "$out/instances.tsv" "$out" "$design / $tag"
