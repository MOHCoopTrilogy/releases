"""sf_sbs.py - side-by-side comparison videos for the fire A/B (PLAN 6c), at the clips' own 60 fps.

    python sf_sbs.py <out.mp4> <panel> [<panel> ...] [--h 540] [--secs 9]
    panel = "<video>|<x0,y0,x1,y1>|<t0 seconds>|<label>"

Each panel is cropped to its box, scaled to the same height, labelled, cut to the same length from its own t0 and
placed left to right; output H.264 crf 16, 60 fps (a 30 fps source is shown with each frame held twice - nothing
is interpolated). Also prints the shot start times found in an sf_run.py run log when given --log <qconsole.log>
(time of each "SFRUN <variant> <shot> start" after the demo's "record").
"""
import re
import subprocess
import sys

FONT = "C\\:/Windows/Fonts/arialbd.ttf"


def shot_times(log):
    t0, out = None, []
    for ln in open(log, encoding="latin-1", errors="replace"):
        m = re.match(r"\[(\d+-\d+-\d+ (\d+):(\d+):(\d+))", ln)
        if not m:
            continue
        s = int(m.group(2)) * 3600 + int(m.group(3)) * 60 + int(m.group(4))
        if t0 is None and re.search(r"sv_record: recording|\[REC\] recording", ln):
            t0 = s
        m2 = re.search(r"SFRUN (\w+) (\w+) start", ln)
        if m2 and t0 is not None:
            out.append((m2.group(2), s - t0))
    return out


def main():
    a = sys.argv[1:]
    if a[0] == "--log":
        for n, t in shot_times(a[1]):
            print("%-24s %4d s" % (n, t))
        return
    out = a[0]
    H = int(a[a.index("--h") + 1]) if "--h" in a else 540
    secs = float(a[a.index("--secs") + 1]) if "--secs" in a else 9.0
    panels = [p for p in a[1:] if p.count("|") == 3]
    ins, fl = [], []
    for i, p in enumerate(panels):
        v, box, t0, label = p.split("|")
        x0, y0, x1, y1 = (int(x) for x in box.split(","))
        ins += ["-ss", t0, "-t", str(secs), "-i", v]
        fl.append("[%d:v]fps=60,crop=%d:%d:%d:%d,scale=-2:%d:flags=lanczos,setsar=1,"
                  "drawtext=fontfile='%s':text='%s':x=12:y=10:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.55:"
                  "boxborderw=6[p%d]" % (i, x1 - x0, y1 - y0, x0, y0, H, FONT, label.replace(":", "\\:"), i))
    fl.append("%shstack=inputs=%d[o]" % ("".join("[p%d]" % i for i in range(len(panels))), len(panels)) if len(panels) > 1
              else "[p0]copy[o]")
    cmd = ["ffmpeg", "-loglevel", "error", "-y"] + ins + ["-filter_complex", ";".join(fl), "-map", "[o]", "-r", "60",
                                                          "-c:v", "libx264", "-preset", "slow", "-crf", "16",
                                                          "-pix_fmt", "yuv420p", "-threads", "2", out]
    subprocess.run(cmd, check=True)
    print("wrote", out)


if __name__ == "__main__":
    main()
