#!/bin/bash
# [flanvil] FL_HITPOSE on: skeletor-cache tour + hit-variant film on 1_3, 1 muted client on the test display
cd /h/hzm_work/flanvil
python -I /h/hzm_work/anvil/tools/heavy.py acquire flanvilgame 40 "flanvil game run fl 1_3 (1 client, muted)" 2>&1 | tail -1
python -I /h/hzm_work/screen_slot.py acquire flanvil 25 "flanvil FL hit variants 1_3 (1 client, muted)" 2>&1 | tail -1
TAG=${1:-h1}; LV=${2:-1_3}
FH_START="-5863 -6019 -185" timeout 1700 python -u -I tools/flhit_test.py $TAG $LV > out/test_${TAG}_$LV.out 2>&1; echo rc=$? >> out/test_${TAG}_$LV.out
python -I /h/hzm_work/screen_slot.py release flanvil
python -I /h/hzm_work/anvil/tools/heavy.py release flanvilgame | tail -1
echo TEST_DONE
