"""[flmg99] mod hooks: anim/mg42_idle.scr, anim/mg42_shoot.scr (minimal), CRLF for the new files"""
R = r"H:/hzm_work/wt_flmg99_mod/"


def sub(fn, old, new):
    t = open(R + fn, newline="").read()
    old = old.replace("\n", "\r\n")
    new = new.replace("\n", "\r\n")
    if t.count(old) != 1:
        raise SystemExit("%s: found %d: %r" % (fn, t.count(old), old[:80]))
    open(R + fn, "w", newline="").write(t.replace(old, new))


def crlf(fn):
    t = open(R + fn, newline="").read().replace("\r\n", "\n").replace("\n", "\r\n")
    open(R + fn, "w", newline="").write(t)


for f in ("anim/fl_mg.scr", "anim/fl_mgeng.scr"):
    crlf(f)

sub("anim/mg42_idle.scr", """if (self.fm_drv == 1 && self.fl_cls == "SoldierA_MachineGunNest")
{
	goto fl_crew_idle
}
""", """if (self.fm_drv == 1 && self.fl_cls == "SoldierA_MachineGunNest")
{
	goto fl_crew_idle
}
//[flmg99 2026-12-03] a Frontline disc soldier the claim rule put on a gun plays SoldierA_Roamer's gun machine: alert
//776 / 777 or 2963-2965, the pause between bursts 826 / 2966 (anim/fl_mg.scr, FL FIDELITY AN44)
if (self.flmg == 1)
{
	goto fl_mg_idle
}
""")
sub("anim/mg42_idle.scr", """self setaimmotionanim local.a local.a local.a
self waittill flaggedanimdone
goto fl_crew_idle
""", """self setaimmotionanim local.a local.a local.a
self waittill flaggedanimdone
goto fl_crew_idle

//[flmg99 2026-12-03] the disc gun machine: one clip per pass (NIL = the stock idle)
fl_mg_idle:
self.painhandler = anim/fl_mg.scr::pain
self.deathhandler = anim/fl_mg.scr::killed
local.a = waitthread anim/fl_mg.scr::idleclip
if (local.a == NIL)
{
	self setaimmotionanim MG42_crouch_idle MG42_stand_idle MG42_high_idle
	self waittill flaggedanimdone
	goto fl_mg_idle
}
self setaimmotionanim local.a local.a local.a
self waittill flaggedanimdone
goto fl_mg_idle
""")

sub("anim/mg42_shoot.scr", """//[flgroups 2026-12-01] a Sealed Orders nest gunner fires with his family's fire clip 784""",
    """//[flmg99 2026-12-03] a Frontline disc soldier on a gun fires with SoldierA_Roamer's fire clip 784 / 2967 (b1 983 /
//985); its 0xc804 marks fire the gun (anim/fl_mg.scr, FL FIDELITY AN44)
if (self.flmg == 1)
{
	local.a = waitthread anim/fl_mg.scr::fireclip
	if (local.a != NIL)
	{
		self.painhandler = anim/fl_mg.scr::pain
		self.deathhandler = anim/fl_mg.scr::killed
		self.blendtime = 0.10
		self setaimmotionanim local.a local.a local.a
		self waittill flaggedanimdone
		end
	}
}

//[flgroups 2026-12-01] a Sealed Orders nest gunner fires with his family's fire clip 784""")
sub("anim/mg42_shoot.scr", """			println ("^~^~^ FLCREWSEEN " + self.entnum + " " + self.fl_cls + " root " + self.fm_root + " clip 784 state " + self.fm_s + " (turret fire)")
		}
""", """			println ("^~^~^ FLCREWSEEN " + self.entnum + " " + self.fl_cls + " root " + self.fm_root + " clip 784 state " + self.fm_s + " (turret fire)")
		}
		//[flmg99 2026-12-03] the gun fires on 784's 0xc804 marks (event 125 -> bi_1a(gun); FL FIDELITY AN28 (a), AN45)
		waitthread anim/fl_mg.scr::nestmarks
""")
print("ok")
