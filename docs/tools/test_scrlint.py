"""test_scrlint.py - scrlint must refuse a minus right after '(' (the game: "unexpected TOKEN_MINUS", the whole file does not load)
and must accept the same vector with a space, in comments and in strings.   python docs/tools/test_scrlint.py"""
import os, subprocess, sys, tempfile

LINT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scrlint.py")
CASES = [
    ("bad", 1, 'main:{\n\tlocal.mn = (-15.5 -15.5 0)\n}end\n'),
    ("good", 0, 'main:{\n\tlocal.mn = ( -15.5 -15.5 0 )\n\tprintln("(-1)")\t//(-1)\n}end\n'),
]
bad = 0
for name, want, text in CASES:
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, name + ".scr"), "w", newline="\n") as f:
            f.write(text)
        r = subprocess.run([sys.executable, LINT, d], capture_output=True, text=True)
    ok = r.returncode == want and (want == 0 or "minus right after" in r.stdout)
    print("ok  " if ok else "FAIL", name, "exit", r.returncode)
    bad += not ok
sys.exit(1 if bad else 0)
