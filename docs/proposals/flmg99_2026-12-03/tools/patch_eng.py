"""[flmg99] engine patch: TurretGun coop_flmgscripted / coop_flmgshot + sv_hzmFlMg ROM cvar (run once on wt_flmg99_eng)"""
import sys
R = r"H:/hzm_work/wt_flmg99_eng/code/fgame/"


def sub(path, old, new, count=1):
    t = open(R + path, newline="").read()
    if t.count(old) != count:
        raise SystemExit("%s: %r found %d times" % (path, old[:60], t.count(old)))
    t = t.replace(old, new)
    open(R + path, "w", newline="").write(t)


NL = "\r\n" if b"\r\n" in open(R + "weapturret.cpp", "rb").read(4000) else "\n"
NLh = "\r\n" if b"\r\n" in open(R + "weapturret.h", "rb").read(4000) else "\n"
NLg = "\r\n" if b"\r\n" in open(R + "g_main.cpp", "rb").read(4000) else "\n"


def L(s, nl):
    return s.replace("\n", nl)


# header: the flag and the two handlers
sub("weapturret.h", "    bool              m_bCoopAiBelt;" + NLh,
    "    bool              m_bCoopAiBelt;" + NLh +
    "    bool              m_bCoopFlMgScripted; // HZM coop [flmg99] AI rounds only on coop_flmgshot (FL disc clip marks)" + NLh)
sub("weapturret.h", "    void EventCoopAiBelt(Event *ev);" + NLh,
    "    void EventCoopAiBelt(Event *ev);" + NLh +
    "    void EventCoopFlMgScripted(Event *ev); // HZM coop [flmg99]" + NLh +
    "    void EventCoopFlMgShot(Event *ev);     // HZM coop [flmg99]" + NLh)

# events
sub("weapturret.cpp", "Event EV_Turret_CoopHeatRates" + NL, L("""Event EV_Turret_CoopFlMgScripted
(
    "coop_flmgscripted",
    EV_DEFAULT,
    "i",
    "state",
    "HZM coop [flmg99]: 1 = an AI gunner's rounds leave only on coop_flmgshot (a Frontline disc soldier's fire clip "
    "marks); the burst state still runs (it picks his fire / idle anim script), no AI heat. 0 = as before",
    EV_NORMAL
);
Event EV_Turret_CoopFlMgShot
(
    "coop_flmgshot",
    EV_DEFAULT,
    NULL,
    NULL,
    "HZM coop [flmg99]: one AI round now (coop_flmgscripted guns with a live actor gunner only; else nothing)",
    EV_NORMAL
);
Event EV_Turret_CoopHeatRates
""", NL))
sub("weapturret.cpp", "    {&EV_Turret_CoopAiBelt,           &TurretGun::EventCoopAiBelt            }," + NL,
    "    {&EV_Turret_CoopAiBelt,           &TurretGun::EventCoopAiBelt            }," + NL +
    "    {&EV_Turret_CoopFlMgScripted,     &TurretGun::EventCoopFlMgScripted      }," + NL +
    "    {&EV_Turret_CoopFlMgShot,         &TurretGun::EventCoopFlMgShot          }," + NL)
sub("weapturret.cpp", "    m_bCoopAiBelt     = false;" + NL,
    "    m_bCoopAiBelt     = false;" + NL + "    m_bCoopFlMgScripted = false; // HZM coop [flmg99]" + NL)
sub("weapturret.cpp", "void TurretGun::EventCoopRestPitch(Event *ev)" + NL, L("""// HZM coop [flmg99 2026-12-03] a Frontline disc gunner (anim/fl_mg.scr, FL FIDELITY AN44): the disc fires the gun on
// the fire clip's 0xc804 marks (event 125 -> bi_1a(gun)), not on a burst timer. Scripted: AI_DoFiring keeps its burst
// state (IsFiring picks mg42_shoot.scr / mg42_idle.scr) and its aim, but its own rounds and heat are off; each mark
// sends coop_flmgshot. Only an AI owner is affected: a player on the gun runs P_ThinkActive as always.
void TurretGun::EventCoopFlMgScripted(Event *ev)
{
    m_bCoopFlMgScripted = ev->GetInteger(1) != 0;
    if (m_bCoopFlMgScripted) {
        m_bOverheated = false;
        m_fHeat       = 0.0f;
    }
}

void TurretGun::EventCoopFlMgShot(Event *ev)
{
    float  fSavedDamage;
    Vector vSavedSpread;
    float  fBonus;

    if (!m_bCoopFlMgScripted || !owner || !owner->IsSubclassOfActor() || owner->IsDead()) {
        return;
    }
    // the same AI scale as every AI round (coop_mg42AiDamage, coop spread bonus), for this shot only
    fSavedDamage               = bulletdamage[FIRE_PRIMARY];
    bulletdamage[FIRE_PRIMARY] = fSavedDamage * HZM_AiTurretDamageScale();
    vSavedSpread               = m_vAIBulletSpread[FIRE_PRIMARY];
    fBonus                     = HZM_AiTurretSpreadBonus();
    m_vAIBulletSpread[FIRE_PRIMARY][0] += fBonus;
    m_vAIBulletSpread[FIRE_PRIMARY][1] += fBonus;
    Fire(FIRE_PRIMARY);
    m_vAIBulletSpread[FIRE_PRIMARY] = vSavedSpread;
    bulletdamage[FIRE_PRIMARY]      = fSavedDamage;
}

void TurretGun::EventCoopRestPitch(Event *ev)
""", NL))

# AI_DoFiring: no heat, no own rounds while scripted
sub("weapturret.cpp", "    if (!HZM_AiTurretOverheatEnabled()) {" + NL,
    "    if (!HZM_AiTurretOverheatEnabled() || m_bCoopFlMgScripted) { // HZM coop [flmg99] scripted: no AI heat" + NL)
sub("weapturret.cpp", "        if (IsFiring() && ReadyToFire(FIRE_PRIMARY)) {" + NL,
    "        if (IsFiring() && ReadyToFire(FIRE_PRIMARY) && !m_bCoopFlMgScripted) { // HZM coop [flmg99]" + NL)
sub("weapturret.cpp", "        if (m_bCoopAiBelt && !ReadyToFire(FIRE_PRIMARY, qfalse)) {" + NL,
    "        if (m_bCoopFlMgScripted) {" + NL +
    "            goto coop_rof_skip; // HZM coop [flmg99] the rounds come from coop_flmgshot; the burst timing below still runs" + NL +
    "        }" + NL +
    "        if (m_bCoopAiBelt && !ReadyToFire(FIRE_PRIMARY, qfalse)) {" + NL)

# gate cvar
sub("g_main.cpp", 'coop_faceanim exists (FL face layer)' + NLg,
    'coop_faceanim exists (FL face layer)' + NLg +
    '    gi.Cvar_Get("sv_hzmFlMg", "1", CVAR_ROM); // HZM coop [flmg99]: TurretGun coop_flmgscripted / coop_flmgshot (FL disc gunners)' + NLg)
print("patched")
