#!/bin/bash
# [flgroups] game.dll of branch flgroups-eng (coop_nofacewall), one heavy job
cd /h/hzm_work/wt_flgroups_eng
python -I /h/hzm_work/anvil/tools/heavy.py acquire flgroupseng 40 "flgroups game.dll build (flgroups-eng)" 2>&1 | tail -1
mkdir -p .cmake && cd .cmake
cmake -G "Visual Studio 18 2026" -A x64 -DUSE_RENDERER_DLOPEN=ON -DFLEX_EXECUTABLE=C:/ProgramData/chocolatey/bin/win_flex.exe -DBISON_EXECUTABLE=C:/ProgramData/chocolatey/bin/win_bison.exe "-DOPENAL_INCLUDE_DIR=C:/mohaa-coop-dev/openmohaa-hzm/code/thirdparty/openal-soft-1.24.3/include" "-DOPENAL_LIBRARY=G:/GOG/Medal of Honor - Allied Assault War Chest/OpenAL32.dll" .. > /h/hzm_work/flgroups/out/eng_cfg.log 2>&1; echo cfg=$?
cmake --build . --config Release --target fgame -- -m:2 > /h/hzm_work/flgroups/out/eng_build.log 2>&1; echo build=$?
python -I /h/hzm_work/anvil/tools/heavy.py release flgroupseng | tail -1
ls -la code/server/fgame/Release/game.dll
echo BUILD_DONE
