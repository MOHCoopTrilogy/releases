"""flsnd: build only the given guns-pak keys (upscale off) from a converter tree -> print the tik + list sound files.
usage: python -I -B gunsone.py <root> <outdir> key [key..]"""
import sys, os, tempfile
root, outd = sys.argv[1], sys.argv[2]
sys.path.insert(0, root + "/docs/tools/frontline")
sys.path.append(r"C:\Users\curry\AppData\Roaming\Python\Python314\site-packages")
sys.path.insert(1, r"H:\hzm_work\flsnd\audit")
import common, flguns
GOG = r"G:\GOG\Medal of Honor - Allied Assault War Chest"
VGM = r"H:\hzm_work\frontline_tools\hzmconv_release\dist\hzmconv\tools\vgmstream\vgmstream-cli.exe"
os.environ.setdefault("HZM_MOD_ROOT", r"H:\hzm_work\flsnd\mod")
files, rep = flguns.build_files(common.FL_ISO, tempfile.mkdtemp(prefix="flg1_"), GOG,
                                progress=lambda **kv: print("progress", kv), opts={"upscale": False, "vgm": VGM, "keys": sys.argv[3:]})
os.makedirs(outd, exist_ok=True)
for n, b in sorted(files.items()):
    if n.startswith("sound/") or n.endswith(".tik"):
        p = os.path.join(outd, n.replace("/", "_"))
        open(p, "wb").write(b)
        print(n, len(b))
import zipfile
if os.environ.get("GUNS_PK3"):
    with zipfile.ZipFile(os.environ["GUNS_PK3"], "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in sorted(files.items()):
            z.writestr(n, b)
    print("pk3", os.environ["GUNS_PK3"], len(files))
