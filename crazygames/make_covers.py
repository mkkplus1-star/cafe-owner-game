#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CrazyGames cover images (1920x1080 landscape · 800x1200 portrait · 800x800 square)
Made from the game's own hero art (square icon) + the game title only (no other text, no borders)."""
import os, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'covers')
os.makedirs(OUT, exist_ok=True)
FONT = '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'


def rounded(im, radius):
    mask = Image.new('L', im.size, 0)
    d = ImageDraw.Draw(mask)
    d.rounded_rectangle((0, 0, im.size[0], im.size[1]), radius=radius, fill=255)
    out = im.convert('RGBA')
    out.putalpha(mask)
    return out


def backdrop(art, w, h, blur=26, dim=0.55):
    # blurred, enlarged art fills the canvas
    sc = max(w / art.size[0], h / art.size[1])
    bg = art.resize((int(art.size[0] * sc) + 1, int(art.size[1] * sc) + 1), Image.LANCZOS)
    x = (bg.size[0] - w) // 2
    y = (bg.size[1] - h) // 2
    bg = bg.crop((x, y, x + w, y + h)).filter(ImageFilter.GaussianBlur(blur))
    # darken for contrast
    dark = Image.new('RGB', (w, h), (31, 17, 8))
    bg = Image.blend(bg, dark, dim)
    return bg.convert('RGBA')


def side_gradient(w, h, rgb, from_left=True, start=0.92, end=0.0, span=0.62):
    g = Image.new('L', (w, 1), 0)
    px = g.load()
    for x in range(w):
        t = x / max(1, w - 1)
        if not from_left:
            t = 1 - t
        a = max(0.0, min(1.0, (span - t) / span))
        px[x, 0] = int(255 * (end + (start - end) * a))
    g = g.resize((w, h))
    layer = Image.new('RGBA', (w, h), rgb + (0,))
    layer.putalpha(g)
    return layer


def draw_title(draw, lines, cx, top, font_sizes, gold_idx, fill=(255, 255, 255), gold=(255, 196, 46), align_center=True):
    y = top
    for i, (text, size) in enumerate(zip(lines, font_sizes)):
        f = ImageFont.truetype(FONT, size)
        bb = draw.textbbox((0, 0), text, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        x = cx - tw // 2 if align_center else cx
        col = gold if i in gold_idx else fill
        # shadow + stroke
        draw.text((x + max(4, size // 34), y + max(5, size // 30)), text, font=f, fill=(0, 0, 0, 190))
        draw.text((x, y), text, font=f, fill=col + (255,), stroke_width=max(2, size // 36), stroke_fill=(38, 20, 8, 255))
        y += int(th * 1.18) + int(size * 0.04)
    return y


def compose(art, lines, font_sizes, gold_idx, w, h, mode):
    bg = backdrop(art, w, h)
    canvas = bg.copy()
    if mode == 'landscape':
        # dark gradient on the left for the title; crisp art on the right
        canvas.alpha_composite(side_gradient(w, h, (28, 14, 6), from_left=True, start=0.93, span=0.58))
        size = int(h * 0.86)
        crisp = rounded(art.resize((size, size), Image.LANCZOS), int(size * 0.06))
        # soft glow behind art
        glow = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gx = int(w - size * 0.53)
        gy = h // 2
        r = int(size * 0.5)
        gd.ellipse((gx - r, gy - r, gx + r, gy + r), fill=(255, 190, 60, 90))
        canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(40)))
        px = int(w - size - int(w * 0.04))
        py = (h - size) // 2
        sh = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((px + 14, py + 20, px + size + 14, py + size + 20), radius=int(size * 0.06), fill=(0, 0, 0, 170))
        canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)))
        canvas.alpha_composite(crisp, (px, py))
        draw = ImageDraw.Draw(canvas)
        total_h = sum(font_sizes) * 1.2
        draw_title(draw, lines, int(w * 0.285), int((h - total_h) / 2) - int(h * 0.02), font_sizes, gold_idx)
    elif mode == 'portrait':
        canvas.alpha_composite(side_gradient(w, h, (28, 14, 6), from_left=True, start=0.0, span=1.0))
        canvas = backdrop(art, w, h, blur=30, dim=0.58)
        canvas.alpha_composite(Image.new('RGBA', (w, 1), (0, 0, 0, 0)))
        # bottom gradient for the title
        bot = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        px = bot.load()
        for yy in range(h):
            t = yy / h
            a = max(0.0, min(1.0, (t - 0.42) / 0.4)) * 235
            for xx in range(w):
                px[xx, yy] = (6, 10, 24, int(a))
        canvas.alpha_composite(bot)
        size = int(w * 0.80)
        crisp = rounded(art.resize((size, size), Image.LANCZOS), int(size * 0.06))
        sh = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        sx, sy = (w - size) // 2, int(h * 0.06)
        ImageDraw.Draw(sh).rounded_rectangle((sx + 10, sy + 16, sx + size + 10, sy + size + 16), radius=int(size * 0.06), fill=(0, 0, 0, 180))
        canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)))
        canvas.alpha_composite(crisp, (sx, sy))
        draw = ImageDraw.Draw(canvas)
        draw_title(draw, lines, w // 2, int(h * 0.60), font_sizes, gold_idx)
    else:  # square
        size = int(w * 0.56)
        crisp = rounded(art.resize((size, size), Image.LANCZOS), int(size * 0.06))
        sh = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        sx, sy = (w - size) // 2, int(h * 0.05)
        ImageDraw.Draw(sh).rounded_rectangle((sx + 8, sy + 14, sx + size + 8, sy + size + 14), radius=int(size * 0.06), fill=(0, 0, 0, 180))
        canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
        canvas.alpha_composite(crisp, (sx, sy))
        draw = ImageDraw.Draw(canvas)
        draw_title(draw, lines, w // 2, int(h * 0.645), font_sizes, gold_idx)
    return canvas.convert('RGB')


def make(all_specs):
    for name, (lines, gold_idx) in all_specs.items():
        art = Image.open(ART).convert('RGB')
        sq = art.size[0]
        L = compose(art, lines, [int(sq * 1) for _ in range(len(lines))], gold_idx, 1920, 1080, 'landscape') if False else None


def build(art_path, name, lines, ls_sizes, pt_sizes, sq_sizes, gold_idx):
    art = Image.open(art_path).convert('RGB')
    w = compose(art, lines, ls_sizes, gold_idx, 1920, 1080, 'landscape')
    w.save(os.path.join(OUT, name + '-landscape-1920x1080.png'))
    p = compose(art, lines, pt_sizes, gold_idx, 800, 1200, 'portrait')
    p.save(os.path.join(OUT, name + '-portrait-800x1200.png'))
    s = compose(art, lines, sq_sizes, gold_idx, 800, 800, 'square')
    s.save(os.path.join(OUT, name + '-square-800x800.png'))
    print('covers:', name, w.size, p.size, s.size)


if __name__ == '__main__':
    ROOT = os.path.dirname(HERE)
    build(os.path.join(ROOT, 'ms-store', 'listing', 'package-logo-1024.png'),
          'coffee-shop-tycoon-us-edition',
          ['Coffee Shop', 'Tycoon:', 'US Edition'],
          [108, 124, 98], [68, 80, 64], [48, 54, 44], gold_idx={1})
