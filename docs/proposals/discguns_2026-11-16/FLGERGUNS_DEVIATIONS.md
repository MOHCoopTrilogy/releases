# Frontline German guns as player guns: deviations from the disc

The converted Frontline Kar98k, Lee-Enfield, Sten, MG42 and Mauser Schnellfeuer (branch flgerguns-110) differ from the
disc in the ways below. Each one is deliberate. Where the user decided it, the decision and its date are given.

| # | gun | deviation | why / who decided |
|---|---|---|---|
| 1 | Kar98k, Lee-Enfield, Sten, MG42 | **The first-person model is the mod's stock mesh in Frontline colours** (user-approved 2026-12-22). The disc model is kept in third person and when the gun is dropped. | The disc meshes are the AI-held low-poly guns, and from 30 cm they read as featureless shapes (option A/B sheet, hold 8). User: "b is fine". Mechanism: `flgunfpv.py` writes `<stub>_fpv.tik` and a cgame `fpmodel` row (engine flgerguns-eng). Skins come from the mod's own HD textures re-toned to the converted variant's measured colours (`textures/coop_fpv/fl/`, no disc pixels). |
| 2 | Mauser Schnellfeuer | Fires at 900 rpm; the disc fires at 720. | User 2026-12-20, "Real one": the real M712's 850-1000 rpm. |
| 3 | Kar98k (third person / dropped) | Has a front post under a hood and a rear leaf, which the AI mesh lacks. The skin is lifted x1.3. | The AI mesh has no sights. The disc steel read black beside the stock guns (bug-13678, bug-13730). In first person this no longer shows (row 1). |
| 4 | Kar98k | The reload uses MOHAA's Mauser stripper clip. | The disc has no clip mesh (`flgunfit.py` keep_base). |
| 5 | Sten (third person / dropped) | Steel is lifted x1.25, with painted shading and brighter weld crowns. | The disc steel is untextured. |
| 6 | MG42 (third person / dropped) | The receiver's feed slot (about 8.5 x 1.5 cm on the disc) is solid on the world model. | Open: restoring it means splitting the receiver cut. No work is planned now; first person uses the stock mesh (row 1). |
| 7 | Lee-Enfield | The wood keeps the disc's tan-olive colour, in first person too. | User's choice, "Tan olive". |
