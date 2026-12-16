#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《카페 사장 키우기》 — PWA / 스토어 아이콘 생성기.

    python3 make_icons.py

아트: 짙은 원두빛 바탕 + 크림빛 커피잔 + 김이 오르는 컵 + 사장 왕관.
출력: icons/ (manifest·maskable·파비콘·애플터치)
      onestore-assets/icon-512x512.png (원스토어 대표 아이콘)
"""
import pathlib

from PIL import Image, ImageDraw, ImageFilter

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "icons"
ONESTORE = HERE / "onestore-assets"

S = 1024
SS = 2
W = S * SS

BG_TOP = (59, 42, 28)      # #3b2a1c
BG_BOTTOM = (23, 18, 15)   # #17120f
AMBER = (245, 158, 11)     # #f59e0b
AMBER_L = (251, 191, 36)   # #fbbf24
CREAM = (254, 243, 199)    # #fef3c7
CREAM_D = (245, 200, 110)
COFFEE = (75, 46, 26)
COFFEE_D = (43, 26, 15)
BROWN = (146, 64, 14)


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def background(size):
    img = Image.new("RGB", (size, size), BG_BOTTOM)
    d = ImageDraw.Draw(img)
    for y in range(size):
        d.line([(0, y), (size, y)], fill=lerp(BG_TOP, BG_BOTTOM, y / (size - 1)))
    glow = Image.new("L", (size, size), 0)
    gd = ImageDraw.Draw(glow)
    r = int(size * 0.46)
    gd.ellipse([size // 2 - r, int(size * 0.50) - r, size // 2 + r, int(size * 0.50) + r], fill=86)
    glow = glow.filter(ImageFilter.GaussianBlur(size * 0.12))
    img.paste(Image.new("RGB", (size, size), (150, 92, 28)), (0, 0), glow)
    return img


def vgrad(size, top, bottom, box=None):
    """세로 그라데이션 이미지를 box 영역에만 만든다(나머지는 투명)."""
    g = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    x0, y0, x1, y1 = box or (0, 0, size, size)
    dd = ImageDraw.Draw(g)
    h = max(1, y1 - y0)
    for y in range(y0, y1):
        dd.line([(x0, y), (x1, y)], fill=lerp(top, bottom, (y - y0) / h) + (255,))
    return g


def art(size=S):
    k = size / S
    img = background(size).convert("RGBA")
    d = ImageDraw.Draw(img)

    def sc(*vals):
        return [v * k for v in vals]

    # ---------- 받침 접시 ----------
    d.ellipse(sc(214, 742, 810, 880), fill=(120, 66, 20, 255))
    d.ellipse(sc(234, 734, 790, 850), fill=(238, 196, 120, 255))
    d.ellipse(sc(318, 752, 706, 814), fill=(206, 152, 74, 255))

    # ---------- 손잡이 ----------
    d.ellipse(sc(668, 610, 884, 772), fill=(232, 180, 96, 255))
    d.ellipse(sc(712, 646, 838, 738), fill=(38, 26, 18, 255))

    # ---------- 김이 오르는 선 (컵 뒤) ----------
    steam = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    sd = ImageDraw.Draw(steam)
    for cx, amp, top_y in ((410, 26, 438), (512, 32, 404), (614, 26, 438)):
        pts = []
        for i in range(0, 121, 6):
            t = i / 120.0
            y = (top_y + (600 - top_y) * t) * k
            x = (cx + amp * (1 - t * 0.35) * (1 if (i // 6) % 2 == 0 else -1) * abs(t - 0.5) * 2) * k
            pts.append((x, y))
        sd.line(pts, fill=CREAM + (150,), width=max(2, int(26 * k)), joint="curve")
    steam = steam.filter(ImageFilter.GaussianBlur(max(1, 5 * k)))
    img = Image.alpha_composite(img, steam)
    d = ImageDraw.Draw(img)

    # ---------- 컵 몸체 (그라데이션 마스크) ----------
    mask = Image.new("L", (size, size), 0)
    md = ImageDraw.Draw(mask)
    md.polygon(sc(292, 596, 732, 596, 694, 790, 330, 790), fill=255)
    md.ellipse(sc(330, 738, 694, 830), fill=255)
    body = vgrad(size, (255, 249, 232), (235, 178, 86), (int(280 * k), int(560 * k), int(740 * k), int(850 * k)))
    grad_rgba = body.copy()
    grad_rgba.putalpha(mask)
    img = Image.alpha_composite(img, grad_rgba)
    d = ImageDraw.Draw(img)

    # 컵 테두리·하이라이트
    d.line(sc(300, 604, 344, 782), fill=(255, 255, 255, 70), width=max(1, int(16 * k)))
    d.line(sc(724, 604, 682, 782), fill=(120, 70, 26, 70), width=max(1, int(12 * k)))

    # ---------- 컵 입구와 커피 ----------
    d.ellipse(sc(280, 552, 744, 646), fill=(247, 224, 178, 255))
    d.ellipse(sc(300, 562, 724, 632), fill=COFFEE + (255,))
    d.ellipse(sc(336, 574, 688, 620), fill=(96, 58, 30, 255))
    # 크레마 무늬
    for cx, cy, rx, ry in ((430, 594, 44, 14), (540, 588, 56, 16), (616, 600, 30, 10)):
        d.ellipse(sc(cx - rx, cy - ry, cx + rx, cy + ry), fill=(196, 138, 74, 255))
    d.ellipse(sc(470, 584, 552, 602), fill=(228, 186, 126, 255))
    d.ellipse(sc(498, 588, 524, 598), fill=(116, 70, 38, 255))

    # ---------- 사장 왕관 ----------
    crown_pts = sc(388, 372, 364, 258, 448, 316, 512, 226, 576, 316, 660, 258, 636, 372)
    crown = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    cd = ImageDraw.Draw(crown)
    cd.polygon(crown_pts, fill=AMBER_L + (255,))
    cd.line(crown_pts + [crown_pts[0], crown_pts[1]], fill=BROWN + (255,), width=max(2, int(14 * k)), joint="curve")
    cd.rounded_rectangle(sc(384, 356, 640, 404), radius=16 * k, fill=AMBER + (255,), outline=BROWN + (255,), width=max(2, int(10 * k)))
    for cx, cy, r in ((512, 380, 16), (452, 380, 10), (572, 380, 10)):
        cd.ellipse(sc(cx - r, cy - r, cx + r, cy + r), fill=CREAM + (255,))
    for cx, cy, r in ((364, 250, 20), (512, 218, 24), (660, 250, 20)):
        cd.ellipse(sc(cx - r, cy - r, cx + r, cy + r), fill=AMBER_L + (255,), outline=BROWN + (255,), width=max(2, int(10 * k)))
    img = Image.alpha_composite(img, crown)
    d = ImageDraw.Draw(img)

    return img.convert("RGB")


def square(img, size, scale=1.0):
    canvas = img.resize((size, size), Image.LANCZOS)
    if scale >= 0.999:
        return canvas
    bg = canvas.getpixel((1, 1))
    out = Image.new("RGB", (size, size), bg)
    inner = int(round(size * scale))
    off = (size - inner) // 2
    out.paste(canvas.resize((inner, inner), Image.LANCZOS), (off, off))
    return out


def main():
    base = art(S)
    OUT.mkdir(parents=True, exist_ok=True)
    ONESTORE.mkdir(parents=True, exist_ok=True)

    for size in (192, 512, 1024):
        square(base, size).save(OUT / f"icon-{size}.png", optimize=True)
    for size in (192, 512):
        square(base, size, 0.78).save(OUT / f"icon-maskable-{size}.png", optimize=True)
    square(base, 180).save(OUT / "apple-touch-icon-180.png", optimize=True)
    for size in (16, 32, 48):
        square(base, size).save(OUT / f"favicon-{size}.png", optimize=True)
    square(base, 512).save(ONESTORE / "icon-512x512.png", optimize=True)

    for p in sorted(OUT.iterdir()):
        print(p.name, Image.open(p).size, p.stat().st_size)


if __name__ == "__main__":
    main()
