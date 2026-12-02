"""[flbulk] behaviour-1 state graph of a class listing (inline-arg cbsdis format): per state its PLAYANIMATION ids and
setstate targets; families = connected groups reached from 'root' states (no literal setstate into them inside b1).
usage: fam.py <listing.lst> <inv tsv> [behaviour=1]  -> prints families with their D / C ids"""
import sys, re, collections

lst, invp = sys.argv[1], sys.argv[2]
want = int(sys.argv[3]) if len(sys.argv) > 3 else 1
conv = collections.defaultdict(set)
for l in list(open(invp))[1:]:
    f = l.rstrip("\n").split("\t")
    conv[int(f[3])].add(f[2])
beh, cur = None, None
anims = collections.defaultdict(list)
succ = collections.defaultdict(set)
varset = set()
PA = "PLAYANIMATION"
pend = None
for ln in open(lst, encoding="latin-1"):
    if pend is not None:
        m2 = re.match(r"\s+[0-9a-f]+\s+\(left on stack\) (.+)$", ln)
        if m2:
            pend.append(m2.group(1).strip()); continue
        nums = [x for x in pend if x.isdigit()]
        if nums and cur is not None:
            anims[cur].append(int(nums[0]))
        pend = None
    if re.search(r"(PLAYANIMATION|%s)\(\)" % PA, ln):
        pend = []; continue
    m = re.match(r"; ==== behaviour (\d+)", ln)
    if m:
        beh = int(m.group(1)); cur = None; continue
    if beh != want:
        continue
    m = re.match(r"L[0-9a-f]+:\s*; state (\d+) ", ln)
    if m:
        cur = int(m.group(1)); continue
    if cur is None:
        continue
    m = re.search(r"(?:PLAYANIMATION|%s)\(([^)]+)\)" % PA, ln)
    if m:
        a = [x.strip() for x in m.group(1).split(",")]
        if a and not a[0].isdigit() and len(a) > 3:
            a = a[1:]
        if a and a[0].isdigit():
            anims[cur].append(int(a[0]))
    for m in re.finditer(r"setstate (\S+)", ln):
        t = m.group(1)
        if t.isdigit():
            succ[cur].add(int(t))
        else:
            varset.add((cur, t))
pred = collections.defaultdict(set)
for s, ts in succ.items():
    for t in ts:
        if t != s:
            pred[t].add(s)
states = set(anims) | set(succ) | set(pred)
roots = sorted(s for s in states if not pred[s])
seen = {}
for r in roots:
    st = [r]
    while st:
        s = st.pop()
        if s in seen:
            continue
        seen[s] = r
        st.extend(succ[s])
for r in sorted(states):
    if r in seen:
        continue
    st = [r]
    while st:
        x = st.pop()
        if x in seen:
            continue
        seen[x] = r
        st.extend(succ[x])
fams = collections.defaultdict(list)
for s, r in seen.items():
    fams[r].append(s)
def tag(i):
    c = conv.get(i, set())
    return "%d%s" % (i, "" if c == {"C"} else "*" if "D" in c and "C" not in c else "~" if c else "?")
for r in sorted(fams):
    ss = sorted(fams[r])
    ids = []
    for s in ss:
        ids += anims.get(s, [])
    if not ids:
        continue
    nd = sum(1 for i in set(ids) if "C" not in conv.get(i, set()))
    print("root %d  states %d-%d (%d)  ids %d, unconverted %d: %s" % (r, ss[0], ss[-1], len(ss), len(set(ids)), nd,
          " ".join(tag(i) for i in sorted(set(ids)))))
print("var setstates:", sorted(varset)[:40])
