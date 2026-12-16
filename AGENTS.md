# AGENTS.md — TRIAD-BISR (MBIST + BIRA + BISR for sky130 OpenRAM SRAM)

Read `docs/00_plan.md` (approved plan, contribution claims, gates) and `docs/STATUS.md` (progress log)
first.  Update `docs/STATUS.md` after every milestone.
The current plan is section 10 of `docs/00_plan.md` (evidence first, then multi-memory, in-field repair,
SoC).  What may be claimed is fixed by `docs/08_prior_art_survey.md` and `docs/claims.yaml`: three levels
(1 new and proved, 2 engineering, 3 reproduction).  Never write that the ECC budget, partitioned steering,
a shared analyser or in-field repair is new.  Re-run the novelty gate (targeted searches, logged in section
5 of the survey) before phases 5 and 6 and before the final text.

## Where things run

- The repo lives on Windows: `D:\MBIST-BISR-BIRA SRAM ASIC PROJECT` (path has spaces, slow `/mnt/d`).
  **Never run EDA tools there.**  Edit files here; this is the git repository (remote: github.com/hieuminhvo250221-del/triad-bisr, public).
- All tools run in WSL (`Ubuntu-22.04`, user `hieu`) on a mirror: `~/work/triad_bisr`.
  Generated files go to `~/work/triad_bisr/build/` (never synced back automatically).
  Curated artifacts for the repo: put them in `build/export/`, then run `tools/sync_results.sh`
  (copies into `results/`).
- User-level tools: `~/work/eda-tools/` (see `docs/env/ENVIRONMENT.md`).  `sudo` needs a password: do not use it.

## Running commands (from Git Bash on Windows)

```bash
# sync repo -> WSL mirror, then run a script there with the environment loaded
tools/wsl.sh <<'EOS'
pytest -q model
EOS

# or by hand
wsl -- bash -l -s <<'EOF'
bash "/mnt/d/MBIST-BISR-BIRA SRAM ASIC PROJECT/tools/sync_to_wsl.sh"
cd ~/work/triad_bisr && source tools/env.sh
...
EOF

# run a script file that already exists in the mirror
MSYS_NO_PATHCONV=1 wsl -- bash -l /home/hieu/work/triad_bisr/tools/setup/90_smoke_openlane.sh
```

Pitfalls that already cost time:
- `wsl -- bash -lc '...$var...'` is parsed twice (variables vanish).  Feed the script on stdin instead.
- Git Bash rewrites arguments that look like `/home/...` into `C:/Program Files/Git/home/...`;
  prefix the command with `MSYS_NO_PATHCONV=1`.
- Inside a stdin-fed script, anything that reads stdin (docker run -i, openroad, sta, tclsh, magic,
  ngspice, ssh) swallows the rest of the script: always add `</dev/null`.
- Interactive PTY sessions are not available from this Windows shell; emulate a TTY inside WSL with
  `script -qec "<cmd>" /dev/null` when a tool insists on one.
- When writing a file with a heredoc, use a delimiter that cannot occur in the content
  (e.g. `<<'__FILE_END__'`).  A Markdown file that itself shows `EOF` once ended the heredoc early
  and the rest of the document was executed as shell commands.
- In heredocs sent through this shell, a doubled backslash collapses to one even with a quoted
  delimiter (LaTeX `\\`, escaped regexes).  Write such files with the file-writing tool or
  build the backslashes in Python (`chr(92)`).
- The WSL distro shuts down about 15 s after the last `wsl.exe` exits (Docker stops with it), so a
  long job must stay attached to a running `wsl` command.
- Never sync the mirror with an ad-hoc `rsync --delete` that lacks the `runs/` exclusion of `tools/sync_to_wsl.sh`: on 2026-12-09 such a one-off sync deleted every `flow/librelane/*/runs/` directory in the mirror (45 GB of layouts); `p10_c1` and `p10_m5c` were regenerated with identical metrics.json; the GDS hashes differ (the GDS header carries the run date; the original files are gone, so the geometry could not be compared).
- Windows drive C: must keep 15 GB free: it filling up once crashed WSL repeatedly. Never copy `flow/`
  or `build/` into a scratch snapshot (an RTL snapshot is a few MB; `flow/` is tens of GB).

## Do not touch

`~/OpenLane` (user's OpenLane 1 checkout), `~/OpenROAD-flow-scripts` (old partial copy),
`~/sram_openroad_lab_*`, `/var/tmp/*` (sealed data of an earlier project), `~/.ciel` (PDK), system packages.

## Tools (after `source tools/env.sh`)

| Purpose | Command | Notes |
|---|---|---|
| RTL-to-GDS sign-off flow | `ol-flow -design <abs dir> -tag <tag> -overwrite` | OpenLane 1.0.2 in Docker; Yosys 0.30, OpenROAD 41a51ea, Magic 8.3.413, Netgen 1.5.255, KLayout 0.28.2 |
| Any tool inside that image | `ol-exec <cmd>` / `ol-shell` | uses the image's own `/openlane` |
| Re-open the user's OpenLane | `openlane-mount` | = `make mount` in `~/OpenLane` with the right image tag |
| Third P&R flow (dockerized) | `bash flow/librelane/run.sh <tag>` / `librelane` | LibreLane 3.0.17, own venv `~/work/eda-tools/venv-librelane`, image pinned by digest; PDK root `~/work/eda-tools/pdk-librelane` (never `~/.ciel`) |
| Second P&R flow (native) | `make -C $FLOW_HOME DESIGN_CONFIG=... WORK_HOME=...` | ORFS tag 26Q2 + OpenROAD 26Q2 + Yosys 0.71 |
| Simulation | `iverilog`/`vvp` 14.0, `verilator` 5.055, `cocotb` 1.9.2 | cocotb for directed tests, Verilator for mass regression |
| Synthesis experiments / formal | `yosys` 0.71, `sby` 0.70 | |
| STA / power | `sta` (bundled with OpenROAD 26Q2), `openroad` | |
| Layout viewing | `klayout` 0.30.7, `magic` 8.3.678, `openroad -gui` | GUI through WSLg |
| LVS (interactive) | `netgen` 1.5.272 | sign-off LVS runs inside OpenLane |
| SPICE | `ngspice` 41 | |
| LaTeX | `tectonic -X compile paper.tex` | IEEEtran works; packages fetched on demand |
| RISC-V compiler | `riscv64-unknown-elf-gcc` 10.2.0, binutils 2.35.1 | system-wide (apt); `-march=rv32i -mabi=ilp32 -ffreestanding -nostdlib`, no libc; used by `fw/build.sh` |
| Python | venv `~/work/eda-tools/venv` (Python 3.10) | pins in `requirements.txt` |
| Lean 4 | `cd lean && lake build` | elan 4.2.4, Lean 4.36.0, Mathlib v4.36.0; `.lake/` (7.4 GB) lives only in the mirror; copy `lake-manifest.json` back when it changes |

PDK: `$PDK_ROOT/sky130A` = `~/.ciel/sky130A` (open_pdks 0fe599b).  SRAM macro views:
`$SRAM_MACRO_DIR/{gds,lef,lib,verilog,spice}`; the project uses `sky130_sram_1kbyte_1rw1r_32x256_8`.

## Setup / verification commands (run inside WSL, from the mirror)

```bash
tools/setup/01_openlane_image.sh   # docker pull (pinned tag)
tools/setup/02_oss_cad_suite.sh    # Yosys/Icarus/Verilator/SBY
tools/setup/03_micromamba_eda.sh   # ngspice, magic, netgen
tools/setup/04_orfs.sh             # sparse ORFS checkout
tools/setup/05_tectonic.sh         # LaTeX
tools/setup/06_python_venv.sh      # Python venv from requirements.txt
tools/setup/07_lean.sh             # elan + Lean 4.36.0 + Mathlib cache, builds lean/
tools/setup/90_smoke_openlane.sh   # spm RTL->GDS, expects 0 DRC / 0 LVS errors
tools/setup/91_smoke_latex.sh      # IEEEtran PDF
tools/setup/92_smoke_orfs.sh       # gcd on sky130hd
```

## Project commands (inside WSL, from the mirror, after `source tools/env.sh`)

```bash
python -m pytest -q                         # golden models vs exhaustive search, theory checks (~90 s)
bash tb/regress.sh 24                       # cocotb: datapath unit tests + system tests for 3 configurations
bash tb/mutation_check.sh                   # 30 RTL mutants must all be caught by the system tests
bash tb/mass.sh 100000 20000                # Verilator mass regression vs golden model, 4 configurations of 256x24, coverage
MASS_CFGS='8 32 4 2 1 20000' bash tb/mass.sh                    # 256x32 data, (39,32) code; fields: AW DW PBITS R NBG maps
MASS_DEFECTS=40 MASS_CFGS='12 32 8 8 1 2000' bash tb/mass.sh    # 4096x32 (~20 min); set MASS_DIR/MASS_OUT for scratch runs
bash flow/yosys/synth.sh 8 8 1 12 32        # quick synthesis: PBITS R NBG AW DW (memory blackboxed unless 256x24)
MASS=1200 bash tb/mutation_check.sh         # same mutants against random maps only (8 survive by design: they need coupling or late faults, which only the directed tests provide; MASS mode exports MASS_STOP_ON_MISMATCH=1 and MASS_MAX_CYCLES=2000000, runtime options of tb/verilator/mass_main.cpp)
bash formal/run.sh [ecc roundtrip dp steer audit audit_p audit_eq]  # SymbiYosys; dp:p16r2 and steer take long; audit = ECC-word store properties; audit_p = in-module properties of the registered store; audit_eq = miter ecc_audit vs ecc_audit_p (small size, unbounded; the depth-45 real-size and real-size PDR files exist but stay out of the default)
bash tb/regress_multi.sh [chips]            # TRIAD-M cocotb tests (4 parallel simulations, ~2 h)
bash tb/mass_multi.sh                       # TRIAD-M Verilator regression against multimem.allocate_multi
bash tb/mutation_multi.sh                   # 13 mutants of the TRIAD-M files, run in private copies of rtl/
bash flow/yosys/synth_multi.sh              # TRIAD-M area sweep -> build/export/ppa/synth_multi.csv
bash flow/librelane/run_multi.sh <tag>      # LibreLane run of triad_multi_top (flow/librelane/triad_multi_top/config.json); export with DESIGN=triad_multi_top EXPORT_DIR=... flow/librelane/export.sh <tag>
bash tb/gls_multi.sh <tag>                  # functional gate-level simulation of a triad_multi_top run (RUN_DIR selects the run directory)
# results/asic/CURRENT_MULTI selects the multi-memory run shown in paper and site (p10_m5c, audit RTL)
bash tb/regress_life.sh                     # TRIAD-L cocotb tests (DW=24 and DW=32 in parallel, ~25 min)
bash tb/mass_life.sh                        # TRIAD-L Verilator scoreboard against model/triad/scrub.py (~1.5 h on 6 cores)
bash tb/mutation_life.sh                    # 16 mutants of the TRIAD-L files, run in private copies of rtl/ (~25 min)
bash flow/yosys/synth_life.sh               # TRIAD-L area against the single-memory wrapper -> build/export/ppa/synth_life.csv
MASS_TOP=triad_life_top MASS_RTL="rtl/ecc30_24.v rtl/ecc39_32.v rtl/triad_ldp.v rtl/mbist_march.v rtl/alloc_enum.v rtl/alloc_dp.v rtl/bisr_ctrl.v rtl/ecc_audit_p.v rtl/scrub_ctrl.v rtl/triad_mem2.v rtl/triad_life_top.v" bash tb/mass.sh 20000 5000 20261124 6   # transparency (scrubbing off); python model/analysis/life_transparency.py compares it with the original wrapper
bash flow/librelane/run_life.sh <tag>       # LibreLane run of triad_life_top (flow/librelane/triad_life_top/config.json)
bash tb/gls_life.sh <tag>                   # functional gate-level simulation of a triad_life_top run
PYTHONPATH=model python model/analysis/lifecycle_report.py --trials 100000 --out build/export/lifecycle   # lifetime comparison of the policies (~2.5 h on 6 cores)
# results/asic/CURRENT_LIFE selects the TRIAD-L run shown in paper and site (p11_l1, 20 ns, registered ECC-word store)
bash fw/build.sh                            # TRIAD-SoC firmware (riscv64-unknown-elf-gcc, rv32i) -> build/soc/firmware.hex, listing, sizes (~10 s)
bash tb/regress_soc.sh                      # TRIAD-SoC scenarios S1-S5 + 20 random dies, cocotb + Icarus (~45 min; SOC_TESTS selects, SOC_DIES sets the die count)
bash tb/mutation_soc.sh                     # 9 mutants of the new SoC files, private copies of rtl/, cheapest scenario first (~1 h, MUT_JOBS parallel)
bash flow/yosys/synth_soc.sh                # TRIAD-SoC area (memories blackboxed) -> build/export/ppa/synth_soc.csv (~5 min; REPARSE=1 re-reads)
PYTHONPATH=model python model/analysis/multimem_yield.py --trials 10000 --out build/export/multimem/yield.csv   # pooled vs independent spare words (~5 h on 6 cores)
PYTHONPATH=model python model/analysis/oracle_sweep.py build/export/verification 100000 11   # solvers vs ILP oracle (~25 min)
PYTHONPATH=model python -m triad.ecc rtl/ecc30_24.v   # regenerate the ECC RTL (copy it back to the repo)
cd model && python -m triad.mc --preset protocol --mixes oehler_d2 --trials 10000 --out ../build/proto/x.csv
bash lean/check.sh                          # Lean: build, no sorry, axiom audit of the 19 main theorems (results/lean/)
bash tb/bist_time.sh                        # BIST time in clock cycles per configuration and for the phase-1 RTL (git archive of bfc05d1)
python tools/sta_summaries.py results/asic/p10_c1   # check counts per corner and macro-path slacks from the stored STA reports (cross-checked with metrics.json)
python tools/demo/waves.py build/sim/dump.fst results/demo/waves   # the six annotated waveform figures of results/demo/waves/
python tools/demo/timing_views.py build/sim/demo/top_tb.fst results/demo/timing   # ten cycle-level views of the same die (run tools/demo/die.sh "<the 11-fault die>" 1 --waves first); windows are found by events in the dump; bash tools/demo/wave_at.sh <us> reopens that dump in gtkwave at one of them
REPARSE=1 bash flow/yosys/sweep.sh build/tmp/s.csv  # re-read the synthesis reports in build/yosys/ without synthesising
PYTHONPATH=model python model/analysis/resource_sweep.py --trials 400 --out build/export/explore   # exact repair rate over R, S, K (~50 min on 8 cores)
python model/analysis/yield_density.py results build/export/explore   # yield at low defect densities from the stored repair rates
bash flow/yosys/scale.sh                    # logic area against memory size (40 syntheses, ~11 min) -> build/export/ppa/synth_scaling.csv, synth_r_sweep.csv
PYTHONPATH=model python model/analysis/fault_model_sweep.py --dies 300 --out build/export/verification   # faults beyond stuck-at, functional reference (model/triad/faultsim.py)
bash tb/mass_fm.sh                          # the same fault classes on the RTL (Verilator) against faultsim; ~45 min
PYTHONPATH=model python tools/site_cases.py # worked examples of the site (8 x 8 toy memory), checked against the solvers and brute force
bash tools/thesis/figs/all.sh               # thesis diagrams and charts -> thesis/fig/ (Graphviz in WSL + build/thesis_venv on Windows; run from Git Bash)
bash tools/thesis/all.sh                    # graduation report (English): thesis/src/*.md -> thesis/out/*.docx, PDF through Word, page images in build/thesis/pages/ (close Word first)
build/thesis_venv/Scripts/python tools/thesis/check_translation.py   # English thesis sources against the Vietnamese originals in thesis/src_vi/ (structure, numbers, no Vietnamese left)
TB_OPT="-Ptop_tb.SKIP_CLEAN=1 -Ptop_tb.CLK_GATE=1" bash tb/regress.sh 24   # the same regression with both phase-12 options on (they default to 0)
bash tb/regress_lock.sh                     # lockstep of the gated-clock core against the free-clock core (40 maps, SKIP_CLEAN off and on)
OPT=1 bash tb/mutation_check.sh             # the five mutants of the phase-12 options (patches rtl/ in place, run alone)
BIST_REF= BIST_LABEL=opt BIST_VFLAGS="-GSKIP_CLEAN=1 -GCLK_GATE=1" BIST_DIR=build/p12/bt_opt BIST_OUT=build/p12/bt_opt.csv bash tb/bist_time.sh   # BIST time of a variant; python model/analysis/skip_time.py out.csv base=<tree> opt+skip=<tree> checks trees against model/triad/bisttime.py
bash flow/librelane/run_opt.sh <tag>        # LibreLane run of the core with both options (flow/librelane/triad_bisr_top/config_opt.json); export with CONFIG=config_opt.json EXPORT_DIR=... flow/librelane/export.sh <tag>
bash flow/power/vcd_power.sh <tag>          # vector-based power of a routed core netlist: gate-level VCD of three windows + OpenSTA read_vcd -> build/export/power/<tag>/ (~4 min)
python model/analysis/sram_char.py build/spice   # ngspice read access of the macro in the three STA corners (trimmed schematic netlist, ~12 min); python tools/spice_margins.py <results/asic/tag> <sram_char.csv> <out.csv> puts the times into the read-path margins
MASS_FM_VFLAGS="-GSKIP_CLEAN=1 -GCLK_GATE=1" MASS_FM_DIR=build/p13/fm_opt MASS_FM_OUT=build/p13/fm_opt_out bash tb/mass_fm.sh   # fault classes with the options on: exits non-zero (67 expected differences in cf_st_other); escape/leak/over_budget must be 0
python model/analysis/sram_char.py build/spice --runs tt:20,ss:20,ff:20 --loads 1.7225,6.89,27.56 --csv sram_char_loads.csv   # read access at the three Liberty table loads (~1.5 h with 2 jobs)
python flow/common/sram_lib_spice.py $SRAM_MACRO_DIR/lib/sky130_sram_1kbyte_1rw1r_32x256_8_TT_1p8V_25C.lib build/spice/sram_char_loads.csv flow/common/lib   # the three macro Liberty files with the simulated dout0 timing (committed in flow/common/lib)
CONFIG=config_spice.json bash flow/librelane/run_opt.sh <tag>   # core with both options, laid out with those Liberty files (p13_c1)
MACRO_LIB_SPICE=$PWD/flow/common/lib OUT_NAME=macro_path_groups_spice.rpt EXPORT_DIR=build/export/asic/<tag> bash flow/librelane/macro_paths.sh <tag>   # macro-path STA of an existing run with those files
python tools/check_claims.py                # claim register: evidence files and bibliography keys exist (--strict at the end)
```

- Defect mixes: `PROVENANCE` in `model/triad/defects.py` says which are read from the original paper
  (`date06`, `date06_logic`, `oehler_d1..d3`), which are ours, and which are unverified (`kang_*`: keep
  out of headline tables).  Changing the sampling of an existing mix breaks the reproducibility test.

- cocotb runs on the apt Icarus 11 (`ICARUS_BIN_DIR=/usr/bin` in `tb/Makefile`): the OSS CAD Suite `vvp`
  embeds its own Python and cannot load the venv.  Verilator 5 from OSS CAD Suite is used for lint.
- The RTL is checked against `model/triad/hwmodel.py` (same enumeration order, so even the chosen steering
  table and spare words must match), which is checked against the exact solvers and exhaustive search.
- Files written with the editor's file-writing tool arrive with CRLF; `tools/sync_to_wsl.sh` converts them.
- A shell command longer than about 8 kB is silently truncated: write big files in several pieces.

## Conventions

- RTL: Verilog-2005 (must pass Icarus, Verilator lint, Yosys 0.30 inside OpenLane).
- RTL parameters: `AW` (address bits), `DW` (24 -> Hsiao (30,24), 32 -> (39,32)), `PBITS`, `R`, `NBG`.  Read data
  is valid three clock edges after the request.  The memory sits behind `rtl/triad_mem.v`: the sky130 macro for
  256x24, otherwise `triad_mem_generic` (simulation model in `tb/sram_fault_model.v`, blackbox in `flow/common/`).
- TRIAD-M (`docs/09_multi_memory.md`): `rtl/triad_multi_top.v` reuses `bisr_ctrl`, `mbist_march`, `alloc_enum`, `alloc_dp` unchanged on a
  virtual address space; its golden model is `hwmodel.allocate` on the virtual memory (`model/triad/multimem.py`).  The GDS `p4_ll8` was
  built from the core RTL: after any edit of a core file show that `flow/yosys/synth.sh` reports for the regression configurations are unchanged.
- TRIAD-L (`docs/10_infield.md`): `rtl/triad_life_top.v` = the single-memory wrapper with `triad_ldp` (copy of `triad_datapath` plus a scrub read
  port and a migration port), `scrub_ctrl` and `triad_mem2`; core files unchanged; the golden model of a quiet pass is `model/triad/scrub.py`; the
  lifetime model `model/triad/lifecycle.py` is independent of the RTL.
- TRIAD-SoC (`docs/11_soc.md`): `rtl/triad_soc_top.v` = unmodified PicoRV32 (`third_party/picorv32`, pinned commit) + `soc_bridge` + `soc_csr` +
  `soc_uart_tx` + `soc_bootmem` around `triad_life_top` (256 x 32); firmware in `fw/` (riscv64-unknown-elf-gcc 10.2.0, `-march=rv32i`); simulation only;
  expected values of `tb/test_soc.py` come from `hwmodel` and `scrub`.
- `tb/mass.sh` vectors depend on the shard count (4th argument, default 10): keep it to reproduce `results/`.
- Phase 11 added `rtl/ecc_audit_p.v` (the ECC-word store with a registered lookup), used only by `triad_life_top` (and the SoC): the store cone was the clock limit of TRIAD-L (255/255 worst paths of the 21 ns layout ended in it), while the core and TRIAD-M keep `ecc_audit` byte-identical. The miter against `ecc_audit` is proved cycle-identical at the small size (abc pdr, unbounded) and bounded to depth 45 at the real size; `tb/test_audit.py` (run by `tb/regress_life.sh` and `tb/mutation_life.py`) is the random unit test. `p11_l1` (20 ns, die 1300 x 840) is the TRIAD-L layout.
- `tb/mutation_check.sh` patches `rtl/` in place while it runs: never run it together with another job that reads
  `rtl/` (regression, synthesis, OpenLane); use an RTL snapshot (`MASS_RTL`, copied design dir) if you must.
- Phase 12 added two parameters of the core that default to 0: `SKIP_CLEAN` (`rtl/bisr_ctrl.v`, fault-free partitions are not enumerated and not
  visited by pass 2) and `CLK_GATE` (`rtl/triad_bisr_top.v`, one `sky130_fd_sc_hd__dlclkp_2` under `TRIAD_ICG_SKY130`, a behavioural latch gate
  otherwise, for `u_march`/`u_enum`/`u_dp`/`u_audit`). `formal/skip_eq.sby` proves `SKIP_CLEAN = 0` cycle-identical to `formal/ref/bisr_ctrl_p11.v`;
  `p12_c6` (`results/asic/CURRENT_OPT`) is the layout with both on. A latch sits in the clock path of that variant: a cycle-based harness must
  evaluate the low clock phase (`tick()` of `tb/verilator/mass_main.cpp`). TRIAD-M, TRIAD-L and the SoC do not have the options.
- Phase 13: `flow/common/lib/*_spice.lib` replace only the `dout0` timing of the PDK Liberty file (falling-edge delay, an added rising-edge arc for
  the cleared output); input constraints stay analytical, so the write path is not covered. `formal/skip_dp.sby` (tasks p4r2, p8r2, p4r4 in the default
  list; p16r2 does not finish) and `formal/skip_enum.sby` back the SKIP_CLEAN argument. The prior-art comparison with the full text of Lv 2021 is in
  `docs/defense/07_cong_trinh_lien_quan.md`: the must-repair rule for words and branching on a multi-fault word are NOT claimed.
- A background job started inside a `wsl` command dies when that command returns; keep one `wsl` call attached for the whole job.
- `tools/sync_results.sh` copies everything under the mirror's `build/export/`, which still holds old exports: on 2026-12-15 it overwrote seven
  tracked files of `results/` and added 125 stray ones (restored with git). Copy the directories you produced instead until `build/export/` is cleaned.
- Phase 10 added the budget audit: `rtl/ecc_audit.v` (ECC-word store), `formal/audit*` (its proofs), audit states in
  `rtl/bisr_ctrl.v` (now 20 states, 5-bit state register). The GDS `p10_c1` (core) and `p10_m5c` (TRIAD-M, 21 ns, die
  1320 x 1600) were built from the audit RTL, as was the superseded TRIAD-L run `p10_l10` (21 ns, die 1300 x 840) before `p11_l1` (20 ns) replaced it; statements about `p4_ll8`/`p5_m3`/`p6_l2` refer to layouts of the pre-audit RTL.
- Python: 3.10, type hints, tests with pytest.  Random experiments take an explicit seed.
- New dependencies: exact version pins, published at least 7 days earlier; record them in
  `requirements.txt` / `docs/env/ENVIRONMENT.md`.
- Every number in the paper/slides must come from a script under version control and a file in `results/`.
- Honest reporting: never claim sign-off results that were not produced by a logged run.
- Every claim in paper, slides or site needs an entry in `docs/claims.yaml`; update its status with the evidence.
- Git: commit at milestones; push only when the user asks.  Docs for the user are in Vietnamese; code, paper and slides in English.

## Website (site/)

- `site/` is an Astro static project (GitHub Pages, base `/triad-bisr/`, English at `/`, Vietnamese at `/vi/`).
- `python tools/site_data.py` regenerates `site/src/data/generated/*.json` from `results/` and copies the
  layout image into `site/public/assets/`; add `--check` to print the extracted ASIC values for review.
- Which run the site shows is controlled by the single line in `results/asic/CURRENT`.
- From `site/`: `npm run data`, `npm run dev` (preview), `npm run build` (data + astro check + build),
  `npm run screens` (Playwright screenshots into `site/.screens/`).
- Sections are MDX files under `site/src/content/sections/{en,vi}/`; frontmatter `order` sets numbering and
  nav, `id` must match across languages. Every number goes through generated JSON — see `site/README.md`.
- Deploy: `.github/workflows/pages.yml` on pushes to `main` touching `site/**`, `results/**`, or
  `tools/site_data.py`.
