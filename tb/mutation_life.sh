#!/usr/bin/env bash
# Can the TRIAD-L tests see bugs in the new RTL?  Sixteen mutants of scrub_ctrl.v, triad_ldp.v and
# triad_life_top.v are made in private copies of rtl/ (build/tmp/ml_<n>/rtl, rtl/ is never touched).  Each is run
# against the Verilator scoreboard (tb/mass_life.sh, small volume) and, if that does not see it, against the
# cocotb suite (tb/regress_life.sh, DW=24).  Run inside WSL from the mirror:  bash tb/mutation_life.sh
#   ONLY=<substring> selects mutants by name; MUT_CHIPS sets the scoreboard volume (default 120 chips).
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
exec python3 tb/mutation_life.py "$@"
