# tools/art/render.py が描き出した PNG を assets/art/ に置き、README の見出し(docs/hero.png)とアイコン(assets/art/icon.png)を組む。
# 使い方: python tools/art/pack.py <render.py の出力フォルダ>
#   boss-1..3・player・white・red → そのまま(大きさは render.py が決めている)
#   deep.png → RGB にして(縦横に繰り返す背景の奥の石畳)
#   見出しとアイコンは promo-hero・promo-icon(透明の背景に影)へ、石畳の背景と題字を敷く。字体は tools/font_src/(subset_font.py が取る原本)
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(sys.argv[1])
OUT = ROOT / "assets" / "art"
OUT.mkdir(parents=True, exist_ok=True)
BG = (14, 17, 22)
TEXT = (230, 230, 230)
DIM = (139, 149, 165)
SPARK = (255, 224, 102)


def load(name):
    return Image.open(SRC / f"{name}.png").convert("RGBA")


def save(im, name):
    im.save(OUT / f"{name}.png", optimize=True)
    print(name, im.size, (OUT / f"{name}.png").stat().st_size)


def main():
    for n in ("boss-1", "boss-2", "boss-3", "player", "white", "red"):
        save(load(n), n)
    save(load("deep").convert("RGB"), "deep")
    if (SRC / "promo-hero.png").exists():
        promo()
    return 0


def font(size, weight):
    f = ImageFont.truetype(str(ROOT / "tools" / "font_src" / "NotoSansJP.ttf"), size)
    try:
        f.set_variation_by_axes([weight])
    except OSError:
        pass
    return f


def plate(w, h, center):
    """背景: ゲームと同じ黒に近い紺に、奥の石畳を薄く敷き、題材の後ろに火花の色のにじみ。"""
    deep = Image.open(OUT / "deep.png").convert("RGB")
    tile = Image.new("RGB", (w, h))
    for y in range(0, h, deep.height):
        for x in range(0, w, deep.width):
            tile.paste(deep, (x, y))
    base = Image.blend(Image.new("RGB", (w, h), BG), tile, 0.22)
    glow = Image.new("L", (w, h), 0)
    r = int(min(w, h) * 0.45)
    cx, cy = int(w * center[0]), int(h * center[1])
    ImageDraw.Draw(glow).ellipse((cx - r, cy - r, cx + r, cy + r), fill=60)
    glow = glow.filter(ImageFilter.GaussianBlur(r * 0.5))
    return Image.composite(Image.new("RGB", (w, h), SPARK), base, glow).convert("RGBA")


def promo():
    w, h = 1280, 640
    bg = plate(w, h, (0.68, 0.55))
    shade = Image.linear_gradient("L").rotate(90).resize((w, h)).point(lambda v: int(max(0, v - 70) * 0.8))
    bg = Image.composite(Image.new("RGBA", (w, h), (*BG, 255)), bg, shade)
    bg.alpha_composite(load("promo-hero"))
    d = ImageDraw.Draw(bg)
    d.text((70, 170), "ParryDuel", font=font(128, 800), fill=TEXT)
    d.text((76, 350), "当たる瞬間に、弾く", font=font(44, 700), fill=SPARK)
    d.text((78, 420), "白い玉は弾く、赤い三角は避ける", font=font(30, 500), fill=TEXT)
    d.text((78, 466), "ブラウザで遊べる 1 対 1 の弾き合い", font=font(26, 500), fill=DIM)
    (ROOT / "docs").mkdir(exist_ok=True)
    bg.convert("RGB").save(ROOT / "docs" / "hero.png", optimize=True)
    print("hero", (ROOT / "docs" / "hero.png").stat().st_size)
    n = 1024
    ic = plate(n, n, (0.5, 0.5))
    ic.alpha_composite(load("promo-icon").resize((n, n), Image.LANCZOS))
    mask = Image.new("L", (n, n), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, n - 1, n - 1), radius=int(n * 0.19), fill=255)
    icon = Image.new("RGBA", (n, n))
    icon.paste(ic, (0, 0), mask)
    icon.resize((256, 256), Image.LANCZOS).save(OUT / "icon.png", optimize=True)
    print("icon", (OUT / "icon.png").stat().st_size)


if __name__ == "__main__":
    sys.exit(main())
