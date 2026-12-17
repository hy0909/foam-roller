"""Colourly 여성 모델(TurboSquid 2570830, arte_art, 표준 라이선스)로 body.glb를 만든다.

원본 파일(.blend, 텍스처)은 저장소에 넣지 않는다. 저장소 밖에 풀어 둔 원본을 읽어서
자세·재질을 바꾼 압축 GLB만 만든다.

실행:
  /Applications/Blender.app/Contents/MacOS/Blender -b <원본 폴더>/colourly_female_base_final.blend \
      --python tools/build_colourly.py -- <원본 폴더> <출력 body.glb>

하는 일
  1) 뼈 이름을 index.html이 쓰는 이름(pelvis, spine_01, upperarm_l …)으로 바꾼다.
  2) 원래 속옷 아랫도리는 지우고, 브라탑은 세이지 크롭 탑으로 칠한다.
  3) 몸 메시를 허리(z 1.07)와 발목(z 0.10)에서 잘라 그 사이를 더스티 블루 하이웨이스트 레깅스로 칠한다.
  4) 단발 아랫부분을 머리에 붙게 끌어올리고 뒤통수에 번을 얹는다(모카색).
  5) 원래 텍스처의 명암은 살리고 색만 매트 파스텔로 바꿔 1024px JPEG로 줄인다.
  6) Draco로 압축해 GLB로 내보낸다.
"""
import bpy, bmesh, sys, os, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT = argv[0], argv[1]
TEX = os.path.join(SRC, 'textures')
WORK = os.path.join(SRC, '_work_tex')   # 중간 텍스처도 저장소 밖에 둔다
os.makedirs(WORK, exist_ok=True)

objs = {o.name: o for o in bpy.data.objects}
rig = objs['Rig']
body, clothes, hair = objs['model_body'], objs['model_clothes'], objs['model_hair']
eyes, mouth, hair_x = objs['model_eyes'], objs['model_mouth'], objs['model_hair_extra']

# 머리 메시만 크기·회전이 물체 변환에 들어 있어, 모두 메시 좌표로 굳혀 월드 좌표와 같게 맞춘다
from mathutils import Matrix
for o in (body, clothes, hair, eyes, mouth, hair_x):
    o.data.transform(o.matrix_world.copy())
    o.matrix_parent_inverse = Matrix.Identity(4); o.matrix_basis = Matrix.Identity(4)

# ---------------------------------------------------------------- 1) 뼈 이름
NAME = {'Root': 'root', 'Hips': 'pelvis', 'Spine.001': 'spine_01', 'Spine1': 'spine_02', 'Spine2': 'spine_03',
        'Neck': 'neck_01', 'Head': 'head'}
for s, t in (('L', 'l'), ('R', 'r')):
    NAME.update({f'Shoulder.{s}': f'clavicle_{t}', f'Arm.{s}': f'upperarm_{t}', f'ForeArm.{s}': f'lowerarm_{t}',
                 f'Hand.{s}': f'hand_{t}', f'UpLeg.{s}': f'thigh_{t}', f'Leg.{s}': f'calf_{t}',
                 f'Foot.{s}': f'foot_{t}', f'ToeBase.{s}': f'ball_{t}'})
    for f in ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky'):
        for k in (1, 2, 3):
            NAME[f'Hand{f}{k}.{s}'] = f'{f.lower()}_0{k}_{t}'
for b in rig.data.bones:
    if b.name in NAME:
        b.name = NAME[b.name]   # 정점 그룹 이름도 Blender가 함께 바꾼다
assert all(n in rig.data.bones for n in NAME.values())

# 머리에 아마추어 모디파이어가 두 번 걸려 있으면 하나만 남긴다
for o in (body, clothes, hair, eyes, mouth, hair_x):
    arms = [m for m in o.modifiers if m.type == 'ARMATURE']
    for m in arms[1:]:
        o.modifiers.remove(m)
    arms[0].object = rig

def weight_of(o, v, names):
    t = 0.0
    for g in v.groups:
        if o.vertex_groups[g.group].name in names:
            t += g.weight
    return t

ARM_BONES = {n for n in rig.data.bones.keys() if n.startswith(('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky'))}

# ---------------------------------------------------------------- 2) 옷: 아랫도리 지우기
bm = bmesh.new(); bm.from_mesh(clothes.data); bm.faces.ensure_lookup_table()
# 연결된 덩어리별로 나눠, 아래쪽(골반) 덩어리를 지운다
seen, islands = set(), []
for f in bm.faces:
    if f in seen: continue
    stack, isl = [f], []
    seen.add(f)
    while stack:
        g = stack.pop(); isl.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h not in seen: seen.add(h); stack.append(h)
    islands.append(isl)
kill = []
for isl in islands:
    zc = sum(f.calc_center_median().z for f in isl) / len(isl)
    if zc < 1.15: kill += isl
bmesh.ops.delete(bm, geom=kill, context='FACES')
bm.normal_update()
for v in bm.verts:   # 팔을 들어도 피부가 탑을 뚫고 나오지 않게 살짝 띄운다
    v.co += v.normal * 0.004
bm.to_mesh(clothes.data); bm.free()
print('clothes islands', len(islands), 'removed faces', len(kill))

# ---------------------------------------------------------------- 3) 레깅스: 몸을 허리·발목에서 자르기
WAIST, ANKLE = 1.07, 0.10
dl = None
bm = bmesh.new(); bm.from_mesh(body.data)
deform = bm.verts.layers.deform.active
arm_idx = {body.vertex_groups[n].index for n in ARM_BONES if n in body.vertex_groups}
def is_arm(v):
    return sum(w for gi, w in v[deform].items() if gi in arm_idx) > 0.5
for z in (WAIST, ANKLE):
    geom = [f for f in bm.faces if not any(is_arm(v) for v in f.verts)]
    edges = list({e for f in geom for e in f.edges}); verts = list({v for f in geom for v in f.verts})
    bmesh.ops.bisect_plane(bm, geom=geom + edges + verts, plane_co=(0, 0, z), plane_no=(0, 0, 1))
bm.faces.ensure_lookup_table()
skin_mat = body.data.materials[0]
leg_mat = bpy.data.materials.new('leggings')
body.data.materials.append(leg_mat)
n_leg = 0
for f in bm.faces:
    c = f.calc_center_median()
    if ANKLE < c.z < WAIST and not any(is_arm(v) for v in f.verts):
        f.material_index = 1; n_leg += 1
bm.to_mesh(body.data); bm.free()
print('leggings faces', n_leg, 'body verts', len(body.data.vertices))

# ---------------------------------------------------------------- 4) 번 머리
head_b = rig.data.bones['head']
HC = rig.matrix_world @ head_b.head_local          # 목 위 머리 뿌리
dg = bpy.context.evaluated_depsgraph_get()
bvh = BVHTree.FromObject(body, dg)                  # 쉬는 자세 몸 표면
ZC, ZLOW = 1.655, 1.50                              # 이 높이 아래 머리카락을 끌어올린다
me = hair.data
moved = []
# 번 머리는 머리카락을 뒤로 바짝 묶는다: 앞머리를 뺀 윗머리·뒷머리는 두피에 가깝게 눌러 부피를 줄인다(누웠을 때 머리가 뜨지 않게)
for v in me.vertices:
    p = v.co
    if p.z < ZC + 0.03 or (p.y < HC.y - 0.02 and p.z < 1.75):
        continue
    loc, nrm, _, dist = bvh.find_nearest(p)
    if loc is None or dist < 0.004: continue
    back = min(1.0, max(0.0, (p.y - (HC.y - 0.02)) / 0.06))   # 뒤쪽일수록 더 바짝
    off = 0.004 + dist * (0.55 - 0.35 * back)
    v.co = p.lerp(loc + nrm * off, 1.0)
for v in me.vertices:
    p = v.co.copy()
    if p.z >= ZC + 0.03:
        continue
    t = min(1.0, max(0.0, (ZC + 0.03 - p.z) / 0.03))   # 0(그대로)→1(완전히 끌어올림)
    q = p.copy()
    if p.z < ZC:
        q.z = ZC - (ZC - p.z) * 0.22
    hit = bvh.find_nearest(q)
    if hit[0] is not None:
        loc, nrm, _, dist = hit
        off = 0.004 + min(dist, 0.06) * 0.04
        q = loc + nrm * off
    v.co = p.lerp(q, t)
    if t > 0.3: moved.append(v.index)
# 끌어올린 머리카락 끝이 삐죽하지 않게 고르게 펴고, 두피 안으로 들어간 점은 다시 밖으로 민다
bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
mv = [bm.verts[i] for i in moved]
for _ in range(2):
    bmesh.ops.smooth_vert(bm, verts=mv, factor=0.4, use_axis_x=True, use_axis_y=True, use_axis_z=True)
for v in mv:
    loc, nrm, _, dist = bvh.find_nearest(v.co)
    if loc is not None and (v.co - loc).dot(nrm) < 0.004:
        v.co = loc + nrm * 0.004
bm.to_mesh(me); bm.free()

# 두피: 머리카락 사이로 피부가 비치지 않게 머리카락 밑 두피 면을 머리색으로 칠한다(귀와 얼굴은 뺀다)
scalp_mat = bpy.data.materials.new('hair_scalp')
body.data.materials.append(scalp_mat)
n_scalp = 0
for f in body.data.polygons:
    vs = [body.data.vertices[i].co for i in f.vertices]
    if min(v.z for v in vs) < 1.60: continue
    c = sum((v for v in vs), Vector()) / len(vs)
    ear = abs(c.x) > 0.068 and c.z < 1.69
    if ear: continue
    if c.y > 0.035 or c.z > 1.70 + max(0.0, -c.y) * 0.6:
        f.material_index = 2; n_scalp += 1
print('scalp faces', n_scalp)

# 번: 뒤통수 위쪽에 납작한 공
bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=1.0)
bun = bpy.context.active_object; bun.name = 'model_bun'
top = max((rig.matrix_world @ v.co).z for v in body.data.vertices)
bun.scale = (0.062, 0.054, 0.054)
bun.location = (0, HC.y + 0.035, top - 0.012)   # 정수리 뒤쪽 위: 누워도 번이 바닥을 받치지 않게
bun.rotation_euler = (math.radians(-55), 0, 0)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
# 공을 머리 표면 밖으로 밀어 파묻히는 부분만 겹치게 둔다
bun.data.materials.append(hair.data.materials[0])
uv = bun.data.uv_layers.active
for li, l in enumerate(bun.data.loops):  # 머리 텍스처의 결 무늬 부분을 쓴다
    u, vv = uv.data[li].uv
    uv.data[li].uv = (0.62 + u * 0.3, 0.15 + vv * 0.7)
for p in bun.data.polygons: p.use_smooth = True
vg = bun.vertex_groups.new(name='head'); vg.add(range(len(bun.data.vertices)), 1.0, 'REPLACE')
bun.parent = rig
m = bun.modifiers.new('Armature', 'ARMATURE'); m.object = rig

# ---------------------------------------------------------------- 5) 텍스처 색
def load(name):
    img = bpy.data.images.load(os.path.join(TEX, name + '.png'))
    w, h = img.size
    a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a)
    return img, a.reshape(h, w, 4)

def save(name, arr, size=1024):
    h, w = arr.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=False)
    img.pixels.foreach_set(arr.astype(np.float32).ravel())
    img.scale(size, size)
    img.filepath_raw = os.path.join(WORK, name + '.jpg'); img.file_format = 'JPEG'
    bpy.context.scene.render.image_settings.quality = 88
    img.save()
    img.source = 'FILE'; img.filepath = img.filepath_raw; img.reload()
    return img

def lum(a):
    return a[..., 0] * 0.3 + a[..., 1] * 0.59 + a[..., 2] * 0.11

def tint(a, rgb, lo, hi, keep=0.0):
    """원래 명암(밝기)만 살려 새 색으로 칠한다. keep은 원래 색을 섞는 비율."""
    L = lum(a)
    ref = np.percentile(L, 70)
    s = np.clip(lo + (hi - lo) * (L / max(ref, 1e-4)), 0, 1.15)[..., None]
    out = np.array(rgb, np.float32)[None, None, :] * s
    out = out * (1 - keep) + a[..., :3] * keep
    res = a.copy(); res[..., :3] = np.clip(out, 0, 1); res[..., 3] = 1
    return res

def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return c   # 8비트 이미지 픽셀은 sRGB 값 그대로다

_, body_px = load('m_body_diffuse')
img_skin = save('skin', tint(body_px, srgb('#f6caae'), 0.74, 1.02, keep=0.1))
img_leg = save('leggings', tint(body_px, srgb('#9fb2cc'), 0.78, 1.0))
_, clo_px = load('m_clothes_diffuse')
img_top = save('top', tint(clo_px, srgb('#b5c9a8'), 0.8, 1.0), 512)
_, hair_px = load('m_hair_diffuse')
img_hair = save('hair', tint(hair_px, srgb('#75553f'), 0.62, 1.0), 512)
_, hx_px = load('m_hair_extra_diffuse')
img_hx = save('hair_extra', tint(hx_px, srgb('#75553f'), 0.62, 1.0), 256)
_, eye_px = load('m_eyes_diffuse')
img_eye = save('eye', eye_px, 512)
_, mo_px = load('m_mouth_diffuse')
img_mo = save('mouth', mo_px, 512)

def flat_material(mat, name, img):
    mat.name = name
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = img
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.9
    bsdf.inputs['Metallic'].default_value = 0.0
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

flat_material(skin_mat, 'skin', img_skin)
flat_material(leg_mat, 'leggings', img_leg)
scalp_mat.use_nodes = True
_b = scalp_mat.node_tree.nodes.get('Principled BSDF')
_b.inputs['Base Color'].default_value = (*[x ** 2.2 for x in srgb('#5e4334')], 1)   # 셰이더 색은 선형값
_b.inputs['Roughness'].default_value = 0.9
flat_material(clothes.data.materials[0], 'top', img_top)
flat_material(hair.data.materials[0], 'hair', img_hair)
flat_material(hair_x.data.materials[0], 'hair_extra', img_hx)
flat_material(eyes.data.materials[0], 'eye', img_eye)
flat_material(mouth.data.materials[0], 'eye_mouth', img_mo)   # 'eye'로 시작하면 접촉 계산에서 빠진다

# ---------------------------------------------------------------- 6) 내보내기
bpy.ops.object.select_all(action='DESELECT')
for o in (rig, body, clothes, hair, hair_x, eyes, mouth, bun):
    o.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_skins=True,
                          export_animations=False, export_morph=False, export_apply=False,
                          export_yup=True, export_materials='EXPORT', export_texcoords=True,
                          export_normals=True, export_image_format='JPEG', export_jpeg_quality=85,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                          export_draco_position_quantization=14, export_draco_normal_quantization=10,
                          export_draco_texcoord_quantization=12)
print('wrote', OUT, os.path.getsize(OUT))
