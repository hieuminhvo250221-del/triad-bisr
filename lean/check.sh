#!/usr/bin/env bash
# Build the Lean development and audit it: no `sorry`, no axiom beyond the three standard ones.
# Run inside WSL from the mirror, after `source tools/env.sh`:  bash lean/check.sh [output dir]
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
out="${1:-../build/export/lean}"
mkdir -p "$out"
lake build </dev/null > "$out/build.log" 2>&1 || { tail -30 "$out/build.log"; exit 1; }
if grep -n -w -E "sorry|admit" Triad/*.lean Triad.lean; then echo "sorry/admit found"; exit 1; fi
lake env lean Audit.lean </dev/null > "$out/axioms.txt" 2>&1
cat "$out/axioms.txt"
if grep -q sorryAx "$out/axioms.txt"; then echo "sorryAx used"; exit 1; fi
bad=$(grep -o -E "\[[^]]*\]" "$out/axioms.txt" | tr -d '[],' | tr ' ' '\n' | grep -v -E "^(propext|Classical\.choice|Quot\.sound)?$" | sort -u || true)
if [ -n "$bad" ]; then echo "unexpected axioms: $bad"; exit 1; fi
n=$(grep -c "depends on axioms\|does not depend on any axioms" "$out/axioms.txt")
want=$(grep -c "^#print axioms" Audit.lean)
[ "$n" -eq "$want" ] || { echo "audited $n of $want theorems"; exit 1; }
echo "lean: $want theorems audited, no sorry, lines: $(cat Triad/*.lean | wc -l)"
