#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《카페 사장 키우기》 MS 스토어용 1920×1080 스토어 목록 이미지 생성.

원스토어용 720×1280 플레이 화면(최신 UI)을 폰 목업으로 얹고, 왼쪽에 제목·설명을
같은 다크 브라운/앰버 톤으로 배치한다(그래픽 1024×578 과 같은 계열).

    python3 ms-store/make-store-screenshots.py
"""
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SRC = os.path.join(ROOT, "onestore-assets", "screens")
OUT = os.path.join(HERE, "listing", "screenshots")
os.makedirs(OUT, exist_ok=True)

SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf"

W, H = 1920, 1080
CREAM = (254, 243, 199)
AMBER = (251, 191, 36)
BODY = (233, 220, 203)
MUT = (176, 155, 132)

SCENES = [
    {
        "out": "01-operating-1920x1080.png",
        "src": "01-home-720x1280.png",
        "kicker": "실시간 카페 운영",
        "title": "골목 카페 사장에서\n프랜차이즈 본점까지",
        "bullets": [
            "1배속·2배속과 일시정지로 원하는 속도로 운영",
            "점심 피크 대기열·좌석·사장 상주까지 한 화면에",
            "날씨·요일·공휴일이 손님 수요를 바꿉니다",
        ],
    },
    {
        "out": "02-staff-1920x1080.png",
        "src": "02-staff-720x1280.png",
        "kicker": "알바 채용과 인건비",
        "title": "면접으로 뽑고\n시간표로 굴립니다",
        "bullets": [
            "속도·친절·성실, 면접해야 드러나는 숨은 능력치",
            "시간대별 근무 인원과 오늘·주 인건비를 바로 확인",
            "주휴수당(개근 요건)·5인 이상 가산수당 자동 계산",
        ],
    },
    {
        "out": "03-schedule-1920x1080.png",
        "src": "04-sched-720x1280.png",
        "kicker": "월~일 시간표",
        "title": "월~일 요일별로\n알바·사장 시간을 짭니다",
        "bullets": [
            "30분 단위 출근·퇴근, 휴게 나눠 2구간 근무",
            "오픈조·미들조·마감조·풀타임·휴무 프리셋",
            "평일 일괄·주말 일괄·전체 일괄로 한 번에 정리",
        ],
    },
    {
        "out": "04-revenue-1920x1080.png",
        "src": "08-revenue-720x1280.png",
        "kicker": "매출과 영업시간",
        "title": "어느 시간에 돈이 되는지\n바로 보입니다",
        "bullets": [
            "오늘·어제 시간대별 매출 막대와 피크 시간",
            "평일·주말 영업시간을 따로, 30분 단위로 설정",
            "하루 정산에서 총매출·인건비·재료비·임대료 확인",
        ],
    },
    {
        "out": "05-real-1920x1080.png",
        "src": "07-popup-720x1280.png",
        "kicker": "실제 카페의 하루",
        "title": "창업 전에 미리 겪어 보는\n카페의 하루",
        "bullets": [
            "무단결근·지각, 시험기간 단축 근무 예고",
            "바쁜 점심시간 카운터 공석과 임시 휴업",
            "카페·자영업 창업을 준비하는 분들을 위한 시뮬레이션",
        ],
    },
]


def background():
    bg = Image.new("RGB", (W, H), (23, 18, 15))
    d = ImageDraw.Draw(bg)
    for y in range(H):
        t = y / (H - 1)
        d.line([(0, y), (W, y)], fill=(int(23 + 18 * t), int(18 + 12 * t), int(15 + 9 * t)))
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r in range(760, 0, -4):
        a = int(34 * (1 - r / 760.0) ** 2)
        gd.ellipse([260 - r, 120 - r, 260 + r, 120 + r], fill=(a * 4, int(a * 2.6), int(a * 0.4)))
    bg = Image.blend(bg, Image.blend(bg, glow, 0.0), 1.0)
    from PIL import ImageChops
    bg = ImageChops.add(bg, glow)

    # 오른쪽 아래 살짝 밝은 면
    soft = Image.new("RGB", (W, H), (0, 0, 0))
    sd = ImageDraw.Draw(soft)
    for r in range(620, 0, -6):
        a = int(16 * (1 - r / 620.0) ** 2)
        sd.ellipse([1580 - r, 980 - r, 1580 + r, 980 + r], fill=(a * 3, int(a * 2), int(a * 1)))
    return ImageChops.add(bg, soft)


def wrap(draw, text, font, max_w):
    lines, cur = [], ""
    for ch in text:
        if draw.textlength(cur + ch, font=font) <= max_w:
            cur += ch
        else:
            lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines


def phone(img_path):
    shot = Image.open(img_path).convert("RGB")
    ph = 900
    pw = round(shot.width * ph / shot.height)
    shot = shot.resize((pw, ph), Image.LANCZOS)

    pad = 14
    frame_w, frame_h = pw + pad * 2, ph + pad * 2
    radius = 42

    # 그림자
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    x0, y0 = 1320, 86
    sd.rounded_rectangle([x0 + 10, y0 + 22, x0 + frame_w + 10, y0 + frame_h + 22],
                         radius=radius, fill=(0, 0, 0, 150))
    shadow = shadow.filter(ImageFilter.GaussianBlur(26))

    frame = Image.new("RGBA", (frame_w, frame_h), (0, 0, 0, 0))
    fd = ImageDraw.Draw(frame)
    fd.rounded_rectangle([0, 0, frame_w - 1, frame_h - 1], radius=radius, fill=(58, 44, 32, 255),
                         outline=(120, 92, 62, 255), width=3)

    mask = Image.new("L", (pw, ph), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, pw - 1, ph - 1], radius=radius - pad, fill=255)
    return shadow, frame, shot, mask, (x0, y0, frame_w, frame_h)


def build(scene):
    bg = background().convert("RGBA")
    shadow, frame, shot, mask, (x0, y0, fw, fh) = phone(os.path.join(SRC, scene["src"]))
    bg = Image.alpha_composite(bg, shadow)
    bg.alpha_composite(frame, (x0, y0))
    bg.paste(shot, (x0 + 14, y0 + 14), mask)

    d = ImageDraw.Draw(bg)
    f_kick = ImageFont.truetype(SANS, 28)
    f_title = ImageFont.truetype(SERIF, 66)
    f_body = ImageFont.truetype(SANS, 31)
    f_foot = ImageFont.truetype(SANS, 25)

    x = 132
    y = 128
    # 브랜드
    f_brand = ImageFont.truetype(SERIF, 34)
    d.text((x, y), "카페 사장 키우기", font=f_brand, fill=CREAM)
    bx = x + d.textlength("카페 사장 키우기", font=f_brand) + 16
    d.text((bx, y + 8), "· 카페 경영 시뮬레이션", font=f_foot, fill=MUT)
    y += 74

    # 키커
    d.rounded_rectangle([x, y, x + d.textlength(scene["kicker"], font=f_kick) + 44, y + 52],
                        radius=26, fill=(45, 33, 22), outline=(120, 92, 62), width=2)
    d.text((x + 22, y + 10), scene["kicker"], font=f_kick, fill=AMBER)
    y += 96

    # 제목
    for line in scene["title"].split("\n"):
        d.text((x, y), line, font=f_title, fill=CREAM, stroke_width=1, stroke_fill=CREAM)
        y += 96
    y += 18

    # 앰버 라인
    d.rounded_rectangle([x, y, x + 92, y + 6], radius=3, fill=AMBER)
    y += 46

    # 불릿
    for b in scene["bullets"]:
        d.ellipse([x + 2, y + 13, x + 14, y + 25], fill=AMBER)
        lines = wrap(d, b, f_body, 980)
        for i, ln in enumerate(lines):
            d.text((x + 34, y), ln, font=f_body, fill=BODY)
            y += 44
        y += 22

    # 하단 푸터
    d.text((x, H - 96), "무료 · 광고 시청은 선택 · 계정 없이 브라우저에 자동 저장", font=f_foot, fill=(140, 121, 100))

    out = os.path.join(OUT, scene["out"])
    bg.convert("RGB").save(out, optimize=True)
    return out, os.path.getsize(out)


for sc in SCENES:
    p, sz = build(sc)
    im = Image.open(p)
    print(os.path.basename(p), im.size, sz, "bytes")
