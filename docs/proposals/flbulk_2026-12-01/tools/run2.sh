#!/bin/bash
# [flbulk] 1_3 tour rerun on ports 13171/13172 (12961 collided with the EA agent's harness)
cd /h/hzm_work/flbulk
python -I /h/hzm_work/anvil/tools/heavy.py acquire flbulk 20 "flbulk game tour fl 1_3 (1 client, muted)" 2>&1 | tail -1
python -I /h/hzm_work/screen_slot.py acquire flbulk 15 "flbulk FL class machines tour 1_3 (1 client, muted)" 2>&1 | tail -1
TOUR_CLS="SoldierA_Balcony Worker_Soldier_Hammer Worker_Soldier_ScrewDriver Worker_Soldier_WallPanel Worker_Supervisor LeaningTableNazi EnemyCornerAmbush_Left EnemyCornerAmbush_Right EnemyLowObjAmbush" \
TOUR_CLS2="SoldierA_Balcony" TOUR_DWELL=14 TOUR_DWELL2=35 TOUR_T1=560 TOUR_T2=170 \
  timeout 850 python -u -I tools/animtestb.py t3 1_3 tour > out/test_t3.out 2>&1; echo rc=$? >> out/test_t3.out
cp run/srvhome/maintt/qconsole.log out/t3_srv_qconsole.log
python -I /h/hzm_work/screen_slot.py release flbulk
python -I /h/hzm_work/anvil/tools/heavy.py release flbulk | tail -1
echo TEST_DONE
