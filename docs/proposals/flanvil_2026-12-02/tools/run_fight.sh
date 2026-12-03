#!/bin/bash
# [flanvil] real-fight check, one mode per call (the screen slot caps a hold at 15 min):
#   run_fight.sh <tag> after   (conv pak; audio, fight, h20, stagger)     run_fight.sh <tag> before   (1.10.97.1 pak; audio)
cd /h/hzm_work/flanvil
TAG=${1:-f1}; MODE=${2:-after}
python -I /h/hzm_work/anvil/tools/heavy.py acquire flanvilgame 30 "flanvil fight test ${FF_LV:-1_3} $MODE (1 client, wav only)" 2>&1 | tail -1
python -I /h/hzm_work/screen_slot.py acquire flanvil 15 "flanvil FL fight test ${FF_LV:-1_3} $MODE (1 client, audio to WAV only, muted)" 2>&1 | tail -1
timeout 1500 python -u -I tools/flfight_test.py $TAG $MODE > out/fight_${TAG}_$MODE.out 2>&1; echo rc=$? >> out/fight_${TAG}_$MODE.out
python -I /h/hzm_work/screen_slot.py release flanvil
python -I /h/hzm_work/anvil/tools/heavy.py release flanvilgame | tail -1
echo FIGHT_DONE $MODE
