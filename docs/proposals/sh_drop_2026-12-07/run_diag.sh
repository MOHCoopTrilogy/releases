#!/bin/bash
# usage: run_diag.sh <tag> <terrain> <SD_VPS> <SD_DIAG> [paks...]  - own renderer build swapped in for the run only
export HZM_TEST_RES=1920x1080
tag=$1; ter=$2; export SD_VPS="$3"; export SD_DIAG="$4"; shift 4
python -I /h/hzm_work/screen_slot.py acquire shdrop 15 "shdrop t1l1 diag muted capped 60"
echo "shdrop $(date)" > /g/mohaa-shdrop/.inuse
cp -n /g/mohaa-shdrop/renderer_opengl2.dll /g/mohaa-shdrop/renderer_opengl2.live.dll
cp ../eng_build/code/renderercommon/renderergl2/Release/renderer_opengl2.dll /g/mohaa-shdrop/renderer_opengl2.dll
python diag_run.py $tag $ter "$@" > ../day/run_$tag.log 2>&1
cp /g/mohaa-shdrop/renderer_opengl2.live.dll /g/mohaa-shdrop/renderer_opengl2.dll
rm -f /g/mohaa-shdrop/.inuse
python -I /h/hzm_work/screen_slot.py release shdrop
echo DIAGDONE $tag
