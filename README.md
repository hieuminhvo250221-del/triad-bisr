# TRIAD-BISR

On-chip exact allocation of spare words, partition-steered spare columns and an ECC budget for an embedded
SRAM macro (MBIST + BIRA + BISR).

Embedded memories are repaired with spare rows and columns, and many also carry an error-correcting code
(ECC) for soft errors. Letting the ECC absorb hard faults raises yield but removes the soft-error
protection of every word that relies on it. This project studies the repair problem in which spare words,
spare columns and ECC are allocated together and the number of ECC-reliant words is capped by a
programmable budget K. It gives must-repair rules, a bound on the fault store and an exact search
(statements mechanised in Lean 4), and builds the result into a self-test and self-repair wrapper around an
unmodified OpenRAM macro (256 x 24 data bits) in SkyWater sky130, taken from RTL to GDS with open-source
tools. Using ECC for hard faults, a limit on that use, spare columns steered per partition, shared analysers
and in-field repair are all prior art and are not claimed; what we claim, to our knowledge and as far as our
literature survey shows, is stated in [`docs/claims.yaml`](docs/claims.yaml) (level 1).

Author: Vo Minh Hieu, Vietnam-Korea University of Information and Communication Technology (VKU),
The University of Danang. Supervisor: Dr. Duong Ngoc Phap. The work is the author's graduation project.

## Links

- Website: <https://hieuminhvo250221-del.github.io/triad-bisr/> (English and Vietnamese)
- Paper: [`paper/triad.pdf`](paper/triad.pdf), sources in `paper/`
- Slides: [`slides/triad_bisr.pptx`](slides/triad_bisr.pptx)
- Claim register: [`docs/claims.yaml`](docs/claims.yaml); prior-art survey: [`docs/08_prior_art_survey.md`](docs/08_prior_art_survey.md)
- Progress log: [`docs/STATUS.md`](docs/STATUS.md); plan: [`docs/00_plan.md`](docs/00_plan.md)
- Defence preparation (Vietnamese): [`docs/defense/`](docs/defense/README.md)
- Environment and tool versions: [`docs/env/ENVIRONMENT.md`](docs/env/ENVIRONMENT.md); working rules: [`AGENTS.md`](AGENTS.md)

## What exists and where the numbers live

No measured number is copied into this file. Every number in the paper, slides and website is generated
from files under `results/`.

| Item | Where |
|---|---|
| Golden model and exact solvers (Python) | `model/`; results in `results/protocol`, `results/automb`, `results/reliability` |
| RTL (parameterised wrapper, 16 partitions in the layout configuration) | `rtl/`; regression in `results/verification` |
| TRIAD-M: the same core serving three memories (512 + 256 + 256 words) with pooled spare words and one ECC budget; simulated, and placed and routed at 21 ns on a 1320 x 1600 um die with 0.03 ns of worst setup slack (`results/asic/p10_m5c/`) | `rtl/triad_multi_top.v`, `docs/09_multi_memory.md` |
| TRIAD-L: in-field scrubbing through the macro's second read port, hard/soft classification, promotion of hard-fault words to free spare words (level 3, not claimed as new); simulated against a behavioural model and the user-data invariants, placed and routed at 20 ns — the clock of the core — on a 1300 x 840 um die, with a registered ECC-word store proved cycle-identical to the combinational one (`results/asic/p11_l1/`); the lifetime comparison of the policies is a model with assumed rates | `rtl/triad_life_top.v`, `docs/10_infield.md`, `results/lifecycle/lifecycle_summary.md` |
| TRIAD-SoC: an unmodified PicoRV32 controls self-test, repair and scrubbing of the TRIAD-L wrapper through registers, loads a program into the self-repaired memory, runs it from there and reports over a UART (level 3, a demonstration; autoMBIST has shown PicoRV32 on self-repaired memory before); RTL simulation only, behavioural memory, not placed and routed (`results/soc/`) | `rtl/triad_soc_top.v`, `fw/`, `docs/11_soc.md` |
| Simulation, mutation and gate-level tests | `tb/` |
| Formal proofs (SymbiYosys) | `formal/` |
| Lean 4 mechanisation | `lean/`; audit in `results/lean/axioms.txt` |
| Synthesis area and sweeps | `flow/yosys/`; results in `results/ppa` |
| RTL to GDS (LibreLane, 20 ns target) | `flow/librelane/`; results in `results/asic` and `results/chip3d` |
| Test time of the BIST | `tb/bist_time.sh`; results in `results/verification/bist_time.csv` |
| Worked cases and playground on the website: 22 cases on an 8 x 8 memory, and a TypeScript solver cross-checked against the Python solvers at every build | `tools/site_cases.py`, `site/src/lib/miniSolver.ts`, `tools/site_playground_vectors.py`, `site/scripts/check_solver.mjs` (run in `npm run build`) |
| Experiments on resources, yield by defect density, logic against memory size, faults beyond stuck-at (RTL against the functional reference) | `results/explore/`, `results/ppa/synth_scaling.csv`, `results/verification/rtl_fault_models.csv` |
| Demo kit: a die chosen by the examiner, the SoC scenarios, layout views, recorded backup | `tools/demo/`, `results/demo/` |
| Paper, slides, website | `paper/`, `slides/`, `site/` (sections 1 to 23 of the website) |

## Limits

- The layout is not sign-off clean: maximum-slew, fanout and capacitance violations remain open.
- There is no silicon; every result is simulation, static analysis or layout.
- In the RTL of the layout run the analyser counted the words of a partition in 7-bit counters, which wrap for 128-word partitions (7 of 201 simulated maps); the counters are now as wide as the partition needs (0 mismatches on the same maps).
- The macro's timing model is typical-corner only and is used in every corner.
- The Lean statements are tied to the Python model and the RTL by tests only, and the proofs have not been
  reviewed by a second person.
- Defect mixes and the soft-error rate are assumptions or taken from the literature; most related work was
  available to us as abstracts only.
- TRIAD-M closes timing at 21 ns, not 20 ns; TRIAD-L and TRIAD-SoC are verified in simulation only (TRIAD-L is also placed and routed; TRIAD-SoC is not), and the lifetime comparison is a model with assumed rates.
- The budget K is enforced only for faults observed by the per-partition passes; inter-partition coupling faults are corrected by the ECC without being counted (`results/verification/rtl_fault_models.csv`). A fix is planned.

## Licence

Code (`rtl/`, `tb/`, `fw/`, `model/`, `flow/`, `formal/`, `lean/`, `tools/`, site source) is under the MIT licence
(`LICENSE`). Text, figures and data (paper, slides, `docs/`, website content, `results/`) are under CC BY 4.0
(`LICENSE-docs`). Third parties keep their own licences: PicoRV32 (ISC, `third_party/picorv32/LICENSE`) and the agent
skills under `.devin/skills/` (their own LICENSE files). The OpenRAM sky130 macros and the PDK are not redistributed
here.

## Repository layout

```
rtl/       synthesizable Verilog (wrapper, March engine, allocator, datapath, ECC)
model/     golden model, solvers, Monte Carlo, analyses (Python)
tb/        cocotb and Verilator testbenches, mutation check, gate-level simulation
formal/    SymbiYosys harnesses
lean/      Lean 4 development
flow/      Yosys, LibreLane and OpenLane flows and export scripts
results/   curated results; the only source of numbers for paper, slides and site
paper/     IEEE conference paper (LaTeX) and its table generator
slides/    slide deck and its builder
site/      static website (Astro)
docs/      plan, theory notes, survey, claim register, progress log
tools/     setup scripts, environment, data generators
```

## Reproduce

The tools run in WSL on a mirror of the repository; see "Project commands" in [`AGENTS.md`](AGENTS.md) for
the environment and the full list. The main commands, from the mirror after `source tools/env.sh`:

```bash
python -m pytest -q                          # golden model against exhaustive search
bash tb/regress.sh 24                        # cocotb unit and system tests
bash tb/mutation_check.sh                    # seeded RTL bugs must all be caught
bash tb/mass.sh 100000 20000                 # Verilator regression against the model
bash formal/run.sh [ecc roundtrip dp steer]  # formal proofs
bash lean/check.sh                           # Lean build and axiom audit
bash flow/yosys/sweep.sh                     # synthesis area sweep
bash flow/librelane/run.sh <tag>             # RTL to GDS
bash tb/gls.sh <tag> librelane               # gate-level simulation of the routed netlist
python tools/check_claims.py                 # claim register against its evidence
python paper/gen_tables.py && cd paper && tectonic -X compile triad.tex
python slides/build_slides.py
cd site && npm ci && npm run build
```
