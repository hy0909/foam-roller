# 폼롤러 3D 탭에 쓰는 여성 인체 모델(body.glb)을 만든다.
# 실행: /Applications/Blender.app/Contents/MacOS/Blender -b --python tools/build_body.py
# 필요: Blender 4.2 이상 + MPFB 확장(extensions.blender.org의 "mpfb").
# 몸통·팔다리 형태, game_engine 리그와 가중치는 MakeHuman 에셋이고 CC0다.
#
# 만드는 순서
#  1) MakeHuman으로 마른 성인 여성 몸을 만들고, 얼굴 타깃으로 애니메이션 영화풍 얼굴형을 잡은 뒤 리그를 넣는다.
#  2) 손·발을 지우고 미튼형 손, 바닥이 평평한 둥근 발을 붙인다.
#  3) 전부 합쳐 복셀 리메시로 한 덩어리 메시를 만들고, 목 아래 몸을 고르게 다듬는다. 가슴은 꼭대기만 흐려 둥글게.
#  4) 원래 몸에서 뼈 가중치를 옮겨 오고, 옷 재질(어깨끈 크롭 탑, 하이웨이스트 레깅스), 번 머리, 눈·눈썹·입을 입힌다.
import bpy, bmesh, os, importlib, math
from mathutils import Vector, Matrix
from mathutils import kdtree

HumanService = importlib.import_module("bl_ext.blender_org.mpfb.services.humanservice").HumanService
TargetService = importlib.import_module("bl_ext.blender_org.mpfb.services.targetservice").TargetService
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "body.glb")

def activate(obj):
    bpy.ops.object.mode_set(mode='OBJECT') if bpy.context.object and bpy.context.object.mode != 'OBJECT' else None
    for o in bpy.context.view_layer.objects: o.select_set(o == obj)
    bpy.context.view_layer.objects.active = obj
def apply_mod(obj, mod):
    activate(obj)
    bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)
    bpy.ops.object.modifier_apply(modifier=mod.name)

bpy.ops.wm.read_factory_settings(use_empty=True)

# 1) 마른 성인 여성 몸 + 리그
macro = TargetService.get_default_macro_info_dict()
macro.update({"gender": 0.0, "age": 0.5, "muscle": 0.3, "weight": 0.32, "proportions": 1.0,
              "height": 0.5, "cupsize": 0.62, "firmness": 0.8})
macro["race"] = {"asian": 0.5, "caucasian": 0.4, "african": 0.1}
body = HumanService.create_human(mask_helpers=False, detailed_helpers=True, extra_vertex_groups=False,
                                 feet_on_ground=True, scale=0.1, macro_detail_dict=macro)
# 애니메이션 영화풍 얼굴: 둥근 머리, 큰 눈, 작은 코·입·귀
TD = os.path.join(os.path.dirname(importlib.import_module("bl_ext.blender_org.mpfb").__file__), "data", "targets")
FACE = [("head/head-round", 0.6), ("eyes/l-eye-scale-incr", 1.0), ("eyes/r-eye-scale-incr", 1.0),
        ("nose/nose-scale-horiz-decr", 0.5), ("nose/nose-scale-vert-decr", 0.6), ("nose/nose-scale-depth-decr", 0.5),
        ("nose/nose-point-width-decr", 0.4), ("nose/nose-point-up", 0.4),
        ("mouth/mouth-scale-horiz-decr", 0.45), ("ears/l-ear-scale-decr", 0.7), ("ears/r-ear-scale-decr", 0.7),
        ("chin/chin-bones-decr", 0.3), ("cheek/l-cheek-volume-incr", 0.2), ("cheek/r-cheek-volume-incr", 0.2)]
for name, w in FACE:
    f = os.path.join(TD, name + ".target.gz")
    if os.path.exists(f): TargetService.load_target(body, f, weight=w)
    else: print("NO TARGET", name)
TargetService.bake_targets(body)
rig = HumanService.add_builtin_rig(body, "game_engine", import_weights=True)
bones = {b.name: b for b in rig.data.bones}
def head_of(n): return rig.matrix_world @ bones[n].head_local
me = body.data

ARM = ("upperarm", "lowerarm")
HAND = ("hand", "thumb", "index", "middle", "ring", "pinky")
FOOT = ("foot", "ball")

# 눈 자리는 도우미 눈 메시의 가운데·크기로 잡아 두었다가 둥근 눈꺼풀로 메운다
def group_center(name):
    gi = body.vertex_groups[name].index
    pts = [v.co.copy() for v in me.vertices if any(g.group == gi and g.weight > 0.5 for g in v.groups)]
    c = sum(pts, Vector()) / len(pts)
    return c, max((p - c).length for p in pts)
eyes = [group_center("helper-l-eye"), group_center("helper-r-eye")]
eye_z = (eyes[0][0].z + eyes[1][0].z) / 2

# 2) 도우미 메시와 손·발 정점을 지운다(얼굴과 머리는 MakeHuman 원래 형태를 쓴다)
body_gi = body.vertex_groups["body"].index
for g in list(body.vertex_groups):
    if g.name not in bones and g.name != "body": body.vertex_groups.remove(g)
vg = {g.index: g.name for g in body.vertex_groups}
body_gi = body.vertex_groups["body"].index
ankle_z = head_of("foot_l").z
bm = bmesh.new(); bm.from_mesh(me); dl = bm.verts.layers.deform.active
def dom(v):
    best, w = "", 0
    for gi, wt in v[dl].items():
        if gi in vg and vg[gi] != "body" and wt > w: best, w = vg[gi], wt
    return best
head_pts = [v.co.copy() for v in bm.verts if body_gi in v[dl] and dom(v) == "head"]
kill = [v for v in bm.verts if body_gi not in v[dl] or v[dl][body_gi] < 0.5
        or dom(v).startswith(HAND)
        or (dom(v).startswith(FOOT) and v.co.z < ankle_z + 0.01)]
bmesh.ops.delete(bm, geom=kill, context='VERTS')
bm.to_mesh(me); bm.free()
body.vertex_groups.remove(body.vertex_groups["body"])
vg = {g.index: g.name for g in body.vertex_groups}

# 원래 몸(손·발 뺀 것)을 가중치 원본으로 남겨 둔다
src = body.copy(); src.data = body.data.copy(); src.name = "weights_src"
bpy.context.collection.objects.link(src)
for m_ in list(src.modifiers): src.modifiers.remove(m_)

def ellipsoid(name, center, radii, axes=None, segs=(48, 32), taper=None):
    """center에 놓인 타원체. axes는 (x, y, z) 방향 벡터 세 개, taper(z)는 높이별 가로 배율."""
    bm2 = bmesh.new()
    bmesh.ops.create_uvsphere(bm2, u_segments=segs[0], v_segments=segs[1], radius=1.0)
    for v in bm2.verts:
        x, y, z = v.co
        k = taper(z) if taper else 1.0
        v.co = Vector((x * radii[0] * k, y * radii[1] * k, z * radii[2]))
    if axes:
        R = Matrix((axes[0], axes[1], axes[2])).transposed()
        for v in bm2.verts: v.co = R @ v.co
    for v in bm2.verts: v.co += center
    m = bpy.data.meshes.new(name); bm2.to_mesh(m); bm2.free()
    o = bpy.data.objects.new(name, m); bpy.context.collection.objects.link(o)
    return o
def basis_from(fwd, side_hint):
    y = fwd.normalized(); x = (side_hint - y * side_hint.dot(y)).normalized(); z = x.cross(y)
    return (x, y, z)

# 머리 크기(머리카락·번 위치를 잡는 데 쓴다)
hp_lo = Vector((min(p.x for p in head_pts), min(p.y for p in head_pts), min(p.z for p in head_pts)))
hp_hi = Vector((max(p.x for p in head_pts), max(p.y for p in head_pts), max(p.z for p in head_pts)))
egg_c = (hp_lo + hp_hi) / 2; egg_c.z = (eye_z + hp_hi.z) / 2
EGG = ((hp_hi.x - hp_lo.x) / 2, (hp_hi.y - hp_lo.y) / 2, hp_hi.z - egg_c.z)
parts = []
# 미튼형 손: 손가락이 붙은 납작한 덩어리 + 엄지
for s in ("l", "r"):
    wr = head_of("hand_" + s); mid = head_of("middle_01_" + s)
    across = head_of("index_01_" + s) - head_of("pinky_01_" + s)
    ax = basis_from(mid - wr, across)
    parts.append(ellipsoid("mitt_" + s, wr + (mid - wr).normalized() * 0.062, (0.038, 0.078, 0.019), ax, (32, 24)))
    t1, t3 = head_of("thumb_01_" + s), head_of("thumb_03_" + s)
    tax = basis_from(t3 - t1, ax[0])
    parts.append(ellipsoid("thumb_" + s, (t1 + t3) / 2, (0.013, 0.033, 0.013), tax, (20, 14)))
# 둥근 발: 뒤꿈치부터 발끝까지 하나의 둥근 덩어리
for s in ("l", "r"):
    an = head_of("foot_" + s); ba = head_of("ball_" + s)
    d = Vector((ba.x - an.x, ba.y - an.y, 0)).normalized()
    side = Vector((-d.y, d.x, 0))
    c = Vector((an.x, an.y, 0)) + d * 0.035; c.z = 0.03
    # 뒤꿈치 쪽은 높고 발끝 쪽은 낮은 둥근 신발 모양
    # 바닥이 평평한 둥근 발(굽 없음): 아래 절반을 납작하게 누른다
    f = ellipsoid("foot_" + s, Vector(), (0.04, 0.1, 0.042), None, (32, 20))
    for v in f.data.vertices:
        if v.co.z < 0: v.co.z *= 0.35
        t = v.co.y / 0.1
        v.co.z *= 1.0 - 0.25 * max(0.0, t)                 # 발끝 쪽만 조금 낮게
    for v in f.data.vertices: v.co = Matrix((side, d, Vector((0, 0, 1)))).transposed() @ v.co + c
    lowest = min(v.co.z for v in f.data.vertices)
    for v in f.data.vertices: v.co.z -= lowest - 0.001
    parts.append(f)
# 다리 끝(발목)이 발에 묻히도록 짧은 원기둥을 이어 준다
for s in ("l", "r"):
    an = head_of("foot_" + s)
    parts.append(ellipsoid("ankle_" + s, Vector((an.x, an.y, ankle_z)), (0.033, 0.035, 0.06), None, (24, 16)))

# 3) 합쳐서 복셀 리메시 → 한 덩어리
for p in parts: p.parent = None
activate(body)
for m_ in list(body.modifiers): body.modifiers.remove(m_)
for o in [body] + parts: o.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.join()
rm = body.modifiers.new("remesh", 'REMESH'); rm.mode = 'VOXEL'; rm.voxel_size = 0.003; rm.adaptivity = 0.0
apply_mod(body, rm)
# 고르게 다듬기: 촘촘함이 일정한 메시라 어디서나 같은 정도로 펴진다(부피는 지킨다)
# 다듬기는 목 아래 몸에만 한다(얼굴은 원래 형태를 지킨다)
soft = body.vertex_groups.new(name="soft")
z0, z1 = head_of("neck_01").z + 0.01, head_of("head").z
for v in body.data.vertices:
    w = 1.0 if v.co.z < z0 else max(0.25, 1.0 - (v.co.z - z0) / max(1e-6, z1 - z0))
    if w > 0: soft.add([v.index], w, 'REPLACE')
ls = body.modifiers.new("soft", 'LAPLACIANSMOOTH'); ls.iterations = 18; ls.lambda_factor = 1.0; ls.vertex_group = "soft"
ls.use_volume_preserve = True; ls.use_normalized = True
apply_mod(body, ls)
sm = body.modifiers.new("soft2", 'SMOOTH'); sm.factor = 0.6; sm.iterations = 10; sm.vertex_group = "soft"
apply_mod(body, sm)
dec = body.modifiers.new("dec", 'DECIMATE'); dec.ratio = 0.17
apply_mod(body, dec)
me = body.data
print("REMESHED", len(me.vertices))
# 가슴: 볼륨은 키워 두고, 꼭대기 둘레 6cm만 흐려 끝이 뾰족하지 않은 매끈한 반구로 만든다
bm = bmesh.new(); bm.from_mesh(me)
c_lo, c_hi, c_y = head_of("spine_03").z - 0.03, head_of("upperarm_l").z, head_of("spine_03").y
chest = [v for v in bm.verts if c_lo < v.co.z < c_hi and v.co.y < c_y and abs(v.co.x) < 0.17]
tips = [min((v for v in chest if v.co.x * sg > 0.03), key=lambda v: v.co.y).co.copy() for sg in (1, -1)]
def w_of(v):
    r = min(math.hypot(v.co.x - t.x, v.co.z - t.z) for t in tips)
    return max(0.0, min(1.0, (0.06 - r) / 0.03))
sub = [v for v in chest if w_of(v) > 0]
wts = [w_of(v) for v in sub]
kd = kdtree.KDTree(len(chest))
for i_, v in enumerate(chest): kd.insert(Vector((v.co.x, 0, v.co.z)), i_)
kd.balance()
sig = 0.014
for _ in range(2):
    ys = [v.co.y for v in chest]; new = []
    for v in sub:
        tw = ty = 0.0
        for (_, i_, d) in kd.find_range(Vector((v.co.x, 0, v.co.z)), sig * 2.5):
            w = math.exp(-d * d / (2 * sig * sig)); tw += w; ty += w * ys[i_]
        new.append(ty / tw)
    for v, y, w in zip(sub, new, wts):
        v.co.y += w * (y - v.co.y)                     # 원뿔처럼 뾰족한 끝을 넓게 흐려 둥근 반구로
for _ in range(6):
    new = [v.co + 0.5 * w * (sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges) - v.co) for v, w in zip(sub, wts)]
    for v, c in zip(sub, new): v.co = c
bm.to_mesh(me); bm.free()

# 4) 뼈 가중치 옮기기: 몸은 원래 메시에서, 새로 붙인 머리·손·발은 해당 뼈에 통째로
for g in list(body.vertex_groups): body.vertex_groups.remove(g)
dt = body.modifiers.new("wt", 'DATA_TRANSFER'); dt.object = src
dt.use_vert_data = True; dt.data_types_verts = {'VGROUP_WEIGHTS'}; dt.vert_mapping = 'POLYINTERP_NEAREST'
dt.layers_vgroup_select_src = 'ALL'; dt.layers_vgroup_select_dst = 'NAME'
activate(body)
bpy.ops.object.datalayout_transfer(modifier="wt")
apply_mod(body, dt)
groups = {g.name: g for g in body.vertex_groups}
for n in bones:
    if n not in groups: groups[n] = body.vertex_groups.new(name=n)
gname = {g.index: g.name for g in body.vertex_groups}
def dom_v(v):
    best, w = "", 0
    for g in v.groups:
        if g.weight > w: best, w = gname.get(g.group, ""), g.weight
    return best
def set_rigid(pred, bone, allow=None):
    idx = [v.index for v in me.vertices if pred(v.co) and (allow is None or dom_v(v).startswith(allow) or dom_v(v) == "")]
    for g in body.vertex_groups: g.remove(idx)
    groups[bone].add(idx, 1.0, 'REPLACE')
    return len(idx)
for s in ("l", "r"):
    wr = head_of("hand_" + s)
    sgn = 1 if s == "l" else -1
    forearm_dir = (wr - head_of("lowerarm_" + s)).normalized()
    set_rigid(lambda p: (p - wr).dot(forearm_dir) > 0.008 and (p - wr).length < 0.2 and p.x * sgn > 0, "hand_" + s,
              ("lowerarm_" + s, "hand_" + s, "thumb", "index", "middle", "ring", "pinky"))
    an = head_of("foot_" + s)
    set_rigid(lambda p: p.z < ankle_z - 0.01 and (Vector((p.x, p.y, 0)) - Vector((an.x, an.y, 0))).length < 0.2 and p.x * sgn > 0, "foot_" + s,
              ("calf_" + s, "foot_" + s, "ball_" + s))
# 크롭 탑 둘레는 팔·쇄골을 따라 올라가지 않게 가슴뼈(spine_03)에 묶는다
t_lo, t_hi = head_of("spine_03").z, head_of("upperarm_l").z - 0.03
sp3 = groups["spine_03"]
for v in me.vertices:
    if not (t_lo < v.co.z < t_hi): continue
    d = dom_v(v)
    if d.startswith(ARM + HAND): continue
    k = max(0.0, min(1.0, (t_hi - v.co.z) / 0.03))
    moved = 0.0
    for g in v.groups:
        nm = gname.get(g.group, "")
        if nm.startswith(("upperarm", "clavicle")):
            dw = g.weight * k; moved += dw; g.weight -= dw
    if moved > 0: sp3.add([v.index], moved, 'ADD')
bpy.ops.object.vertex_group_normalize_all(lock_active=False)
bpy.ops.object.vertex_group_limit_total(limit=4)
bpy.ops.object.vertex_group_normalize_all(lock_active=False)
vg = {g.index: g.name for g in body.vertex_groups}

# 5) 재질: 피부 / 크롭 탑 / 하이웨이스트 레깅스 (경계 높이에서 수평으로 잘라 곧게)
def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16)/255 for i in (0, 2, 4)]
    return [x/12.92 if x <= 0.04045 else ((x+0.055)/1.055)**2.4 for x in c] + [1]
def make_mat(name, hexcol, rough=0.88):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = srgb(hexcol)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in p.inputs: p.inputs["Specular IOR Level"].default_value = 0.2
    return m
M = {k: make_mat(k, c) for k, c in [("skin", "#f2cbb5"), ("top", "#b6ceb2"), ("legging", "#8ea3c0"), ("hair", "#7a5d55"), ("eye", "#d9a993")]}
me.materials.clear()
for k in ("skin", "top", "legging"): me.materials.append(M[k])
waist_z = head_of("spine_02").z - 0.012
top_low = head_of("spine_03").z + 0.03
top_high = head_of("upperarm_l").z - 0.06
# 어깨끈: 겨드랑이 위로 어깨를 넘어 앞뒤로 이어지는 가는 끈
strap_x = abs(head_of("clavicle_l").x + head_of("upperarm_l").x) / 2 * 0.95
strap_w = 0.009
strap_top = head_of("neck_01").z + 0.03
print("STRAP", strap_x, top_high, strap_top)
leg_end = ankle_z + 0.035
bm = bmesh.new(); bm.from_mesh(me)
for z in (waist_z, top_low, top_high, leg_end):
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, z), plane_no=(0, 0, 1))
for x in (strap_x - strap_w, strap_x + strap_w, -strap_x + strap_w, -strap_x - strap_w):
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(x, 0, 0), plane_no=(1, 0, 0))
dl = bm.verts.layers.deform.active
def dom_bm(v):
    best, w = "", 0
    for gi, wt in v[dl].items():
        if gi in vg and wt > w: best, w = vg[gi], wt
    return best
for f in bm.faces:
    z = f.calc_center_median().z
    doms = [dom_bm(v) for v in f.verts]
    arm = sum(d.startswith(ARM + HAND) for d in doms) > len(doms) / 2
    if arm or z <= leg_end: f.material_index = 0
    elif z < waist_z: f.material_index = 2
    elif top_low < z < top_high: f.material_index = 1
    elif top_high <= z < strap_top and abs(abs(f.calc_center_median().x) - strap_x) < strap_w: f.material_index = 1
    else: f.material_index = 0
    f.smooth = True
bm.to_mesh(me); bm.free()

# 6) 번 머리: 달걀 머리 위에 얇게 덮이는 머리카락 + 둥근 번
# 두피 면을 그대로 복사해 살짝 띄운 뒤 두께를 준다(귀 둘레와 이마 아래는 비운다)
ears = []
for sg in (1, -1):
    side = [p for p in head_pts if p.x * sg > 0 and abs(p.z - eye_z) < 0.04]
    ears.append(max(side, key=lambda p: p.x * sg))
def is_hair(c):
    if c.z < eye_z - 0.11 or (c - egg_c).length > 0.2: return False
    if any((c - e).length < 0.03 for e in ears): return False
    t = max(0.0, min(1.0, (c.y - hp_lo.y) / (hp_hi.y - hp_lo.y)))    # 0 이마 … 1 뒤통수
    line = eye_z + 0.075 - 0.035 * (abs(c.x - egg_c.x) / EGG[0]) ** 2   # 이마 머리선(관자놀이 쪽이 낮다)
    line = line * (1 - t ** 1.3) + (eye_z - 0.1) * t ** 1.3           # 뒤로 갈수록 목덜미까지 내려온다
    return c.z > line
hm = bmesh.new(); hm.from_mesh(me)
hm.faces.ensure_lookup_table()
hd = hm.verts.layers.deform.active
head_i = [i_ for i_, n_ in vg.items() if n_ in ("head", "neck_01")]
def head_w(v): return sum(v[hd].get(i_, 0.0) for i_ in head_i)
kill = [f for f in hm.faces if not (all(head_w(v) > 0.5 for v in f.verts) and is_hair(f.calc_center_median()))]
bmesh.ops.delete(hm, geom=kill, context='FACES')
hm.verts.layers.deform.remove(hd)                     # 몸의 뼈 가중치는 버리고 아래에서 머리뼈에만 묶는다
hm.normal_update()
for v in hm.verts: v.co += v.normal * 0.006
# 들쭉날쭉한 머리선만 살짝 고른다(경계 변이 꼭 두 개인 점만)
edge = [v for v in hm.verts if v.is_boundary and sum(e.is_boundary for e in v.link_edges) == 2]
for _ in range(12):
    new = [v.co + 0.5 * (sum((e.other_vert(v).co for e in v.link_edges if e.is_boundary), Vector()) / 2 - v.co) for v in edge]
    for v, c in zip(edge, new): v.co = c
hdata = bpy.data.meshes.new("hair"); hm.to_mesh(hdata); hm.free()
hair = bpy.data.objects.new("hair", hdata); bpy.context.collection.objects.link(hair)
for g in list(hair.vertex_groups): hair.vertex_groups.remove(g)
hdata.materials.clear()
activate(hair)
sw = hair.modifiers.new("out", 'SHRINKWRAP'); sw.target = body
sw.wrap_method = 'NEAREST_SURFACEPOINT'; sw.wrap_mode = 'OUTSIDE_SURFACE'; sw.offset = 0.004
apply_mod(hair, sw)
sol = hair.modifiers.new("thick", 'SOLIDIFY'); sol.thickness = 0.005; sol.offset = -1; sol.use_rim = True
apply_mod(hair, sol)
bun = ellipsoid("bun", Vector((egg_c.x, egg_c.y + 0.06, egg_c.z + EGG[2] + 0.005)), (0.05, 0.05, 0.046), segs=(40, 24))
# 얼굴: 큰 눈(흰자·눈동자·하이라이트·위 속눈썹), 또렷한 눈썹, 입술색과 볼 홍조
for k, c in [("eye", "#f6f2ec"), ("eye_iris", "#5a4038"), ("eye_pupil", "#231a18"), ("eye_hl", "#ffffff"),
             ("eye_lash", "#2e2422"), ("eye_brow", "#5b4038"), ("eye_mouth", "#a0635c")]:
    M[k] = make_mat(k, c, 0.6 if k in ("eye", "eye_iris", "eye_pupil", "eye_hl") else 0.9)
FWD = Vector((0, -1, 0))
def tube(name, pts, radii, flat=1.0, segs=8):
    """점을 따라가는 가는 관(속눈썹·눈썹). flat<1이면 얼굴 쪽으로 납작하게."""
    bm2 = bmesh.new(); rings = []
    for k_, p in enumerate(pts):
        t = (pts[min(k_ + 1, len(pts) - 1)] - pts[max(k_ - 1, 0)]).normalized()
        n1 = t.cross(FWD).normalized(); n2 = t.cross(n1).normalized()
        rings.append([bm2.verts.new(p + radii[k_] * (math.cos(a) * n1 + flat * math.sin(a) * n2))
                      for a in (2 * math.pi * q / segs for q in range(segs))])
    for a_, b_ in zip(rings, rings[1:]):
        for q in range(segs): bm2.faces.new((a_[q], a_[(q + 1) % segs], b_[(q + 1) % segs], b_[q]))
    for r_ in (rings[0], rings[-1][::-1]): bm2.faces.new(r_[::-1] if r_ is rings[0] else r_)
    m_ = bpy.data.meshes.new(name); bm2.to_mesh(m_); bm2.free()
    o_ = bpy.data.objects.new(name, m_); bpy.context.collection.objects.link(o_)
    return o_
def skin_hit(p, d=FWD):
    ok, loc, nor, _ = body.ray_cast(p - d * 0.08, d, distance=0.2)
    return (loc, nor) if ok else (None, None)
mid_x = (eyes[0][0].x + eyes[1][0].x) / 2
nose_tip = min((p for p in me.vertices if abs(p.co.x - mid_x) < 0.004 and eye_z - 0.06 < p.co.z < eye_z - 0.01), key=lambda v: v.co.y).co.copy()
lip_z, best = nose_tip.z - 0.03, -1
for q in range(40):                                        # 코끝 아래에서 가장 깊이 들어간 곳 = 입술 사이
    z = nose_tip.z - 0.012 - 0.0008 * q
    loc, _ = skin_hit(Vector((mid_x, nose_tip.y, z)))
    if loc and loc.y > best and nose_tip.z - 0.038 < z < nose_tip.z - 0.024: best, lip_z = loc.y, z
print("FACE nose", nose_tip, "lip_z", lip_z)
face_objs = []
for side, (c, r) in zip((1, -1), eyes):
    R = r * 1.08
    c = c + FWD * (R * 0.22)                          # 흰자가 더 보이게 살짝 앞으로
    out = Vector((side, 0, 0))
    look = (FWD + out * 0.08).normalized()
    parts_ = [("eye", ellipsoid("sclera", c, (R, R, R), None, (32, 20))),
              ("eye_iris", ellipsoid("iris", c + look * (R * 0.88), (R * 0.5, R * 0.2, R * 0.54), basis_from(look, out), (28, 14))),
              ("eye_pupil", ellipsoid("pupil", c + look * (R * 0.97), (R * 0.26, R * 0.12, R * 0.28), basis_from(look, out), (20, 10))),
              ("eye_hl", ellipsoid("hl", c + look * (R * 0.96) + Vector((side * 0.2 * R, 0, 0.22 * R)), (R * 0.11, R * 0.08, R * 0.11), None, (12, 8)))]
    # 위 속눈썹: 흰자 위쪽 가장자리를 따라 바깥 끝이 살짝 올라가는 선
    lash = []
    for q in range(15):
        th = -1.05 + 2.1 * q / 14                          # 안쪽(-) … 바깥(+)
        el = 0.5 * math.cos(th * 1.1) + 0.1
        d_ = Vector((side * math.sin(th) * math.cos(el), -math.cos(th) * math.cos(el), math.sin(el)))
        p = c + d_ * R * 1.08
        if th > 0.75: p.z += (th - 0.75) * R * 0.5
        lash.append(p)
    rads = [0.0006 + 0.0011 * math.sin(math.pi * (q / 14) ** 0.8) for q in range(15)]
    parts_.append(("eye_lash", tube("lash", lash, rads, 0.6)))
    # 눈썹: 눈 위 이마에 붙여 그린 도톰한 활 모양
    brow = []
    for q in range(13):
        u = q / 12
        x = c.x + side * (-0.45 + 1.5 * u) * R
        z = c.z + R * (1.4 + 0.3 * math.sin(math.pi * min(1.0, u * 1.15)) - 0.15 * u)
        loc, nor = skin_hit(Vector((x, c.y, z)))
        if loc: brow.append(loc + nor * 0.0015)
    rb = [0.0019 * (1.15 - 0.6 * (q / max(1, len(brow) - 1)) ** 1.5) for q in range(len(brow))]
    if len(brow) > 3: parts_.append(("eye_brow", tube("brow", brow, rb, 0.45)))
    if side == 1:                                       # 입: 살짝 웃는 가는 선
        mouth = []
        for q in range(11):
            u = q / 10 * 2 - 1
            loc, nor = skin_hit(Vector((mid_x + u * 0.011, c.y, lip_z + 0.0025 * u * u)))
            if loc: mouth.append(loc + nor * 0.0006)
        if len(mouth) > 3: parts_.append(("eye_mouth", tube("mouth", mouth, [0.0007 * (1 - 0.5 * abs(q / (len(mouth) - 1) * 2 - 1)) for q in range(len(mouth))], 0.5)))
    for k, o_ in parts_:
        o_.data.materials.append(M[k])
        for f in o_.data.polygons: f.use_smooth = True
        face_objs.append(o_)
eye_objs = face_objs
for o in (hair, bun, *eye_objs):
    if not o.data.materials: o.data.materials.append(M["hair"])
    for f in o.data.polygons: f.use_smooth = True
    g = o.vertex_groups.new(name="head"); g.add([v.index for v in o.data.vertices], 1.0, 'REPLACE')
# 입술색과 볼 홍조는 정점 색으로 부드럽게 번지게 칠한다(나머지는 흰색 = 원래 색)
cheeks = []
for side, (c, r) in zip((1, -1), eyes):
    loc, _ = skin_hit(Vector((c.x + side * 0.006, c.y, c.z - 0.03)))
    if loc: cheeks.append(loc)
col = me.color_attributes.new("Color", 'FLOAT_COLOR', 'POINT')
LIP, BLUSH = (0.86, 0.55, 0.55), (1.0, 0.74, 0.70)
for v in me.vertices:
    rgb = [1.0, 1.0, 1.0]
    dx, dz = (v.co.x - mid_x) / 0.015, (v.co.z - lip_z) / 0.0075
    if v.co.y < nose_tip.y + 0.03:
        w = max(0.0, 1.0 - (dx * dx + dz * dz)) ** 0.35 * 0.8
        rgb = [a + (b - a) * w for a, b in zip(rgb, LIP)]
        for ch in cheeks:
            d = (v.co - ch).length
            w = math.exp(-d * d / (2 * 0.011 ** 2)) * 0.75
            rgb = [a + (b - a) * w for a, b in zip(rgb, BLUSH)]
    col.data[v.index].color = (*rgb, 1.0)
me.color_attributes.active_color = col
for o in (hair, bun, *eye_objs):
    c_ = o.data.color_attributes.new("Color", 'FLOAT_COLOR', 'POINT')
    for d_ in c_.data: d_.color = (1, 1, 1, 1)

# 합치고 리그에 연결
activate(body)
for o in (hair, bun, *eye_objs): o.select_set(True)
bpy.ops.object.join()
for m_ in list(body.modifiers): body.modifiers.remove(m_)
am = body.modifiers.new("rig", 'ARMATURE'); am.object = rig
if body.data.has_custom_normals: bpy.ops.mesh.customdata_custom_splitnormals_clear()
body.name = "body"; rig.name = "rig"
bpy.data.objects.remove(src, do_unlink=True)

# 7) 내보내기(Draco 압축)
for o in bpy.context.view_layer.objects: o.select_set(o in (body, rig))
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_skins=True,
                          export_animations=False, export_morph=False, export_apply=False,
                          export_yup=True, export_materials='EXPORT', export_texcoords=False,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                          export_draco_position_quantization=14, export_draco_normal_quantization=10,
                          export_vertex_color='ACTIVE', export_all_vertex_colors=False)
print("WROTE", OUT, len(body.data.vertices), "verts")
