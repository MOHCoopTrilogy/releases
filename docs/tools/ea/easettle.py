#!/usr/bin/env python3
"""The smart objects of 1_11 that fall down while the level runs: the XD_108 house corner.

Until 2026-12-13 the converter dropped its pieces itself and built the corner already fallen. The original shows otherwise
(reference run of the level, free camera, before and after its group 0x40097 was activated): the corner STANDS - roof peak,
beams and all - until the gag "Explosion" (GagTrigger07) activates it, then falls in well under a second behind its own
dust. Two of its three objects move, each as ONE rigid body; the third (the side wall) never does. Where they come to rest
was read from the running original's object matrices. The map script plays the fall (level.ea_pr_fall / ea_pr_fallang).
"""
import math

# sob: (offset of the object's origin in metres, (pitch, yaw, roll) at rest)
REST = {"XD_108_small": ((0.768, -0.683, -2.547), (-22.6, -2.5, 39.4)),
        "XD_108_large": ((0.013, -0.014, -1.355), (27.5, 8.2, 32.0))}


def at_rest(sob, tris, scale):
    """triangles around the object's origin (map units, scale units per metre) -> the same where it lies"""
    off, (p, y, r) = REST[sob]
    (sp, cp), (sy, cy), (sr, cr) = ((math.sin(math.radians(a)), math.cos(math.radians(a))) for a in (p, y, r))
    ax = ((cp * cy, cp * sy, -sp), (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, sr * cp),
          (cr * sp * cy + sr * sy, cr * sp * sy - sr * cy, cr * cp))
    return [tuple(tuple(sum(v[i] * ax[i][k] for i in range(3)) + off[k] * scale for k in range(3)) for v in t) for t in tris]


def falling(stream):
    """the smart objects with a '<sob>__falling' state in the level stream (1_11: XD_108_large, _small, _side)"""
    import re
    return sorted(set(m.group(1).decode("latin-1") for m in re.finditer(rb"(\w{2,40})__falling\b", stream)))
