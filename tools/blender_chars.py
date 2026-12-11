"""Sprite dei personaggi pre-renderizzati in Blender (stile beat'em up 16 bit).

Uso:  blender -b -noaudio --python tools/blender_chars.py -- [nome ...]
      (nomi: hero thug brute boss; senza nomi li fa tutti)

Pipeline:
  1. ogni personaggio e' costruito da script (modificatore Skin + Subdivision) e messo in posa
     con le pose di poses.py, ruotato di 3/4 verso la telecamera ortografica;
  2. Cycles a 1 campione produce i passaggi: alpha, normali, indice oggetto, indice materiale, profondita';
  3. l'illuminazione la calcolo qui (luce principale + controluce), quantizzata sulle rampe di colore
     della palette Mega Drive di ogni materiale, poi contorno esterno e linee interne tra le parti.
Scrive res/gfx/<nome>.png (PNG indicizzato a 16 colori, righe = animazioni, colonne = fotogrammi).
"""
import bpy, math, os, sys, shutil
import numpy as np
from mathutils import Vector, Matrix
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import poses

OUT = os.path.join(HERE, "..", "res", "gfx")
TMP = "/tmp/claude-0/s/687653771951/scratchpad/blrender"
PPM = 45.0          # pixel per metro
U = 0.032           # metri per unita' delle pose
YAW = 0.0
ELEV = math.radians(10)

def C(r, g, b): return (r * 36, g * 36, b * 36)

# ------------------------------------------------------------------ palette e rampe (scuro -> chiaro)
PAL_HERO = [C(7,0,7), C(1,0,1), C(3,1,1), C(5,3,2), C(6,4,3), C(7,6,5), C(2,1,1), C(4,2,1),
            C(3,0,1), C(5,1,1), C(7,3,2), C(1,1,3), C(2,3,5), C(4,5,6), C(7,7,7), C(7,6,2)]
RAMP_HERO = dict(skin=[2, 3, 4, 5], hair=[1, 6, 7], top=[8, 9, 10], pants=[11, 12, 13], shirt=[13, 14],
                 shoes=[1, 6, 7], dark=[1, 1, 6], band=[7, 15], metal=[13, 14])
PAL_ENEMY = [C(7,0,7), C(1,0,1), C(3,2,1), C(5,3,2), C(6,5,3), C(0,2,1), C(1,4,2), C(3,6,3),
             C(2,0,3), C(4,1,4), C(6,3,6), C(1,1,2), C(3,3,4), C(7,3,0), C(3,1,0), C(7,7,6)]
RAMP_ENEMY = dict(skin=[1, 2, 3, 4], green=[5, 6, 7], purple=[8, 9, 10], pants=[1, 11, 12], pantsl=[11, 12, 15],
                  orange=[14, 13], brown=[1, 14, 13], dark=[1, 1, 11], white=[12, 15], shoes=[1, 11, 12],
                  red=[14, 13, 13], pantsp=[1, 8, 9], leather=[1, 11, 12])

CHARS = {
    "hero":  dict(pal=PAL_HERO, ramps=RAMP_HERO, fw=80, fh=96, scale=1.0, bulk=1.0,
                  top="top", sleeves="long", pants="pants", shoes="shoes", hair="hero", shirt="shirt",
                  shades=True, band="band"),
    "thug":  dict(pal=PAL_ENEMY, ramps=RAMP_ENEMY, fw=80, fh=96, scale=0.97, bulk=0.95,
                  top="green", sleeves="none", pants="pants", shoes="shoes", hair="mohawk"),
    "brute": dict(pal=PAL_ENEMY, ramps=RAMP_ENEMY, fw=80, fh=96, scale=1.04, bulk=1.22,
                  top="purple", sleeves="short", pants="pantsp", shoes="shoes", hair="short_dark"),
    "boss":  dict(pal=PAL_ENEMY, ramps=RAMP_ENEMY, fw=96, fh=112, scale=1.2, bulk=1.4,
                  top="leather", sleeves="none", pants="purple", shoes="shoes", hair="bald", beard=True,
                  band="red", vest=True),
}

# ------------------------------------------------------------------ scena
def setup_scene(fw, fh):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 1
    sc.cycles.use_denoising = False
    sc.cycles.use_preview_denoising = False
    sc.render.resolution_x, sc.render.resolution_y = fw, fh
    sc.render.resolution_percentage = 100
    sc.render.filter_size = 0.01
    sc.render.film_transparent = True
    cam = bpy.data.cameras.new("cam")
    cam.type = 'ORTHO'
    cam.sensor_fit = 'VERTICAL'
    cam.ortho_scale = fh / PPM
    co = bpy.data.objects.new("cam", cam)
    sc.collection.objects.link(co)
    sc.camera = co
    co.rotation_euler = (math.pi / 2 - ELEV, 0, 0)
    f = Vector((0, math.cos(ELEV), -math.sin(ELEV)))
    u = Vector((0, math.sin(ELEV), math.cos(ELEV)))
    a = (fh / 2 - 2) / PPM
    co.location = a * u - 10 * f
    vl = sc.view_layers[0]
    vl.use_pass_normal = True
    vl.use_pass_object_index = True
    vl.use_pass_material_index = True
    vl.use_pass_z = True
    sc.use_nodes = True
    nt = sc.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    fo = nt.nodes.new("CompositorNodeOutputFile")
    fo.base_path = TMP
    fo.format.file_format = 'OPEN_EXR'
    fo.file_slots.clear()
    for p in ("Image", "Normal", "IndexOB", "IndexMA", "Depth"):
        fo.file_slots.new(p)
        nt.links.new(rl.outputs[p], fo.inputs[p])
    root = bpy.data.objects.new("root", None)
    sc.collection.objects.link(root)
    root.rotation_euler = (0, 0, YAW)
    return sc, root

MATS = {}
def mat(name, ramp_id):
    if name not in MATS:
        m = bpy.data.materials.new(name)
        m.pass_index = ramp_id
        MATS[name] = m
    return MATS[name]

class Builder:
    def __init__(self, root, ramps):
        self.root, self.ramps, self.objs = root, ramps, []
        self.ramp_names = list(ramps.keys())
        self.next_ob = 1

    def _finish(self, ob, matname):
        ob.parent = self.root
        ob.pass_index = self.next_ob
        self.next_ob += 1
        m = mat(matname, self.ramp_names.index(matname) + 1)
        ob.data.materials.append(m)
        bpy.context.scene.collection.objects.link(ob)
        self.objs.append(ob)
        return ob

    def skin(self, name, pts, matname, edges=None, sub=2):
        """pts: lista di (posizione, (raggio_x, raggio_y)); di default una catena."""
        me = bpy.data.meshes.new(name)
        verts = [p for p, r in pts]
        if edges is None: edges = [(i, i + 1) for i in range(len(pts) - 1)]
        me.from_pydata(verts, edges, [])
        ob = bpy.data.objects.new(name, me)
        mod = ob.modifiers.new("skin", 'SKIN')
        mod.use_smooth_shade = True
        for i, (p, r) in enumerate(pts):
            sv = me.skin_vertices[0].data[i]
            sv.radius = r
            sv.use_root = (i == 0)
        s = ob.modifiers.new("sub", 'SUBSURF')
        s.levels = s.render_levels = sub
        return self._finish(ob, matname)

    def ellipsoid(self, name, center, radii, matname, rot=(0, 0, 0)):
        me = bpy.data.meshes.new(name)
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1.0)
        bm.to_mesh(me); bm.free()
        for p in me.polygons: p.use_smooth = True
        ob = bpy.data.objects.new(name, me)
        ob.location = center
        ob.scale = radii
        ob.rotation_euler = rot
        return self._finish(ob, matname)

    def box(self, name, center, size, matname, rot=(0, 0, 0), bevel=True):
        me = bpy.data.meshes.new(name)
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=2.0)
        bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me)
        ob.location = center
        ob.scale = size
        ob.rotation_euler = rot
        if bevel:
            b = ob.modifiers.new("bev", 'BEVEL'); b.width = 0.3; b.segments = 2
            b.affect = 'EDGES'
        return self._finish(ob, matname)

    def clear(self):
        for ob in self.objs:
            me = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            if me and me.users == 0: bpy.data.meshes.remove(me)
        self.objs = []
        self.next_ob = 1

def build(B, pose, cfg):
    """Busto e testa girati di 3/4 verso la telecamera, arti nel piano laterale delle pose."""
    s, k = cfg["scale"], cfg["bulk"]
    A, AH = math.radians(40), math.radians(48)
    lat = Vector((-math.sin(A), -math.cos(A), 0))      # verso il lato vicino alla telecamera
    fwd = Vector((math.cos(A), -math.sin(A), 0))       # direzione del petto
    RF = 1.85  # compensa il restringimento della suddivisione
    R = lambda rx, ry=None: (rx * s * k * RF, (ry if ry is not None else rx) * s * k * RF)
    def P(key, w=0.0):
        x, yy = pose[key]
        return Vector((x * U * s, 0, -yy * U * s)) + lat * w
    def lerp(a, b, t): return a + (b - a) * t
    hip, neck, head = P("hip"), P("neck"), P("head")
    head = head + Vector((0, 0, -0.035 * s))
    s0 = s
    RzH = Matrix.Rotation(-AH, 3, 'Z')
    RzT = Matrix.Rotation(-A, 3, 'Z')
    def H(dx, dy, dz): return head + RzH @ Vector((dx * s, dy * s, dz * s))
    hrot = lambda rx=0.0, ry=0.0: (rx, ry, -AH)
    sw = 0.24 * s * (0.65 + 0.35 * k)
    hw = 0.115 * s * (0.75 + 0.25 * k)
    top, pants = cfg["top"], cfg["pants"]

    # busto (coordinate locali: x = avanti, y = larghezza), ruotato verso la telecamera
    lean = neck - hip
    def TL(t, z_extra=0.0):  # punto locale lungo il busto
        v = lean * t
        return Vector((v.x / max(0.3, math.cos(A)) * 0.8, 0, v.z + z_extra))
    def torso_obj(name, pts, m, sub=2):
        ob = B.skin(name, pts, m, sub=sub)
        ob.location = hip
        ob.rotation_euler = (0, 0, -A)
        return ob
    torso_obj("torso", [(TL(0, -0.04 * s), R(0.1, 0.12)), (TL(0.38), R(0.095, 0.11)),
                        (TL(0.72), R(0.125, 0.165)), (TL(0.93), R(0.1, 0.15))], top)
    torso_obj("belt", [(TL(0, 0.02 * s), R(0.103, 0.123)), (TL(0, 0.06 * s), R(0.103, 0.123))], "dark", sub=1)
    zc = lean.z
    if cfg.get("shirt"):
        B.ellipsoid("shirt", hip + RzT @ Vector((0.17 * s * k, -0.02, zc * 0.62)), (0.05 * s, 0.075 * s, 0.2 * s), cfg["shirt"], rot=(0, 0, -A))
    if cfg.get("vest"):
        B.ellipsoid("chest", hip + RzT @ Vector((0.17 * s * k, -0.02, zc * 0.6)), (0.06 * s, 0.11 * s * k, 0.21 * s), "skin", rot=(0, 0, -A))

    # collo e testa
    s = s0 * 1.18  # testa piu' grande (proporzioni da picchiaduro)
    B.skin("neck", [(neck + Vector((0, 0, -0.06 * s)), R(0.048)), (head + Vector((-0.01 * s, 0, -0.08 * s)), R(0.042))], "skin")
    B.ellipsoid("head", head, (0.1 * s, 0.092 * s, 0.118 * s), "skin", rot=hrot())
    B.ellipsoid("jaw", H(0.03, 0, -0.06), (0.075 * s, 0.075 * s, 0.055 * s), "skin", rot=hrot())
    B.ellipsoid("nose", H(0.1, 0, -0.015), (0.024 * s, 0.018 * s, 0.026 * s), "skin", rot=hrot())
    B.ellipsoid("ear", H(-0.01, -0.09, -0.01), (0.022 * s, 0.015 * s, 0.032 * s), "skin", rot=hrot())
    hair = cfg["hair"]
    if hair == "hero":
        B.ellipsoid("hair", H(-0.03, 0, 0.04), (0.105, 0.102, 0.098), "hair", rot=hrot())
        ob = B.objs[-1]; ob.scale = (0.105 * s, 0.102 * s, 0.098 * s)
        for i, (dx, dz, ang) in enumerate(((0.06, 0.085, -0.7), (0.01, 0.115, -0.25), (-0.05, 0.11, 0.3), (-0.1, 0.06, 0.9))):
            B.box("spike%d" % i, H(dx, 0, dz), (0.05 * s, 0.075 * s, 0.026 * s), "hair", rot=hrot(0, ang))
        B.ellipsoid("sideburn", H(0.0, -0.065, -0.005), (0.035 * s, 0.035 * s, 0.05 * s), "hair", rot=hrot())
    elif hair == "mohawk":
        for i in range(6):
            a = math.radians(-55 + i * 28)
            B.box("mo%d" % i, H(math.sin(a) * 0.1, 0, math.cos(a) * 0.12 + 0.025), (0.032 * s, 0.022 * s, 0.055 * s), "orange", rot=hrot(0, a))
    elif hair == "short_dark":
        B.ellipsoid("hair", H(-0.02, 0, 0.045), (0.1 * s, 0.097 * s, 0.088 * s), "dark", rot=hrot())
    if cfg.get("shades"):
        B.box("shades", H(0.088, -0.005, 0.012), (0.028 * s, 0.1 * s, 0.022 * s), "dark", rot=hrot(), bevel=False)
    else:
        for side in (-1, 1):
            B.box("eye%d" % side, H(0.088, side * 0.042, 0.015), (0.014 * s, 0.016 * s, 0.012 * s), "dark", rot=hrot(), bevel=False)
            B.box("brow%d" % side, H(0.094, side * 0.04, 0.038), (0.012 * s, 0.03 * s, 0.009 * s), "dark",
                  rot=hrot(-0.3 * side), bevel=False)
    if cfg.get("beard"):
        B.ellipsoid("beard", H(0.05, 0, -0.078), (0.072 * s, 0.085 * s, 0.062 * s), "brown", rot=hrot())
    if cfg.get("band"):
        B.ellipsoid("band", H(0.0, 0, 0.045), (0.108 * s, 0.1 * s, 0.022 * s), cfg["band"], rot=hrot())
        B.box("bandtail", H(-0.15, 0.03, 0.02), (0.05 * s, 0.012, 0.013 * s), cfg["band"], rot=hrot(0, 0.5))

    s = s0
    # gambe
    foot = Vector((math.cos(math.radians(25)), -math.sin(math.radians(25)), 0))
    for side, w in (("b", -hw), ("f", hw)):
        hp = hip + lat * w + Vector((0, 0, -0.05 * s))
        kn, ft = P("k" + side, w), P("f" + side, w * 0.9)
        ank = ft + Vector((0, 0, 0.075 * s))
        B.skin("leg" + side, [(hp, R(0.085, 0.085)), (lerp(hp, kn, 0.5), R(0.073)), (kn, R(0.057)),
                              (lerp(kn, ank, 0.45), R(0.055)), (ank, R(0.042))], pants)
        toe = ank + foot * 0.14 * s + Vector((0, 0, -0.045 * s))
        B.skin("shoe" + side, [(ank + Vector((-0.03 * s, 0, -0.025 * s)), R(0.037, 0.035)), (toe, R(0.029, 0.031))], cfg["shoes"])

    # braccia
    for side, w in (("b", -sw), ("f", sw)):
        sh = neck + Vector((0, 0, -0.08 * s)) + lat * w
        el, wr = P("e" + side, w * 0.95), P("h" + side, w * 0.6)
        upper = top if cfg["sleeves"] in ("long", "short") else "skin"
        lower = top if cfg["sleeves"] == "long" else "skin"
        B.skin("uarm" + side, [(sh, R(0.072, 0.074)), (lerp(sh, el, 0.45), R(0.062)), (el, R(0.047))], upper)
        B.skin("farm" + side, [(el, R(0.047)), (lerp(el, wr, 0.4), R(0.05)), (wr, R(0.037))], lower)
        d = (wr - el).normalized() if (wr - el).length > 1e-4 else Vector((1, 0, 0))
        f = (k ** 0.5) * s
        B.ellipsoid("fist" + side, wr + d * 0.04 * s, (0.078 * f, 0.07 * f, 0.07 * f), "skin")

# ------------------------------------------------------------------ resa a pixel
def load_pass(name, frame, fw, fh):
    path = os.path.join(TMP, "%s%04d.exr" % (name, frame))
    im = bpy.data.images.load(path)
    a = np.array(im.pixels[:], dtype=np.float32).reshape(fh, fw, 4)[::-1]
    bpy.data.images.remove(im)
    return a

L_KEY = Vector((-0.35, -0.8, 0.5)).normalized()
L_RIM = Vector((0.75, 0.25, 0.35)).normalized()

def shade_frame(frame, cfg, ramps_by_id):
    fw, fh = cfg["fw"], cfg["fh"]
    img = load_pass("Image", frame, fw, fh)
    nrm = load_pass("Normal", frame, fw, fh)[..., :3]
    obi = load_pass("IndexOB", frame, fw, fh)[..., 0].round().astype(int)
    mai = load_pass("IndexMA", frame, fw, fh)[..., 0].round().astype(int)
    dep = load_pass("Depth", frame, fw, fh)[..., 0]
    alpha = img[..., 3] > 0.5
    key = np.clip(nrm @ np.array(L_KEY), 0, 1)
    rim = np.clip(nrm @ np.array(L_RIM), 0, 1) ** 2
    lum = 0.12 + 0.88 * key + 0.45 * rim
    out = np.zeros((fh, fw), dtype=np.uint8)
    for rid, ramp in ramps_by_id.items():
        m = alpha & (mai == rid)
        n = len(ramp)
        q = np.clip(((lum[m] - 0.1) / 0.95) * n, 0, n - 1).astype(int)
        out[m] = np.array(ramp)[q]
    # linee interne: dove una parte diversa sta davanti
    inner = np.zeros_like(alpha)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        o2 = np.roll(np.roll(obi, dy, 0), dx, 1)
        d2 = np.roll(np.roll(dep, dy, 0), dx, 1)
        a2 = np.roll(np.roll(alpha, dy, 0), dx, 1)
        inner |= alpha & a2 & (o2 != obi) & (d2 < dep - 0.035)
    for rid, ramp in ramps_by_id.items():
        m = inner & (mai == rid)
        out[m] = 1 if ramp[0] != 1 else 1
    # contorno esterno (dentro la sagoma)
    edge = np.zeros_like(alpha)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        edge |= alpha & ~np.roll(np.roll(alpha, dy, 0), dx, 1)
    out[edge] = 1
    out[~alpha] = 0
    return out

def render_char(name):
    cfg = CHARS[name]
    fw, fh = cfg["fw"], cfg["fh"]
    MATS.clear()
    sc, root = setup_scene(fw, fh)
    B = Builder(root, cfg["ramps"])
    ramps_by_id = {i + 1: r for i, r in enumerate(cfg["ramps"].values())}
    cols = max(len(a) for a in poses.ANIMS)
    sheet = np.zeros((fh * len(poses.ANIMS), fw * cols), dtype=np.uint8)
    shutil.rmtree(TMP, ignore_errors=True)
    n = 0
    for r, anim in enumerate(poses.ANIMS):
        for c, pose in enumerate(anim):
            n += 1
            B.clear()
            build(B, pose, cfg)
            sc.frame_current = n
            bpy.ops.render.render(write_still=False)
            sheet[r * fh:(r + 1) * fh, c * fw:(c + 1) * fw] = shade_frame(n, cfg, ramps_by_id)
    im = Image.fromarray(sheet, "P")
    flat = []
    for col in cfg["pal"]: flat += list(col)
    im.putpalette(flat + [0] * (768 - len(flat)))
    im.save(os.path.join(OUT, name + ".png"), transparency=0)
    print("scritto", name, sheet.shape)

if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for nm in (argv or list(CHARS.keys())):
        render_char(nm)
