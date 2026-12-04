#!/bin/bash
# [flmg99] in-game check, one level per call: FM_LV=1_3 run_test.sh <tag>
cd /h/hzm_work/flmg99
TAG=${1:-t1}
python -I /h/hzm_work/anvil/tools/heavy.py acquire flmg99game 30 "flmg99 MG crew test ${FM_LV:-1_3} (1 client, muted)" 2>&1 | tail -1
python -I /h/hzm_work/screen_slot.py acquire flmg99 20 "flmg99 FL MG crew test ${FM_LV:-1_3} (1 client, muted, in_gamepad 0)" 2>&1 | tail -1
timeout 1500 python -u -I tools/flmg_test.py $TAG > out/test_${TAG}_${FM_LV:-1_3}.out 2>&1; echo rc=$? >> out/test_${TAG}_${FM_LV:-1_3}.out
python -I /h/hzm_work/screen_slot.py release flmg99
python -I /h/hzm_work/anvil/tools/heavy.py release flmg99game | tail -1
echo TEST_DONE
