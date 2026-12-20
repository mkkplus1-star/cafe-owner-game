#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《카페 사장 키우기》 최상단 HUD 글씨 잘림(...) 검증 — 라이브(또는 지정) URL을 실제 브라우저로 확인한다.

    python3 check_hud_text.py [WEB_URL] [ONESTORE_URL]

확인:
  · 웹·원스토어, 모바일 360×800 · 390×844 · PC 1280×800
  · #hud 안의 어떤 글자도 text-overflow:ellipsis 잘림이 없음(계산된 스타일 + scrollWidth>clientWidth)
  · 카페 이름(.hud-grade) · 등급/Day 안내(.hud-sub) · 자금(.hud-cash) · '🔄 처음부터'(.hud-reset) 온전히 표시
  · 긴 카페 이름(16자)·높은 등급(프랜차이즈 본점)·지점·큰 자금·대출 스트레스 상태에서도 잘림·넘침 0
  · 이름/자금/버튼 겹침 없음 · 문서 가로 넘침 0 · 콘솔 에러 0
결과: evidence/check-hud-text.json · evidence/hud-text-*.png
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


HUD_JS = r"""() => {
  const $ = s => document.querySelector(s);
  const r = el => { if (!el) return null; const b = el.getBoundingClientRect();
    return { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height),
             right: Math.round(b.right), bottom: Math.round(b.bottom) }; };
  const ownText = el => Array.from(el.childNodes).filter(n => n.nodeType === 3)
    .map(n => n.textContent.trim()).join(' ').trim();
  const clipped = [];
  document.querySelectorAll('#hud *').forEach(el => {
    const cs = getComputedStyle(el);
    const t = ownText(el);
    if (!t) return;
    const ell = cs.textOverflow === 'ellipsis';
    const clipX = el.scrollWidth > el.clientWidth + 1;
    const clipY = el.scrollHeight > el.clientHeight + 1 && (cs.overflowY === 'hidden' || cs.overflow === 'hidden');
    if (ell || clipX || clipY) clipped.push({
      cls: el.className || el.tagName, text: t.slice(0, 40),
      sw: el.scrollWidth, cw: el.clientWidth, sh: el.scrollHeight, ch: el.clientHeight,
      ell, clipX, clipY, overflow: cs.overflow, whiteSpace: cs.whiteSpace
    });
  });
  const name = $('.hud-grade'), sub = $('.hud-sub'), cash = $('.hud-cash'), btn = $('.hud-reset');
  const top = $('.hud-top');
  const csSub = sub ? getComputedStyle(sub) : null;
  return {
    vw: innerWidth, vh: innerHeight,
    docSW: document.documentElement.scrollWidth, bodySW: document.body.scrollWidth,
    top: r(top), topSW: top ? top.scrollWidth : null, topCW: top ? top.clientWidth : null,
    name: r(name), nameSW: name ? name.scrollWidth : null, nameCW: name ? name.clientWidth : null,
    sub: r(sub), subSW: sub ? sub.scrollWidth : null, subCW: sub ? sub.clientWidth : null,
    subText: sub ? sub.textContent.trim() : null,
    subEllipsis: csSub ? csSub.textOverflow : null, subWS: csSub ? csSub.whiteSpace : null,
    cash: r(cash), cashSW: cash ? cash.scrollWidth : null, cashCW: cash ? cash.clientWidth : null,
    cashText: cash ? cash.innerText.replace(/\n/g, ' ') : null,
    btn: r(btn), btnSW: btn ? btn.scrollWidth : null, btnCW: btn ? btn.clientWidth : null,
    btnText: btn ? btn.textContent.trim() : null,
    nameText: name ? name.textContent.trim() : null,
    clipped,
  };
}"""


def overlap(a, b):
    if not a or not b:
        return False
    return not (a["right"] <= b["x"] or b["right"] <= a["x"] or a["bottom"] <= b["y"] or b["bottom"] <= a["y"])


def check_view(b, tag, url, vp, mobile, save, shot=None):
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
    # 첫 방문 안내가 뜨면 닫는다(세이브는 seenPrologue 상태 유지)
    for _ in range(3):
        try:
            if pg.evaluate("document.getElementById('modalWrap') && document.getElementById('modalWrap').classList.contains('on')"):
                pg.click("#modalBox .choices button", timeout=1500)
                pg.wait_for_timeout(200)
            else:
                break
        except Exception:
            break
    m = pg.evaluate(HUD_JS)
    rec(f"[{tag}] 최상단 HUD 말줄임/잘림 요소 0건", len(m["clipped"]) == 0, m["clipped"][:4])
    rec(f"[{tag}] hud-top 내부 넘침 0", m["topSW"] <= m["topCW"], {"sw": m["topSW"], "cw": m["topCW"]})
    rec(f"[{tag}] 문서 가로 넘침 0", m["docSW"] <= m["vw"] and m["bodySW"] <= m["vw"], {"docSW": m["docSW"], "vw": m["vw"]})
    rec(f"[{tag}] 카페 이름 온전 표시", bool(m["name"] and m["nameSW"] <= m["nameCW"] + 1 and m["nameText"]), {"text": m["nameText"], "sw": m["nameSW"], "cw": m["nameCW"]})
    rec(f"[{tag}] 등급·Day 안내 온전 표시", bool(m["sub"] and m["subSW"] <= m["subCW"] + 1 and "카페 사장 키우기" in (m["subText"] or "") and m["subEllipsis"] != "ellipsis"),
        {"text": m["subText"], "sw": m["subSW"], "cw": m["subCW"], "ell": m["subEllipsis"]})
    rec(f"[{tag}] 자금 온전 표시", bool(m["cash"] and m["cashSW"] <= m["cashCW"] + 1 and m["cashText"]), {"text": m["cashText"], "sw": m["cashSW"], "cw": m["cashCW"]})
    rec(f"[{tag}] '🔄 처음부터' 버튼 표시·우측 상단", bool(m["btn"] and "처음부터" in (m["btnText"] or "") and m["btn"]["right"] <= m["vw"] and m["btn"]["y"] < m["vh"] * 0.5 and m["btnSW"] <= m["btnCW"] + 1),
        {"btn": m["btn"], "text": m["btnText"], "sw": m["btnSW"], "cw": m["btnCW"]})
    rec(f"[{tag}] 이름·자금·버튼 겹침 없음", not overlap(m["name"], m["cash"]) and not overlap(m["cash"], m["btn"]) and not overlap(m["name"], m["btn"]),
        {"name": m["name"], "cash": m["cash"], "btn": m["btn"]})
    if shot:
        pg.screenshot(path=str(EVID / shot))

    # 스트레스: 16자 이름 · 최고 등급 · 지점 · 큰 자금 · 대출
    pg.evaluate("""() => { try {
      S.cafeName = '가을 오후 햇살 맛집 카페'; S.grade = 4; S.day = 365; S.branches = 11;
      S.cash = 1234567890; S.loan = 30000000; renderHud();
    } catch(e) {} }""")
    pg.wait_for_timeout(350)
    m2 = pg.evaluate(HUD_JS)
    rec(f"[{tag}] 스트레스(긴 이름·최고 등급·지점·큰 자금·대출) 잘림 0건", len(m2["clipped"]) == 0, m2["clipped"][:4])
    rec(f"[{tag}] 스트레스에서도 hud-top 넘침 0", m2["topSW"] <= m2["topCW"] and m2["docSW"] <= m2["vw"],
        {"topSW": m2["topSW"], "topCW": m2["topCW"], "docSW": m2["docSW"], "nameSW": m2["nameSW"], "nameCW": m2["nameCW"], "subSW": m2["subSW"], "subCW": m2["subCW"], "nameText": m2["nameText"], "subText": m2["subText"]})
    rec(f"[{tag}] 스트레스에서도 이름·자금·버튼 겹침 없음", not overlap(m2["name"], m2["cash"]) and not overlap(m2["cash"], m2["btn"]) and not overlap(m2["name"], m2["btn"]),
        {"name": m2["name"], "cash": m2["cash"], "btn": m2["btn"]})
    if shot:
        pg.screenshot(path=str(EVID / shot.replace(".png", "-stress.png")))

    # 스트레스 2: 띄어쓰기 없는 16자 이름(한 덩어리)
    pg.evaluate("""() => { try { S.cafeName = '가나다라마바사아자차카타파하가나'; renderHud(); } catch(e) {} }""")
    pg.wait_for_timeout(250)
    m3 = pg.evaluate(HUD_JS)
    rec(f"[{tag}] 스트레스2(공백 없는 16자 이름) 잘림 0건", len(m3["clipped"]) == 0 and m3["topSW"] <= m3["topCW"] and m3["docSW"] <= m3["vw"] and not overlap(m3["name"], m3["cash"]),
        {"nameSW": m3["nameSW"], "nameCW": m3["nameCW"], "clipped": m3["clipped"][:3], "name": m3["name"], "cash": m3["cash"]})
    rec(f"[{tag}] 콘솔 에러 0 · 페이지 예외 0", len(errs) == 0 and len(perrs) == 0, {"errs": errs[:5], "perrs": perrs[:5]})
    ctx.close()


save = load_save()
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
    check_view(b, "웹 모바일 360", WEB, {"width": 360, "height": 800}, True, save, "hud-text-web-mobile-360x800.png")
    check_view(b, "웹 모바일 390", WEB, {"width": 390, "height": 844}, True, save, "hud-text-web-mobile-390x844.png")
    check_view(b, "웹 PC 1280", WEB, {"width": 1280, "height": 800}, False, save, "hud-text-web-desktop-1280x800.png")
    check_view(b, "원스토어 모바일 360", ONE, {"width": 360, "height": 800}, True, save, "hud-text-onestore-mobile-360x800.png")
    check_view(b, "원스토어 모바일 390", ONE, {"width": 390, "height": 844}, True, save, "hud-text-onestore-mobile-390x844.png")
    check_view(b, "원스토어 PC 1280", ONE, {"width": 1280, "height": 800}, False, save, "hud-text-onestore-desktop-1280x800.png")
    b.close()

ok = all(r["ok"] for r in rows)
(EVID / "check-hud-text.json").write_text(json.dumps({"url": {"web": WEB, "onestore": ONE}, "ok": ok, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
print("\n%d/%d OK" % (sum(1 for r in rows if r["ok"]), len(rows)))
sys.exit(0 if ok else 1)
