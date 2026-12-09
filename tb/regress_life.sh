#!/usr/bin/env bash
# cocotb tests of TRIAD-L (inside WSL from the mirror, after `source tools/env.sh`):
#   bash tb/regress_life.sh
# Two independent simulations in parallel: DW=24 (real 256x32 macro model) and DW=32 (generic dual-port
# model), both PBITS=4 R=2 NBG=1.  LIFE_RTL overrides the RTL file list, LIFE_TAG the build tag,
# LIFE_TESTS a comma list of tests, LIFE_ONLY the list of configurations (dw24 dw32).
set -uo pipefail
rc_audit=0
cd "$(dirname "${BASH_SOURCE[0]}")/.."
root="$PWD"
RTL="${LIFE_RTL:-../rtl/ecc30_24.v ../rtl/ecc39_32.v ../rtl/mbist_march.v ../rtl/alloc_enum.v ../rtl/alloc_dp.v ../rtl/bisr_ctrl.v ../rtl/ecc_audit_p.v ../rtl/triad_ldp.v ../rtl/scrub_ctrl.v ../rtl/triad_mem2.v ../rtl/triad_life_top.v}"
tag="${LIFE_TAG:-life}"
run() {  # name dw
  local out="$root/build/sim/${tag}_$1"
  rm -rf "$out"; mkdir -p "$out"
  ( cd tb && TESTCASE="${LIFE_TESTS:-}" TB_DW=$2 TB_PBITS=4 TB_R=2 EXTRA_COMPILE_ARGS="-Plife_tb.DW=$2" \
      make TOPLEVEL=life_tb MODULE=test_life SRC="$RTL life_tb.v" SIM_BUILD="$out" \
           COCOTB_RESULTS_FILE="$out/results.xml" > "$out.log" 2>&1 </dev/null )
  if [ -f "$out/results.xml" ] && ! grep -q -E '<(failure|error)' "$out/results.xml"; then
    echo "PASS  $1: $(grep -c '<testcase' "$out/results.xml") tests"
  else
    echo "FAIL  $1 (see build/sim/${tag}_$1.log)"; grep -E "Error|assert|failed" "$out.log" | head -8
    return 1
  fi
}
if [ -z "${LIFE_ONLY:-}" ] && [ -z "${LIFE_TESTS:-}" ]; then
  echo "== audit unit test =="
  bash tb/run.sh audit_pair_tb test_audit ../rtl/ecc_audit.v ../rtl/ecc_audit_p.v ../rtl/alloc_enum.v audit_pair_tb.v | tail -1 || rc_audit=1
fi
pids=()
for r in ${LIFE_ONLY:-dw24 dw32}; do
  case $r in dw24) run dw24 24 & ;; dw32) run dw32 32 & ;; esac
  pids+=($!)
done
rc=0
for p in "${pids[@]}"; do wait "$p" || rc=1; done
if [ -z "${LIFE_ONLY:-}" ] && [ -z "${LIFE_TESTS:-}" ]; then
  python3 - "$root" "$tag" "${LIFE_CSV:-$root/build/export/verification/life_directed.csv}" <<'__PY_END__'
import re, sys, xml.etree.ElementTree as ET
from pathlib import Path
root, tag, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
out.parent.mkdir(parents=True, exist_ok=True)
rows = ["config,tests,passed,clean_pass_cycles"]
for name, dw in (("dw24", 24), ("dw32", 32)):
    xml = ET.parse(root / f"build/sim/{tag}_{name}/results.xml").getroot()
    n = bad = 0
    for c in xml.iter("testcase"):
        n += 1
        bad += c.find("failure") is not None or c.find("error") is not None
    m = re.search(r"clean pass: (\d+) cycles", (root / f"build/sim/{tag}_{name}.log").read_text())
    rows.append(f"AW=8 DW={dw} PBITS=4 R=2,{n},{n - bad},{m.group(1) if m else ''}")
out.write_text("\n".join(rows) + "\n")
__PY_END__
fi
exit $((rc | rc_audit))
