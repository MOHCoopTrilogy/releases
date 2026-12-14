P = r"H:\hzm_work\eafull\eng\code\cgame\cg_modelanim.c"
s = open(P, encoding="latin-1", newline="").read()
for a, b in (("            static int lastPrint;", "            static int lastPrint[EA_TREAD_SLOTS];"),
             ("            if (cg.time - lastPrint > 1000 || cg.time < lastPrint) {", "            if (cg.time - lastPrint[slot] > 1000 || cg.time < lastPrint[slot]) {"),
             ("                lastPrint = cg.time;", "                lastPrint[slot] = cg.time;")):
    assert s.count(a) == 1, a
    s = s.replace(a, b)
open(P, "w", encoding="latin-1", newline="").write(s)
print("ok")
