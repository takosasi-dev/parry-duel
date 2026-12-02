# blendkit: 自作ソフトの絵を Blender 4.2 で描き出す共通の部品(照明・材質・形・カメラ・書き出し)。
# 絵柄をそろえるため、どのリポジトリの描き出しもこの部品だけで組む。各リポジトリの tools/art/ に同じ物の写しを置く(直す時は全部の写しをそろえる)。
# 絵柄: 丸みのある「おもちゃ」の質感。左上からのやわらかい光、縁の照り、色は sRGB の 16 進で渡す(Standard で写すので色がずれない)。
import math
import sys

import bmesh
import bpy

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def lin(hexcol):
    """'#ff7a59' → 線形の RGBA(Blender の材質の色は線形)。"""
    h = hexcol.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


def reset(samples=96):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "CUDA"  # OptiX はこの版とドライバーで初期化に失敗した(2026-12-01)
        prefs.get_devices()
        if any(d.type == "CUDA" for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == "CUDA"
            sc.cycles.device = "GPU"
    except Exception:
        pass
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.compression = 60
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    return sc


def world(sc, top="#3a5a6a", bottom="#0a1418", strength=1.0):
    """上が明るく下が暗い空(映り込みと環境光)。"""
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mp = nt.nodes.new("ShaderNodeMapRange")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    mp.inputs["From Min"].default_value = -1.0
    mp.inputs["From Max"].default_value = 1.0
    nt.links.new(sep.outputs["Z"], mp.inputs["Value"])
    nt.links.new(mp.outputs["Result"], ramp.inputs["Fac"])
    cr = ramp.color_ramp
    cr.elements[0].color = lin(bottom)
    cr.elements[1].color = lin(top)
    bg.inputs["Strength"].default_value = strength
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def area(name, loc, rot, size, power, color="#ffffff"):
    d = bpy.data.lights.new(name, "AREA")
    d.shape = "RECTANGLE"
    d.size, d.size_y = size
    d.energy = power
    d.color = lin(color)[:3]
    o = bpy.data.objects.new(name, d)
    o.location = loc
    o.rotation_euler = [math.radians(a) for a in rot]
    bpy.context.collection.objects.link(o)
    o.visible_camera = False
    return o


def studio(scale=1.0, key=1.0, rim_color="#bff4ff"):
    """決まった 3 灯: 左上前の主光・右の弱い補助・後ろ上の縁の光。scale は被写体の大きさ(単位)。"""
    s = scale
    area("key", (-3.2 * s, -4.0 * s, 4.2 * s), (52, 0, -38), (3 * s, 3 * s), 900 * s * s * key)
    area("fill", (4.0 * s, -3.0 * s, 0.5 * s), (80, 0, 52), (4 * s, 4 * s), 160 * s * s * key)
    area("rim", (0.8 * s, 4.0 * s, 3.4 * s), (-50, 0, 170), (3 * s, 1.2 * s), 700 * s * s * key, rim_color)


def sun_light(power=3.0, rot=(40, 0, -30), color="#ffffff"):
    """平らな面にむらなく当たる光(並べて使うマスの絵は、これでないとマスごとに濃淡の縞が出る)。既定は左上の手前から。"""
    d = bpy.data.lights.new("sun", "SUN")
    d.energy = power
    d.color = lin(color)[:3]
    d.angle = math.radians(8)
    o = bpy.data.objects.new("sun", d)
    o.rotation_euler = [math.radians(a) for a in rot]
    bpy.context.collection.objects.link(o)
    return o


def material(name, hexcol, rough=0.45, sss=0.0, coat=0.0, metallic=0.0, emit=0.0, alpha=1.0, transmission=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(hexcol)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (1.0, 0.45, 0.3)
        b.inputs["Subsurface Scale"].default_value = 0.08
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.08
    if emit:
        b.inputs["Emission Color"].default_value = lin(hexcol)
        b.inputs["Emission Strength"].default_value = emit
    if transmission:
        b.inputs["Transmission Weight"].default_value = transmission
        b.inputs["IOR"].default_value = 1.31
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
    return m


def bump(m, scale=6.0, strength=0.2, kind="noise", detail=4.0, coords="Object"):
    """材質の面に細かい凹凸(noise = ざらざら、voronoi = 石の粒)。"""
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    if kind == "voronoi":
        tex = nt.nodes.new("ShaderNodeTexVoronoi")
        src = tex.outputs["Distance"]
    else:
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Detail"].default_value = detail
        src = tex.outputs["Fac"]
    tex.inputs["Scale"].default_value = scale
    bp = nt.nodes.new("ShaderNodeBump")
    nt.links.new(tc.outputs[coords], tex.inputs["Vector"])
    nt.links.new(src, bp.inputs["Height"])
    bp.inputs["Strength"].default_value = strength
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def fog(m, near_hex, far_hex, start=2.0, end=30.0, low_z=-8.0, high_z=8.0, low_hex=None):
    """カメラから遠いほど水や霧の色に溶かす(背景の奥行き)。霧の色は高さで near_hex(上)→ low_hex(下)。"""
    nt = m.node_tree
    out = nt.nodes["Material Output"]
    surf = out.inputs["Surface"].links[0].from_socket
    cam = nt.nodes.new("ShaderNodeCameraData")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = start
    mr.inputs["From Max"].default_value = end
    nt.links.new(cam.outputs["View Z Depth"], mr.inputs["Value"])
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    hz = nt.nodes.new("ShaderNodeMapRange")
    hz.inputs["From Min"].default_value = low_z
    hz.inputs["From Max"].default_value = high_z
    nt.links.new(sep.outputs["Z"], hz.inputs["Value"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = lin(low_hex or far_hex)
    ramp.color_ramp.elements[1].color = lin(near_hex)
    nt.links.new(hz.outputs["Result"], ramp.inputs["Fac"])
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mr.outputs["Result"], mix.inputs["Fac"])
    nt.links.new(surf, mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def _active(o, name, mat):
    o.name = name
    if mat:
        o.data.materials.append(mat)
    return o


def smooth(o, angle=40):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    try:
        bpy.ops.object.shade_auto_smooth(angle=math.radians(angle))
    except Exception:
        bpy.ops.object.shade_smooth()


def soften(o, width=0.05, seg=3, angle=40):
    """角を面取りして照りを乗せる。"""
    m = o.modifiers.new("bev", "BEVEL")
    m.width = width
    m.segments = seg
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(angle)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=m.name)
    smooth(o)
    return o


def rbox(name, w, h, d, r, loc=(0, 0, 0), mat=None, seg=8):
    """角の丸い箱(幅 w = X・奥行き d = Y・高さ h = Z)。全部の辺を r で丸める。"""
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.scale = (w, d, h)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if r > 0:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=r, segments=seg, profile=0.5, affect="EDGES")
        bm.to_mesh(o.data)
        bm.free()
    smooth(o, 60)
    return _active(o, name, mat)


def ball(name, r, loc=(0, 0, 0), scale=(1, 1, 1), mat=None, seg=48):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=seg, ring_count=seg // 2)
    o = bpy.context.active_object
    o.scale = scale
    bpy.ops.object.shade_smooth()
    return _active(o, name, mat)


def cyl(name, r, d, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, verts=48, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d, vertices=verts, location=loc, rotation=[math.radians(a) for a in rot])
    o = bpy.context.active_object
    _active(o, name, mat)
    if bevel:
        soften(o, bevel, 3)
    return o


def cone(name, r, d, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, verts=32, r2=0.0):
    bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=d, vertices=verts, location=loc, rotation=[math.radians(a) for a in rot])
    o = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    return _active(o, name, mat)


def torus(name, R, r, loc=(0, 0, 0), rot=(0, 0, 0), mat=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, location=loc, rotation=[math.radians(a) for a in rot],
                                     major_segments=64, minor_segments=24)
    o = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    return _active(o, name, mat)


def tube(name, pts, radii, mat=None, res=6):
    """点の列を通る太さの変わる管(足・ケーブル・線)。pts は (x, y, z)、radii は点ごとの太さ。"""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 1.0
    cu.bevel_resolution = res
    cu.use_fill_caps = True
    sp = cu.splines.new("NURBS")
    sp.points.add(len(pts) - 1)
    for p, (x, y, z), r in zip(sp.points, pts, radii):
        p.co = (x, y, z, 1.0)
        p.radius = r
    sp.use_endpoint_u = True
    sp.order_u = min(4, len(pts))
    sp.resolution_u = 16
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    if mat:
        cu.materials.append(mat)
    return o


def text3d(name, body, size=1.0, depth=0.1, loc=(0, 0, 0), mat=None, font=None, align="CENTER"):
    """立体の文字(ASCII 向け。日本語は PIL で後から重ねる)。正面(-Y)を向く。"""
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = depth
    cu.bevel_depth = depth * 0.35
    cu.bevel_resolution = 3
    cu.align_x = align
    cu.align_y = "CENTER"
    if font:
        cu.font = bpy.data.fonts.load(font)
    o = bpy.data.objects.new(name, cu)
    o.location = loc
    o.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.collection.objects.link(o)
    if mat:
        cu.materials.append(mat)
    return o


def ortho_cam(sc, width, res, center=(0, 0), tilt=0.0, dist=20.0):
    """正面(-Y から +Y を見る)の平行投影。width は写す横幅(単位)、res は (幅 px, 高さ px)。tilt は上から見下ろす角度(度)。"""
    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cd.ortho_scale = width if res[0] >= res[1] else width * res[1] / res[0]
    cd.clip_end = 200
    o = bpy.data.objects.new("cam", cd)
    a = math.radians(tilt)
    o.location = (center[0], -dist * math.cos(a), center[1] + dist * math.sin(a))
    o.rotation_euler = (math.radians(90 - tilt), 0, 0)
    bpy.context.collection.objects.link(o)
    sc.camera = o
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    return o


def persp_cam(sc, loc, target, lens=50, res=(1280, 640)):
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.clip_end = 400
    o = bpy.data.objects.new("cam", cd)
    o.location = loc
    bpy.context.collection.objects.link(o)
    tgt = bpy.data.objects.new("cam_target", None)
    tgt.location = target
    bpy.context.collection.objects.link(tgt)
    c = o.constraints.new("TRACK_TO")
    c.target = tgt
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    sc.camera = o
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    return o


def shadow_catcher(z=0.0, size=40.0):
    """影だけを受ける床(透明の背景に影だけ落ちる)。"""
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    o = bpy.context.active_object
    o.name = "catcher"
    o.is_shadow_catcher = True
    return o


def hero_scene(kind="hero", samples=128, accent="#4fe0cf", tilt=18.0, dist=None, height=1.0):
    """見出し・アイコン用の決まった構図。題材は原点のまわり、床(z = 0)の上に高さ 2 単位(幅 3 単位)ほどで置く。
    kind = "hero": 1280×640 で、原点が絵の右寄り(横 68%)に来る。"icon": 1024 四方の真ん中。
    背景は透明で、床には影だけが落ちる(hero.py が背景と字を敷く)。斜めから見せたい時は題材の側を z 軸で回す。"""
    sc = reset(samples)
    world(sc, "#cfe6ee", "#1a2a30", 0.55)
    s = 2.2
    area("key", (-3.0 * s, -3.2 * s, 4.0 * s), (50, 0, -42), (2.6 * s, 2.6 * s), 1100 * s * s)
    area("fill", (4.2 * s, -2.4 * s, 1.2 * s), (75, 0, 58), (4 * s, 4 * s), 220 * s * s)
    area("rim", (1.5 * s, 3.8 * s, 3.0 * s), (-55, 0, 160), (3 * s, 1.2 * s), 900 * s * s, accent)
    shadow_catcher(0.0, 60.0)
    a = math.radians(tilt)
    dist = dist or (6.6 if kind == "icon" else 11.0)
    if kind == "icon":
        res, shift = (1024, 1024), 0.0
    else:
        res, shift = (1280, 640), -0.18 * dist * 36.0 / 50.0  # 絵の横 68% に原点が来るよう、見る点を左へずらす
    persp_cam(sc, (shift, -dist * math.cos(a), height + dist * math.sin(a)), (shift, 0, height), 50, res)
    return sc


def clear_objects():
    """照明・カメラ・空は残して、形だけを消す(同じ照明で何枚も描く時)。"""
    for o in list(bpy.data.objects):
        if o.type in ("MESH", "CURVE", "FONT"):
            bpy.data.objects.remove(o, do_unlink=True)


def render(sc, path):
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path, flush=True)
