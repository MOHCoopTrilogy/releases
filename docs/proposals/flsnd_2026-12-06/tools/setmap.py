r"""[flsnd 2026-12-06] for given GunBnk / ImpBnk / MovBnk files: every (module, set, index) -> stream, with each stream's
PCM sha1 / length / rate / silent.   setmap.py <DATA path> ..."""
import hashlib, os, subprocess, sys, tempfile, wave
sys.path.insert(0, r"H:\hzm_work\flsnd\root\docs\tools\frontline")
sys.path.insert(1, r"H:\hzm_work\flsnd\audit")
import common, flcore, flaudio
VGM = r"H:/hzm_work/frontline_tools/hzmconv_release/dist/hzmconv/tools/vgmstream/vgmstream-cli.exe"
disc = flcore.Disc(common.FL_ISO)
def pcm(buf, sub):
    fd, p = tempfile.mkstemp(suffix=".bnk"); os.write(fd, buf); os.close(fd); w = p + ".wav"
    try:
        subprocess.run([VGM, "-o", w, "-s", str(sub), p], capture_output=True, creationflags=0x08000000)
        with wave.open(w) as f_:
            fr = f_.readframes(f_.getnframes()); return hashlib.sha1(fr).hexdigest()[:10], round(f_.getnframes() / f_.getframerate(), 3), f_.getframerate(), not any(fr)
    except Exception as e:
        return None
    finally:
        for q in (p, w):
            if os.path.exists(q): os.remove(q)
for f in sys.argv[1:]:
    b = disc.read(f)
    tail = b[b.find(b"BNKl"):]
    live = flaudio.bnk_live_streams(b)       # slot -> stream
    for m in flaudio.aems_modules(b):
        for nd in flaudio.aems_graph(b, m["module"]).values():
            if nd["type"] != (4, 11):
                continue
            try:
                sl = flaudio.aems_set_slots(b, nd)
            except Exception:
                continue
            for i, s in enumerate(sl):
                st = live.get(s)
                print("%s\tm%d\tset 0x%x\tidx %d\tslot %s\tstream %s\t%s" % (os.path.basename(f), m["module"], nd["id"], i, s, st,
                                                                    pcm(tail, st) if st else "-"))
