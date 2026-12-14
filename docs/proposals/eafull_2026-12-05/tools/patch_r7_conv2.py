"""eafull r7 converter patch 2: rig entry / exit end offsets (the clips stand in the rig's own frame)."""
p = r"H:\hzm_work\eafull\root\docs\tools\ea\eaanimconv.py"
s = open(p, encoding="utf-8", newline="").read()


def rep(a, b):
    global s
    if s.count(a) != 1:
        raise SystemExit("nomatch " + a[:70])
    s = s.replace(a, b)


rep('''            clipinfo[alias] = (bank.clip(h)["duration"], (frs[-1]["Bip01 pos"][0] - frs[0]["Bip01 pos"][0]) * 0.52,
                               (frs[-1]["Bip01 pos"][1] - frs[0]["Bip01 pos"][1]) * 0.52)''',
    '''            # [eafull r7] the clips stand in the rig's own frame (root motion against the bind pelvis, not re-based per
            # clip): +3 / +4 = where the pelvis ENDS against the model origin (the stand pelvis' -1.1 / 0.08 taken off)
            clipinfo[alias] = (bank.clip(h)["duration"], (frs[-1]["Bip01 pos"][0] - frs[0]["Bip01 pos"][0]) * 0.52,
                               (frs[-1]["Bip01 pos"][1] - frs[0]["Bip01 pos"][1]) * 0.52,
                               (frs[-1]["Bip01 pos"][0] + 1.1) * 0.52, (frs[-1]["Bip01 pos"][1] - 0.08) * 0.52)''')
rep('''                            t_, f_, l_ = clipinfo[al]''', '''                            t_, f_, l_, ef_, el_ = clipinfo[al]''')
rep('''                                         % (k_, j_ + 1, al, k_, j_ + 1, t_, k_, j_ + 1, f_, k_, j_ + 1, l_))''',
    '''                                         % (k_, j_ + 1, al, k_, j_ + 1, t_, k_, j_ + 1, f_, k_, j_ + 1, l_))
                            lines.append('\\tlevel.ea_rigIo["%sEF#%d"] = %.1f\\n\\tlevel.ea_rigIo["%sEL#%d"] = %.1f'
                                         % (k_, j_ + 1, ef_, k_, j_ + 1, el_))''')
rep('''# "F#k" / "L#k" the pelvis travel (world units, forward / left) the clip leaves him with. EA_RIGIO=0 = none''',
    '''# "F#k" / "L#k" the pelvis travel over the clip and "EF#k" / "EL#k" where the pelvis ends against the rig point (world
# units, forward / left; the clips are in the rig's frame). EA_RIGIO=0 = none''')
open(p, "w", encoding="utf-8", newline="").write(s)
print("ok")
