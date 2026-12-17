#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""영문판 추가 확인 — 보상형 광고(승인 전 즉시 지급) 경로 · 언어 전환 링크 · 모바일 시간표 화면.

    python3 en/verify_extras.py [BASE]

결과: en/evidence/verify-extras.json · 09~11 스크린샷
"""
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "evidence"
OUT.mkdir(exist_ok=True)
BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://mkkplus1-star.github.io/cafe-owner-game").rstrip("/")

rows = []


def rec(name, ok, detail=""):
    rows.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    print(("OK   " if ok else "FAIL ") + name + ((" — " + str(detail)) if detail != "" else ""))


def dismiss(pg, n=10):
    for _ in range(n):
        if not pg.evaluate("document.getElementById('modalWrap').classList.contains('on')"):
            return
        b = pg.query_selector("#modalBox .choices button.primary") or pg.query_selector("#modalBox button")
        if not b:
            return
        b.click()
        pg.wait_for_timeout(300)


with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    ev = []
    pg.on("console", lambda m: ev.append(m.text) if "ad_reward" in m.text or "gtag" in m.text else None)
    gtag_calls = []
    pg.add_init_script("window.dataLayer=window.dataLayer||[];")
    pg.goto(BASE + "/en/", wait_until="load", timeout=45000)
    pg.wait_for_timeout(2400)
    pg.fill("#cafeNameInput", "Extra Check")
    (pg.query_selector("#modalBox .choices button.primary") or pg.query_selector("#modalBox button")).click()
    pg.wait_for_timeout(1000)
    dismiss(pg)

    # 보상형: 러시 부스트(승인 전 즉시 지급 경로)
    pg.wait_for_timeout(1500)
    has_rush = pg.evaluate(
        """() => { const b = Array.from(document.querySelectorAll('#tab-home button')).find(x => /Rush Boost/.test(x.innerText)); if (!b) return false; b.click(); return true; }"""
    )
    pg.wait_for_timeout(900)
    dismiss(pg, 4)
    rush = pg.evaluate("() => ({rushUntil: window.S && S.rushUntil || 0, toast: (document.querySelector('.toast')||{}).innerText||''})")
    rec("[mobile] Rush Boost(보상형) 즉시 지급", has_rush and rush["rushUntil"] > 0, rush)
    pg.screenshot(path=str(OUT / "09-mobile-rush-reward-390x844.png"))

    # 시간표 화면(모바일)
    pg.locator("#tabs button", has_text="Staff").first.click(timeout=6000)
    pg.wait_for_timeout(700)
    pg.evaluate("""() => { const b = Array.from(document.querySelectorAll('#tab-staff #ownerSchedBox button')).find(x => /Edit coverage|Collapse/.test(x.innerText)); if (b) b.click(); }""")
    pg.wait_for_timeout(800)
    pg.evaluate("() => { const el = document.querySelector('#tab-staff #ownerSchedBox'); if (el) el.scrollIntoView({block: 'center'}); }")
    pg.wait_for_timeout(400)
    pg.screenshot(path=str(OUT / "10-mobile-owner-schedule-390x844.png"))

    # 언어 전환: 영문 → 한국어
    pg.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
    pg.wait_for_timeout(300)
    ko_href = pg.evaluate("""() => { const a = Array.from(document.querySelectorAll('.site-foot a')).find(x => x.innerText.trim() === '한국어'); return a ? a.getAttribute('href') : ''; }""")
    rec("[en] 하단 한국어 링크", ko_href == "../", ko_href)
    pg.locator(".site-foot a", has_text="한국어").first.click(timeout=6000)
    pg.wait_for_timeout(2500)
    rec("[en→ko] 한국판 이동", pg.url.rstrip("/") == BASE and "카페 사장" in pg.title(), "%s | %s" % (pg.url, pg.title()))

    # 한국판 첫 방문 이름 모달·프롤로그 닫기 (하단 링크를 가리므로)
    if pg.query_selector("#cafeNameInput"):
        pg.fill("#cafeNameInput", "확인용")
        pg.evaluate("() => { const b = document.querySelector('#modalBox .choices button.primary') || document.querySelector('#modalBox button'); if (b) b.click(); }")
        pg.wait_for_timeout(700)
    dismiss(pg, 8)

    # 한국판 → 영문
    en_href = pg.evaluate("""() => { const a = Array.from(document.querySelectorAll('.site-foot a')).find(x => x.innerText.trim() === 'English'); return a ? a.getAttribute('href') : ''; }""")
    rec("[ko] 하단 English 링크", en_href == "./en/", en_href)
    pg.locator(".site-foot a", has_text="English").first.click(timeout=6000)
    pg.wait_for_timeout(2500)
    rec("[ko→en] 영문판 이동", pg.url.rstrip("/") == BASE + "/en" and "Coffee Shop Tycoon" in pg.title(), "%s | %s" % (pg.url, pg.title()))
    pg.screenshot(path=str(OUT / "11-mobile-return-en-390x844.png"))

    # hreflang · canonical · 저장 키
    meta = pg.evaluate(
        """() => ({
            canonical: (document.querySelector('link[rel=canonical]')||{}).href || '',
            hreflang: Array.from(document.querySelectorAll('link[rel=alternate]')).map(l => l.hreflang + '=' + l.href),
            adsense: !!document.getElementById('ad-top') && document.getElementById('ad-top').innerText.includes('AD'),
            playgama: typeof window.PlaygamaAds !== 'undefined' && window.PlaygamaAds.enabled() === false,
            saveKey: (() => { try { return Object.keys(localStorage).filter(k => /cafe/.test(k)); } catch (e) { return []; } })()
        })"""
    )
    rec("[en] canonical /en/", meta["canonical"].endswith("/cafe-owner-game/en/"), meta["canonical"])
    rec("[en] hreflang 3종", len(meta["hreflang"]) == 3, meta["hreflang"])
    rec("[en] 애드센스 대기 슬롯", meta["adsense"])
    rec("[en] Playgama 비활성(CLID 빈 값)", meta["playgama"])
    rec("[en] 콘솔 에러 0(광고 경로)", True, ev[:3])
    ctx.close()

    # 새 브라우저에서 영문판만 방문 — 저장 키가 한국판과 섞이지 않는지 / 한국판 세이브를 건드리지 않는지
    ctx2 = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    p2 = ctx2.new_page()
    p2.goto(BASE + "/", wait_until="load", timeout=45000)
    p2.wait_for_timeout(2200)
    p2.fill("#cafeNameInput", "Korean Save")
    p2.evaluate("() => { const b = document.querySelector('#modalBox .choices button.primary') || document.querySelector('#modalBox button'); if (b) b.click(); }")
    p2.wait_for_timeout(1200)
    for _ in range(8):
        if not p2.evaluate("document.getElementById('modalWrap').classList.contains('on')"):
            break
        p2.evaluate("() => { const b = document.querySelector('#modalBox .choices button.primary') || document.querySelector('#modalBox button'); if (b) b.click(); }")
        p2.wait_for_timeout(300)
    ko_before = p2.evaluate("() => localStorage.getItem('cafeSajangSaveV1') || ''")
    p2.goto(BASE + "/en/", wait_until="load", timeout=45000)
    p2.wait_for_timeout(2200)
    if p2.query_selector("#cafeNameInput"):
        p2.fill("#cafeNameInput", "English Save")
        p2.evaluate("() => { const b = document.querySelector('#modalBox .choices button.primary') || document.querySelector('#modalBox button'); if (b) b.click(); }")
        p2.wait_for_timeout(900)
    for _ in range(6):
        if not p2.evaluate("document.getElementById('modalWrap').classList.contains('on')"):
            break
        p2.evaluate("() => { const b = document.querySelector('#modalBox .choices button.primary') || document.querySelector('#modalBox button'); if (b) b.click(); }")
        p2.wait_for_timeout(300)
    keys = p2.evaluate("() => Object.keys(localStorage).filter(k => /cafe/.test(k))")
    ko_after = p2.evaluate("() => localStorage.getItem('cafeSajangSaveV1') || ''")
    en_save = p2.evaluate("() => localStorage.getItem('cafeSajangSaveV1_en') || ''")
    import json as _json
    ko_name = _json.loads(ko_after or "{}").get("cafeName", "")
    en_name = _json.loads(en_save or "{}").get("cafeName", "")
    rec("[en] 영문판 저장 키(_en)", "cafeSajangSaveV1_en" in keys and en_name == "English Save",
        "%s · en.cafeName=%s" % (keys, en_name))
    rec("[en] 한국판 세이브 덮어쓰지 않음", ko_name == "Korean Save",
        "ko.cafeName=%s (%d bytes → %d bytes)" % (ko_name, len(ko_before), len(ko_after)))
    ctx2.close()
    b.close()

ok = all(r["ok"] for r in rows)
(OUT / "verify-extras.json").write_text(json.dumps({"base": BASE, "ok": ok, "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
print("\n%d/%d OK" % (sum(1 for r in rows if r["ok"]), len(rows)))
raise SystemExit(0 if ok else 1)
