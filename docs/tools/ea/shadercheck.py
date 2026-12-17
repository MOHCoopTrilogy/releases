"""shadercheck.py - a converted shader must parse in BOTH renderers. An unknown general parameter or stage keyword makes
ParseShader / ParseStage return qfalse and the WHOLE shader is DEFAULTED (gl2 tr_shader.c:3107 / :2147, gl1 :2657):
it draws as its plain image and nothing warns but one console line. [eawire 2026-12-17] The EA wet smears wrote 'nofog'
at shader level (a stage keyword) and all three became white-framed rectangles. The word lists are shaderkw.json,
generated from the engine source by shaderkw_gen.py.

check(text) -> [problems]; assert_ok(text, what) raises SystemExit on any. Numbers, file names and vectors are not
checked; directives and the word right after blendFunc / rgbGen / alphaGen / tcGen / tcMod / deformVertexes /
surfaceparm / sort / alphaFunc are."""
import json, os, re

_KW = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "shaderkw.json")))["both"]
_W = {k: set(v) for k, v in _KW.items()}
_PREFIX_GENERAL = ("q3map", "qer")
_VALUE = {   # stage directive -> the word sets its next token may come from
    "blendfunc": ("ParseStage", "NameToSrcBlendMode", "NameToDstBlendMode"),
    "rgbgen": ("ParseStage",), "alphagen": ("ParseStage",), "tcgen": ("ParseStage",),
    "tcmod": ("ParseTexMod",), "alphafunc": ("ParseStage", "NameToAFunc"),
}
# surfaceparm is not checked: an unknown one is skipped silently by the renderer (MOHAA's surface types - metal, wood,
# grill ... - are compiler / game words), never DEFAULTED
_GVALUE = {"deformvertexes": ("ParseDeform",), "sort": ("ParseSort",)}


def _num(t):
    return re.fullmatch(r"[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?", t) is not None


def _ok(t, groups):
    return any(t in _W.get(g, ()) or any(t.startswith(x) for x in _W.get(g + ":prefix", ())) for g in groups)


def check(text):
    out, name, depth = [], None, 0
    text = re.sub(r"//[^\n]*", "", text)
    for line in text.splitlines():
        toks = re.findall(r'"[^"]*"|\S+', line)
        i = 0
        while i < len(toks):
            t = toks[i]
            if t == "{":
                depth += 1; i += 1; continue
            if t == "}":
                depth -= 1; i += 1
                if depth == 0: name = None
                continue
            lt = t.lower()
            if depth == 0:
                name = t; i += 1; continue
            if depth == 1:
                if not (_ok(lt, ("ParseShader",)) or lt.startswith(_PREFIX_GENERAL)):
                    out.append("%s: general '%s' rejected (shader DEFAULTED)" % (name, t))
                elif lt in _GVALUE and i + 1 < len(toks):
                    v = toks[i + 1].lower()
                    if not _num(v) and not _ok(v, _GVALUE[lt]):
                        out.append("%s: %s '%s' not known (ignored by the renderer)" % (name, t, toks[i + 1]))
            elif depth == 2:
                # ParseVector takes no parentheses: in 'rgbGen const ( r g b )' it reads '(' as 0 and two numbers, and the
                # stage loop then reads 'b' and ')' as keywords: DEFAULTED (the mod's coop_scope_glass_* lenses)
                if "(" in toks[i + 1:] or ")" in toks[i + 1:]:
                    out.append("%s: stage line '%s' has a standalone parenthesis (shader DEFAULTED)" % (name, line.strip()))
                if not _ok(lt, ("ParseStage",)):
                    out.append("%s: stage '%s' rejected (shader DEFAULTED)" % (name, t))
                elif lt in _VALUE and i + 1 < len(toks):
                    v = toks[i + 1].lower()
                    if not _num(v) and not _ok(v, _VALUE[lt]):
                        out.append("%s: %s '%s' not known (substituted / ignored by the renderer)" % (name, t, toks[i + 1]))
            # one directive per line: its arguments run to the line's end or the next brace
            i += 1
            while i < len(toks) and toks[i] not in ("{", "}"):
                i += 1
    if depth != 0:
        out.append("unbalanced braces (depth %d at end)" % depth)
    return out


def assert_ok(text, what="shader"):
    bad = check(text)
    if bad:
        raise SystemExit("shadercheck: %d problem(s) in %s - the engine would DEFAULT these shaders:\n  %s"
                         % (len(bad), what, "\n  ".join(bad[:40])))


if __name__ == "__main__":
    import sys, zipfile
    for p in sys.argv[1:]:
        z = zipfile.ZipFile(p)
        for n in z.namelist():
            if n.endswith(".shader"):
                b = check(z.read(n).decode("latin-1"))
                print(p, n, len(b)); [print("   ", x) for x in b[:60]]
