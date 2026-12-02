#!/bin/bash
# [flgroups] 1_3 long logged run crossing the start triggers, then the code-73 springs (ambushers, leaning men) and the
# balcony men (turn fix, hit machine), 1 muted client, private homes, ports 13391/13392
cd /h/hzm_work/flgroups
python -I /h/hzm_work/anvil/tools/heavy.py acquire flgroups 60 "flgroups game run fl 1_3 (1 client, muted)" 2>&1 | tail -1
python -I /h/hzm_work/screen_slot.py acquire flgroups 30 "flgroups FL groups 1_3 (1 client, muted)" 2>&1 | tail -1
TAG=${1:-b1}
FG_CLS="SoldierA_Balcony Talk_Generic Worker_Soldier_Hammer Worker_Soldier_ScrewDriver Worker_Soldier_WallPanel Worker_Supervisor LeaningTableNazi SoldierB_Roamer SoldierC_Roamer" \
FG_CLS2="SoldierA_Balcony LeaningTableNazi EnemyCornerAmbush_Left EnemyCornerAmbush_Right EnemyLowObjAmbush" \
FG_HIT="SoldierA_Balcony" FG_TRIG=4 FG_MAN=${FG_MAN:-12} FG_MAN2=${FG_MAN2:-40} FG_T1=1100 FG_T2=700 \
  timeout 1900 python -u -I tools/grouptest.py $TAG 1_3 > out/test_$TAG.out 2>&1; echo rc=$? >> out/test_$TAG.out
python -I /h/hzm_work/screen_slot.py release flgroups
python -I /h/hzm_work/anvil/tools/heavy.py release flgroups | tail -1
echo TEST_DONE
