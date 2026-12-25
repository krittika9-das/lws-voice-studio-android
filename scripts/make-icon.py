#!/usr/bin/env python3
"""Draw the Krittika Voice Studio app icon (Indian / Hindu saffron-gold theme).

Legacy launcher icons + header avatar get a full saffron gradient background
with a golden ॐ ring, sound-wave bars and a glowing diya (lamp).
The adaptive foreground is transparent (background colour comes from
res/values/colors.xml -> ic_launcher_background = deep saffron).

Run from the project root:  python3 scripts/make-icon.py
Needs Pillow + numpy.
"""
import pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
RES = ROOT / "app" / "src" / "main" / "res"

S = 2            # supersampling factor
N = 1024         # logical canvas
W = N * S

DEVANAGARI_FONT = "/system/fonts/NotoSansDevanagari-VF.ttf"

GOLD = (255, 200, 87, 255)        # #FFC857
GOLD_LIGHT = (255, 228, 156, 255)  # #FFE49C
GOLD_DEEP = (244, 164, 46, 255)    # #F4A42E
IVORY = (255, 248, 231, 255)       # #FFF8E7
FLAME = (255, 179, 0, 255)         # #FFB300
FLAME_CORE = (255, 241, 178, 255)  # #FFF1B2


def sc(v):
    return int(round(v * S))


def create_background():
    """Warm saffron gradient: bright marigold top-left -> deep vermilion bottom."""
    y, x = np.mgrid[0:N, 0:N].astype(np.float32)
    t = np.clip((x * 0.35 + y * 0.85) / N, 0, 1)
    c1 = np.array([255, 167, 38], dtype=np.float32)   # #FFA726 marigold
    c2 = np.array([230, 81, 0], dtype=np.float32)     # #E65100 saffron
    c3 = np.array([123, 30, 10], dtype=np.float32)    # #7B1E0A deep vermilion
    grad = np.empty((N, N, 3), dtype=np.float32)
    lo = t <= 0.55
    tl = np.clip(t / 0.55, 0, 1)[..., None]
    th = np.clip((t - 0.55) / 0.45, 0, 1)[..., None]
    grad[:] = (c1[None, None, :] * (1 - tl) + c2[None, None, :] * tl)
    grad = np.where(lo[..., None], grad,
                    c2[None, None, :] * (1 - th) + c3[None, None, :] * th)

    # warm golden glow behind the central motif
    d = np.sqrt((x - 512) ** 2 + (y - 470) ** 2) / N
    glow = np.clip(1 - d * 2.9, 0, 1)[..., None] ** 2
    grad = grad + glow * np.array([105, 72, 18], dtype=np.float32)

    # subtle sun-ray halo (temple / diya light feel)
    ang = np.arctan2(y - 470, x - 512)
    rays = (0.5 + 0.5 * np.cos(ang * 18)) ** 6
    r = np.sqrt((x - 512) ** 2 + (y - 470) ** 2) / N
    ray_mask = np.clip((r - 0.16) * 4.2, 0, 1) * np.clip((0.62 - r) * 2.2, 0, 1)
    grad = grad + (rays * ray_mask * 26)[..., None] * np.array([1.0, 0.82, 0.38],
                                                                dtype=np.float32)

    grad = np.clip(grad, 0, 255).astype(np.uint8)
    return Image.fromarray(grad, "RGB").resize((W, W), Image.BICUBIC).convert("RGBA")


def add_glyph_om(layer, cx, cy, size):
    """Draw the sacred ॐ in ivory with a soft maroon shadow."""
    font = ImageFont.truetype(DEVANAGARI_FONT, sc(size))
    try:
        font.set_variation_by_name("Bold")
    except Exception:
        pass
    tmp = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    bbox = td.textbbox((0, 0), "ॐ", font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pos = (sc(cx) - tw / 2 - bbox[0], sc(cy) - th / 2 - bbox[1])

    # shadow
    sh = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((pos[0], pos[1] + sc(8)), "ॐ", font=font,
                            fill=(70, 18, 6, 150))
    sh = sh.filter(ImageFilter.GaussianBlur(sc(7)))
    layer.alpha_composite(sh)

    td.text(pos, "ॐ", font=font, fill=IVORY)
    layer.alpha_composite(tmp)
    return tmp


def draw_motif(layer, scale=1.0, center=(512, 512)):
    """Golden ॐ ring + sound waves + glowing diya, kept inside the safe zone."""
    d = ImageDraw.Draw(layer)
    cx, cy = center
    # motif is designed around (512, 440); shift if a different centre is used
    dy = cy - 440

    def P(x, y):
        return (cx + (x - 512) * scale, cy + (y - 440) * scale)

    def box(x0, y0, x1, y1):
        a = P(x0, y0)
        b = P(x1, y1)
        return [sc(a[0]), sc(a[1]), sc(b[0]), sc(b[1])]

    # ---- sound-wave bars (left and right of the ring) ----
    bar_specs = [(186, 74), (214, 142), (242, 98)]
    for bx, bh in bar_specs:
        # Left side: outer -> inner
        a = P(bx, 440 - bh / 2)
        b = P(bx + 20, 440 + bh / 2)
        d.rounded_rectangle([sc(a[0]), sc(a[1]), sc(b[0]), sc(b[1])],
                            radius=sc(10 * scale), fill=GOLD_LIGHT)
        # Right side (mirror)
        a = P(1024 - bx - 20, 440 - bh / 2)
        b = P(1024 - bx, 440 + bh / 2)
        d.rounded_rectangle([sc(a[0]), sc(a[1]), sc(b[0]), sc(b[1])],
                            radius=sc(10 * scale), fill=GOLD_LIGHT)

    # ---- golden ring (temple arch / mandala circle) ----
    d.ellipse(box(512 - 228, 440 - 228, 512 + 228, 440 + 228),
              outline=GOLD, width=sc(20 * scale))
    d.ellipse(box(512 - 204, 440 - 204, 512 + 204, 440 + 204),
              outline=GOLD_LIGHT, width=sc(4 * scale))

    # small golden dots around the lower ring (flower-petal hint)
    for k in range(-3, 4):
        ang = np.deg2rad(90 + k * 18)
        px = 512 + 228 * np.cos(ang)
        py = 440 + 228 * np.sin(ang)
        rr = 5.5
        d.ellipse(box(px - rr, py - rr, px + rr, py + rr), fill=IVORY)

    # ---- small four-point sparkles near the ring ----
    def star(sx, sy, rv, rh, fill):
        pts = [(sx, sy - rv), (sx + rh * 0.3, sy - rh * 0.3), (sx + rh, sy),
               (sx + rh * 0.3, sy + rh * 0.3), (sx, sy + rv),
               (sx - rh * 0.3, sy + rh * 0.3), (sx - rh, sy),
               (sx - rh * 0.3, sy - rh * 0.3)]
        d.polygon([(sc(P(px, py)[0]), sc(P(px, py)[1])) for px, py in pts],
                  fill=fill)

    star(322, 246, 26, 21, GOLD_LIGHT)
    star(704, 214, 20, 16, GOLD_LIGHT)
    star(716, 300, 10, 8, IVORY)

    # ---- glowing diya (lamp) below the ring ----
    # warm glow behind the flame
    glow = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gx, gy = P(512, 690)
    gr = 76 * scale
    gd.ellipse([sc(gx - gr), sc(gy - gr), sc(gx + gr), sc(gy + gr)],
               fill=(255, 180, 40, 150))
    glow = glow.filter(ImageFilter.GaussianBlur(sc(22)))
    layer.alpha_composite(glow)

    # bowl (lower half of an ellipse) with a rim
    bx0, by0 = P(512 - 116, 748 - 58)
    bx1, by1 = P(512 + 116, 748 + 58)
    d.pieslice([sc(bx0), sc(by0), sc(bx1), sc(by1)], start=0, end=180,
               fill=GOLD_DEEP)
    rx0, ry0 = P(512 - 120, 748 - 12)
    rx1, ry1 = P(512 + 120, 748 + 12)
    d.ellipse([sc(rx0), sc(ry0), sc(rx1), sc(ry1)], fill=GOLD_LIGHT)
    # decorative centre stripe on the bowl
    sx0, sy0 = P(512 - 46, 772)
    sx1, sy1 = P(512 + 46, 782)
    d.rounded_rectangle([sc(sx0), sc(sy0), sc(sx1), sc(sy1)], radius=sc(5),
                        fill=GOLD)

    # flame: teardrop
    tip = P(512, 648)
    left = P(512 - 26, 712)
    right = P(512 + 26, 712)
    bottom = P(512, 752)
    pts = []
    # right curve: tip -> bottom
    for i in range(1, 21):
        t = i / 20
        px = tip[0] + (bottom[0] - tip[0]) * t
        py = tip[1] + (bottom[1] - tip[1]) * t
        bulge = np.sin(np.pi * t) ** 0.85
        px += (right[0] - tip[0]) * bulge * 0.98
        pts.append((sc(px), sc(py)))
    # left curve: bottom -> tip
    for i in range(19, 0, -1):
        t = i / 20
        px = tip[0] + (bottom[0] - tip[0]) * t
        py = tip[1] + (bottom[1] - tip[1]) * t
        bulge = np.sin(np.pi * t) ** 0.85
        px -= (tip[0] - left[0]) * bulge * 0.98
        pts.append((sc(px), sc(py)))
    d.polygon(pts, fill=FLAME)
    # inner bright core
    tip2 = P(512, 678)
    bot2 = P(512, 738)
    pts2 = []
    for i in range(1, 16):
        t = i / 15
        px = tip2[0] + (bot2[0] - tip2[0]) * t
        py = tip2[1] + (bot2[1] - tip2[1]) * t
        pts2.append((sc(px + 13 * np.sin(np.pi * t) ** 0.85 * scale),
                     sc(py)))
    for i in range(14, 0, -1):
        t = i / 15
        px = tip2[0] + (bot2[0] - tip2[0]) * t
        py = tip2[1] + (bot2[1] - tip2[1]) * t
        pts2.append((sc(px - 13 * np.sin(np.pi * t) ** 0.85 * scale),
                     sc(py)))
    d.polygon(pts2, fill=FLAME_CORE)


def make_layers():
    bg = create_background()
    motif = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    draw_motif(motif)
    add_glyph_om(motif, 512, 438, 326)

    # soft drop shadow for depth
    shadow = motif.filter(ImageFilter.GaussianBlur(sc(9)))
    sh_layer = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    sh_layer.paste((55, 14, 4, 130), mask=shadow.getchannel("A"))

    full = Image.alpha_composite(bg, sh_layer)
    full = Image.alpha_composite(full, motif)
    master = full.resize((N, N), Image.LANCZOS).convert("RGB")

    # foreground for the adaptive icon: transparent, motif only
    fg = Image.alpha_composite(sh_layer, motif).resize((N, N), Image.LANCZOS)
    return master, fg


def save_sizes(img, files, mode):
    for rel, size in files:
        out = RES / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        resized = img.resize((size, size), Image.LANCZOS)
        if mode == "RGB":
            resized = resized.convert("RGB")
        resized.save(out, "PNG", optimize=True)
        print("wrote", rel, size)


def main():
    master, fg = make_layers()
    (ROOT / "assets-src").mkdir(exist_ok=True)
    master.save(ROOT / "assets-src" / "app-icon.png", "PNG", optimize=True)
    fg.save(ROOT / "assets-src" / "app-icon-foreground.png", "PNG", optimize=True)

    # legacy launcher icons (48dp base)
    legacy = []
    for d, size in [("mdpi", 48), ("hdpi", 72), ("xhdpi", 96),
                    ("xxhdpi", 144), ("xxxhdpi", 192)]:
        legacy.append((f"mipmap-{d}/ic_launcher.png", size))
    save_sizes(master, legacy, "RGB")

    # adaptive icon foreground (108dp canvas, art stays in the 66dp safe zone)
    fg_files = []
    for d, size in [("mdpi", 108), ("hdpi", 162), ("xhdpi", 216),
                    ("xxhdpi", 324), ("xxxhdpi", 432)]:
        fg_files.append((f"mipmap-{d}/ic_launcher_foreground.png", size))
    save_sizes(fg, fg_files, "RGBA")

    # Header avatar served at /profile.jpg = the icon (no old photo)
    avatar = ROOT / "app" / "src" / "main" / "assets" / "profile.jpg"
    master.resize((512, 512), Image.LANCZOS).save(avatar, "JPEG", quality=92, optimize=True)
    print("wrote", avatar.relative_to(ROOT), 512)


if __name__ == "__main__":
    main()
