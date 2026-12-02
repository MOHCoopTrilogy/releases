#!/bin/bash
# [lipsync] xemu reference of the wounded gunner's line (mg_hurt, LSYN 10007): SOLO screen slot, no openmohaa running
L=/h/hzm_work/lipsync
python -I /h/hzm_work/anvil/tools/heavy.py acquire lipsync 25 "lipsync xemu reference (solo)" | tail -1
python -I /h/hzm_work/screen_slot.py acquire lipsync 15 "lipsync xemu talking gunner reference solo" | tail -1
export REF_GDB=4456
ok=0
for i in $(seq 1 24); do
  if tasklist | grep -qi "openmohaa\|omohaaded"; then sleep 30; continue; fi
  sh /h/hzm_work/ref_xemu/xemu_safe_launch.sh launch fl "lipsync gunner line close-up (solo)"; r=$?; echo "launch rc=$r"
  if [ $r = 0 ]; then ok=1; break; fi
  sleep 30
done
if [ $ok != 1 ]; then echo "no launch"; python -I /h/hzm_work/screen_slot.py release lipsync; python -I /h/hzm_work/anvil/tools/heavy.py release lipsync; echo XDONE; exit 1; fi
sleep 10
cd /h/hzm_work/ref_xemu/tools
# wreck_pre: player 11 m east of the wreck; to ~3 m east of the gunner (inside the 6.2 m gun range = his line), facing him
timeout 120 python -u $L/xlip.py $L/xemu/g2 wreck_pre 136.1,-74.15,-3.5 6658,-3561 18 > $L/xemu_g2.txt 2>&1; echo "xlip rc=$?"
sh /h/hzm_work/ref_xemu/xemu_safe_launch.sh close
python -I /h/hzm_work/screen_slot.py release lipsync | tail -1
python -I /h/hzm_work/anvil/tools/heavy.py release lipsync | tail -1
echo XDONE
