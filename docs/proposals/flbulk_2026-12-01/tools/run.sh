#!/bin/bash
# [flbulk] in-game tours: 1_3 then 1_1, one muted client, private homes (flbulk/run); screen slot + heavy lock
cd /h/hzm_work/flbulk
python -I /h/hzm_work/anvil/tools/heavy.py acquire flbulk 35 "flbulk game tours fl 1_3 + 1_1 (1 client, muted)" 2>&1 | tail -1
python -I /h/hzm_work/screen_slot.py acquire flbulk 15 "flbulk FL class machines tour 1_3 (1 client, muted)" 2>&1 | tail -1
TOUR_CLS="SoldierA_Balcony Worker_Soldier_Hammer Worker_Soldier_ScrewDriver Worker_Soldier_WallPanel Worker_Supervisor LeaningTableNazi EnemyCornerAmbush_Left EnemyCornerAmbush_Right EnemyLowObjAmbush SoldierB_Roamer SoldierC_Roamer" \
TOUR_CLS2="SoldierA_Balcony SoldierC_Roamer" TOUR_DWELL=16 TOUR_DWELL2=30 TOUR_T1=600 TOUR_T2=200 \
  timeout 840 python -u -I tools/animtestb.py t1 1_3 tour > out/test_t1.out 2>&1; echo rc=$? >> out/test_t1.out
python -I /h/hzm_work/screen_slot.py release flbulk
python -I /h/hzm_work/screen_slot.py acquire flbulk 15 "flbulk FL class machines tour 1_1 (1 client, muted)" 2>&1 | tail -1
TOUR_CLS="TransHangout_SoldierTalker1 SoldierB_Roamer SoldierC_Roamer" TOUR_CLS2="SoldierB_Roamer SoldierC_Roamer SoldierA_Roamer" \
TOUR_DWELL=30 TOUR_DWELL2=25 TOUR_T1=560 TOUR_T2=240 \
  timeout 840 python -u -I tools/animtestb.py t2 1_1 tour > out/test_t2.out 2>&1; echo rc=$? >> out/test_t2.out
python -I /h/hzm_work/screen_slot.py release flbulk
python -I /h/hzm_work/anvil/tools/heavy.py release flbulk | tail -1
echo TEST_DONE
