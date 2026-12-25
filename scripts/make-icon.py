#!/usr/bin/env python3
"""Draw the Krittika Voice Studio app icon (all Android densities + adaptive icon).

Run from the project root:  python3 scripts/make-icon.py
Needs Pillow + numpy (both available on the build phone).
"""
import pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
RES = ROOT / "app" / "src" / "main" / "res"

S = 4            # supersampling factor
N = 1024         # logical canvas
W = N * S


def sc(v):
    return int(round(v * S))


def make_master():
    # Diagonal indigo -> violet gradient background
    y, x = np.mgrid[0:N, 0:N].astype(np.float32)
    t = (x * 0.55 + y * 0.45) / N
    c1 = np.array([76, 61, 226], dtype=np.float32)   # #4C3DE2
    c2 = np.array([139, 61, 240], dtype=np.float32)  # #8B3DF0
    grad = c1[None, None, :] * (1 - t[..., None]) + c2[None, None, :] * t[..., None]
    # soft radial glow top-left
    d = np.sqrt(((x - 260) ** 2 + (y - 230) ** 2) / (N * N))
    glow = np.clip(1 - d * 2.1, 0, 1)[..., None] ** 2
    grad = grad + glow * np.array([55, 45, 80], dtype=np.float32)
    grad = np.clip(grad, 0, 255).astype(np.uint8)
    img = Image.fromarray(grad, "RGB").resize((W, W), Image.BICUBIC).convert("RGBA")

    layer = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    white = (255, 255, 255, 255)
    soft = (255, 255, 255, 225)

    # ---- sound-wave bars (left and right of the mic) ----
    bars = [(230, 74), (276, 138), (322, 100)]
    for bx, bh in bars:
        d.rounded_rectangle(
            [sc(bx), sc(508 - bh / 2), sc(bx + 28), sc(508 + bh / 2)],
            radius=sc(14), fill=soft)
    for bx, bh in bars:
        rx = N - bx - 28
        d.rounded_rectangle(
            [sc(rx), sc(508 - bh / 2), sc(rx + 28), sc(508 + bh / 2)],
            radius=sc(14), fill=soft)

    # ---- microphone ----
    # holder arc (U shape)
    d.arc([sc(366), sc(388), sc(658), sc(670)], start=0, end=180,
          fill=white, width=sc(40))
    # rounded caps on the arc ends (centreline y = 529)
    for cx in (386, 638):
        d.ellipse([sc(cx - 20), sc(529 - 20), sc(cx + 20), sc(529 + 20)], fill=white)

    # stem + base
    d.rounded_rectangle([sc(486), sc(648), sc(538), sc(762)], radius=sc(24), fill=white)
    d.rounded_rectangle([sc(408), sc(748), sc(616), sc(796)], radius=sc(24), fill=white)

    # mic capsule
    d.rounded_rectangle([sc(428), sc(246), sc(596), sc(558)], radius=sc(84), fill=white)

    # ---- golden sparkles ----
    def star(cx, cy, rv, rh, fill):
        pts = [(cx, cy - rv), (cx + rh * 0.32, cy - rh * 0.32), (cx + rh, cy),
               (cx + rh * 0.32, cy + rh * 0.32), (cx, cy + rv),
               (cx - rh * 0.32, cy + rh * 0.32), (cx - rh, cy),
               (cx - rh * 0.32, cy - rh * 0.32)]
        d.polygon([(sc(px), sc(py)) for px, py in pts], fill=fill)

    gold = (255, 209, 102, 255)
    gold2 = (255, 228, 156, 255)
    star(676, 318, 54, 44, gold)
    star(732, 262, 26, 21, gold2)

    # subtle shadow behind the mic for depth
    shadow = layer.filter(ImageFilter.GaussianBlur(sc(10)))
    img = Image.alpha_composite(img, Image.composite(
        Image.new("RGBA", (W, W), (25, 8, 80, 110)), Image.new("RGBA", (W, W), (0, 0, 0, 0)),
        shadow.getchannel("A")))
    img = Image.alpha_composite(img, layer)

    return img.resize((N, N), Image.LANCZOS).convert("RGB")


def save_sizes(img, files):
    for rel, size in files:
        out = RES / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        img.resize((size, size), Image.LANCZOS).save(out, "PNG", optimize=True)
        print("wrote", rel, size)


def main():
    master = make_master()
    # keep a copy of the master for reference
    (ROOT / "assets-src").mkdir(exist_ok=True)
    master.save(ROOT / "assets-src" / "app-icon.png", "PNG", optimize=True)

    # legacy launcher icons (48dp base)
    legacy = []
    for d, size in [("mdpi", 48), ("hdpi", 72), ("xhdpi", 96),
                    ("xxhdpi", 144), ("xxxhdpi", 192)]:
        legacy.append((f"mipmap-{d}/ic_launcher.png", size))
    save_sizes(master, legacy)

    # adaptive icon foreground (108dp canvas, art stays in the 66dp safe zone)
    fg = []
    for d, size in [("mdpi", 108), ("hdpi", 162), ("xhdpi", 216),
                    ("xxhdpi", 324), ("xxxhdpi", 432)]:
        fg.append((f"mipmap-{d}/ic_launcher_foreground.png", size))
    save_sizes(master, fg)

    # Header avatar served at /profile.jpg = the new mic logo (no old photo)
    avatar = ROOT / "app" / "src" / "main" / "assets" / "profile.jpg"
    master.resize((512, 512), Image.LANCZOS).save(avatar, "JPEG", quality=92, optimize=True)
    print("wrote", avatar.relative_to(ROOT), 512)


if __name__ == "__main__":
    main()
