#!/usr/bin/env python3
"""[flgroups 2026-12-01] engine patch (openmohaa-hzm, branch flgroups-eng): Actor 'coop_nofacewall 0|1' - skip
DontFaceWall for this actor. MOHAA's balcony attack think ends in PostThink(true) -> DontFaceWall, which turns a man
whose facing points at a wall back to the open side; a Frontline balcony man faces his target wherever it is (b1 1088
14102 turn). Advertised by sv_hzmFlNoDfw 1 (ROM) so a script calls it only on a game.dll that has it.
usage: patch_eng_nodfw.py <engine root>"""
import os
import sys

R = sys.argv[1]
F = os.path.join(R, "code", "fgame")


def rep(path, a, b):
    p = os.path.join(F, path)
    raw = open(p, "rb").read()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8")
    if crlf:
        s = s.replace("\r\n", "\n")
    if b in s:
        print("already", path)
        return
    if s.count(a) != 1:
        raise SystemExit("anchor %d in %s: %r" % (s.count(a), path, a[:60]))
    s = s.replace(a, b)
    if crlf:
        s = s.replace("\n", "\r\n")
    open(p, "wb").write(s.encode("utf-8"))
    print("patched", path)


rep("actor.h", "    bool  m_bHzmGunSeat;\n",
    "    bool  m_bHzmGunSeat;\n"
    "    // HZM coop [flgroups 2026-12-01] coop_nofacewall: DontFaceWall skipped (a disc balcony man faces his target)\n"
    "    bool  m_bHzmNoDfw;\n")
rep("actor.h", "    void             EventSetTurretSeat(Event *ev);\n",
    "    void             EventSetTurretSeat(Event *ev);\n"
    "    void             EventSetNoFaceWall(Event *ev); // HZM coop [flgroups]\n")
rep("actor.cpp", "    {&EV_Actor_SetTurretSeat,                 &Actor::EventSetTurretSeat                },\n",
    "    {&EV_Actor_SetTurretSeat,                 &Actor::EventSetTurretSeat                },\n"
    "    {&EV_Actor_SetNoFaceWall,                 &Actor::EventSetNoFaceWall                }, // HZM coop [flgroups]\n")
rep("actor.cpp", "Event EV_Actor_SetBalconyHeight\n(\n",
    "// HZM coop [flgroups 2026-12-01] a Frontline balcony man turns to face his target even when that faces a wall\n"
    "Event EV_Actor_SetNoFaceWall\n(\n    \"coop_nofacewall\",\n    EV_DEFAULT,\n    \"i\",\n    \"on\",\n"
    "    \"1 = this actor's think never turns him away from a wall he faces (DontFaceWall skipped), 0 = stock\",\n"
    "    EV_NORMAL\n);\n"
    "Event EV_Actor_SetBalconyHeight\n(\n")
rep("actor.cpp", "    m_bHzmGunSeat        = false;\n",
    "    m_bHzmGunSeat        = false;\n"
    "    m_bHzmNoDfw          = false; // HZM coop [flgroups]\n")
rep("actor.cpp", "void Actor::DontFaceWall(void)\n{\n",
    "void Actor::DontFaceWall(void)\n{\n"
    "    if (m_bHzmNoDfw) { // HZM coop [flgroups 2026-12-01] coop_nofacewall\n"
    "        m_eDontFaceWallMode = 0;\n"
    "        return;\n"
    "    }\n")
rep("actor.cpp", "void Actor::EventSetTurretSeat(Event *ev)\n{\n",
    "void Actor::EventSetNoFaceWall(Event *ev)\n{\n"
    "    // HZM coop [flgroups 2026-12-01]\n"
    "    m_bHzmNoDfw = ev->NumArgs() < 1 || ev->GetInteger(1) != 0;\n"
    "}\n\n"
    "void Actor::EventSetTurretSeat(Event *ev)\n{\n")
rep("g_main.cpp", "    gi.Cvar_Get(\"sv_hzmFlStop\", \"1\", CVAR_ROM);",
    "    gi.Cvar_Get(\"sv_hzmFlNoDfw\", \"1\", CVAR_ROM); // HZM coop [flgroups]: 1 coop_nofacewall (balcony man faces his target)\n"
    "    gi.Cvar_Get(\"sv_hzmFlStop\", \"1\", CVAR_ROM);")
print("done")
