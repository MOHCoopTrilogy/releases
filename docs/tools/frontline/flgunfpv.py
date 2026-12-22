"""[flgerguns 2026-12-22, user: option B "b is fine"] FIRST-PERSON stand-ins of the converted Frontline German guns.

The disc meshes of these guns are the AI-held low-poly models: seen from 30 cm in first person they read as featureless
shapes beside the stock guns. The user chose: the player's own first-person view draws the mod's STOCK mesh of that gun in
the Frontline colours; third person (other players, your own 3P camera) and the dropped / world gun keep the disc model.

What the converter writes for each gun in FPV (on the player's PC, into the converted guns pak, never shipped):
  * models/weapons/byo/<stub>_fpv.tik - the stub's own shipped setup block (the stock mesh = the base look) with the
    toned shaders coop_fpv_fl_<shader> (shipped by the mod: scripts/coop_fpv_fl.shader + textures/coop_fpv/fl/, the
    mod's own HD textures re-toned to numbers, no disc pixels), the converted gun's tiki-local client sound aliases (the
    disc's fire still plays in first person) and the same `$include` body (same anim list -> the entity's frame indices
    stay valid when cgame swaps the model);
  * in scripts/hzm_adssights_byo_fl.txt, INSTEAD of the fitted-mesh sight row:
        fpmodel models/weapons/byo/<stub>.tik models/weapons/byo/<stub>_fpv.tik     (cgame CG_AdsByoFpModel, engine flgerguns-eng)
        alias   models/weapons/byo/<stub>_fpv.tik <base tik> "<name>" "<base name>"
    so the sight picture, aimed and hip clips are the stock gun's own (the stub's alias row in hzm_adssights_stub.txt
    already sends <stub>.tik to the base gun; the second alias does the same for the stand-in's own tiki name, which the
    cgame ADS code reads after the swap).
Without the engine support the fpmodel row is an unknown keyword to an older cgame: CG_AdsByoParse stops reading THAT
file at it ("rest of the file skipped"), so the fpmodel rows are written LAST in the file, after every sight row.
"""
import re

# key -> {stock shader: toned shader}; surfaces whose stock shader is not listed keep it (clip, belt: brass, not the gun)
FPV = {
    "fl_kar98": {"KAR98": "coop_fpv_fl_kar98"},
    "fl_enfield": {"enfield": "coop_fpv_fl_enfield", "enfieldcull": "coop_fpv_fl_enfieldcull"},
    "fl_sten": {"sten_smg": "coop_fpv_fl_sten_smg"},
    "fl_mg42p": {"mg42": "coop_fpv_fl_mg42"},
}
# the base tiki / base weapon name of each (the stub alias rows say the same; gen_disc_stubs.py)
BASE = {"fl_kar98": ("models/weapons/kar98.tik", "Mauser KAR 98K"),
        "fl_enfield": ("models/weapons/enfield.tik", "Lee-Enfield"),
        "fl_sten": ("models/weapons/sten.tik", "Sten Mark II"),
        "fl_mg42p": ("models/weapons/mg42portable.tik", "MG42")}


def _setup_block(stub_tik):
    m = re.search(r"(?ms)^setup\s*\{.*?^\}", stub_tik)
    if not m:
        raise ValueError("stub has no setup block")
    return m.group(0)


def patch(key, cfg, files, vfs):
    """-> (files, fp_rows): files with the fitted-mesh sight row dropped and the stand-in tik added; the rows to append
    LAST to the rows file. Keys outside FPV come back untouched with no rows."""
    if key not in FPV:
        return files, []
    stub = cfg["stub"]
    tikp = "models/weapons/byo/%s.tik" % stub
    shipped = (vfs.read(tikp) or b"").decode("latin-1")        # the mod's shipped stub (the base look, ours)
    setup = _setup_block(shipped)
    for old, new in FPV[key].items():
        setup, n = re.subn(r"(?mi)(\bshader\s+)%s\b" % re.escape(old), r"\g<1>%s" % new, setup)
        if not n:
            raise ValueError("%s: stock shader %s not in the stub setup" % (key, old))
    conv = files[tikp].decode("latin-1")
    # the converted tik's tiki-local client aliases (the disc fire): its init/client block between setup and the body
    cl = re.search(r"(?ms)^init\s*\{\s*client\s*\{.*?^\}", conv)
    inc = re.search(r"(?m)^\$include\s+\S+", conv)
    fpv = ["TIKI",
           "// HZM coop discguns [flgerguns]: CONVERTED on this PC (never shipped). The FIRST-PERSON stand-in of %s: the" % tikp,
           "// mod's stock mesh in the Frontline colours (user 2026-12-22, option B). Drawn only in the player's own view",
           "// (cgame fpmodel row); third person and the dropped gun keep the disc model.",
           setup, ""]
    if cl:
        fpv += [cl.group(0), ""]
    fpv += [inc.group(0), ""]
    files["models/weapons/byo/%s_fpv.tik" % stub] = "\n".join(fpv).encode()
    files.pop("_row", None)            # the stand-in aims as the base gun: the stub alias row, not a fitted-mesh row
    bt, bn = BASE[key]
    rows = ['alias models/weapons/byo/%s_fpv.tik %s "%s" "%s"' % (stub, bt, cfg["name"], bn),
            "fpmodel %s models/weapons/byo/%s_fpv.tik" % (tikp, stub)]
    return files, rows
