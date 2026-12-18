#!/usr/bin/env python3
"""MOH European Assault (Xbox) level reader for the BYO converter. Our own code, stdlib only.

Same interface as flcore.Level (Frontline), so flconvert.py drives both games:
  meshes()    -> dict(cell, draw, tex, verts, cols, uvs, tris)   (tex = texture key or None)
  texture(k)  -> shpx dict {name, w, h, type, rgba}
  collision() -> (name, verts, tris[(a, b, c, flags)])
  navpoints() / entities()

Sources inside DATA/1/<level>/ (reads the disc image in place, never writes it):
  asyncstr.rez  BRGR + LZSS (rez.py): CMPn/<l>_Art_cN.cpt (render, eacpt.py) + .rtc (symbols and
                relocations, eartc.py: mesh -> texture SHAPENAME), CMP0/<l>_C_C0.cdb (collision, eacdb.py)
  level_a.str   EAGL4 resident stream: the SHPX texture blocks, keyed by shape name.
"""
import os
import re
import struct

import rez
import eacpt
import eacdb
import eartc
import shpx
import eacptfx
from flcore import Disc  # noqa: F401  (same XDVDFS disc reader)


def level_dir(level):
    return f"DATA/{level.split('_')[0]}/{level}/"


FX_SHADERS = {"Moh4_Cpt_SubAlphaEnvMap": "wet", "Moh4_Cpt_Texture1AlphaMap": "flick", "Moh3_Cpt_Falloff_Texture1": "beam"}


class Level:
    def __init__(self, disc, level):
        self.disc, self.level = disc, level
        d = level_dir(level)
        data = disc.read(d + "asyncstr.rez")
        self.rez = {}
        for e in rez.entries(data):
            key = e[0].split("/data/", 1)[-1].split("/", 2)[-1]       # "CMP0/1_11_Art_c0.cpt"
            self.rez[key] = rez.payload(data, e)
        self.stream = disc.read(d + "level_a.str")
        self._tex = None
        self.fx = {}            # tex key -> its shapes, for the FX_SHADERS draws
        self.dropped = []       # (cell, object, offset, vertices) of every draw the reader could not decode
        self.cells = sorted((k for k in self.rez if k.endswith(".cpt")),
                            key=lambda k: int(re.search(r"_c(\d+)\.cpt$", k).group(1)))

    # ---------------- textures ----------------
    def _index_textures(self):
        self._tex = {}
        for m in re.finditer(b"SHPX", self.stream):
            o = m.start()
            size, count = struct.unpack_from("<II", self.stream, o + 4)
            if not (16 < size < 16 << 20 and 0 < count < 64):
                continue
            try:
                for im in shpx.decode(self.stream, o):
                    if im["rgba"] is not None:
                        self._tex.setdefault(im["name"], im)
            except (struct.error, IndexError, ValueError):
                continue

    def texture(self, key):
        if self._tex is None:
            self._index_textures()
        return self._tex.get(key.split("#")[0].split("+")[0]) if key else None

    def texture2(self, key):
        """the top layer of a two-layer key 'base+top'"""
        if not key or "+" not in key:
            return None
        if self._tex is None:
            self._index_textures()
        return self._tex.get(key.split("#")[0].split("+")[1])

    @staticmethod
    def hint(key):
        """shader hint for the converter: 'glow' = blended, no depth write (from the EAGL render state)"""
        return key.split("#", 1)[1] if key and "#" in key else None

    # ---------------- render meshes ----------------
    def _cell_objects(self, cell):
        """[(cpt, rtc)] per ELF object of a cell. 0.7.27: a .cpt holds up to two objects (header word 21 = count,
        then {elf offset, size} pairs; the .rtc's object table: object 0 at words 7/8, object 1 at words 10/11).
        Object 1 - 52 of 76 cells on 1_11, ~950 KB - is the translucent / cut-out pass: barbed wire, grass and wheat
        cards, fire sprites. It was never read (its pointers are relative to its own ELF): the wire by the bridge
        and the grass were missing. Each object is handed on as its own cell image, ELF at 0x80 like object 0."""
        cpt = self.rez[cell]
        rtc = self.rez.get(cell[:-4] + ".rtc")
        out = [(cpt, rtc)]
        try:
            n = struct.unpack_from("<I", cpt, 84)[0]
            if n < 2 or not rtc:
                return out
            off1, size1 = struct.unpack_from("<2I", cpt, 96)
            nr = struct.unpack_from("<I", rtc, 16)[0]
            if not off1 or not size1 or off1 + size1 > len(cpt) or cpt[off1:off1 + 4] != b"\x7fELF" or nr < 2:
                return out
            ro, rs = struct.unpack_from("<2I", rtc, 40)
            if ro + rs > len(rtc):
                return out
            hdr = bytearray(rtc[:0x30])
            struct.pack_into("<I", hdr, 0x20, rs)
            out.append((bytes(0x80) + cpt[off1:off1 + size1], bytes(hdr) + rtc[ro:ro + rs]))
        except struct.error:
            pass
        return out

    def meshes(self):
        for cell in self.cells:
          for _obj, (cpt, rtc) in enumerate(self._cell_objects(cell)):
            bind, state = {}, {}
            if rtc:
                c = eartc.Cell(cpt, rtc)
                rms = sorted((v, n[len("__RM:::__GP_RM_"):]) for n, v, s, sh in c.syms if n.startswith("__RM:::__GP_RM_"))
                for i, (v, n) in enumerate(rms):
                    hi = rms[i + 1][0] if i + 1 < len(rms) else v + 0x4000
                    t = c.textures_in(v, hi)
                    if t:
                        bind[n] = t
                    s = c.state_in(v, hi)
                    if s:
                        state[n] = s
            lost = []
            got = eacpt.meshes(cpt, lost)
            self.dropped += [(cell, _obj) + x for x in lost]
            for k, m in enumerate(got):
                name = m["name"][:-3] if m["name"].endswith("_RM") else m["name"]
                shapes = bind.get(name, [])
                tex = shapes[0][0] if shapes else None
                if tex and len(shapes) > 1 and m.get("uv2"):
                    tex = shapes[0][0] + "+" + shapes[1][0]   # two-layer terrain: base + top (vertex-alpha blended)
                st = state.get(name)
                fx = FX_SHADERS.get(m["shader"])
                if fx and shapes:
                    # [eapass] shaders with a composite of their own (eacptfx.py writes them from the decoded programs)
                    tex = shapes[0][0] + "#" + fx
                    if fx == "flick":       # the cell's own flicker track + the column its card starts on
                        _r = eacptfx.flick_rate(self._cell_objects(cell)[0][0])
                        tex += ".%d.%d" % (round(_r * 1000), round((m["uv2"][0][0] % 1.0) * 256))
                    self.fx[tex] = [x[0] for x in shapes]
                elif tex and st and st["blend"] and not st["zwrite"]:
                    # translucent light card (blend, no depth write): drawn blended, not opaque. [eawire 2026-12-18] a card
                    # whose GeoPrimState is XBF_SRCALPHA,XBF_ONE,XBO_ADD is ADDITIVE on the disc (1_11: 10 draws, 9 textures,
                    # e.g. ~a7S / e9Vr, the light pools on the church gallery floor): blended, their dark textures at alpha
                    # 255 laid opaque black boards over the floor (EA 6b). EA_GLOWADD_OLD=1 restores the old tag
                    tex += "#glowadd" if st.get("add") and not os.environ.get("EA_GLOWADD_OLD") else "#glow"
                cols = [(min(255, 2 * b[2]), min(255, 2 * b[1]), min(255, 2 * b[0]), b[3]) for b in m["col"]]  # x2: shader const if m["col"] else [(255, 255, 255, 255)] * len(m["pos"])
                uvs = m["uv"] or [(0.0, 0.0)] * len(m["pos"])
                yield {"cell": cell, "draw": k, "tex": tex, "tex2": shapes[1][0] if len(shapes) > 1 else None,
                       "shader": m["shader"], "verts": m["pos"], "cols": cols, "uvs": uvs, "uvs2": m.get("uv2"), "nrms": m.get("nrm"),
                       "tris": list(eacpt.strip_tris(m["idx"]))}

    # ---------------- collision ----------------
    def collision(self):
        for name in sorted(k for k in self.rez if k.endswith(".cdb")):
            verts, tris, surf = eacdb.read(self.rez[name])
            # 4th element: the triangle's collision type (u16 word 3 of the triangle, an index into the .cdb's
            # type table at sec8; 0.7.24). Type 0 is the original's blocker volume (see flconvert EA_CLIP0)
            yield name, verts, [(a, b, c, s[0]) for (a, b, c), s in zip(tris, surf)]

    # ---------------- placement (entity decode pending; see STUDY.md) ----------------
    def navpoints(self):
        return []

    def entities(self):
        return []
