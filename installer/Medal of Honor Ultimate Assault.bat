@echo off
rem Starts Medal of Honor Ultimate Assault. For the no-installer download: keep this file next to openmohaa.exe.
rem "+set com_target_game 2" is what loads the mod and both expansion packs. Without it only plain Allied Assault starts.
rem Older graphics card? Put a space and  +set cl_renderer opengl1  at the end of the line that begins with "start".
if not exist "%~dp0openmohaa.exe" (
  echo openmohaa.exe is not next to this file.
  echo Unzip all parts of the download into your game folder, then start this file from there.
  pause
  exit /b 1
)
start "" /D "%~dp0." "%~dp0openmohaa.exe" +set com_target_game 2 %*
