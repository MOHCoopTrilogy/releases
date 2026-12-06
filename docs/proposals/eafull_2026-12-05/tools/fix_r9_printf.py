P = r"H:\hzm_work\eafull\eng\code\cgame\cg_modelanim.c"
s = open(P, encoding="latin-1", newline="").read()
bad = 't %.3f\n", cent->currentState.number'
assert s.count(bad) == 1
s = s.replace(bad, 't %.3f\\n", cent->currentState.number')
open(P, "w", encoding="latin-1", newline="").write(s)
print("ok")
