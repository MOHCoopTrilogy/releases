#!/bin/bash
# [flbehav] grenade reactions + alert/curious machines in game, one level per call (1 muted client, audio to a WAV only)
cd /h/hzm_work/flbehav
TAG=${1:-g1}; export FF_LV=${2:-1_3}
python -I /h/hzm_work/anvil/tools/heavy.py acquire flbehavgame 30 "flbehav grenade/mood test $FF_LV (1 client, wav only)" 2>&1 | tail -1
python -I /h/hzm_work/screen_slot.py acquire flbehav 15 "flbehav FL grenade + mood test $FF_LV (1 client, muted, audio to WAV)" 2>&1 | tail -1
timeout 1200 python -u -I tools/flgren_test.py $TAG after > out/gren_${TAG}.out 2>&1; echo rc=$? >> out/gren_${TAG}.out
python -I /h/hzm_work/screen_slot.py release flbehav
python -I /h/hzm_work/anvil/tools/heavy.py release flbehavgame | tail -1
echo GREN_DONE
