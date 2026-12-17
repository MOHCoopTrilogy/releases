"""shaderkw_gen.py <openmohaa-hzm root> -> shaderkw.json: the shader words BOTH renderers' parsers accept (renderergl1 and
renderergl2 tr_shader.c), per parser function, for shadercheck.py. Re-run when a renderer learns a new keyword. [eawire]"""
import json, os, re, sys
FUNCS = ("ParseShader", "ParseStage", "ParseTexMod", "ParseDeform", "ParseWaveForm", "ParseSort", "NameToSrcBlendMode",
         "NameToDstBlendMode", "NameToAFunc", "NameToGenFunc")


def words(src):
    # function name -> every string literal a token is compared with inside that function
    out, cur = {}, None
    for line in src.splitlines():
        if line.strip().startswith("//"):
            continue
        m = re.match(r"^(?:static\s+)?\w+\s*\*?\s*(\w+)\s*\(", line)
        if m and not line.rstrip().endswith(";"):
            cur = m.group(1)
        if cur in FUNCS:
            for w in re.findall(r'stricmp\s*\(\s*\w+\s*,\s*"([^"]+)"', line):
                out.setdefault(cur, set()).add(w.lower())
            # Q_stricmpn(token, "word", n): a PREFIX match (clampmap matches clampmapx / clampmapy)
            for w, n in re.findall(r'stricmpn\s*\(\s*\w+\s*,\s*"([^"]+)"\s*,\s*(\d+)', line):
                out.setdefault(cur + ":prefix", set()).add(w.lower()[:int(n)])
    m = re.search(r"infoParm_t\s+infoParms\[\]\s*=\s*\{(.*?)\n\};", src, re.S)
    out["surfaceparm"] = {w.lower() for w in re.findall(r'\{\s*"([^"]+)"', m.group(1))} if m else set()
    return out


root = sys.argv[1]
sets = [words(open(os.path.join(root, "code", r, "tr_shader.c"), encoding="latin-1").read()) for r in ("renderergl1", "renderergl2")]
both = {k: sorted(sets[0].get(k, set()) & sets[1].get(k, set())) for k in set(sets[0]) | set(sets[1])}
only = {r: {k: sorted(s.get(k, set()) - sets[1 - i].get(k, set())) for k in s} for i, (r, s) in enumerate(zip(("gl1", "gl2"), sets))}
json.dump({"both": both, "only": only}, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "shaderkw.json"), "w"), indent=0)
print({k: len(v) for k, v in both.items()})
