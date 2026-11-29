"""mk_flametongue.py - native TALL flame-tongue flipbooks from a real Mantaflow fire simulation (smoke & fire fire-smooth,
PLAN.md section 6c, round 6+). Our own renders: Blender (GPL; the output is ours, no third-party art - same pipeline and
licence note as mk_smoke.py / p2_fireball.py).

    blender -b -noaudio -t 4 --python mk_flametongue.py -- <outdir> [--var A] [--res 192] [--px 128] [--samples 48]
                                                                   [--bake-only | --render-only]

What it makes: ONE narrow licking flame (EA's beam / roof-edge fire is many of these, 120 a second, life 0.8 s): a thin
fuel source (a short cylinder lying along the view axis, so the tongues of its length overlap into fibres), a tall narrow
domain, high flame vorticity. Rendered by an orthographic side camera as pure EMISSION of the `flame` grid on black, at
PX x 2*PX - no colour: gen_eafire_tex.py turns the intensity into alpha and applies the EA alpha -> colour ramp, and
cross-fades the tail of the window into its head so the loop is seamless.
    <outdir>/<var>/f_0001.png ...   (16-bit grey, intensity)
Variants (--var) change the source size / position / vorticity so several tongues can be mixed per particle.
Deterministic: a re-run reproduces the frames.
TRAP: --render-only does NOT reuse a bake - setting up the domain (resolution, cache range) frees its cache in a fresh
Blender session, so the render reads an empty grid and writes black frames (round 10, 2026-11-24). Bake and render in
one run.
"""
import bpy, sys, os, math

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
outdir = argv[0]
opt = {}
i = 1
while i < len(argv):
    if argv[i].startswith("--"):
        k = argv[i][2:]
        if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
            opt[k] = argv[i + 1]; i += 2
        else:
            opt[k] = True; i += 1
    else:
        i += 1
VAR = str(opt.get("var", "A"))
RES = int(opt.get("res", 192))
PX = int(opt.get("px", 128))
SAMPLES = int(opt.get("samples", 48))
# variant: (source radius, source length along view, x offset, vorticity, flame vorticity, fuel, burn rate)
V = {"A": (0.030, 0.22, 0.0, 0.35, 2.2, 1.6, 0.80),
     "B": (0.040, 0.14, 0.01, 0.50, 2.8, 1.9, 0.70),
     "C": (0.024, 0.30, -0.01, 0.25, 1.8, 1.3, 0.95)}[VAR]
SRC_R, SRC_L, SRC_X, VORT, FVORT, FUEL, BURN = V
# any of them can be overridden from the command line (tuning rounds): --r --len --x --vort --fvort --fuel --burn
SRC_R, SRC_L, SRC_X = float(opt.get("r", SRC_R)), float(opt.get("len", SRC_L)), float(opt.get("x", SRC_X))
VORT, FVORT, FUEL, BURN = (float(opt.get(k, v)) for k, v in (("vort", VORT), ("fvort", FVORT), ("fuel", FUEL), ("burn", BURN)))
DX, DZ = 0.56, 1.30            # domain width (x and y) and height, metres; camera shows DX x 2*DX (wide x tall)
START, NFR = int(opt.get("start", 70)), int(opt.get("nfr", 40))   # steady-state window exported (N loop + M fade)

out = os.path.join(outdir, VAR)
os.makedirs(out, exist_ok=True)
cache = os.path.join(outdir, "cache_" + VAR)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, START + NFR + 1
sc.render.fps = 30
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = False          # denoising smears the fine fibres
sc.render.resolution_x, sc.render.resolution_y = PX, 2 * PX
sc.render.film_transparent = False
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "BW"
sc.render.image_settings.color_depth = "16"
sc.view_settings.view_transform = "Standard"
sc.view_settings.look = "None"
sc.cycles.volume_bounces = 0
sc.cycles.volume_step_rate = 0.5
sc.cycles.pixel_filter_type = "BLACKMAN_HARRIS"
sc.cycles.filter_width = 1.2

bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, DZ / 2))
dom = bpy.context.object
dom.name = "Domain"; dom.scale = (DX, DX, DZ)
m = dom.modifiers.new("Fluid", "FLUID"); m.fluid_type = "DOMAIN"
d = m.domain_settings
d.domain_type = "GAS"
d.resolution_max = RES
d.cache_type = "ALL"
d.cache_frame_start, d.cache_frame_end = 1, START + NFR + 1
d.cache_directory = cache
d.use_noise = False
d.alpha = 0.0                 # no smoke-density buoyancy: the heat drives it
d.beta = 2.6
d.vorticity = VORT
d.use_dissolve_smoke = True
d.dissolve_speed = 12
d.burning_rate = BURN
d.flame_smoke = 0.0
d.flame_vorticity = FVORT
d.flame_ignition = 1.25
d.flame_max_temp = 2.2
d.use_adaptive_timesteps = True
d.cfl_condition = 2.0
for side in ("front", "back", "right", "left", "top"):
    try:
        setattr(d, "use_collision_border_" + side, False)    # open walls: nothing piles up against them
    except AttributeError:
        pass

bpy.ops.mesh.primitive_cylinder_add(radius=SRC_R, depth=SRC_L, location=(SRC_X, 0, 0.06),
                                    rotation=(math.pi / 2, 0, 0), vertices=24)
fl = bpy.context.object
fl.name = "Flow"
fl.hide_render = True
fm = fl.modifiers.new("Fluid", "FLUID"); fm.fluid_type = "FLOW"
f = fm.flow_settings
f.flow_type = "FIRE"
f.flow_behavior = "INFLOW"
f.flow_source = "MESH"
f.surface_distance = 1.2
f.volume_density = 1.0
f.fuel_amount = FUEL
f.temperature = 1.4
f.subframes = 2
f.use_initial_velocity = True
f.velocity_coord = (0.0, 0.0, 0.35)
# a slow wobble of the source keeps the tongue licking side to side, as a real edge fire does
for fr, x in ((1, SRC_X), (13, SRC_X + 0.018), (29, SRC_X - 0.015), (47, SRC_X + 0.012), (61, SRC_X - 0.02),
              (79, SRC_X + 0.016), (97, SRC_X - 0.01), (113, SRC_X + 0.02), (131, SRC_X)):
    fl.location.x = x; fl.keyframe_insert("location", index=0, frame=fr)

# material: emission of the flame grid only (no absorption, no scattering) -> a pure intensity image
mat = bpy.data.materials.new("Flame")
mat.use_nodes = True
nt = mat.node_tree
for n in list(nt.nodes):
    nt.nodes.remove(n)
o = nt.nodes.new("ShaderNodeOutputMaterial")
pv = nt.nodes.new("ShaderNodeVolumePrincipled")
nt.links.new(pv.outputs["Volume"], o.inputs["Volume"])
pv.inputs["Density"].default_value = 0.0
pv.inputs["Blackbody Intensity"].default_value = 0.0
pv.inputs["Emission Color"].default_value = (1.0, 1.0, 1.0, 1.0)
at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "flame"
mu = nt.nodes.new("ShaderNodeMath"); mu.operation = "MULTIPLY"
mu.inputs[1].default_value = float(opt.get("gain", 6.0))
nt.links.new(at.outputs["Fac"], mu.inputs[0])
nt.links.new(mu.outputs[0], pv.inputs["Emission Strength"])
dom.data.materials.append(mat)

w = bpy.data.worlds.new("W"); sc.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0

bpy.ops.object.camera_add(location=(0, -10, DX), rotation=(math.pi / 2, 0, 0))
cam = bpy.context.object
cam.data.type = "ORTHO"
cam.data.ortho_scale = 2 * DX         # the larger side (height) of a 1:2 frame
cam.location.z = DX                   # frame bottom at z 0
sc.camera = cam

if not opt.get("render-only"):
    bpy.context.view_layer.objects.active = dom
    bpy.ops.fluid.bake_data()
    print("BAKE DONE", VAR)
if opt.get("bake-only"):
    sys.exit(0)
for k, fr in enumerate(range(START, START + NFR)):
    sc.frame_set(fr)
    sc.render.filepath = os.path.join(out, "f_%04d.png" % (k + 1))
    bpy.ops.render.render(write_still=True)
    print("RENDERED", VAR, fr)
print("ALL DONE", VAR)
