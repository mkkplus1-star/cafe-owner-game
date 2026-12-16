#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""원스토어 판매정보용 이미지 — 아이콘 512×512 · 그래픽 1024×578 (《카페 사장 키우기》)."""
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
FONT = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
if not os.path.exists(FONT):
    FONT = "/usr/share/fonts/truetype/noto/NotoSansCJKkr-Regular.ttf"
SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf"

# 1) 아이콘: 저장소의 512 아이콘을 그대로 쓴다
icon = Image.open(os.path.join(ROOT, "icons", "icon-512.png")).convert("RGB")
if icon.size != (512, 512):
    icon = icon.resize((512, 512), Image.LANCZOS)
icon.save(os.path.join(HERE, "icon-512x512.png"), optimize=True)

# 2) 그래픽 1024×578: 아이콘 + 제목/부제 (게임 UI 와 같은 다크 브라운 톤)
W, H = 1024, 578
bg = Image.new("RGB", (W, H), (23, 18, 15))
d = ImageDraw.Draw(bg)
for y in range(H):
    t = y / (H - 1)
    d.line([(0, y), (W, y)], fill=(int(23 + 20 * t), int(18 + 14 * t), int(15 + 10 * t)))
# 상단 앰버 글로우 (위쪽에서 번지는 따뜻한 빛)
glow = Image.new("RGB", (W, H), (0, 0, 0))
gd = ImageDraw.Draw(glow)
for r in range(420, 0, -3):
    a = int(30 * (1 - r / 420.0) ** 2)
    gd.ellipse([W // 2 - r, -r - 60, W // 2 + r, r - 60], fill=(a * 4, int(a * 2.6), int(a * 0.4)))
from PIL import ImageChops
bg = ImageChops.add(bg, glow)

# 아이콘을 왼쪽에 원형 페이드로 얹는다
ic = icon.crop((40, 40, 472, 472)).resize((350, 350), Image.LANCZOS).convert("RGBA")
mask = Image.new("L", (350, 350), 0)
md = ImageDraw.Draw(mask)
cx = cy = 175
for r in range(175, 0, -1):
    a = 255 if r <= 120 else int(255 * ((175 - r) / 55.0) ** 1.2)
    md.ellipse([cx - r, cy - r, cx + r, cy + r], fill=max(0, min(255, a)))
ic.putalpha(mask)
bg.paste(ic, (72, 114), ic)

f_title = ImageFont.truetype(SERIF, 62)
f_big = ImageFont.truetype(FONT, 40)
f_mid = ImageFont.truetype(FONT, 28)
f_small = ImageFont.truetype(FONT, 23)

x = 462
d = ImageDraw.Draw(bg)
d.text((x, 96), "카페 사장 키우기", font=f_title, fill=(254, 243, 199))
d.text((x, 182), "골목 카페 → 프랜차이즈 본점", font=f_big, fill=(251, 191, 36))
d.text((x, 248), "알바 면접·근무표·재고·키오스크까지", font=f_mid, fill=(233, 220, 203))
d.text((x, 290), "직접 챙기는 카페 경영 시뮬레이션", font=f_mid, fill=(233, 220, 203))
d.text((x, 352), "등급 5단계 · 메뉴 8종 · 알바 최대 6명", font=f_small, fill=(201, 184, 163))
d.text((x, 390), "업적 14종 · 2호점 확장 · 하루 1회 접속 보상", font=f_small, fill=(201, 184, 163))
d.text((x, 440), "무료 · 광고 시청은 선택", font=f_small, fill=(154, 136, 113))

bg.save(os.path.join(HERE, "graphic-1024x578.png"), optimize=True)

for name in ("icon-512x512.png", "graphic-1024x578.png"):
    p = os.path.join(HERE, name)
    im = Image.open(p)
    print(name, im.size, os.path.getsize(p), "bytes")
