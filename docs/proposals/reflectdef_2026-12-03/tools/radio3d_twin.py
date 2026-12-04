"""radio3d_twin.py - rebuild ONE 3D attic radio menu (ui/hzm_radio3d_<r>.urc in zzzzzzzzzzzzzz_hzm_menus3d.pk3) from its
regenerated flat radio menu (ui/hzm_radio_<r>.urc), without the bake / Blender inputs make_stage3.py needs.

make_stage3.py (docs/proposals/kickoff_2026-10-18/menus3d) derives each 3D twin from the flat radio menu by a fixed text
transform: rename the menu, clear the background, rewrite the zoom-out pops into the attic's fly-back, gate the 2D
backdrop art off while ui_hzmRad3d is set, and insert a Scene3D (the radio close-up) plus the fade-in overlay labels
in front of the first resource. Everything that transform takes from the bake (the shelf pose, the scene and overlay
block) is already IN the shipped twin, so it is read back from there. The transform is then proved on the OLD flat
menu (it must reproduce the shipped twin byte for byte) before it is applied to the new one.

    python -I radio3d_twin.py <radio> <old flat urc> <shipped 3D urc> <new flat urc> <out 3D urc>
"""
import re
import sys

POPRE = re.compile(r"set ui_hzmRadZoom 1; globalwidgetcommand [^\"]*?uiafter 0\.45 set ui_hzmRadZoom 0; popmenu (\d)")


def rd(p):
    return open(p, encoding="latin-1", newline="").read().replace("\r\n", "\n")


def params(twin):
    m = re.search(r"globalwidgetcommand atticscene scenefly 0\.6 ([-0-9. ]+?); uiafter 0\.25 popmenu", twin)
    shelf = m.group(1)
    a = twin.index("resource\nScene3D")
    # the block runs up to the first resource that is neither the scene nor an overlay label
    pos = a
    while True:
        nxt = twin.index("resource\n", pos + 1)
        head = twin[nxt:nxt + 200]
        if 'name "rov_' not in head:
            return shelf, twin[a:nxt]
        pos = nxt


def transform(r, s, shelf, block):
    s = s.replace('menu "hzm_radio_%s" ' % r, 'menu "hzm_radio3d_%s" ' % r, 1)
    assert 'menu "hzm_radio3d_%s" ' % r in s
    if r == "video":
        s = s.replace('stuffcommand "seta ui_menuRoom 0"', 'stuffcommand "seta ui_menuRoom 0; seta ui_atticMain 0"')
    s = s.replace("bgcolor 0 0 0 1\nborderstyle NONE\nbgfill 0 0 0 1", "bgcolor 0 0 0 0\nborderstyle NONE\nbgfill 0 0 0 0", 1)
    s, n = POPRE.subn(r"set ui_hzmRadFade 3; uiafter 0.07 set ui_hzmRadFade 2; uiafter 0.14 set ui_hzmRadFade 1; uiafter 0.21 set ui_hzmRadFade 0; uiafter 0.25 set ui_atcStop 1; uiafter 0.26 globalwidgetcommand atticscene scenefly 0.6 " + shelf + r"; uiafter 0.25 popmenu \1; uiafter 0.3 set ui_hzmRad3d 0", s)
    assert n >= 3, n

    def gate(m):
        blk = m.group(0)
        if 'shader "hzm_rd_bd_' not in blk:
            return blk
        return re.sub(r'enabledcvar "([^"]*)"', lambda e: 'enabledcvar "%s ui_hzmRad3d!=1"' % e.group(1), blk, count=1)
    s = re.sub(r"resource\nLabel\n\{.*?\n\}\n", gate, s, flags=re.S)
    return s.replace("\nresource\n", "\n" + block + "resource\n", 1)


def add_pages(r, block, flat):
    """make_stage3 writes 8 fade-in overlay labels per radio page (rov_<c|s>_<page>_<1..4>, shader hzm_rdov_<r>_p<page>),
    page after page. A page the new flat menu has and the shipped twin does not (2026-12-03: GRAPHICS page 3,
    REFLECTIONS) gets the last page's 8 labels with the page index swapped - same rects, alphas and fade steps."""
    have = sorted({int(k) for k in re.findall(r'name "rov_c_(\d+)_1"', block)})
    want = sorted({int(k) for k in re.findall(r"hzm_rd_bd_rs_%s_p(\d+)_c" % r, flat)})
    last = have[-1]
    labs = re.findall(r'resource\nLabel\n\{\n\tname "rov_[cs]_%d_\d".*?\n\}\n' % last, block, flags=re.S)
    assert len(labs) == 8, len(labs)
    for k in want:
        if k in have:
            continue
        block += "".join(lb.replace("rov_c_%d_" % last, "rov_c_%d_" % k).replace("rov_s_%d_" % last, "rov_s_%d_" % k)
                         .replace("hzm_rdov_%s_p%d" % (r, last), "hzm_rdov_%s_p%d" % (r, k))
                         .replace("ui_hzmRadPage==%d" % last, "ui_hzmRadPage==%d" % k) for lb in labs)
        print("overlay labels: page %d added (from page %d)" % (k, last))
    return block


def main():
    r, old2, twin, new2, out = sys.argv[1:6]
    t = rd(twin)
    shelf, block = params(t)
    proof = transform(r, rd(old2), shelf, block)
    if proof != t:
        import difflib
        print("\n".join(list(difflib.unified_diff(t.splitlines(), proof.splitlines(), lineterm="", n=1))[:40]))
        raise SystemExit("the transform does not reproduce the shipped twin from the old flat menu - stop")
    print("proof: old flat menu -> shipped twin, byte-identical")
    open(out, "w", encoding="latin-1", newline="\n").write(transform(r, rd(new2), shelf, add_pages(r, block, rd(new2))))
    print("wrote", out)


if __name__ == "__main__":
    main()
