#!/bin/sh
# eafull r9 item 2: hunt alias 69b1509e (C332) on the private xemu (muted, xemu_safe_launch.sh, our pid only):
# (1) ea_nebel: walk to (-67.42,17.36) where the "Press A to Fire Nebelwerfer" prompt shows (TRACE_ea_railgun.md), face yaw 34,
#     press A (plan nebA); (2) ea_vantage: face the white Panzer at about (40,82) and fire (plan pz; b swaps reach the bazooka).
L=/h/hzm_work/ref_xemu/xemu_safe_launch.sh
T=/h/hzm_work/ref_xemu/tools
EO=/h/hzm_work/eafull/xemu9
cd $T
export REF_GDB=4456
python -I /h/hzm_work/screen_slot.py acquire eafull 15 "eafull: xemu EA alias hunt r9 (muted, secondary screen)" || exit 1
mine() { [ "$(cat xemu.pid 2>/dev/null)" = "$MY" ] && tasklist //FI "PID eq $MY" 2>/dev/null | grep -q -i xemu; }
sh $L launch ea "eafull r9 alias hunt" > $EO/launch.log 2>&1
MY=$(sed -n 's/^pid \([0-9]*\) .*/\1/p' $EO/launch.log)
if [ -n "$MY" ] && [ "$(cat xemu.pid 2>/dev/null)" = "$MY" ]; then
  sleep 35
  S=ea_nebel; mkdir -p $EO/$S; W="$(cygpath -w $EO/$S)"
  mine && python ref.py hmp "loadvm $S" >> $EO/launch.log 2>&1; sleep 4
  mine && python ref.py hmp "loadvm $S" >> $EO/launch.log 2>&1; sleep 4
  mine && timeout 120 python ea_walk.py "$W\walk.log" -67.42,17.36 >> $EO/$S/run.out 2>&1
  mine && timeout 60 python ea_face.py -50.84,28.54 >> $EO/$S/run.out 2>&1
  mine && python ref.py seq "look:$W\a_pre.jpg" >> $EO/launch.log 2>&1
  mine && timeout 200 python $EO/ea_alias_trace9.py "$W" nebA >> $EO/$S/run.out 2>&1
  mine && python ref.py seq "look:$W\z_end.jpg" >> $EO/launch.log 2>&1
  S=ea_vantage; mkdir -p $EO/$S; W="$(cygpath -w $EO/$S)"
  mine && python ref.py hmp "loadvm $S" >> $EO/launch.log 2>&1; sleep 4
  mine && python ref.py hmp "loadvm $S" >> $EO/launch.log 2>&1; sleep 4
  mine && timeout 60 python ea_face.py 40,82 >> $EO/$S/run.out 2>&1
  mine && python ref.py seq "look:$W\a_pre.jpg" >> $EO/launch.log 2>&1
  mine && timeout 200 python $EO/ea_alias_trace9.py "$W" pz >> $EO/$S/run.out 2>&1
  mine && python ref.py seq "look:$W\z_end.jpg" >> $EO/launch.log 2>&1
  mine && sh $L close >> $EO/launch.log 2>&1
fi
echo done > $EO/done.txt
python -I /h/hzm_work/screen_slot.py release eafull
