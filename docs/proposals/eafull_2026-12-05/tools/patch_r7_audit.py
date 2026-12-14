p = r"H:\hzm_work\eafull\audit\ea_audit.py"
s = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
a = '''    rule = RULES.get(tn) or RULES.get(hx)
    if rule:'''
b = '''    # [eafull r7] (EA FIDELITY C330 / C331) rig entry / exit definitions, per instance: {e4b5ae33 crc32 of a state name of the
    # rig's graph, 276d2c08 -> the RuntimeRigDefinitionType (id = crc32 of the rig name, its 6452bcfe = the graph)}
    if tn in ("RuntimeRigEntryDefinitionType", "RuntimeRigExitDefinitionType"):
        import eanav, eagraph  # noqa: E401
        if not RIGC:
            RIGC["st"] = {gid: {(zlib.crc32(nm_.encode()) & 0xffffffff): nm_ for _s, nm_, _c, _l in rows_ if nm_}
                          for gid, rows_ in eagraph.state_clips(d).items()}
            RIGC["g"] = {}
            for p_, cid_, typ_, sz_ in eanav.chunks(d):
                if typ_ == (zlib.crc32(b"RuntimeRigDefinitionType") & 0xffffffff):
                    g_ = eanav._tlv(d, p_).get(0x6452bcfe, (0, b""))[1]
                    RIGC["g"][cid_] = struct.unpack_from("<I", g_, 0)[0] if len(g_) >= 4 else None
            RIGC["nm"] = {zlib.crc32(x_) & 0xffffffff: x_.decode() for x_ in set(re.findall(rb"(?:amb_ics|RTR)_[A-Za-z0-9_]+", d))}
        f_ = eanav._tlv(d, p)
        st_ = struct.unpack("<I", f_[0xe4b5ae33][1][:4])[0] if 0xe4b5ae33 in f_ else None
        rd_ = struct.unpack_from("<I", f_[0x276d2c08][1], 0)[0] if 0x276d2c08 in f_ else None
        gid_ = RIGC["g"].get(rd_)
        sn_ = RIGC["st"].get(gid_, {}).get(st_, "%08x" % (st_ or 0))
        rn_ = RIGC["nm"].get(rd_, "%08x" % (rd_ or 0))
        kind_ = "entry" if "Entry" in tn else "exit"
        ev_ = anchor(r"RIG_IO_OUT", T)
        if rn_.startswith("amb_ics_") and ev_:
            k_, n_ = "C", "ICS scene %s %s %s: played through level.ea_rigIo (maps/coop_ea_1_11.scr ea_rig_in / ea_rig_out)" % (
                rn_, kind_, sn_)
        elif gid_ in (0x02bea96a, 0xae13bfa3):
            k_, n_ = "D", "mounted gun %s %s: converted (ea_mmg_%s, labels fixed C331), not played: the mount seats him at once" % (
                kind_, sn_, "enter" if kind_ == "entry" else "exit")
        elif gid_ == 0x6c9b378b and sn_ in ("COVER_STAND_ENTER_CENTER", "COVER_STAND_ENTER_LEFT", "COVER_STAND_ENTER_RIGHT",
                                            "COVER_STAND_ENTER_STAND", "COVER_STAND_EXIT_CENTER", "COVER_STAND_EXIT_LEFT",
                                            "COVER_STAND_EXIT_RIGHT"):
            k_, n_ = "C", "cover point %s %s: anim/ea_cover.scr run-ins / stand entry / exits (C78b, C120, C169)" % (kind_, sn_)
        elif gid_ == 0xcf90d793:
            k_, n_ = "C", "grenade reaction %s %s: anim/grenadekick.scr / grenadereturn.scr (C153, C167)" % (kind_, sn_)
        elif gid_ == 0x9ccf1b09:
            k_, n_ = "NA", "prone rig %s %s: the Prone graph is never started on the disc (neverclean prone proof)" % (kind_, sn_)
        elif gid_ == 0x9930d76b:
            k_, n_ = "C", "base rig %s %s: the plain stand state = the soldier's own stand (no clip of its own)" % (kind_, sn_)
        else:
            k_, n_ = "D", "%s %s %s: decoded, not wired (melee: C168 rule; cover CROUCH / EXIT_STAND)" % (rn_, kind_, sn_)
        add(f, uid, "chunk", tn, "%08x" % cid, sz, k_, 0 if k_ == "NA" else 1, "" if k_ in ("C", "NA") else "L",
            ("A " + ev_) if (ev_ and k_ == "C") else "K", n_)
        continue
    rule = RULES.get(tn) or RULES.get(hx)
    if rule:'''
a2 = a.replace("\n", nl)
assert s.count(a2) == 1
s = s.replace(a2, b.replace("\n", nl))
a3 = "clip_used = set(int(h, 16) for h in TR[\"clips\"])"
assert s.count(a3) == 1
s = s.replace(a3, a3 + nl + "RIGC = {}      # [eafull r7] rig entry / exit decode cache")
open(p, "w", encoding="utf-8", newline="").write(s)
print("ok")
