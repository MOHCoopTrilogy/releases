#!/bin/sh
# eafull r7 item 6: hunt alias 69b1509e (L2.ABK:15) on the private xemu (muted, via xemu_safe_launch.sh, our pid only):
# the sound-event alias lookup 0x1acf40 traced (trace101/ea_alias_trace.py) over three 1_11 snapshots not yet traced:
# the Nebelwerfer (fire it), the bazooka (rockets), a fight.
L=/h/hzm_work/ref_xemu/xemu_safe_launch.sh
T=/h/hzm_work/ref_xemu/tools
EO=/h/hzm_work/eafull/xemu7
cd $T
export REF_GDB=4456
python -I /h/hzm_work/screen_slot.py acquire eafull 20 "eafull: xemu EA alias hunt (muted, secondary screen)" || exit 1
mine() { [ "$(cat xemu.pid 2>/dev/null)" = "$MY" ] && tasklist //FI "PID eq $MY" 2>/dev/null | grep -q -i xemu; }
sh $L launch ea "eafull r7 alias hunt" > $EO/launch.log 2>&1
MY=$(sed -n 's/^pid \([0-9]*\) .*/\1/p' $EO/launch.log)
if [ -n "$MY" ] && [ "$(cat xemu.pid 2>/dev/null)" = "$MY" ]; then
  sleep 35
  for pair in "ea_nebel:fuse" "dg_rus1_baz:baz" "ea_fight1:stance"; do
    S=${pair%%:*}; P=${pair##*:}
    mkdir -p $EO/$S; W="$(cygpath -w $EO/$S)"
    mine && python ref.py hmp "loadvm $S" >> $EO/launch.log 2>&1; sleep 4
    mine && python ref.py hmp "loadvm $S" >> $EO/launch.log 2>&1; sleep 4
    mine && python ref.py seq "look:$W\a_load.jpg" >> $EO/launch.log 2>&1
    mine && timeout 300 python /h/hzm_work/trace101/ea_alias_trace.py "$W" $P >> $EO/$S/run.out 2>&1
    mine && python ref.py seq "look:$W\z_end.jpg" >> $EO/launch.log 2>&1
  done
  mine && sh $L close >> $EO/launch.log 2>&1
fi
echo done > $EO/done.txt
python -I /h/hzm_work/screen_slot.py release eafull
