"""flshaderchk - refuse a converted pak whose shader text the renderer would reject (our code).

ParseShader (renderergl1/gl2 tr_shader.c) returns false on an unknown GENERAL keyword ("WARNING: unknown general
shader parameter") and ParseStage on an unknown stage keyword ("WARNING: unknown parameter"): the whole shader is
then DEFAULTED and draws its plain image - a silent texture fail (EA agent 2026-12-16, a shader-level `nofog`).
check(files) scans every scripts/*.shader the converter wrote against the keywords BOTH renderers accept and
raises ShaderError listing the offenders, so such a pak is never written.

The keyword sets are the stricmp/stricmpn tokens of ParseShader / ParseStage in openmohaa-hzm (gl1 and gl2): a
keyword only one renderer knows is refused too, because a player may run either.
"""
import re

GENERAL = set("back backside backsided clamptime cull deformvertexes disable entitymergable force32bit front "
              "frontside frontsided light nomerge nomipmaps none nopicmip oriented parallel parallel_oriented "
              "parallel_upright polygonoffset portal portalsky skyparms sort spritegen spritescale surfaceparm "
              "tesssize twosided".split())
# gl2 alone also knows fogparms, q3gl2_*; "front*" are gl2-only too, but they never reach a converted shader
STAGE = set("$lightmap $whiteimage alphafunc alphagen animmap animmaponce animmapphase blendfunc depthfunc depthmask "
            "depthwrite map nextbundle nocolormask nocolorwrite nodepthmask nodepthtest nodepthwrite nofog nomipmaps "
            "nopicmip rgbgen tcgen tcmod texgen ifcvar ifcvarnot".split())


class ShaderError(RuntimeError):
    pass


def _known(kw, stage):
    k = kw.lower()
    if stage:
        return k in STAGE or k.startswith("clampmap")       # clampmap / clampmapx / clampmapy: an 8-char prefix
    return k in GENERAL or k.startswith("qer") or k.startswith("q3map")


def scan(text):
    """[(shader, keyword, is_stage)] for the first token of every line inside a shader body / stage"""
    text = re.sub(r"//[^\n]*", "", text)
    out = []
    depth, name = 0, None
    for line in text.splitlines():
        first = True
        for t in re.findall(r"\{|\}|[^\s{}]+", line):
            if t == "{":
                depth += 1
                first = True
                continue
            if t == "}":
                depth -= 1
                first = True
                continue
            if depth == 0:
                name = t
            elif depth in (1, 2) and first:
                out.append((name, t, depth == 2))
            first = False
    return out


def check(files):
    """files: {pak path: bytes}. Returns the number of shaders checked; raises ShaderError on any unknown keyword"""
    bad, names = [], set()
    for path, data in files.items():
        if not path.lower().endswith(".shader"):
            continue
        for sh, kw, st in scan(data.decode("latin-1")):
            names.add(sh)
            if not _known(kw, st):
                bad.append("%s: %s '%s' (%s)" % (path, "stage keyword" if st else "general keyword", kw, sh))
    if bad:
        raise ShaderError("%d shader keyword(s) the renderer rejects (the shader would be DEFAULTED):\n  %s"
                          % (len(bad), "\n  ".join(bad[:40])))
    return len(names)
