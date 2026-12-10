# OpenROAD GUI session of tools/demo/layout.sh: cells coloured by module (OpenROAD highlight groups 0..7).
# ODB=<odb> LABELS=<labels.tsv from tools/demo/module_map.py> [LIBS="a.lib b.lib" SDC=.. SPEF=..]  openroad -gui tools/demo/layout_or.tcl
set timing [expr {[info exists ::env(LIBS)] && [info exists ::env(SDC)] && [info exists ::env(SPEF)]}]
if {$timing} { foreach lib $::env(LIBS) { read_liberty $lib } }
read_db $::env(ODB)
gui::set_display_controls "Nets/*" visible false
set mods {u_enum u_dpath u_dp u_march u_ctrl u_pool u_scrub u_audit}
if {[file exists $::env(LABELS)]} {
  set fh [open $::env(LABELS) r]
  while {[gets $fh line] >= 0} {
    lassign [split $line "\t"] inst mod
    set g [lsearch -exact $mods $mod]
    if {$g >= 0} { catch {gui::highlight_inst $inst $g} }
  }
  close $fh
  puts "colours: [join [lmap m $mods c {green yellow cyan magenta red {dark green} {dark magenta} blue} {format {%s=%s} $c $m}] {, }]"
}
if {$timing} {
  read_sdc $::env(SDC)
  read_spef $::env(SPEF)
  puts "timing loaded ($::env(CORNER)): worst setup slack [sta::format_time [sta::worst_slack_cmd max] 3] ns, worst hold slack [sta::format_time [sta::worst_slack_cmd min] 3] ns"
  puts "recomputed by this OpenROAD; the sign-off values of all nine corners are in results/asic/<run>/timing_corners.csv"
  catch {gui::update_timing_report}
  catch {gui::show_widget "Timing Report"}
  puts "Timing Report pane: the Setup and Hold tabs list the worst paths; click a row to draw that path on the layout."
} else {
  puts "timing not loaded (no post-route STA step found in the run directory)."
}
