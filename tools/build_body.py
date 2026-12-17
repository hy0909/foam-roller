# 폼롤러 3D 탭에 쓰는 여성 인체 모델(body.glb)을 만든다.
# 실행: /Applications/Blender.app/Contents/MacOS/Blender -b --python tools/build_body.py
# 필요: Blender 4.2 이상 + MPFB 확장(extensions.blender.org의 "mpfb").
# 기본 메시·체형 타깃·game_engine 리그와 가중치는 MakeHuman 에셋이고 CC0다.
import bpy, bmesh, os, sys, importlib, math
from mathutils import Vector

mpfb = importlib.import_module("bl_ext.blender_org.mpfb")
HumanService = importlib.import_module("bl_ext.blender_org.mpfb.services.humanservice").HumanService
TargetService = importlib.import_module("bl_ext.blender_org.mpfb.services.targetservice").TargetService

def laplace(verts, iters, k):
    # 이웃 평균 쪽으로 동시에 당기는 단순 라플라스 다듬기
    vs = list(verts)
    for _ in range(iters):
        new = [v.co + k * (sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges) - v.co) for v in vs]
        for v, c in zip(vs, new): v.co = c

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "body.glb")

# 빈 장면에서 시작
bpy.ops.wm.read_factory_settings(use_empty=True)

# 1) 성인 여성 체형
macro = TargetService.get_default_macro_info_dict()
macro.update({"gender": 0.0, "age": 0.5, "muscle": 0.58, "weight": 0.44, "proportions": 0.95,
              "height": 0.45, "cupsize": 0.42, "firmness": 0.65})
macro["race"] = {"asian": 0.6, "caucasian": 0.3, "african": 0.1}
body = HumanService.create_human(mask_helpers=False, detailed_helpers=True, extra_vertex_groups=False,
                                 feet_on_ground=True, scale=0.1, macro_detail_dict=macro)
TargetService.bake_targets(body)

# 2) game_engine 리그(골반, 척추 3마디, 목, 머리, 쇄골, 팔, 손가락, 다리, 발)
rig = HumanService.add_builtin_rig(body, "game_engine", import_weights=True)
bones = {b.name: b for b in rig.data.bones}
def head_of(n): return rig.matrix_world @ bones[n].head_local

me = body.data
vg = {g.index: g.name for g in body.vertex_groups}

# 눈 위치는 도우미 눈 메시의 가운데로 잡는다
def group_center(name):
    gi = body.vertex_groups[name].index
    pts = [body.matrix_world @ v.co for v in me.vertices if any(g.group == gi and g.weight > 0.5 for g in v.groups)]
    c = sum(pts, Vector()) / len(pts)
    r = max((p - c).length for p in pts)
    return c, r
eyes = [group_center("helper-l-eye"), group_center("helper-r-eye")]

# 3) 도우미 정점(옷 맞춤용 보조 메시)을 지운다
body_gi = body.vertex_groups["body"].index
bm = bmesh.new(); bm.from_mesh(me)
dl = bm.verts.layers.deform.active
bm.verts.ensure_lookup_table()
kill = [v for v in bm.verts if body_gi not in v[dl] or v[dl][body_gi] < 0.5]
bmesh.ops.delete(bm, geom=kill, context='VERTS')
bm.to_mesh(me); bm.free()
# 리그 뼈가 아닌 정점 그룹은 지운다(내보낼 때 쓸모없음)
for g in list(body.vertex_groups):
    if g.name not in bones: body.vertex_groups.remove(g)
vg = {g.index: g.name for g in body.vertex_groups}

# 서브디비전 1단계를 실제 메시에 적용해 실루엣과 관절 굴곡을 매끈하게 한다(뼈 가중치도 함께 나뉜다)
bpy.context.view_layer.objects.active = body
for o in bpy.context.view_layer.objects: o.select_set(o == body)
sub = body.modifiers.new("smooth", 'SUBSURF'); sub.levels = 1; sub.render_levels = 1; sub.quality = 3
bpy.ops.object.modifier_move_to_index(modifier="smooth", index=0)
bpy.ops.object.modifier_apply(modifier="smooth")
me = body.data

# 4) 재질: 피부 / 크롭 탑 / 하이웨이스트 레깅스
def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16)/255 for i in (0, 2, 4)]
    return [x/12.92 if x <= 0.04045 else ((x+0.055)/1.055)**2.4 for x in c] + [1]
def make_mat(name, hexcol, rough=0.85):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = srgb(hexcol)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in p.inputs: p.inputs["Specular IOR Level"].default_value = 0.2
    return m
M = {k: make_mat(k, c) for k, c in [("skin", "#f2cbb5"), ("top", "#b6ceb2"), ("legging", "#8ea3c0"),
                                     ("hair", "#7a5d55"), ("eye", "#d9a993")]}
for k in ("skin", "top", "legging"): me.materials.append(M[k])

ARM = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")
waist_z = head_of("spine_02").z - 0.01           # 배꼽 조금 아래: 레깅스 윗선
top_low = head_of("spine_03").z + 0.03            # 가슴 아래: 크롭 탑 아랫선
top_high = head_of("upperarm_l").z - 0.05          # 겨드랑이 높이: 크롭 탑 윗선
ankle_z = head_of("foot_l").z + 0.03
def dominant_bm(v, dl):
    best, w = "", 0
    for gi, wt in v[dl].items():
        if wt > w and gi in vg: best, w = vg[gi], wt
    return best
# 경계 높이마다 메시를 수평으로 잘라 옷 경계선을 매끈하게 만든다
bm = bmesh.new(); bm.from_mesh(me)
for z in (waist_z, top_low, top_high, ankle_z):
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, z), plane_no=(0, 0, 1))
dl = bm.verts.layers.deform.active
for f in bm.faces:
    c = f.calc_center_median(); z = c.z
    doms = [dominant_bm(v, dl) for v in f.verts]
    arm = sum(d.startswith(ARM) for d in doms) > len(doms) / 2
    if arm or z <= ankle_z: f.material_index = 0
    elif z < waist_z: f.material_index = 2
    elif top_low < z < top_high: f.material_index = 1
    else: f.material_index = 0
    f.smooth = True
# 크롭 탑 안쪽 가슴은 매끈하게 눌러 스포츠 탑처럼 보이게 한다
top_verts = [v for v in bm.verts if top_low + 0.004 < v.co.z < top_high - 0.004 and v.co.y < head_of("spine_03").y
             and not dominant_bm(v, dl).startswith(ARM)]
# 가슴 앞쪽 깊이(y)를 1.2cm 반경으로 흐리게 해 작은 돌기를 없앤다. 정점이 아주 촘촘한 곳도 거리 기준이라 고르게 펴진다
from mathutils import kdtree
kd = kdtree.KDTree(len(top_verts))
for n_, v in enumerate(top_verts): kd.insert(Vector((v.co.x, 0, v.co.z)), n_)
kd.balance()
sig = 0.012
bm.normal_update()
def _avg_n(v):
    acc = Vector()
    for (co, n_, d) in kd.find_range(Vector((v.co.x, 0, v.co.z)), 0.025): acc += top_verts[n_].normal
    return acc.normalized()
frontness = [max(0.0, min(1.0, (-_avg_n(v).y - 0.45) / 0.35)) for v in top_verts]
for _ in range(2):
    ys = [v.co.y for v in top_verts]
    new = []
    for v in top_verts:
        tw = ty = 0.0
        for (co, n_, d) in kd.find_range(Vector((v.co.x, 0, v.co.z)), sig * 2.5):
            w = math.exp(-d * d / (2 * sig * sig)); tw += w; ty += w * ys[n_]
        new.append(ty / tw)
    # 띠 가장자리 가까이는 덜 바꿔 경계선이 그대로 이어지게 한다
    for v, y, fr in zip(top_verts, new, frontness):
        edge = min(v.co.z - top_low, top_high - v.co.z)
        a = max(0.0, min(1.0, (edge - 0.004) / 0.015)) * fr
        v.co.y = v.co.y + a * (y - v.co.y)
bm.to_mesh(me); bm.free()

def dominant(v):
    best, w = None, 0
    for g in v.groups:
        if g.weight > w and g.group in vg: best, w = vg[g.group], g.weight
    return best or ""

# 얼굴 이목구비를 살짝 눌러 단순하게 만든다(눈 자리는 그대로)
bm = bmesh.new(); bm.from_mesh(me); dl = bm.verts.layers.deform.active
hc = head_of("head")
face_v = [v for v in bm.verts if dominant_bm(v, dl) == "head" and v.co.y < hc.y - 0.05
          and all((v.co - e[0]).length > e[1] * 1.6 for e in eyes)]
laplace(face_v, 6, 0.5)
bm.to_mesh(me); bm.free()

# 5) 머리카락: 머리를 감싸는 구를 두피에 감아 붙이고, 비스듬한 면으로 머리선을 자른 매끈한 덮개
head_c = head_of("head")
eye_z = (eyes[0][0].z + eyes[1][0].z) / 2
hv = [body.matrix_world @ v.co for v in me.vertices if dominant(v) == "head"]
lo = Vector((min(p.x for p in hv), min(p.y for p in hv), min(p.z for p in hv)))
hi = Vector((max(p.x for p in hv), max(p.y for p in hv), max(p.z for p in hv)))
hc = (lo + hi) / 2; hc.z = max(hc.z, eye_z)
bpy.ops.mesh.primitive_uv_sphere_add(segments=72, ring_count=48, radius=1, location=hc)
hair = bpy.context.active_object; hair.name = "hair"
hair.scale = ((hi.x - lo.x) * 0.62, (hi.y - lo.y) * 0.62, (hi.z - hc.z) * 1.15)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
# 머리선: 앞은 눈썹 위, 옆은 귀 윗부분, 뒤는 목덜미 위를 지나는 비스듬한 면 아래를 지운다
front = Vector((0, lo.y, eye_z + 0.05)); back = Vector((0, hi.y, eye_z - 0.055))
n = (back - front).cross(Vector((1, 0, 0))).normalized()
if n.z < 0: n = -n
bm = bmesh.new(); bm.from_mesh(hair.data)
bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=front - hair.location,
                       plane_no=n, clear_inner=True)
bm.to_mesh(hair.data); bm.free()
def wrap(obj, mode, offset):
    bpy.context.view_layer.objects.active = obj
    for o in bpy.context.view_layer.objects: o.select_set(o == obj)
    sw = obj.modifiers.new("wrap", 'SHRINKWRAP'); sw.target = body
    sw.wrap_method = 'NEAREST_SURFACEPOINT'; sw.wrap_mode = mode; sw.offset = offset
    bpy.ops.object.modifier_apply(modifier="wrap")
wrap(hair, 'ON_SURFACE', 0.012)
bm = bmesh.new(); bm.from_mesh(hair.data)
laplace(bm.verts, 8, 0.5)                                  # 귀·이목구비 자국을 지운다
laplace([v for v in bm.verts if v.is_boundary], 10, 0.5)   # 머리선을 고르게
bm.to_mesh(hair.data); bm.free()
wrap(hair, 'OUTSIDE_SURFACE', 0.009)                        # 파고든 곳만 밖으로
bm = bmesh.new(); bm.from_mesh(hair.data)
laplace([v for v in bm.verts if v.is_boundary], 30, 0.5)   # 감아 붙이며 생긴 머리선 굴곡을 다시 고른다
laplace(bm.verts, 2, 0.4)
bm.to_mesh(hair.data); bm.free()
sol = hair.modifiers.new("thick", 'SOLIDIFY'); sol.thickness = 0.006; sol.offset = -1
bpy.ops.object.modifier_apply(modifier="thick")
for f in hair.data.polygons: f.use_smooth = True
hair.data.materials.clear(); hair.data.materials.append(M["hair"])
g = hair.vertex_groups.new(name="head"); g.add([v.index for v in hair.data.vertices], 1.0, 'REPLACE')

def add_sphere(name, center, radius, scale, mat, bone):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=radius, location=center)
    s = bpy.context.active_object; s.name = name; s.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for f in s.data.polygons: f.use_smooth = True
    s.data.materials.append(mat)
    g = s.vertex_groups.new(name=bone); g.add([v.index for v in s.data.vertices], 1.0, 'REPLACE')
    return s
top_z = max((body.matrix_world @ v.co).z for v in me.vertices)
bun = add_sphere("bun", Vector((head_c.x, head_c.y + 0.07, top_z - 0.005)), 0.05, (1, 1, 0.92), M["hair"], "head")
eye_objs = [add_sphere("eye", c, r * 0.92, (1, 1, 1), M["eye"], "head") for c, r in eyes]

# 머리카락·번·눈을 몸 메시에 합쳐 하나의 스킨드 메시로 만든다
for o in bpy.context.view_layer.objects: o.select_set(o in [body, hair, bun] + eye_objs)
bpy.context.view_layer.objects.active = body
bpy.ops.object.join()
for m_ in list(body.modifiers):
    if m_.type != 'ARMATURE': body.modifiers.remove(m_)
if not any(m_.type == 'ARMATURE' for m_ in body.modifiers):
    am = body.modifiers.new("rig", 'ARMATURE'); am.object = rig

body.name = "body"; rig.name = "rig"
# 사용자 지정 법선이 남아 있으면 매끈하게 다듬은 모양 대신 옛 음영이 보인다. 지우고 다시 계산하게 한다
bpy.context.view_layer.objects.active = body
for o in bpy.context.view_layer.objects: o.select_set(o == body)
if body.data.has_custom_normals: bpy.ops.mesh.customdata_custom_splitnormals_clear()
print("CUSTOM_NORMALS_LEFT", body.data.has_custom_normals)

# 5) 내보내기
for o in bpy.context.view_layer.objects: o.select_set(o in (body, rig))
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_skins=True,
                          export_animations=False, export_morph=False, export_apply=False,
                          export_yup=True, export_materials='EXPORT', export_texcoords=False,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                          export_draco_position_quantization=14, export_draco_normal_quantization=10)
print("WROTE", OUT, len(me.vertices), "verts")
