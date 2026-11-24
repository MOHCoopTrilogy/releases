"""burn_p1_testpak.py - Phase 1 TEST pak for a private client (never shipped, never the user's install).

    python burn_p1_testpak.py      -> H:/hzm_work/burning/paks/p1/  (the burn pak + zzzzzzzzzzzzzzzzzz_burn_test.pk3)

The test pak carries the working-tree copies of every script the burning feature touches (they beat the deployed
code pak from the client's homepath), the generated scream aliases, and global/burn_p1.scr: spawn a German at the
sf_run look target and ignite him through coop_mod/burning.scr::ignite exactly as a fire would.
"""
import os, shutil, zipfile

MOD = r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod"
OUT = r"H:\hzm_work\burning\paks\p1"
FILES = ["coop_mod/burning.scr", "coop_mod/main.scr", "coop_mod/aihandler.scr", "coop_mod/officer.scr",
         "coop_mod/blastreact.scr", "global/pain.scr", "ubersound/coop_burn.scr"]
SCR = r"""// burn_p1.scr - Phase 1 test overlay (private client only)
spawn:
	if(level.burn_a != NIL && level.burn_a != NULL){ level.burn_a remove }
	waitframe
	local.x = int( getcvar "sf_lx" )
	local.y = int( getcvar "sf_ly" )
	local.gz = int( getcvar "sf_gz" )
	local.g = trace ( local.x local.y ( local.gz + 600 ) ) ( local.x local.y ( local.gz - 1200 ) ) 1
	local.os = local.x + " " + local.y + " " + ( local.g[2] + 1 )
	local.a = spawn models/human/german_wehrmact_soldier.tik "origin" local.os
	level.burn_a = local.a
	waitframe
	local.yaw = float( getcvar "burn_yaw" )
	local.a.angles = ( 0 local.yaw 0 )
	println ( "^~^~^ BURNP1 spawn " + local.os + " team " + local.a.team )
	wait float( getcvar "burn_delay" )
	if( local.a != NULL ){
		level.coop_burnNextAny = 0
		thread coop_mod/burning.scr::ignite local.a $player[1] "test"
	}
end
"""


def main():
    os.makedirs(OUT, exist_ok=True)
    shutil.copy2(os.path.join(MOD, "zzzzzzzzzzzzzzzzz_coop_burn.pk3"), os.path.join(OUT, "zzzzzzzzzzzzzzzzz_coop_burn.pk3"))
    p = os.path.join(OUT, "zzzzzzzzzzzzzzzzzz_burn_test.pk3")
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        for f in FILES:
            z.write(os.path.join(MOD, f.replace("/", os.sep)), f)
        z.writestr("global/burn_p1.scr", SCR)
    print("wrote", OUT)


main()
