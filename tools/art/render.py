# ParryDuel の立体の絵を Blender で描き出す。共通の部品は同じフォルダの blendkit.py。
# 使い方: blender --background --factory-startup --python tools/art/render.py -- <出力フォルダ> [game|promo|all|名前,名前]
# 出る物(PNG・背景は透明)。このあと python tools/art/pack.py <出力フォルダ> が assets/art/ と docs/hero.png に置く。
#   boss-1..3.png  敵の形(六角・ひし形・逆三角)の結晶。1 単位 = 100 px で 3 単位四方を 2 倍の 600 px。
#                  中の形(振り子の揺れ)・芯の光・ひび・割れる時のかけらはコードが重ねる
#   player.png     自分の三角(上向き)。3 単位四方 = 半径 28 px の 3 倍を 2 倍で 168 px。色はコードが掛ける(白っぽく描く)
#   white.png・red.png  攻撃の頭(白い玉・下向きの赤い三角)。白と赤・丸と三角の区別は今までどおり。光と輪はコード
#   deep.png       背景の奥の六角の石畳(縦横に繰り返す)
#   promo-hero.png・promo-icon.png  README の見出しとアイコンの題材(blendkit の hero_scene)
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import blendkit as K  # noqa: E402

OUT = K.ARGS[0] if K.ARGS else "."
WHAT = K.ARGS[1] if len(K.ARGS) > 1 else "all"
os.makedirs(OUT, exist_ok=True)

# ui/kit.gd の色(敵はコードが col.darkened(0.42 前後) で塗っていたので、同じくらいの明るさに落として渡す)
C_BOSS = ["#536070", "#7a6440", "#7e3e3e"]
C_RED = "#ff4d4d"
SIDES = {1: (6, 1.1, 0), 2: (4, 1.2, 0), 3: (3, 1.2, 180)}  # 辺の数・半径(単位)・回し(Blender の円柱は回し 0 で頂点が上)


def gem(name, sides, r, spin, mat, face, depth=0.5):
    """多角形の柱に、浅い角すいの正面を乗せた結晶。正面は -Y(カメラ側)。"""
    K.cyl(name, r, depth, (0, 0, 0), (90, spin, 0), mat, verts=sides, bevel=0.06 * r)
    K.cone(name + "_face", r * 0.86, 0.24 * r, (0, -depth / 2.0 - 0.12 * r, 0), (90, spin, 0), face, verts=sides, r2=r * 0.5)


def bosses():
    for b in (1, 2, 3):
        sc = K.reset(128)
        K.world(sc, "#7c8796", "#0a0c10", 0.5)
        K.studio(1.3)
        sides, r, spin = SIDES[b]
        body = K.material("body", C_BOSS[b - 1], rough=0.35, coat=0.6)
        K.bump(body, scale=9.0, strength=0.08)
        gem("boss", sides, r, spin, body, body)
        K.ortho_cam(sc, 3.0, (600, 600), (0, 0))
        K.render(sc, f"{OUT}/boss-{b}.png")


def player():
    sc = K.reset(96)
    K.world(sc, "#c8d0d8", "#1a1e24", 0.6)
    K.studio(1.0)
    m = K.material("p", "#e8f2ea", rough=0.3, coat=0.7)
    gem("player", 3, 1.0, 0, m, m, depth=0.45)
    K.ortho_cam(sc, 3.0, (168, 168), (0, 0))
    K.render(sc, f"{OUT}/player.png")


def heads():
    sc = K.reset(96)
    K.world(sc, "#e6eaef", "#20242a", 0.7)
    K.studio(1.0)
    K.ball("w", 1.0, (0, 0, 0), (1, 1, 1), K.material("w", "#f4f6f8", rough=0.18, coat=1.0, emit=0.6))  # 灰色の玉に見えないよう、少し自分で光らせる
    K.ortho_cam(sc, 3.0, (132, 132), (0, 0))
    K.render(sc, f"{OUT}/white.png")
    sc = K.reset(96)
    K.world(sc, "#e6eaef", "#20242a", 0.6)
    K.studio(1.0)
    m = K.material("r", C_RED, rough=0.25, coat=0.8, emit=0.25)
    gem("red", 3, 1.0, 180, m, m, depth=0.4)
    K.ortho_cam(sc, 3.0, (166, 166), (0, 0))
    K.render(sc, f"{OUT}/red.png")


# ---- 背景の奥の六角の石畳。頂点が上の六角を、横 10 個・縦 12 段(偶数)で 1 周させるので縦横に繰り返せる ----
def deep():
    a = 0.4
    w = math.sqrt(3) * a
    W, H = 10 * w, 12 * 1.5 * a
    sc = K.reset(64)
    K.world(sc, "#8a94a4", "#0c0e12", 0.45)
    K.sun_light(2.4, (35, 0, -25))
    K.rbox("grout", W * 1.6, H * 1.6, 0.2, 0.0, (W / 2.0, 0.25, -H / 2.0), K.material("grout", "#111318", rough=0.95))
    looks = []
    for i, c in enumerate(("#3b414b", "#434a55", "#353a43")):
        m = K.material(f"stone{i}", c, rough=0.7)
        K.bump(m, scale=14.0, strength=0.25)
        looks.append(m)
    protos = {}
    for row in range(-1, 14):
        for col in range(-1, 12):
            x = col * w + (w / 2.0 if row % 2 else 0.0)
            z = -row * 1.5 * a
            look = ((row % 12) * 7 + (col % 10) * 3) % 3  # 端をまたいでも同じ石
            dy = ((row % 12) * 13 + (col % 10) * 5) % 4 * 0.02  # 少しずつ高さを変える(端をまたいでも同じ値)
            if look not in protos:
                protos[look] = K.cyl(f"hex{look}", a * 0.93, 0.3, (x, dy, z), (90, 30, 0), looks[look], verts=6, bevel=0.04)
                continue
            o = bpy.data.objects.new(f"hex{row}_{col}", protos[look].data)
            o.location = (x, dy, z)
            o.rotation_euler = protos[look].rotation_euler
            bpy.context.collection.objects.link(o)
    K.ortho_cam(sc, W, (round(W * 100), round(H * 100)), (W / 2.0, -H / 2.0))
    K.render(sc, f"{OUT}/deep.png")


# ---- README の見出しとアイコン: 弾く線の上で、白い玉を弾いた瞬間(火花)と、奥の赤い逆三角の敵 ----
def promo():
    for kind in ("hero", "icon"):
        sc = K.hero_scene(kind, accent="#ffe066")
        line = K.material("line", "#e6e6e6", rough=0.3, coat=0.5)
        K.cyl("bar", 0.06, 3.2, (0, 0, 0.45), (0, 90, 0), line)
        for x in (-0.8, 0.0, 0.8):
            K.torus(f"ring{x}", 0.22, 0.035, (x, 0, 0.45), (90, 0, 0), line)
        K.ball("white", 0.26, (0.0, -0.05, 0.86), (1, 1, 1), K.material("w", "#f4f6f8", rough=0.18, coat=1.0, sss=0.3))
        spark = K.material("spark", "#ffe066", emit=6.0)
        for k in range(9):
            ang = math.radians(-70 + k * 17.5)
            ln = 0.35 + 0.15 * (k % 3)
            K.tube(f"sp{k}", [(math.sin(ang) * 0.3, -0.1, 0.6 + math.cos(ang) * 0.3), (math.sin(ang) * (0.3 + ln), -0.1, 0.6 + math.cos(ang) * (0.3 + ln))],
                   [0.025, 0.006], spark, res=2)
        boss = K.material("boss", C_BOSS[2], rough=0.35, coat=0.6)
        o = K.cyl("boss", 0.62, 0.32, (0.5, 1.6, 1.85), (90, 90, 0), boss, verts=3, bevel=0.04)
        o.rotation_euler = (math.radians(90), math.radians(180), math.radians(-12))
        pl = K.material("pl", "#7ce38b", rough=0.3, coat=0.6)
        K.cyl("player", 0.22, 0.16, (0.0, -0.9, 0.22), (90, 0, 0), pl, verts=3, bevel=0.02)
        for li in bpy.data.lights:
            li.energy *= 0.6
        K.render(sc, f"{OUT}/promo-{kind}.png")


JOBS = {"bosses": bosses, "player": player, "heads": heads, "deep": deep, "promo": promo}
GROUPS = {"game": ["bosses", "player", "heads", "deep"], "promo": ["promo"], "all": list(JOBS)}
for job in GROUPS.get(WHAT, WHAT.split(",")):  # 1 つだけ描き直す時は bosses・heads のように名前を並べる
    JOBS[job]()
