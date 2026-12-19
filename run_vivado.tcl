# Usage:  vivado -mode batch -source run_vivado.tcl
# Synthesises + implements every config out-of-context and writes
# results/summary.csv  (LUTs, FFs, datapath delay, WNS, dynamic power).

set part   xc7a35tcpg236-1
set period 10.0
set outdir results
file mkdir $outdir

# name  TYPE  N   K  R  P      (TYPE: 0 exact, 1 LOA, 2 trunc, 3 GeAr)
set configs {
  {exact    0 16  0 0 0}
  {loa_k4   1 16  4 0 0}
  {loa_k8   1 16  8 0 0}
  {trunc_k4 2 16  4 0 0}
  {trunc_k8 2 16  8 0 0}
  {gear_r4p4 3 16 0 4 4}
  {gear_r2p6 3 16 0 2 6}
  {gear_r4p8 3 16 0 4 8}
}

proc grab {file regex} {
  set f [open $file]; set d [read $f]; close $f
  if {[regexp $regex $d -> v]} { return $v }
  return NA
}

read_verilog [list adders.v top_wrap.v]

set fh [open $outdir/summary.csv w]
puts $fh "name,N,K,R,P,luts,ffs,delay_ns,wns_ns,dyn_power_w"

foreach cfg $configs {
  lassign $cfg name type N K R P
  catch {close_design}

  synth_design -top top_wrap -part $part -mode out_of_context \
    -flatten_hierarchy rebuilt \
    -generic TYPE=$type -generic N=$N -generic K=$K \
    -generic R=$R -generic P=$P

  create_clock -period $period -name clk [get_ports clk]

  opt_design
  place_design
  route_design

  set util $outdir/${name}_util.rpt
  set pwr  $outdir/${name}_power.rpt
  report_utilization    -file $util
  report_timing_summary -file $outdir/${name}_timing.rpt

  # Same fixed input activity for every design (vectorless).
  # For better accuracy replace with a SAIF from timing simulation.
  set_switching_activity -static_probability 0.5 -toggle_rate 50 \
    [get_ports {a[*] b[*]}]
  report_power -file $pwr

  set tp   [get_timing_paths -setup -max_paths 1]
  set dly  [get_property DATAPATH_DELAY $tp]
  set wns  [get_property SLACK $tp]
  set luts [grab $util {\|\s*(?:Slice|CLB) LUTs\*?\s*\|\s*(\d+)}]
  set ffs  [grab $util {\|\s*(?:Slice|CLB) Registers\s*\|\s*(\d+)}]
  set dyn  [grab $pwr  {Dynamic \(W\)\s*\|\s*([0-9.]+)}]

  puts $fh "$name,$N,$K,$R,$P,$luts,$ffs,$dly,$wns,$dyn"
  flush $fh
}
close $fh
puts "Done: $outdir/summary.csv"
