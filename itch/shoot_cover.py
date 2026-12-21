#!/usr/bin/env python3
"""itch.io 커버 이미지(630×500 @2x = 1260×1000) 렌더."""
import pathlib
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
HERE = pathlib.Path(__file__).resolve().parent
SRC = (HERE / "cover.html").as_uri()
OUT = HERE / "cover-630x500.png"

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox"])
    p = b.new_page(viewport={"width": 630, "height": 500}, device_scale_factor=2)
    p.goto(SRC)
    p.wait_for_timeout(500)
    p.screenshot(path=str(OUT))
    b.close()
print("ok", OUT)
