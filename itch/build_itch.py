#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""itch.io 업로드용 self-contained 빌드 (en/index.html → itch/index.html + ZIP).

    python3 itch/build_itch.py

en/index.html 은 그대로 두고 itch용 사본에서만 정리한다:
  - GA4(googletagmanager) · Playgama 광고 어댑터 스크립트 태그 제거
  - PWA head(manifest · ../icons) · 서비스워커(../sw.js) 제거
  - canonical / hreflang / og:url·og:image / twitter:image / JSON-LD 제거
  - 상·하단 광고 자리(#ad-top/#ad-bottom)와 하단 타 게임·개인정보 링크 제거
게임 로직·밸런스·localStorage 저장키는 그대로. AdBridge는 adsenseClient 가 빈 값이라
광고를 요청하지 않고, 보상형 '광고 시청' 선택지는 예전처럼 즉시 지급된다.
"""
import pathlib
import re
import sys
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = ROOT / "en" / "index.html"
OUT = HERE / "index.html"
ZIP = HERE / "coffee-shop-tycoon-en.zip"


def strip(html, pattern, label, expect=1):
    new, n = re.subn(pattern, "", html, flags=re.S)
    if n != expect:
        sys.exit("%s: expected %d removal(s), got %d" % (label, expect, n))
    return new


def main() -> int:
    html = SRC.read_text(encoding="utf-8")

    html = strip(
        html,
        r'\s*<!-- GA4: visit and pageview tracking -->\s*<script async src="https://www\.googletagmanager\.com/gtag/js\?id=G-NTSP6HP2P4"></script>\s*<script>\s*window\.dataLayer.*?</script>',
        "GA4",
    )
    html = strip(
        html,
        r'\s*<!-- Playgama Ads adapter:[^\n]*-->\s*<script src="playgama-ads\.js"></script>',
        "playgama",
    )
    html = strip(html, r'\s*<!-- PWA-STORE-HEAD:BEGIN.*?<!-- PWA-STORE-HEAD:END -->', "PWA-STORE-HEAD")
    html = strip(html, r'\s*<link rel="canonical"[^>]*>', "canonical")
    html = strip(html, r'\s*<link rel="alternate" hreflang="[^"]*"[^>]*>', "hreflang", expect=3)
    html = strip(html, r'\s*<meta property="og:image"[^>]*>', "og:image")
    html = strip(html, r'\s*<meta property="og:image:(?:width|height|alt)"[^>]*>', "og:image dims", expect=3)
    html = strip(html, r'\s*<meta property="og:url"[^>]*>', "og:url")
    html = strip(html, r'\s*<meta name="twitter:image"[^>]*>', "twitter:image")
    html = strip(html, r'\s*<script type="application/ld\+json">.*?</script>', "json-ld")
    html = strip(
        html,
        r'\s*<!-- Top ad slot[^\n]*-->\s*<div class="ad-slot" id="ad-top"[^>]*></div>',
        "ad-top",
    )
    html = strip(
        html,
        r'\s*<!-- Bottom ad slot[^\n]*-->\s*<div class="ad-slot" id="ad-bottom"[^>]*></div>',
        "ad-bottom",
    )
    html = strip(html, r'\s*<details class="cross-promo cross-promo-fold">.*?</details>', "more-games")
    html = strip(html, r'\s*<p class="site-foot">.*?</p>', "site-foot")
    html = strip(html, r'<style[^>]*>(?:(?!</style>).)*cross-promo(?:(?!</style>).)*</style>\s*', "cross-promo-css", expect=2)
    html = html.replace('var SHARE_URL = "https://mkkplus1-star.github.io/cafe-owner-game/en/";',
                        'var SHARE_URL = "";', 1)
    html = strip(html, r'\s*<!-- PWA-STORE:BEGIN.*?<!-- PWA-STORE:END -->', "PWA-STORE sw")

    OUT.write_text(html, encoding="utf-8")
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(OUT, "index.html")

    checks = [
        ("no GA4", "googletagmanager" not in html and "G-NTSP6HP2P4" not in html),
        ("no playgama script tag", 'src="playgama-ads.js"' not in html),
        ("no ad slot elements", 'id="ad-top"' not in html and 'id="ad-bottom"' not in html),
        ("no cross promo / footer", "cross-promo" not in html and "human-or-ai-game" not in html and "site-foot\"><a" not in html),
        ("share url cleared", 'var SHARE_URL = "";' in html),
        ("no ../ refs", "../" not in html),
        ("no manifest/sw", "manifest.webmanifest" not in html and "serviceWorker" not in html),
        ("no github links", "mkkplus1-star.github.io" not in html),
        ("game intact", 'id="app"' in html and "var HOURLY_DEMAND" in html and "function renderAll" in html),
        ("zip has index.html", zipfile.ZipFile(ZIP).namelist() == ["index.html"]),
    ]
    for name, ok in checks:
        print(("OK   " if ok else "FAIL ") + name)
    print("itch/index.html:", OUT.stat().st_size, "bytes")
    print("itch/coffee-shop-tycoon-en.zip:", ZIP.stat().st_size, "bytes")
    return 0 if all(ok for _, ok in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
