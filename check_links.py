#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""루트 허브·기존 웹도구 7곳의 《카페 사장 키우기》 연계 링크 라이브 검증.

    python3 check_links.py

확인: 각 페이지 HTTP 200 · 콘솔 에러 0 · 가로 넘침 0(1440×900 · 390×844) ·
      《카페 사장 키우기》 카드/푸터 링크 노출 · 허브 카드 클릭 → 게임 새 탭 열림
결과: evidence/check-links.json · evidence/11~hub·promo 스크린샷
"""
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
HERE = pathlib.Path(__file__).resolve().parent
EVID = HERE / "evidence"
EVID.mkdir(exist_ok=True)

PAGES = [
    ("hub", "허브", "https://mkkplus1-star.github.io/"),
    ("chem-cert-cbt", "자격증 CBT 11종", "https://mkkplus1-star.github.io/chem-cert-cbt/"),
    ("chem-editor", "화학구조 편집기", "https://mkkplus1-star.github.io/chem-editor/"),
    ("chem-unit-calc", "화학·공정 단위 계산기", "https://mkkplus1-star.github.io/chem-unit-calc/"),
    ("hazmat-calc", "위험물 지정수량 계산기", "https://mkkplus1-star.github.io/hazmat-calc/"),
    ("hazmat-master-cbt", "위험물기능장 CBT", "https://mkkplus1-star.github.io/hazmat-master-cbt/"),
    ("opic-practice", "OPIc 모의고사", "https://mkkplus1-star.github.io/opic-practice/"),
    ("tax-pension-calc", "연금저축·IRP·ISA 계산기", "https://mkkplus1-star.github.io/tax-pension-calc/"),
]

rows = []


def rec(name, ok, detail=""):
    rows.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("OK   " if ok else "FAIL ") + name + ((" — " + str(detail)) if detail != "" else ""))


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
    for key, label, url in PAGES:
        for w, h, tag in ((1440, 900, "1440"), (390, 844, "390")):
            ctx = b.new_context(viewport={"width": w, "height": h}, locale="ko-KR",
                                device_scale_factor=2 if w == 390 else 1, is_mobile=(w == 390), has_touch=(w == 390))
            pg = ctx.new_page()
            errs, perrs, resp = [], [], []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: perrs.append(str(e)))
            pg.on("response", lambda r: resp.append(r.status) if r.url.rstrip("/") == url.rstrip("/") else None)
            pg.goto(url, wait_until="load")
            pg.wait_for_timeout(1400)
            info = pg.evaluate("""() => {
              const links = [...document.querySelectorAll('a[href*="cafe-owner-game"]')];
              const vis = links.filter(a => { const r = a.getBoundingClientRect(); return r.width > 0 && r.height > 0; });
              const card = vis.find(a => (a.innerText || '').includes('카페 사장 키우기'));
              const r = card ? card.getBoundingClientRect() : null;
              return {
                overflow: document.documentElement.scrollWidth - window.innerWidth,
                links: vis.length,
                cardText: card ? card.innerText.replace(/\\s+/g, ' ').trim().slice(0, 80) : '',
                cardTop: r ? Math.round(r.top + window.scrollY) : -1,
                fiveOf: (document.body.innerText.match(/웹게임 5종|웹게임 5\\s*종/g) || []).length,
                fourLeft: (document.body.innerText.match(/웹게임 4종|웹게임 4중/g) || []).length
              };
            }""")
            rec(f"[{label}] {tag}px HTTP 200", 200 in resp, resp[:2])
            rec(f"[{label}] {tag}px 카페 카드/링크 노출", info["links"] >= 1 and "카페 사장 키우기" in info["cardText"], info["cardText"])
            rec(f"[{label}] {tag}px 가로 넘침 0", info["overflow"] <= 1, info["overflow"])
            rec(f"[{label}] {tag}px 콘솔 에러 0", len(errs) == 0, errs[:2])
            rec(f"[{label}] {tag}px 페이지 예외 0", len(perrs) == 0, perrs[:2])
            if w == 1440 and key == "hub":
                pg.screenshot(path=str(EVID / "11-hub-desktop-1440.png"))
                pg.locator("#games").scroll_into_view_if_needed()
                pg.wait_for_timeout(200)
                pg.screenshot(path=str(EVID / "12-hub-games-desktop-1440.png"))
                grid = pg.locator("nav.grid.games")
                if grid.count() == 1:
                    grid.screenshot(path=str(EVID / "12b-hub-games-grid-1440.png"))
            if w == 390 and key == "hub":
                pg.screenshot(path=str(EVID / "13-hub-mobile-390.png"), full_page=False)
            if w == 1440 and key != "hub":
                # 게임 안내 배너(prg-cta) 또는 카드 영역만 캡처
                el = pg.query_selector(".prg-cta, .card-game, section[aria-label*='웹게임']")
                if el:
                    el.scroll_into_view_if_needed()
                    pg.wait_for_timeout(150)
                    el.screenshot(path=str(EVID / f"promo-{key}-1440.png"))
            if w == 390 and key == "hub":
                pass
            ctx.close()

    # 허브 카드 클릭 → 새 탭에서 게임 열림
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
    pg = ctx.new_page()
    pg.goto("https://mkkplus1-star.github.io/", wait_until="load")
    pg.wait_for_timeout(800)
    card = pg.locator('a.card-game.cafe[href="/cafe-owner-game/"]')
    rec("허브: 카페 카드 버튼 존재", card.count() == 1, card.count())
    with ctx.expect_page(timeout=15000) as newpg_info:
        card.first.click()
    newpg = newpg_info.value
    newpg.wait_for_load_state("load")
    newpg.wait_for_timeout(1200)
    rec("허브 카드 클릭 → 게임 새 탭 열림", "cafe-owner-game" in newpg.url and "카페 사장 키우기" in newpg.title(), {"url": newpg.url, "title": newpg.title()})
    ctx.close()
    b.close()

ok = sum(1 for r in rows if r["ok"])
print("\n결과: %d / %d 통과" % (ok, len(rows)))
(EVID / "check-links.json").write_text(json.dumps({"results": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
sys.exit(0 if ok == len(rows) else 1)
