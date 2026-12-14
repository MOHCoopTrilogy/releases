#!/bin/sh
# run_xtrace.sh <snapshot> <plan> <outdir> : flsnd xemu FL send trace (muted, test screen, solo). Screen slot; launch /
# close ONLY through xemu_safe_launch.sh; act only on our own pid (tools/xemu.pid). Copied from fltrace99/run_trace.sh.
SNAP=$1; PLAN=$2; O=$3
mkdir -p $O
L=/h/hzm_work/ref_xemu/xemu_safe_launch.sh
cd /h/hzm_work/ref_xemu/tools
export REF_GDB=4456
python -I /h/hzm_work/screen_slot.py acquire flsnd 15 "flsnd: xemu fl $SNAP send trace, solo (muted)" || exit 1
sh $L launch fl "flsnd $SNAP $PLAN" > $O/launch.log 2>&1
MY=$(sed -n 's/^pid \([0-9]*\) .*/\1/p' $O/launch.log)
if [ -z "$MY" ] || [ "$(cat xemu.pid 2>/dev/null)" != "$MY" ]; then
  echo "never launched" > $O/done.txt; python -I /h/hzm_work/screen_slot.py release flsnd; exit 2
fi
mine() { [ "$(cat xemu.pid 2>/dev/null)" = "$MY" ] && tasklist //FI "PID eq $MY" 2>/dev/null | grep -q -i xemu; }
sleep 35
mine && python ref.py hmp "loadvm $SNAP" >> $O/launch.log 2>&1
sleep 3
mine && python ref.py hmp "loadvm $SNAP" >> $O/launch.log 2>&1
sleep 3
mine && python ref.py seq "look:$(cygpath -w $O)\a_start.jpg" >> $O/launch.log 2>&1
mine && python /h/hzm_work/flsnd/tools/fl_snd_trace.py "$(cygpath -w $O)" $PLAN > $O/run.out 2>&1
mine && python ref.py seq "look:$(cygpath -w $O)\z_end.jpg" >> $O/launch.log 2>&1
mine && sh $L close >> $O/launch.log 2>&1
python -I /h/hzm_work/screen_slot.py release flsnd
echo done > $O/done.txt
