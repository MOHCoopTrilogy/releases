"""[flbehav] behaviour-0 (the AI brain) of a Frontline soldier class, read from its cbsdis listing, as data: per state
its parent, entry / event / watcher blocks, and in each block the b1 requests (call L09aa(N) = event 36 -> b1 state N;
L09b7(N) = event 175 -> b1 N; L09c4 = event 123 -> b1 90), setstates, timers (REGISTERTIMEREVENT ticks, event),
voice requests (SENDEVENTSELF(37, k) -> b2 state k), face (bi_e0(k)), messages. usage: b0map.py <lst> <out.json>"""
import re, sys, json, collections
src, dst = sys.argv[1], sys.argv[2]
lines = open(src, encoding="latin-1").read().splitlines()
beh = None; states = {}; blocks = collections.OrderedDict(); cur = None; stcur = None
lab2blk = {}
for ln in lines:
    m = re.match(r"; ==== behaviour (\d+)", ln)
    if m:
        beh = int(m.group(1)); continue
    if beh != 0:
        continue
    m = re.match(r";   state (\d+): entry (L[0-9a-f]+)\s+parent-state (\S+)", ln)
    if m:
        stcur = int(m.group(1)); states[stcur] = {"entry": m.group(2), "parent": m.group(3), "ev": {}, "watch": []}; continue
    m = re.match(r";       on event (\d+) \(.*\) -> (L[0-9a-f]+)", ln)
    if m and stcur is not None:
        states[stcur]["ev"][int(m.group(1))] = m.group(2); continue
    m = re.match(r";       watcher (L[0-9a-f]+|none)\s+p1=0x([0-9a-f]+) p2=0x([0-9a-f]+)", ln)
    if m and stcur is not None:
        p2 = int(m.group(3), 16)
        states[stcur]["watch"].append({"lab": m.group(1), "p1": int(m.group(2), 16), "msg": p2 & 0xffff,
                                       "filter": (p2 >> 16) & 0xff})
        continue
    m = re.match(r"(L[0-9a-f]+):\s*;\s*(state (\d+) (entry|on event (\d+)|watcher)|function)?", ln)
    if m:
        cur = m.group(1)
        blocks.setdefault(cur, {"hdr": (m.group(2) or "").strip(), "ops": []})
        continue
    if cur and ln.strip() and not ln.startswith(";"):
        blocks[cur]["ops"].append(ln.strip())
# a block's code runs until the next state/function header: fold plain labels into the preceding header block
order = list(blocks)
own = {}
head = None
for l in order:
    h = blocks[l]["hdr"]
    if h:
        head = l
    own[l] = head
code = collections.defaultdict(list)
for l in order:
    code[own[l] or l].extend(blocks[l]["ops"])
def scan(ops):
    r = collections.defaultdict(list)
    for o in ops:
        s = re.sub(r"^[0-9a-f]{4}\s+", "", o)
        for k, pat in (("b1", r"call L09aa\((\w+)\)"), ("b1_175", r"call L09b7\((\w+)\)"), ("b1_90", r"call (L09c4)\("),
                       ("set", r"setstate (.+)$"), ("voice", r"SENDEVENTSELF\(37, (\w+)\)"), ("face", r"bi_e0\((\w+)\)"),
                       ("timer", r"REGISTERTIMEREVENT\(([^)]*)\)"), ("msg", r"SENDMESSAGE\(([^)]*)\)"),
                       ("self", r"SENDEVENTSELF\(((?!37,)[^)]*)\)"), ("ai", r"(AISETCOVERPOINT|REGISTERTARGETSEARCH|"
                       r"REGISTERTARGETCHECK|STOPTARGETCHECK|REGISTERMMGCHECK|AISENDFLAG)\(([^)]*)\)")):
            for mm in re.finditer(pat, s):
                r[k].append(" ".join(g for g in mm.groups() if g))
    return dict(r)
out = {}
for s, d in sorted(states.items()):
    e = {"parent": d["parent"], "entry": scan(code.get(d["entry"], [])), "ev": {}, "watch": []}
    for ev, l in d["ev"].items():
        e["ev"][ev] = scan(code.get(l, []))
    for w in d["watch"]:
        e["watch"].append(dict(w, **scan(code.get(w["lab"], []))))
    out[s] = e
json.dump(out, open(dst, "w"), indent=1)
for s, e in out.items():
    rq = e["entry"].get("b1", []) + [x for v in e["ev"].values() for x in v.get("b1", [])]
    print(s, "parent", e["parent"], "b1", rq, "set", e["entry"].get("set", []), "voice", e["entry"].get("voice", []))
