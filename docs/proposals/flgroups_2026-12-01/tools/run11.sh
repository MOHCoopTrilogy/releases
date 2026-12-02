#!/bin/bash
# [flgroups] 1_1 long logged run crossing the start triggers + the MG nest (1 muted client, private homes, 13391/13392)
cd /h/hzm_work/flgroups
python -I /h/hzm_work/anvil/tools/heavy.py acquire flgroups 60 "flgroups game run fl 1_1 (1 client, muted)" 2>&1 | tail -1
python -I /h/hzm_work/screen_slot.py acquire flgroups 30 "flgroups FL MG crew + groups 1_1 (1 client, muted)" 2>&1 | tail -1
TAG=${1:-a1}
FG_CLS="${FG_CLS:-SoldierA_MachineGunNest TransHangout_SoldierTalker1 TransHangout_SoldierListener1 SoldierB_Roamer SoldierC_Roamer}" \
FG_TRIG=4 FG_MAN=15 FG_NEST=${FG_NEST:-120} FG_T1=1100 FG_T2=400 \
  timeout 1700 python -u -I tools/grouptest.py $TAG 1_1 > out/test_$TAG.out 2>&1; echo rc=$? >> out/test_$TAG.out
python -I /h/hzm_work/screen_slot.py release flgroups
python -I /h/hzm_work/anvil/tools/heavy.py release flgroups | tail -1
echo TEST_DONE
