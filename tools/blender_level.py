"""Sfondo del livello (piano A) pre-renderizzato in Blender.

Uso:  blender -b -noaudio --python tools/blender_level.py

La scena 3D (strada con bar e magazzini, deposito container, molo) e' vista da una telecamera
ortografica inclinata. Tutti gli elementi e le texture si ripetono con periodo multiplo di 8 pixel
e la luce e' solo diretta (sole/luna + lampade puntiformi, ombre nette): cosi' il render e'
deterministico e i tile 8x8 si ripetono, restando nei limiti di VRAM del Mega Drive.

Il risultato viene quantizzato su due palette da 16 colori (PAL0 calcolata, PAL1 = cielo) scelte
tile per tile, con retinatura ordinata, e i tile in eccesso vengono fusi con i piu' simili.
Scrive res/gfx/level.png (8 bpp, indici 0-31) e inc/hudtiles.h.
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
TMP = "/tmp/claude-0/s/687653771951/scratchpad/lvrender"
PPM = 45.0
W, H = 2560, 224
THETA = math.radians(25)
WALL_Y = 5.26
TILE_BUDGET = int(os.environ.get('TILE_BUDGET', 100000))

def px(v): return v / PPM

# ------------------------------------------------------------------ scena e telecamera
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = 1
sc.cycles.use_denoising = False
sc.cycles.max_bounces = 0
sc.cycles.diffuse_bounces = 0
sc.cycles.glossy_bounces = 0
sc.cycles.transmission_bounces = 0
sc.cycles.transparent_max_bounces = 0
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.resolution_percentage = 100
sc.render.filter_size = 0.01
sc.cycles.pixel_filter_type = 'BOX'
sc.render.film_transparent = True
sc.view_settings.view_transform = 'Standard'
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.0

cam = bpy.data.cameras.new("cam")
cam.type = 'ORTHO'
cam.sensor_fit = 'HORIZONTAL'
cam.ortho_scale = W / PPM
co = bpy.data.objects.new("cam", cam)
sc.collection.objects.link(co)
sc.camera = co
co.rotation_euler = (math.pi / 2 - THETA, 0, 0)
f = Vector((0, math.cos(THETA), -math.sin(THETA)))
u = Vector((0, math.sin(THETA), math.cos(THETA)))
# punto (x, 0, 0) -> riga 224 (bordo basso); il muro (y=WALL_Y, z=0) -> riga ~124
Cy = (H / 2) / PPM / math.sin(THETA)
co.location = Vector((px(W / 2), Cy, 0)) - 40 * f

vl = sc.view_layers[0]
vl.use_pass_diffuse_color = True
vl.use_pass_position = True
vl.use_pass_normal = True
sc.use_nodes = True
nt = sc.node_tree
nt.nodes.clear()
rl = nt.nodes.new("CompositorNodeRLayers")
fo = nt.nodes.new("CompositorNodeOutputFile")
fo.base_path = TMP
fo.format.file_format = 'OPEN_EXR'
fo.file_slots.clear()
for p in ("Image", "DiffCol", "Position", "Normal"):
    fo.file_slots.new(p)
    nt.links.new(rl.outputs[p], fo.inputs[p])

# ------------------------------------------------------------------ materiali
MATS = {}
def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.cycles.emission_sampling = 'NONE'   # le superfici luminose non illuminano (niente rumore)
    n = m.node_tree.nodes
    bsdf = n["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    MATS[name] = m
    return m, m.node_tree, bsdf

def rgb(h):
    h = h.lstrip("#")
    return tuple((int(h[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4)) + (1.0,)

def flat(name, color, emit=None, strength=0.0, rough=0.85, spec=0.15):
    m, t, b = new_mat(name)
    b.inputs["Base Color"].default_value = rgb(color)
    if emit:
        b.inputs["Emission Color"].default_value = rgb(emit)
        b.inputs["Emission Strength"].default_value = strength
    return m

def coords(t, plane, period=None):
    """Vettore 2D dalle coordinate mondo: plane 'xz' (muri) o 'xy' (pavimenti); x ripetuto ogni 'period' px."""
    n = t.nodes
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    t.links.new(tc.outputs["Object"], sep.inputs[0])
    xo = sep.outputs[0]
    if period:
        wr = n.new("ShaderNodeMath"); wr.operation = 'WRAP'
        t.links.new(sep.outputs[0], wr.inputs[0])
        wr.inputs[1].default_value = px(period); wr.inputs[2].default_value = 0.0
        xo = wr.outputs[0]
    comb = n.new("ShaderNodeCombineXYZ")
    t.links.new(xo, comb.inputs[0])
    t.links.new(sep.outputs[2 if plane == "xz" else 1], comb.inputs[1])
    return comb.outputs[0]

def brick_mat(name, c1, c2, mortar, bw, bh, plane="xz", offset=0.5, period=None, mortar_size=0.012, emit=None, strength=0.0):
    m, t, b = new_mat(name)
    br = t.nodes.new("ShaderNodeTexBrick")
    br.offset = offset
    br.inputs["Color1"].default_value = rgb(c1)
    br.inputs["Color2"].default_value = rgb(c2)
    br.inputs["Mortar"].default_value = rgb(mortar)
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = mortar_size
    br.inputs["Brick Width"].default_value = bw
    br.inputs["Row Height"].default_value = bh
    br.inputs["Bias"].default_value = 0.0
    t.links.new(coords(t, plane, period), br.inputs["Vector"])
    t.links.new(br.outputs["Color"], b.inputs["Base Color"])
    if emit:
        b.inputs["Emission Color"].default_value = rgb(emit)
        b.inputs["Emission Strength"].default_value = strength
    return m

def stripes_mat(name, c1, c2, period_px, axis="x", plane="xz", diagonal=False, rough=0.8):
    """Strisce a due colori con periodo esatto in pixel (lungo x, oppure lungo z/y)."""
    m, t, b = new_mat(name)
    n = t.nodes
    v = coords(t, plane)
    sep = n.new("ShaderNodeSeparateXYZ"); t.links.new(v, sep.inputs[0])
    val = sep.outputs[0] if axis == "x" else sep.outputs[1]
    if diagonal:
        add = n.new("ShaderNodeMath"); add.operation = 'ADD'
        t.links.new(sep.outputs[0], add.inputs[0]); t.links.new(sep.outputs[1], add.inputs[1]); val = add.outputs[0]
    wr = n.new("ShaderNodeMath"); wr.operation = 'WRAP'
    t.links.new(val, wr.inputs[0]); wr.inputs[1].default_value = px(period_px); wr.inputs[2].default_value = 0.0
    gt = n.new("ShaderNodeMath"); gt.operation = 'GREATER_THAN'
    t.links.new(wr.outputs[0], gt.inputs[0]); gt.inputs[1].default_value = px(period_px) / 2
    mix = n.new("ShaderNodeMix"); mix.data_type = 'RGBA'
    t.links.new(gt.outputs[0], mix.inputs[0])
    mix.inputs[6].default_value = rgb(c1); mix.inputs[7].default_value = rgb(c2)
    t.links.new(mix.outputs[2], b.inputs["Base Color"])
    return m

# palette dei materiali (scelta per stare bene su 30 colori)
M = dict(
    brick=brick_mat("brick", "#8a3b2b", "#7a3224", "#3a2a2a", px(16), 0.16),
    brick2=brick_mat("brick2", "#5e5a6e", "#55516a", "#2c2a38", px(16), 0.16),
    plaster=brick_mat("plaster", "#5f6f6a", "#5a6a65", "#3d4744", px(64), 0.9, offset=0.0, mortar_size=0.02),
    plinth=flat("plinth", "#3c3c46"),
    frame=flat("frame", "#3a2418"),
    wood=flat("wood", "#6b4226"),
    glass_warm=flat("glass_warm", "#000000", emit="#ffb24a", strength=1.0),
    glass_dark=flat("glass_dark", "#141c2c", rough=0.2, spec=0.6),
    neon_pink=flat("neon_pink", "#000000", emit="#ff4fc8", strength=1.4),
    neon_cyan=flat("neon_cyan", "#000000", emit="#4ff4ff", strength=1.4),
    lamp=flat("lamp", "#000000", emit="#fff2b0", strength=1.6),
    metal=flat("metal", "#30343e", rough=0.4, spec=0.5),
    shutter=stripes_mat("shutter", "#6c7686", "#4a5262", 6, axis="z"),
    hazard=stripes_mat("hazard", "#e8c020", "#1c1c1c", 16, axis="x", diagonal=True),
    awning=stripes_mat("awning", "#b8282a", "#e8e0d0", 16, axis="x"),
    sidewalk=brick_mat("sidewalk", "#8e8e96", "#86868e", "#5a5a64", px(32), 0.5, plane="xy", offset=0.0, mortar_size=0.03),
    curb=flat("curb", "#b0b0b8"),
    asphalt=brick_mat("asphalt", "#3a3a46", "#363642", "#3a3a46", px(8), 0.2, plane="xy", offset=0.5, mortar_size=0.0),
    roadline=flat("roadline", "#d8c860"),
    concrete=brick_mat("concrete", "#7a7a7e", "#747478", "#5c5c62", px(64), 1.2, plane="xy", offset=0.5, mortar_size=0.02),
    yellow=flat("yellow", "#e0b818"),
    planks=brick_mat("planks", "#8c5c3a", "#8c5c3a", "#2a180c", px(96), 16 / PPM / math.sin(THETA), plane="xy", offset=0.33, mortar_size=0.045),
    rail=flat("rail", "#8a6a48"),
    bollard=flat("bollard", "#2c2c34", rough=0.4, spec=0.5),
    bag=flat("bag", "#1e2a22", rough=0.3, spec=0.6),
    barrel_b=stripes_mat("barrel_b", "#2a58a0", "#22488a", 8, axis="z"),
    barrel_r=stripes_mat("barrel_r", "#a83a20", "#8a2e1a", 8, axis="z"),
    cont_red=stripes_mat("cont_red", "#a83226", "#8a281e", 8),
    cont_blue=stripes_mat("cont_blue", "#2c5aa0", "#244a86", 8),
    cont_green=stripes_mat("cont_green", "#2f7a4a", "#26643c", 8),
    crate=brick_mat("crate", "#9a7040", "#8e6638", "#4a3018", px(32), 0.12, offset=0.0, mortar_size=0.015),
    sign=flat("sign", "#e8c020"),
    signtext=flat("signtext", "#181818"),
    rope=flat("rope", "#c8b080"),
)

# ------------------------------------------------------------------ geometria
def box(x0, x1, y0, y1, z0, z1, m, name="b"):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(me); bm.free()
    for v in me.vertices:
        v.co.x = px(x0) if v.co.x < 0 else px(x1)
        v.co.y = y0 if v.co.y < 0 else y1
        v.co.z = z0 if v.co.z < 0 else z1
    ob = bpy.data.objects.new(name, me)
    me.materials.append(M[m])
    sc.collection.objects.link(ob)
    return ob

def cyl(xc, yc, z0, z1, r, m, horizontal=False, seg=16, name="c"):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=z1 - z0)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    ob.location = (px(xc), yc, (z0 + z1) / 2)
    if horizontal: ob.rotation_euler = (0, math.pi / 2, 0)
    me.materials.append(M[m])
    sc.collection.objects.link(ob)
    return ob

def sphere(xc, yc, zc, r, m, sz=1.0):
    me = bpy.data.meshes.new("s")
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=r)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new("s", me)
    ob.location = (px(xc), yc, zc); ob.scale = (1, 1, sz)
    me.materials.append(M[m])
    sc.collection.objects.link(ob)
    return ob

def text(s, x, z, size, m, y=WALL_Y - 0.06, extrude=0.01):
    cu = bpy.data.curves.new("t", 'FONT')
    cu.body = s; cu.size = size; cu.extrude = extrude; cu.align_x = 'CENTER'
    ob = bpy.data.objects.new("t", cu)
    ob.location = (px(x), y, z); ob.rotation_euler = (math.pi / 2, 0, 0)
    cu.materials.append(M[m])
    sc.collection.objects.link(ob)
    return ob

LIGHTS = []   # luci puntiformi calcolate in post (senza rumore)
def point_light(x, y, z, power, color=(1.0, 0.78, 0.45)):
    LIGHTS.append((np.array([px(x), y, z]), power, np.array(color)))

sun = bpy.data.lights.new("moon", 'SUN')
sun.energy = 2.2; sun.color = (0.7, 0.78, 1.0); sun.angle = 0.0
so = bpy.data.objects.new("moon", sun)
so.rotation_euler = (math.radians(52), math.radians(-28), math.radians(-12))
sc.collection.objects.link(so)
AMB = np.array([0.20, 0.21, 0.30])   # luce ambiente (aggiunta in post: albedo * AMB)

WY = WALL_Y
VIS_TOP = 2.6   # sopra ~2.45 m il muro finisce sotto l'HUD

def module_bar(x):
    box(x, x + 256, WY, WY + 2, 0, 3.4, "brick")
    box(x, x + 256, WY - 0.05, WY, 0, 0.22, "plinth")
    box(x + 22, x + 138, WY - 0.08, WY, 0.42, 1.98, "frame")          # vetrina
    box(x + 26, x + 134, WY - 0.1, WY - 0.09, 0.46, 1.94, "glass_warm")
    for mx in (54, 80, 106):
        box(x + mx, x + mx + 3, WY - 0.13, WY - 0.1, 0.46, 1.94, "frame")
    box(x + 26, x + 134, WY - 0.13, WY - 0.1, 1.18, 1.22, "frame")
    for i in range(6):  # bottiglie in controluce sul bancone
        box(x + 32 + i * 16, x + 36 + i * 16, WY - 0.12, WY - 0.1, 1.22, 1.42 + 0.05 * (i % 2), "frame")
    text("BAR", x + 80, 1.48, 0.36, "neon_pink", y=WY - 0.15)
    box(x + 14, x + 146, WY - 0.75, WY, 1.98, 2.06, "awning")          # tenda
    a = box(x + 14, x + 146, WY - 0.75, WY - 0.68, 1.86, 2.06, "awning")
    box(x + 156, x + 204, WY - 0.06, WY, 0, 2.08, "frame")            # porta
    box(x + 160, x + 200, WY - 0.08, WY - 0.03, 0, 2.02, "wood")
    box(x + 168, x + 192, WY - 0.09, WY - 0.07, 1.2, 1.8, "glass_warm")
    box(x + 194, x + 197, WY - 0.12, WY - 0.08, 0.95, 1.05, "metal")
    box(x + 172, x + 188, WY - 0.2, WY, 2.14, 2.24, "lamp")           # lampada sopra la porta
    point_light(x + 180, WY - 0.6, 2.05, 60)
    cyl(x + 236, WY - 0.08, 0, 3.4, 0.06, "metal")                     # pluviale
    sphere(x + 214, WY - 0.35, 0.22, 0.26, "bag", 0.85)                # sacchi della spazzatura
    sphere(x + 226, WY - 0.25, 0.3, 0.24, "bag", 1.1)

def module_warehouse(x):
    box(x, x + 256, WY, WY + 2, 0, 3.4, "plaster")
    box(x, x + 256, WY - 0.05, WY, 0, 0.22, "plinth")
    box(x + 36, x + 156, WY - 0.07, WY, 0, 2.1, "metal")               # serranda
    box(x + 40, x + 152, WY - 0.09, WY - 0.08, 0.12, 2.0, "shutter")
    box(x + 40, x + 152, WY - 0.09, WY - 0.08, 0.0, 0.12, "hazard")
    box(x + 88, x + 104, WY - 0.12, WY - 0.09, 0.25, 0.3, "metal")
    box(x + 176, x + 240, WY - 0.06, WY, 1.3, 1.92, "metal")           # finestra con sbarre
    box(x + 180, x + 236, WY - 0.08, WY - 0.07, 1.34, 1.88, "glass_dark")
    for bx in range(184, 236, 8):
        box(x + bx, x + bx + 2, WY - 0.11, WY - 0.08, 1.34, 1.88, "metal")
    box(x + 176, x + 240, WY - 0.05, WY, 0.6, 1.05, "sign")            # cartello
    text("MOLO 9", x + 208, 0.73, 0.22, "signtext", y=WY - 0.07)
    box(x + 88, x + 104, WY - 0.25, WY, 2.18, 2.26, "lamp")
    point_light(x + 96, WY - 0.7, 2.1, 70)
    cyl(x + 168, WY - 0.45, 0, 0.85, 0.28, "barrel_b")                 # bidoni
    cyl(x + 200, WY - 0.5, 0, 0.85, 0.28, "barrel_r")

def street_floor(x0, x1):
    box(x0, x1, 3.2, WY, -0.1, 0.0, "sidewalk")
    box(x0, x1, 3.04, 3.2, -0.1, 0.12, "curb")
    box(x0, x1, -1.0, 3.04, -0.2, -0.02, "asphalt")
    for x in range(x0, x1, 64):
        box(x, x + 32, 1.45, 1.6, -0.02, -0.015, "roadline")

def module_containers(x, cm, gap=False):
    if gap:   # cataste di casse e varco verso il mare
        for (cx, h) in ((16, 2), (64, 3), (112, 1)):
            for k in range(h):
                box(x + cx, x + cx + 40, WY + 0.2, WY + 1.2, k * 0.62, k * 0.62 + 0.6, "crate")
        box(x + 176, x + 256, WY, WY + 2.4, 0, 2.6, cm)
    else:
        box(x + 4, x + 252, WY, WY + 2.4, 0, 2.6, cm)
        for lx in (110, 118, 134, 142):                                  # porte e leve
            box(x + lx, x + lx + 2, WY - 0.05, WY, 0.1, 2.5, "metal")
        box(x + 124, x + 128, WY - 0.03, WY, 0.05, 2.55, "plinth")
    box(x, x + 256, WY - 0.03, WY, 0, 0.06, "plinth")

def yard_floor(x0, x1):
    box(x0, x1, -1.0, WY, -0.1, 0.0, "concrete")
    box(x0, x1, 4.4, 4.52, 0.0, 0.004, "yellow")
    box(x0, x1, 0.6, 0.72, 0.0, 0.004, "yellow")

def module_pier(x):
    for p in range(0, 256, 64):                                         # parapetto
        box(x + p + 2, x + p + 10, WY - 0.1, WY + 0.08, 0, 1.15, "rail")
    box(x, x + 256, WY - 0.06, WY + 0.04, 1.05, 1.15, "rail")
    box(x, x + 256, WY - 0.06, WY + 0.04, 0.55, 0.62, "rail")
    cyl(x + 160, WY - 0.6, 0, 0.5, 0.2, "bollard")                     # bitta e cima
    cyl(x + 160, WY - 0.6, 0.5, 0.56, 0.27, "bollard")
    box(x + 168, x + 200, WY - 0.64, WY - 0.56, 0.0, 0.05, "rope")
    cyl(x + 40, WY - 0.3, 0, 2.2, 0.06, "metal")                       # lampione
    box(x + 30, x + 50, WY - 0.38, WY - 0.22, 2.12, 2.24, "lamp")
    point_light(x + 40, WY - 0.6, 2.0, 80)

def pier_floor(x0, x1):
    box(x0, x1, -1.0, WY + 0.4, -0.12, 0.0, "planks")

def gate(x):
    box(x - 16, x + 16, WY - 0.3, WY + 0.6, 0, 3.4, "brick2")
    box(x - 16, x + 16, WY - 0.32, WY - 0.3, 0, 0.6, "hazard")
    box(x - 10, x + 10, WY - 0.5, WY - 0.3, 2.12, 2.22, "lamp")
    point_light(x, WY - 0.8, 2.0, 50)

# zona 1: strada (0..1024)
for i, x in enumerate(range(0, 1024, 256)):
    (module_bar if i % 2 == 0 else module_warehouse)(x)
street_floor(0, 1024)
# zona 2: deposito container (1024..1792)
for x, cm, g in ((1024, "cont_red", False), (1280, "cont_blue", True), (1536, "cont_green", False)):
    module_containers(x, cm, g)
yard_floor(1024, 1792)
# zona 3: molo (1792..2560)
for x in range(1792, 2560, 256):
    module_pier(x)
pier_floor(1792, 2560)
gate(1024); gate(1792)

# le superfici luminose non devono essere viste dai raggi diffusi (eviterebbe il rumore)
EMISSIVE = {"glass_warm", "neon_pink", "neon_cyan", "lamp"}
for ob in sc.objects:
    mats = [m.name for m in getattr(ob.data, "materials", [])] if ob.data else []
    if any(m in EMISSIVE for m in mats):
        ob.visible_diffuse = False; ob.visible_glossy = False; ob.visible_transmission = False
        ob.visible_shadow = False

# ------------------------------------------------------------------ render
import shutil
shutil.rmtree(TMP, ignore_errors=True)
sc.frame_current = 1
bpy.ops.render.render(write_still=False)

def load(name):
    im = bpy.data.images.load(os.path.join(TMP, "%s0001.exr" % name))
    a = np.array(im.pixels[:], dtype=np.float32).reshape(H, W, 4)[::-1]
    return a

img, alb = load("Image"), load("DiffCol")
pos, nrm = load("Position")[..., :3], load("Normal")[..., :3]
alpha = img[..., 3] > 0.5
lin = img[..., :3] + alb[..., :3] * AMB
# le lampade illuminano solo muri e oggetti verticali vicini (i pavimenti restano ripetibili)
vert = (np.abs(nrm[..., 2]) < 0.5) & (pos[..., 2] > 0.03)
for lp, power, col in LIGHTS:
    d = lp[None, None, :] - pos
    dist2 = np.maximum((d ** 2).sum(-1), 0.05)
    ndl = np.clip((nrm * d).sum(-1) / np.sqrt(dist2), 0, 1)
    fade = np.clip((2.2 - np.sqrt(dist2)) / 0.8, 0, 1)
    lin += (alb[..., :3] * col[None, None, :] * (power * 0.012 * ndl * fade / dist2)[..., None]) * vert[..., None]
srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(np.clip(lin, 0.0031308, None), 1 / 2.4) - 0.055)
rgb8 = np.clip(srgb * 255, 0, 255)
np.save(os.path.join(TMP, "level_rgb.npy"), rgb8)
np.save(os.path.join(TMP, "level_alpha.npy"), alpha)
print("render ok", rgb8.shape)

# ------------------------------------------------------------------ quantizzazione a 2 palette
def md(c):  # colore -> griglia Mega Drive (3 bit per canale)
    return np.clip(np.round(np.asarray(c) / 36.0), 0, 7) * 36

sky = Image.open(os.path.join(ROOT, "res", "gfx", "sky.png"))
skypal = np.array(sky.getpalette()[:48], dtype=float).reshape(16, 3)

BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0 - 0.47
DITHER = 22.0

def kmeans(pts, k, fixed, iters=18, seed=1):
    rng = np.random.default_rng(seed)
    cen = pts[rng.choice(len(pts), k, replace=False)].astype(float)
    for _ in range(iters):
        allc = np.vstack([fixed, cen])
        d = ((pts[:, None, :] - allc[None]) ** 2).sum(-1)
        lab = d.argmin(1)
        for j in range(k):
            sel = pts[lab == len(fixed) + j]
            if len(sel): cen[j] = sel.mean(0)
    return md(cen)

ys, xs = np.nonzero(alpha)
pts = rgb8[ys, xs]
sub = pts[np.random.default_rng(0).choice(len(pts), min(40000, len(pts)), replace=False)]
fixed = np.array([[0, 0, 36], [252, 252, 252]], dtype=float)   # quasi nero (bordo HUD) e bianco (font)

def quant_tile(block, ablock, pal, yy, xx):
    bay = BAYER[np.ix_(yy % 4, xx % 4)][..., None] * DITHER
    d = (((block + bay)[:, :, None, :] - pal[None, None, 1:]) ** 2).sum(-1)
    idx = d.argmin(-1) + 1
    err = ((pal[idx] - block) ** 2).sum(-1)
    idx[~ablock] = 0; err[~ablock] = 0
    return idx, err.sum()

def MDC(r, g, b): return [r * 36, g * 36, b * 36]
# palette del piano A disegnata per i materiali della scena (PAL1 = cielo: blu, viola, rosa)
pal0 = np.array([MDC(7, 0, 7), MDC(0, 0, 1), MDC(1, 1, 2), MDC(2, 2, 3), MDC(3, 3, 4), MDC(5, 5, 6),
                 MDC(2, 0, 0), MDC(4, 1, 1), MDC(6, 2, 1), MDC(2, 1, 0), MDC(4, 2, 1), MDC(6, 4, 2),
                 MDC(7, 6, 1), MDC(1, 3, 2), MDC(2, 5, 3), MDC(7, 7, 7)], dtype=float)
out = np.zeros((H, W), dtype=np.uint8)
assign = {}
for ty in range(0, H, 8):
    for tx in range(0, W, 8):
        blk = rgb8[ty:ty + 8, tx:tx + 8]; ab = alpha[ty:ty + 8, tx:tx + 8]
        yy, xx = np.arange(ty, ty + 8), np.arange(tx, tx + 8)
        i0, e0 = quant_tile(blk, ab, pal0, yy, xx)
        i1, e1 = quant_tile(blk, ab, skypal, yy, xx)
        if e1 < e0 * 0.9:
            assign[(ty, tx)] = 1; i1[ab] += 16; out[ty:ty + 8, tx:tx + 8] = i1
        else:
            assign[(ty, tx)] = 0; out[ty:ty + 8, tx:tx + 8] = i0
print("tile su PAL1:", sum(assign.values()))

# ------------------------------------------------------------------ riduzione tile
def tiles_of(a):
    t = a.reshape(H // 8, 8, W // 8, 8).transpose(0, 2, 1, 3).reshape(-1, 64)
    return t
def canon(t):
    f = t.reshape(8, 8)[:, ::-1].reshape(64)
    return min(tuple(t), tuple(f))

full_pal = np.vstack([pal0, skypal])
T = tiles_of(out)
keys = [canon(t) for t in T]
uniq = {}
for i, k in enumerate(keys): uniq.setdefault(k, []).append(i)
print("tile unici prima della riduzione:", len(uniq))
ulist = list(uniq.keys())
if len(ulist) > TILE_BUDGET:
    arr = np.array(ulist)
    cols = full_pal[arr]                       # (n, 64, 3)
    freq = np.array([len(uniq[k]) for k in ulist])
    alive = np.ones(len(ulist), bool)
    repl = np.arange(len(ulist))
    flat_c = cols.reshape(len(ulist), -1)
    # distanza tra tile (colori) ; i tile rari vengono assorbiti dal piu' simile
    order = np.argsort(freq)
    n_alive = len(ulist)
    D = None
    for i in order:
        if n_alive <= TILE_BUDGET: break
        d = ((flat_c[alive] - flat_c[i]) ** 2).sum(1)
        cand = np.nonzero(alive)[0]
        d[cand == i] = 1e18
        j = cand[d.argmin()]
        alive[i] = False; repl[i] = j; n_alive -= 1
    def root(i):
        while repl[i] != i: i = repl[i]
        return i
    newT = T.copy()
    for ui, k in enumerate(ulist):
        r = root(ui)
        if r != ui:
            for ti in uniq[k]: newT[ti] = np.array(ulist[r])
    out = newT.reshape(H // 8, W // 8, 8, 8).transpose(0, 2, 1, 3).reshape(H, W).astype(np.uint8)
    print("tile unici dopo la riduzione:", len({canon(t) for t in tiles_of(out)}))

im = Image.fromarray(out, "P")
palflat = [int(v) for v in full_pal.reshape(-1)]
im.putpalette(palflat + [0] * (768 - len(palflat)))
im.save(os.path.join(ROOT, "res", "gfx", "level.png"), transparency=0)
Image.fromarray(np.uint8(rgb8 * alpha[..., None])).save(os.path.join(TMP, "level_full.png"))

# ------------------------------------------------------------------ colori HUD (indici in PAL0)
def nearest(c):
    return int(((pal0[1:] - np.array(c)) ** 2).sum(1).argmin() + 1)
hud = dict(DARK=1, WHITE=15, YEL=nearest((252, 216, 36)), YELL=nearest((252, 252, 144)), YELD=nearest((180, 120, 0)),
           RED=nearest((216, 36, 36)), REDL=nearest((252, 108, 108)), EMPTY=nearest((90, 20, 30)))
def row(c): return "0x" + ("%X" % c) * 8
rows = [[hud["DARK"]] * 8,
        [hud["DARK"], hud["YEL"], hud["YELL"], hud["YEL"], hud["YEL"], hud["YEL"], hud["YELD"], hud["DARK"]],
        [hud["DARK"]] + [hud["EMPTY"]] * 6 + [hud["DARK"]],
        [hud["DARK"], hud["RED"], hud["REDL"], hud["RED"], hud["RED"], hud["RED"], hud["EMPTY"], hud["DARK"]]]
with open(os.path.join(ROOT, "inc", "hudtiles.h"), "w") as fh:
    fh.write("/* generato da tools/blender_level.py: tile dell'HUD con gli indici della palette del livello */\n")
    fh.write("static const u32 hudTiles[4 * 8] = {\n")
    for r in rows:
        fh.write("    " + ", ".join(row(c) for c in r) + ",\n")
    fh.write("};\n")
print("palette PAL0:", [tuple(int(v) for v in c) for c in pal0])
print("HUD:", hud)
