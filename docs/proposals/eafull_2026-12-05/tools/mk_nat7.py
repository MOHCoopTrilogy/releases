s = open("nat_eafull.py", encoding="utf-8").read()
a = r'|EAICSPOSE) (\d+) ([^\n]*)")'
assert s.count(a) == 1
s = s.replace(a, r'|EAICSPOSE|EARIGIO) (\d+) ([^\n]*)")')
a = 'evs = [(m.group(1), m.group(2)) for m in EV.finditer(new) if m.group(1) not in ("EAFSHOT", "EAPAUSE")]'
assert s.count(a) == 1
s = s.replace(a, a + '\n            if os.environ.get("QA_ONLY"):\n                evs = [e_ for e_ in evs if e_[0] in os.environ["QA_ONLY"].split(",")]')
a = "burst_until = time.time() + 2.5"
assert s.count(a) == 1
s = s.replace(a, 'burst_until = time.time() + float(os.environ.get("QA_BURST", "2.5"))')
open("nat7.py", "w", encoding="utf-8").write(s)
print("ok")
