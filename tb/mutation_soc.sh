#!/usr/bin/env bash
# Can the TRIAD-SoC scenarios (S1-S5) see bugs in the new RTL?  Nine mutants of soc_bridge.v, soc_csr.v and
# triad_soc_top.v in private copies of rtl/ (build/tmp/ms_<n>/rtl; rtl/ is never touched).  Run inside WSL from the
# mirror after `bash fw/build.sh`:  bash tb/mutation_soc.sh     (ONLY=<substring>, MUT_JOBS=<parallel runs>, default 4)
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
exec python3 tb/mutation_soc.py "$@"
