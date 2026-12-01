# Dump of the placed instances of an ODB for tools/demo/module_map.py:  ODB=<file> OUT=<tsv> openroad -no_splash -exit instdump.tcl
# columns: name master class width_dbu height_dbu x_dbu y_dbu nets (signal nets only, space separated)
read_db $::env(ODB)
set blk [ord::get_db_block]
set fh [open $::env(OUT) w]
puts $fh "#dbu [$blk getDbUnitsPerMicron]"
set die [$blk getDieArea]
puts $fh "#die [$die xMin] [$die yMin] [$die xMax] [$die yMax]"
foreach i [$blk getInsts] {
  set m [$i getMaster]
  set mn [$m getName]
  if {[$m isBlock]} { set cls block } elseif {[$m isFiller]} { set cls fill } elseif {[string match "*tapvpwrvgnd*" $mn] || [string match "*decap*" $mn]} { set cls tap } else { set cls cell }
  set bb [$i getBBox]
  set nets {}
  if {$cls eq "cell"} {
    foreach it [$i getITerms] {
      if {([$it isInputSignal] || [$it isOutputSignal]) && [$it getNet] != "NULL"} { lappend nets [[$it getNet] getName] }
    }
  }
  puts $fh "[$i getName]\t$mn\t$cls\t[$m getWidth]\t[$m getHeight]\t[$bb xMin]\t[$bb yMin]\t[join $nets { }]"
}
close $fh
exit
