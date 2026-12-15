#!/usr/bin/env bash
# RTL-to-GDS of the core with both options on (SKIP_CLEAN = 1, CLK_GATE = 1 with the sky130 clock-gating cell), LibreLane,
# inside WSL from the mirror:  flow/librelane/run_opt.sh <tag> [extra librelane args]   (config_opt.json = config.json + two keys)
# Logs to build/librelane_<tag>.log; run dir is flow/librelane/triad_bisr_top/runs/<tag>.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../../tools/env.sh"
tag="${1:-p12_c1}"; shift || true
design="$TRIAD_ROOT/flow/librelane/triad_bisr_top"
mkdir -p "$TRIAD_BUILD"
"$LIBRELANE_VENV/bin/librelane" \
    --docker-no-tty --dockerized \
    --pdk-root "$LIBRELANE_PDK_ROOT" \
    --run-tag "$tag" "$@" "$design/config_opt.json" \
    > "$TRIAD_BUILD/librelane_$tag.log" 2>&1 || true
grep -E "^\[(ERROR|SUCCESS)|errors|violations|metrics" "$TRIAD_BUILD/librelane_$tag.log" | tail -20
run="$design/runs/$tag"
[ -f "$run/final/metrics.json" ] && python3 - "$run/final/metrics.json" <<'PY'
import json, sys
m = json.load(open(sys.argv[1]))
for k in sorted(m):
    print(f"{k:42s} {m[k]}")
PY
