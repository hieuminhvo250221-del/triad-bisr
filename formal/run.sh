#!/usr/bin/env bash
# Run the SymbiYosys checks.  Workdirs and logs go under build/formal/ so the repo directory stays
# clean.  [files] paths in the .sby files resolve relative to this directory (formal/).
#   ecc.sby        SEC-DED (30,24) code: corrects 1, detects 2 errors                  (induction)
#   ecc39.sby      SEC-DED (39,32) code: same properties                               (induction)
#   roundtrip.sby  repair datapath from an arbitrary state: steering + ECC, spare word (induction)
#   dp.sby         dynamic programme: optimal and attained, for four (P, R) sizes      (complete bounded check)
#   steer.sby      free-form traffic on the steering datapath                          (bounded, depth 11)
#   audit.sby      ECC-word store: no duplicates, count monotone, count <= NE+1, over == (count > K) (induction)
#   audit_p.sby    the same properties for the registered store ecc_audit_p (induction)
#   audit_eq.sby   ecc_audit_p cycle-identical to ecc_audit at the small size (abc pdr, unbounded)
#   skip_eq.sby    bisr_ctrl SKIP_CLEAN=0 cycle-identical to the p11 sequencer (abc pdr, unbounded)
#   skip_ne.sby    negative control: SKIP_CLEAN=1 must fail (bounded; not in the default list)
#   skip_dp.sby    skipping a fault-free partition does not change the DP plan (complete bounded check;
#                  tasks p4r2 p8r2 p4r4 in the default list; p16r2 and neg are not: p16r2 did not
#                  finish in 5 h, neg is the negative control)
#   skip_enum.sby  an empty window enumerates to "no cost, no steering" (bounded; task small in the
#                  default list, task real (WBITS=4 CW=30, ~980 steps) is not)
#   audit_eq_big.sby  the same at the real size (bounded, depth 45, 30 min limit; not in the default list)
# Usage: bash formal/run.sh [file | file:task ...]     (default: all)
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
mkdir -p ../build/formal
fail=0
[ "$#" -eq 0 ] && set -- ecc roundtrip dp steer audit audit_p audit_eq skip_eq skip_dp:p4r2 skip_dp:p8r2 skip_dp:p4r4 skip_enum:small
for it in "$@"; do
  f="${it%%:*}"; task=""; [ "$it" != "$f" ] && task="${it#*:}"
  log="../build/formal/$f${task:+_$task}.log"
  sby -f --prefix "../build/formal/$f" "$f.sby" $task > "$log" 2>&1 </dev/null
  passes=$(grep -c "DONE (PASS" "$log"); bad=$(grep -c "DONE (\(FAIL\|ERROR\|UNKNOWN\|TIMEOUT\)" "$log")
  grep "DONE (" "$log" | sed "s/^SBY [0-9: ]*//; s/^/$f.sby: /"
  if [ "$passes" -eq 0 ] || [ "$bad" -ne 0 ]; then fail=1; tail -15 "$log"; fi
done
exit "$fail"
