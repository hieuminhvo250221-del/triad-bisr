#!/usr/bin/env bash
# Copy the reports of a LibreLane run that belong in the repository to build/export_p4/asic/<tag>/
# and render the final layout to a PNG.   flow/librelane/export.sh <tag>
# DESIGN (default triad_bisr_top) names the design directory, top module and GDS; EXPORT_DIR overrides the
# output directory (default $TRIAD_BUILD/export_p4/asic/<tag>); RUN_DIR overrides the run directory.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../../tools/env.sh"
tag="$1"
design="${DESIGN:-triad_bisr_top}"
run="${RUN_DIR:-$TRIAD_ROOT/flow/librelane/$design/runs/$tag}"
sta=$(echo "$run"/[0-9]*-openroad-stapostpnr)
out="${EXPORT_DIR:-$TRIAD_BUILD/export_p4/asic/$tag}"; mkdir -p "$out"

cp "$run/final/metrics.json" "$out/metrics.json"
man=$(ls "$run"/[0-9]*-misc-reportmanufacturability/manufacturability.rpt "$run"/[0-9]*-misc-reportmanufacturability/reports/*.rpt 2>/dev/null | head -1 || true)
[ -n "$man" ] && cp "$man" "$out/manufacturability.rpt" || true

# per-corner STA summaries + power + checks + worst-slack lists
for c in max_tt_025C_1v80 max_ss_100C_1v60 max_ff_n40C_1v95 \
         min_tt_025C_1v80 min_ss_100C_1v60 min_ff_n40C_1v95 \
         nom_tt_025C_1v80 nom_ss_100C_1v60 nom_ff_n40C_1v95; do
    d="$sta/$c"
    [ -d "$d" ] || continue
    mkdir -p "$out/sta_$c"
    for f in checks.rpt power.rpt violator_list.rpt unpropagated.rpt \
             ws.max.rpt ws.min.rpt wns.max.rpt wns.min.rpt tns.max.rpt; do
        [ -f "$d/$f" ] && cp "$d/$f" "$out/sta_$c/$f" || true
    done
done

lvs=$(ls "$run"/[0-9]*-checker-lvs/reports/*.rpt "$run"/[0-9]*-netgen-lvs/reports/*.rpt 2>/dev/null | head -1 || true)
[ -n "$lvs" ] && cp "$lvs" "$out/$design.lvs.rpt" || true
# post-repair antenna report first, initial check as fallback
ant=$(ls "$run"/[0-9]*-openroad-repairantennas/*/reports/antenna.rpt \
        "$run"/[0-9]*-openroad-checkantennas/reports/antenna.rpt 2>/dev/null | head -1 || true)
[ -n "$ant" ] && cp "$ant" "$out/antenna_check.rpt" || true
antsum=$(ls "$run"/[0-9]*-openroad-repairantennas/*/reports/antenna_summary.rpt \
           "$run"/[0-9]*-openroad-checkantennas/reports/antenna_summary.rpt 2>/dev/null | head -1 || true)
[ -n "$antsum" ] && cp "$antsum" "$out/antenna_summary.rpt" || true
for d in "$run"/[0-9]*-magic-drc/reports/drc.magic.rpt "$run"/[0-9]*-klayout-drc/reports/drc.klayout.lyrdb; do
    [ -f "$d" ] && cp "$d" "$out/" || true
done
ir=$(ls "$run"/[0-9]*-openroad-irdropreport/irdrop.rpt "$run"/[0-9]*-openroad-irdropreport/reports/*.rpt 2>/dev/null | head -1 || true)
[ -n "$ir" ] && cp "$ir" "$out/irdrop.rpt" || true
cp "$TRIAD_ROOT/flow/librelane/$design/${CONFIG:-config.json}" "$out/config.json"

# timing_corners.csv: worst setup/hold slack per corner from the multi-corner STA (wns.*.rpt).
echo "corner,setup_slack_ns,hold_slack_ns" > "$out/timing_corners.csv"
for c in max_tt_025C_1v80 max_ss_100C_1v60 max_ff_n40C_1v95 \
         min_tt_025C_1v80 min_ss_100C_1v60 min_ff_n40C_1v95 \
         nom_tt_025C_1v80 nom_ss_100C_1v60 nom_ff_n40C_1v95; do
    s=$(awk '/:/{print $2; exit}' "$sta/$c/ws.max.rpt" 2>/dev/null)
    h=$(awk '/:/{print $2; exit}' "$sta/$c/ws.min.rpt" 2>/dev/null)
    echo "$c,${s:-},${h:-}" >> "$out/timing_corners.csv"
done

gds="$run/final/gds/$design.gds"
[ -f "$gds" ] || gds="$run/final/klayout_gds/$design.klayout.gds"
if [ -f "$gds" ]; then
  sha256sum "$gds" | sed "s|$run/||" > "$out/gds.sha256"
  mkdir -p "$TRIAD_BUILD/tmp"
  cat > "$TRIAD_BUILD/tmp/shot.py" <<'PY'
import pya, os
view = pya.LayoutView()
ly = view.load_layout(os.environ["GDS"], True)
lv = view.active_cellview().layout()
tops = lv.top_cells()
for c in tops:
    if c.name == os.environ["TOP"]:
        lv.cell(c.cell_index())
        break
view.max_hier()
view.set_config("background-color", "#ffffff")
view.save_image(os.environ["PNG"], 1800, 1000)
PY
  GDS="$gds" TOP="$design" PNG="$out/layout.png" QT_QPA_PLATFORM=offscreen klayout -zz -r "$TRIAD_BUILD/tmp/shot.py" </dev/null >/dev/null 2>&1 \
    || echo "layout image not rendered"
fi
# sta_checks_summary.csv (typical corner), sta_checks_corners.csv and, when macro_path_groups.rpt is there,
# macro_paths.csv; the counts are checked against metrics.json.
python3 "$TRIAD_ROOT/tools/sta_summaries.py" "$out"
ls -la "$out" | awk 'NR>3{print $5, $9}'
