# One headless image of an ODB (run under xvfb-run):  ODB=<odb> OUT=<png> [WIDTH=1600] [CLOCK=1] [LABELS=<tsv>] openroad -no_splash -gui -exit stage_image.tcl
# `save_image` only renders a window when -area is given, so the whole die is passed explicitly.
# CLOCK=1 highlights the clock net; LABELS (instance <TAB> module, from tools/demo/module_map.py) colours the cells by module.
read_db $::env(ODB)
set blk [ord::get_db_block]
set die [$blk getDieArea]
set w [expr {1600}]
if {[info exists ::env(WIDTH)]} { set w $::env(WIDTH) }
set res [expr {double([$die xMax] - [$die xMin]) / $w}]
if {[info exists ::env(CLOCK)]} { gui::highlight_net clk 0 }
if {[info exists ::env(LABELS)] && [file exists $::env(LABELS)]} {
  set groups {}
  set fh [open $::env(LABELS) r]
  while {[gets $fh line] >= 0} {
    lassign [split $line "\t"] inst mod
    if {$mod ne "" && [string match "u_*" $mod]} {
      set g [lsearch -exact {u_enum u_dpath u_dp u_march u_ctrl u_pool u_scrub} $mod]
      if {$g >= 0} { gui::highlight_inst $inst $g }
    }
  }
  close $fh
}
save_image -area "[$die xMin] [$die yMin] [$die xMax] [$die yMax]" -resolution $res $::env(OUT)
exit
