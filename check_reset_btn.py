#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《카페 사장 키우기》 상단 '🔄 처음부터' 버튼 검증 — 라이브(또는 지정) URL을 실제 브라우저로 띄워 확인한다.

    python3 check_reset_btn.py [WEB_URL] [ONESTORE_URL]

확인:
  · 웹·원스토어, 모바일 390×844 · PC 1280×800 · 좁은 360×800
  · HUD 상단 우측에 '🔄 처음부터' 버튼이 보이고 화면 밖으로 넘치지 않음(가로 넘침 0)
  · HUD 1줄 정렬 유지(PC: hud-row 한 줄·왼쪽 세로 메뉴, 모바일: 하단 가로 메뉴)
  · 큰 자금·긴 카페 이름에서도 hud-top 이 넘치지 않고 말줄임으로 버팀
  · 클릭 → 기존 확인 모달('처음부터 시작할까요?') 유지 · 취소하면 진행 상태 그대로
  · '처음부터 시작' 확인 → Day 1 · 시작 자금으로 초기화 + 카페 이름 모달
  · 콘솔 에러 0 · 페이지 예외 0
결과: evidence/check-reset-btn.json · evidence/reset-btn-*.png
"""
import json
import pathlib
import sys
import time

from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
WEB = sys.argv[1] if len(sys.argv) > 1 else "https://mkkplus1-star.github.io/cafe-owner-game/"
ONE = sys.argv[2] if len(sys.argv) > 2 else "https://mkkplus1-star.github.io/cafe-owner-game/onestore/"
HERE = pathlib.Path(__file__).resolve().parent
EVID = HERE / "evidence"
EVID.mkdir(exist_ok=True)
FIXTURE = HERE / "onestore" / "evidence" / "legacy-save-v1-sample.json"

rows = []


def rec(name, ok, detail=""):
    rows.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("OK   " if ok else "FAIL ") + name + ((" — " + str(detail)) if detail != "" else ""))


def load_save():
    save = json.loads(FIXTURE.read_text(encoding="utf-8"))
    save["lastSeen"] = int(time.time() * 1000)
    save["pendingOffline"] = None
    return save


def open_page(b, url, vp, mobile, save):
    ctx = b.new_context(viewport=vp, device_scale_factor=2 if mobile else 1, locale="ko-KR",
                        is_mobile=mobile, has_touch=mobile)
    pg = ctx.new_page()
    errs, perrs = [], []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: perrs.append(str(e)))
    pg.add_init_script("try{localStorage.setItem('cafeSajangSaveV1', %s);}catch(e){}"
                       % json.dumps(json.dumps(save, ensure_ascii=False)))
    pg.goto(url, wait_until="load")
    pg.wait_for_timeout(1200)
    return ctx, pg, errs, perrs


def metrics(pg):
    return pg.evaluate("""() => {
      const r = el => { if(!el) return null; const b = el.getBoundingClientRect();
        return {x:Math.round(b.x), y:Math.round(b.y), w:Math.round(b.width), h:Math.round(b.height),
                right:Math.round(b.right), bottom:Math.round(b.bottom)}; };
      const $ = s => document.querySelector(s);
      const btn = $('.hud-reset');
      const st = btn ? getComputedStyle(btn) : null;
      const grade = $('.hud-grade');
      return {
        vw: innerWidth, vh: innerHeight,
        docSW: document.documentElement.scrollWidth, bodySW: document.body.scrollWidth,
        btn: r(btn), btnText: btn ? btn.textContent.trim() : null,
        btnVisible: btn ? (st.display !== 'none' && st.visibility !== 'hidden' && parseFloat(st.opacity) > 0) : false,
        btnMinH: st ? st.minHeight : null,
        hudTop: r($('.hud-top')), hudTopSW: $('.hud-top') ? $('.hud-top').scrollWidth : null,
        hudTopCW: $('.hud-top') ? $('.hud-top').clientWidth : null,
        grade: r(grade), gradeSW: grade ? grade.scrollWidth : null, gradeCW: grade ? grade.clientWidth : null,
        cash: r($('.hud-cash')),
        hudRow: r($('.hud-row')), hudRowH: $('.hud-row') ? Math.round($('.hud-row').getBoundingClientRect().height) : null,
        cashText: $('.hud-cash .amt') ? $('.hud-cash .amt').textContent : null,
        tabs: r($('#tabs')),
        tabsDir: $('#tabs') ? getComputedStyle($('#tabs')).flexDirection : null,
        day: (typeof S !== 'undefined') ? S.day : null,
        sCash: (typeof S !== 'undefined') ? S.cash : null,
        modalOn: document.getElementById('modalWrap') && document.getElementById('modalWrap').classList.contains('on'),
        modalTitle: (document.querySelector('#modalBox h2') || {}).textContent || null,
        modalBtns: Array.from(document.querySelectorAll('#modalBox .choices button, #modalBox button')).map(b => b.textContent.trim()).slice(0, 8),
      };
    }""")


def check_view(b, tag, url, vp, mobile, save, shot=None):
    ctx, pg, errs, perrs = open_page(b, url, vp, mobile, save)
    m = metrics(pg)
    # 1) 버튼 존재·가시·문구
    rec(f"[{tag}] 상단 HUD '🔄 처음부터' 버튼 표시", bool(m["btn"] and m["btnVisible"] and "처음부터" in (m["btnText"] or "")),
        {"btn": m["btn"], "text": m["btnText"], "minH": m["btnMinH"]})
    # 2) 화면(뷰포트) 안 우측 상단
    in_view = bool(m["btn"] and m["btn"]["x"] >= 0 and m["btn"]["right"] <= m["vw"] and m["btn"]["y"] >= 0 and m["btn"]["y"] < (m["vh"] * 0.5))
    rec(f"[{tag}] 버튼이 화면 안 우측 상단", in_view, m["btn"])
    # 3) 가로 넘침 없음 / HUD top 내부 넘침 없음
    rec(f"[{tag}] 가로 넘침 0 (문서)", m["docSW"] <= m["vw"] and m["bodySW"] <= m["vw"], {"docSW": m["docSW"], "vw": m["vw"]})
    rec(f"[{tag}] hud-top 내부 넘침 0", m["hudTopSW"] <= m["hudTopCW"], {"sw": m["hudTopSW"], "cw": m["hudTopCW"]})
    # 4) 레이아웃: PC = 왼쪽 세로 메뉴 + HUD 칩 1줄, 모바일 = 하단 가로 메뉴
    if not mobile:
        rec(f"[{tag}] PC 왼쪽 세로 메뉴 유지", m["tabsDir"] == "column" and m["tabs"]["x"] < m["hudTop"]["x"] + 40, {"tabs": m["tabs"], "dir": m["tabsDir"]})
        rec(f"[{tag}] PC HUD 칩 1줄 정렬 유지", m["hudRowH"] is not None and m["hudRowH"] <= 48, {"hudRowH": m["hudRowH"]})
    else:
        rec(f"[{tag}] 모바일 하단 가로 메뉴 유지", m["tabsDir"] == "row" and m["tabs"]["y"] > m["vh"] * 0.8, {"tabs": m["tabs"], "dir": m["tabsDir"]})
    # 5) 상태: 실플레이 세이브(Day 13) 로드됨
    rec(f"[{tag}] 실플레이 세이브 로드 (Day 13)", m["day"] == 13, {"day": m["day"], "cash": m["sCash"]})
    if shot:
        pg.screenshot(path=str(EVID / shot))
    # 6) 큰 자금·긴 이름 스트레스: 넘침 없이 말줄임
    pg.evaluate("""() => { try { S.cash = 1234567890; S.cafeName = '아주 긴 이름의 동네 카페'; renderHud(); } catch(e) {} }""")
    pg.wait_for_timeout(300)
    m2 = metrics(pg)
    rec(f"[{tag}] 큰 자금·긴 이름에서도 넘침 0", m2["docSW"] <= m2["vw"] and m2["hudTopSW"] <= m2["hudTopCW"],
        {"docSW": m2["docSW"], "hudTopSW": m2["hudTopSW"], "hudTopCW": m2["hudTopCW"], "gradeCW": m2["gradeCW"], "gradeSW": m2["gradeSW"]})
    if shot:
        pg.screenshot(path=str(EVID / shot.replace(".png", "-stress.png")))
    # 원래 저장 상태로 되돌림(확인 클릭 테스트용)
    pg.evaluate("() => { try { S.cash = 1256723; S.cafeName = '레거시카페'; renderHud(); } catch(e) {} }")
    pg.wait_for_timeout(200)

    # 7) 버튼 클릭 → 확인 모달 유지 → 취소 → 상태 그대로
    pg.click(".hud-reset")
    pg.wait_for_timeout(300)
    mc = metrics(pg)
    rec(f"[{tag}] 클릭 시 확인 모달 유지", mc["modalOn"] and "처음부터" in (mc["modalTitle"] or ""), {"title": mc["modalTitle"], "btns": mc["modalBtns"]})
    if shot:
        pg.screenshot(path=str(EVID / shot.replace(".png", "-confirm.png")))
    # 취소 버튼(모달 안 '취소') 클릭 — danger 모달이라 '취소'가 primary 로 강조된다
    cancel = pg.query_selector("#modalBox .choices button:has-text('취소')")
    if cancel:
        cancel.click()
        pg.wait_for_timeout(250)
    after_cancel = metrics(pg)
    rec(f"[{tag}] 취소 시 진행 상태 유지 (Day 13)", after_cancel["day"] == 13 and after_cancel["sCash"] == 1256723 and not after_cancel["modalOn"],
        {"day": after_cancel["day"], "cash": after_cancel["sCash"], "modalOn": after_cancel["modalOn"]})

    # 8) 다시 클릭 → '처음부터 시작' 확정 → 초기화 + 카페 이름 모달
    pg.click(".hud-reset")
    pg.wait_for_timeout(300)
    confirm = pg.query_selector("#modalBox .choices button:has-text('처음부터 시작')")
    if confirm is None:
        btns = pg.query_selector_all("#modalBox .choices button")
        confirm = btns[0] if btns else None
    if confirm:
        confirm.click()
        pg.wait_for_timeout(600)
    after = pg.evaluate("""() => {
      const st = document.getElementById('modalWrap').classList.contains('on');
      const box = document.getElementById('modalBox');
      const title = (box.querySelector('h2') || {}).textContent || '';
      const input = box.querySelector('input');
      let saved = null; try { saved = JSON.parse(localStorage.getItem('cafeSajangSaveV1') || 'null'); } catch(e) {}
      return { day: S.day, cash: S.cash, modalOn: st, title: title.trim(),
               hasNameInput: !!input, savedDay: saved ? saved.day : null, savedCash: saved ? saved.cash : null };
    }""")
    rec(f"[{tag}] '처음부터 시작' → Day 1·시작 자금 초기화", after["day"] == 1 and after["cash"] == 3000000 and after["savedDay"] == 1,
        after)
    rec(f"[{tag}] 초기화 뒤 카페 이름 모달", after["modalOn"] and after["hasNameInput"], {"title": after["title"], "modalOn": after["modalOn"], "hasNameInput": after["hasNameInput"]})
    if shot:
        pg.screenshot(path=str(EVID / shot.replace(".png", "-after-reset.png")))

    # 9) 콘솔 에러·페이지 예외 0
    rec(f"[{tag}] 콘솔 에러 0 · 페이지 예외 0", len(errs) == 0 and len(perrs) == 0, {"errs": errs[:5], "perrs": perrs[:5]})
    ctx.close()


save = load_save()
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
    check_view(b, "웹 모바일 390", WEB, {"width": 390, "height": 844}, True, save, "reset-btn-web-mobile-390x844.png")
    check_view(b, "웹 PC 1280", WEB, {"width": 1280, "height": 800}, False, save, "reset-btn-web-desktop-1280x800.png")
    check_view(b, "웹 좁은 360", WEB, {"width": 360, "height": 800}, True, save)
    check_view(b, "원스토어 모바일 390", ONE, {"width": 390, "height": 844}, True, save, "reset-btn-onestore-mobile-390x844.png")
    check_view(b, "원스토어 PC 1280", ONE, {"width": 1280, "height": 800}, False, save, "reset-btn-onestore-desktop-1280x800.png")
    b.close()

ok = all(r["ok"] for r in rows)
(EVID / "check-reset-btn.json").write_text(json.dumps({"url": {"web": WEB, "onestore": ONE}, "ok": ok, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
print("\n%d/%d OK" % (sum(1 for r in rows if r["ok"]), len(rows)))
sys.exit(0 if ok else 1)
