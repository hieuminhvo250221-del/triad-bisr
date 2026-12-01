# OpenROAD GUI session of tools/demo/layout.sh: cells coloured by module (OpenROAD highlight groups 0..7).
# ODB=<odb> LABELS=<labels.tsv from tools/demo/module_map.py> [SDC=.. SPEF=..]  openroad -gui tools/demo/layout_or.tcl
read_db $::env(ODB)
set mods {u_enum u_dpath u_dp u_march u_ctrl u_pool u_scrub u_mem}
if {[file exists $::env(LABELS)]} {
  set fh [open $::env(LABELS) r]
  while {[gets $fh line] >= 0} {
    lassign [split $line "\t"] inst mod
    set g [lsearch -exact $mods $mod]
    if {$g >= 0} { catch {gui::highlight_inst $inst $g} }
  }
  close $fh
  puts "colours (highlight group): [join [lmap m $mods g {0 1 2 3 4 5 6 7} {format {%d=%s} $g $m}] {, }]"
}
puts "worst setup path: needs liberty/SDC/SPEF; load them and call gui::show_worst_path (see docs)."
