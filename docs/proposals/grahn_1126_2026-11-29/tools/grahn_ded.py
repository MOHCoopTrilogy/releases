"""grahn_ded.py - headless dedicated boot of m5l3 with the bug-11699/11700 overlay: proves cover.scr and maps/m5l3.scr
compile and coop init runs on a dedicated server (SOURCE_OF_TRUTH 'Headless verification'). Private dir, own port.
    python grahn_ded.py <secs>
"""
import os, shutil, subprocess, sys, time, zipfile
sys.path.insert(0, r"C:\mohaa-coop-dev\docs\tools")
import harness_window as hw  # noqa: E402

SECS = int(sys.argv[1]) if len(sys.argv) > 1 else 100
GOG = r"G:\GOG\Medal of Honor - Allied Assault War Chest"
LIVE = r"G:\mohaa-gl2"
D = r"G:\mohaa-grahn1126-ded"
HOME = os.path.join(D, "home")
MT = os.path.join(HOME, "maintt")
MOD = r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod"
os.makedirs(MT, exist_ok=True)
for fn in ("omohaaded.exe", "game.dll", "OpenAL64.dll", "SDL2.dll"):
    shutil.copy2(os.path.join(LIVE, fn), os.path.join(D, fn))
for fn in os.listdir(MT):
    if fn.endswith(".pk3") or fn == "qconsole.log":
        os.remove(os.path.join(MT, fn))
with zipfile.ZipFile(os.path.join(MT, "zzzzzzzzzzzzzzzzzzzzzz_grahn_test.pk3"), "w", zipfile.ZIP_DEFLATED) as z:
    for rel in ("coop_mod/cover.scr", "maps/m5l3.scr"):
        z.write(os.path.join(MOD, rel.replace("/", os.sep)), rel)
open(os.path.join(MT, "grahn_ded.cfg"), "w", newline="\n").write(
    "set developer 1\nset sv_maxclients 4\nset g_gametype 2\nset coop_dbno 1\nset debug 1\nmap m5l3\n")
args = [os.path.join(D, "omohaaded.exe"), "+set", "com_target_game", "2", "+set", "dedicated", "1", "+set", "fs_basepath", GOG,
        "+set", "fs_homepath", HOME, "+set", "net_port", "12995", "+set", "sv_maxclients", "4", "+set", "g_gametype", "2",
        "+set", "logfile", "2", "+set", "developer", "1", "+exec", "grahn_ded.cfg"]
p = subprocess.Popen(args, cwd=D, **hw.popen_kwargs())
try:
    time.sleep(SECS)
finally:
    p.kill()
print("killed", p.pid)
