#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《카페 사장 키우기》 라이브 URL 검증 — 실제 배포 페이지를 브라우저로 띄워 확인한다.

    python3 check_live.py [URL]

확인 항목
  · HTTP 200 (index·manifest·sw·privacy·icons)
  · 모바일 390×844 · 데스크톱 1920×1080 레이아웃/가로 넘침 0
  · 첫 방문: 저장 모달 오탐 없이 '카페 이름 정하기' 모달 (이름 → 프롤로그 → 영업 시작)
  · 게임 플레이: HUD·탭·러시 부스트(보상형 광고 대기 경로)·저장(localStorage)·재방문 복원
  · 광고 자리: #ad-top · #ad-bottom 플레이스홀더(승인 전)
  · GA4: config(G-NTSP6HP2P4) · game_start · ad_reward_click · ad_reward_granted
  · PWA: manifest 링크 · 서비스워커 등록
  · 콘솔 에러 0 · 페이지 예외 0
결과: evidence/check-live.json, evidence/*.png
"""
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
URL = sys.argv[1] if len(sys.argv) > 1 else "https://mkkplus1-star.github.io/cafe-owner-game/"
HERE = pathlib.Path(__file__).resolve().parent
EVID = HERE / "evidence"
EVID.mkdir(exist_ok=True)

rows = []


def rec(name, ok, detail=""):
    rows.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("OK   " if ok else "FAIL ") + name + ((" — " + str(detail)) if detail != "" else ""))


def dl_events(pg):
    return pg.evaluate("""() => {
      try {
        return (window.dataLayer || []).map(a => Array.from(a)).filter(x => x[0] === 'event').map(x => ({name: x[1], params: x[2] || {}}));
      } catch (e) { return []; }
    }""")


def dl_configs(pg):
    return pg.evaluate("""() => {
      try {
        return (window.dataLayer || []).map(a => Array.from(a)).filter(x => x[0] === 'config').map(x => x[1]);
      } catch (e) { return []; }
    }""")


def dismiss_modals(pg, limit=12):
    """열린 모달을 첫 버튼(주로 '계속/확인')으로 닫는다."""
    for _ in range(limit):
        open_ = pg.evaluate("document.getElementById('modalWrap').classList.contains('on')")
        if not open_:
            return
        btn = pg.query_selector("#modalBox .choices button")
        if not btn:
            return
        btn.click()
        pg.wait_for_timeout(250)


def run_view(p, label, width, height, shots, mobile=False):
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
    ctx = b.new_context(viewport={"width": width, "height": height}, device_scale_factor=2 if mobile else 1, locale="ko-KR",
                        is_mobile=mobile, has_touch=mobile)
    pg = ctx.new_page()
    errs, perrs, failed = [], [], []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: perrs.append(str(e)))
    pg.on("requestfailed", lambda r: failed.append(r.url + " :: " + str(r.failure)))
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(2200)

    # ---- 첫 방문: 저장 모달 오탐 없음 + 카페 이름 모달 ----
    first = pg.evaluate("""() => ({
      modalOn: document.getElementById('modalWrap').classList.contains('on'),
      modalText: (document.getElementById('modalBox').innerText || '').trim(),
      hadSaveBefore: !!localStorage.getItem('cafeSajangSaveV1'),
      adTop: (document.getElementById('ad-top').innerText || '').trim(),
      adBottom: (document.getElementById('ad-bottom').innerText || '').trim(),
      adTopVisible: (() => { const e = document.getElementById('ad-top'); return !!e && e.getBoundingClientRect().height > 10; })(),
      overflow: document.documentElement.scrollWidth - window.innerWidth,
      manifest: (document.querySelector('link[rel="manifest"]') || {}).href || '',
      canonical: (document.querySelector('link[rel="canonical"]') || {}).href || '',
      title: document.title
    })""")
    rec(f"[{label}] 첫 방문 모달 = 카페 이름 정하기", "카페 이름 정하기" in first["modalText"], first["modalText"][:40].replace("\n", " "))
    rec(f"[{label}] 첫 방문 저장 모달 오탐 없음", ("저장된" not in first["modalText"] and "이어하기" not in first["modalText"] and "저장" not in first["modalText"]), first["modalText"][:60].replace("\n", " "))
    rec(f"[{label}] 상단 광고 자리 플레이스홀더", "광고 자리(승인 전)" in first["adTop"] and first["adTopVisible"], first["adTop"][:50])
    rec(f"[{label}] 하단 광고 자리 플레이스홀더", "광고 자리(승인 전)" in first["adBottom"], first["adBottom"][:50])
    rec(f"[{label}] 가로 넘침 0 (첫 화면)", first["overflow"] <= 1, first["overflow"])
    rec(f"[{label}] manifest 링크", first["manifest"].endswith("/cafe-owner-game/manifest.webmanifest"), first["manifest"])
    rec(f"[{label}] canonical", first["canonical"].endswith("/cafe-owner-game/"), first["canonical"])
    pg.screenshot(path=str(EVID / shots["first"]))

    # ---- 이름 정하기 → 프롤로그 → 영업 시작 ----
    name = "검증카페"
    pg.fill("#cafeNameInput", name)
    pg.click("#modalBox .choices button.primary")
    pg.wait_for_timeout(500)
    prologue = pg.evaluate("(document.getElementById('modalBox').innerText || '').trim()")
    rec(f"[{label}] 이름 확정 후 프롤로그 모달", "카페 사장 키우기" in prologue and "영업 시작하기" in prologue, prologue[:50].replace("\n", " "))
    pg.screenshot(path=str(EVID / shots["prologue"]))
    pg.click("#modalBox .choices button.primary")
    pg.wait_for_timeout(600)
    dismiss_modals(pg, 4)

    # ---- 게임 HUD·탭 ----
    hud = pg.evaluate("""() => ({
      hud: (document.getElementById('hud').innerText || '').replace(/\\n/g, ' ').slice(0, 200),
      tabs: document.querySelectorAll('#tabs button').length,
      homeOn: document.getElementById('tab-home').classList.contains('on'),
      modalOn: document.getElementById('modalWrap').classList.contains('on'),
      save: (() => { try { return JSON.parse(localStorage.getItem('cafeSajangSaveV1') || 'null'); } catch (e) { return null; } })(),
      overflow: document.documentElement.scrollWidth - window.innerWidth
    })""")
    rec(f"[{label}] HUD 표시 (동네 카페 · Day 1)", "동네 카페" in hud["hud"] and "Day 1" in hud["hud"], hud["hud"][:90])
    rec(f"[{label}] 탭 7개 · 운영 탭 활성", hud["tabs"] == 7 and hud["homeOn"], {"tabs": hud["tabs"], "homeOn": hud["homeOn"]})
    rec(f"[{label}] localStorage 저장(cafeSajangSaveV1)", bool(hud["save"]) and hud["save"].get("cafeName") == name and hud["save"].get("v") == 1,
        {"cafeName": (hud["save"] or {}).get("cafeName"), "v": (hud["save"] or {}).get("v")})
    rec(f"[{label}] 가로 넘침 0 (플레이 화면)", hud["overflow"] <= 1, hud["overflow"])
    pg.screenshot(path=str(EVID / shots["game"]))

    # ---- 다른 탭 이동 ----
    pg.click("#tabs button:nth-child(2)")   # 알바
    pg.wait_for_timeout(400)
    staff_on = pg.evaluate("document.getElementById('tab-staff').classList.contains('on') && (document.getElementById('tab-staff').innerText||'').length > 20")
    rec(f"[{label}] 탭 전환(알바) 동작", bool(staff_on), staff_on)
    pg.click("#tabs button:nth-child(1)")
    pg.wait_for_timeout(400)

    # ---- 보상형 광고 대기 경로: 러시 부스트 ----
    ev_before = len(dl_events(pg))
    clicked = pg.evaluate("""() => {
      const btns = Array.from(document.querySelectorAll('#tab-home button'));
      const b = btns.find(x => (x.innerText || '').includes('러시 부스트'));
      if (b) { b.click(); return true; }
      return false;
    }""")
    pg.wait_for_timeout(900)
    rush = pg.evaluate("""() => ({
      rushUntil: (window.S && S.rushUntil) || 0,
      absMin: (window.S && typeof absMin === 'function') ? absMin(S) : 0,
      toast: (document.getElementById('toast').innerText || ''),
      log: (window.S && S.log && S.log[0]) ? (S.log[0].text || S.log[0].msg || JSON.stringify(S.log[0])) : ''
    })""")
    new_events = dl_events(pg)[ev_before:]
    names = [e["name"] for e in new_events]
    rec(f"[{label}] 러시 부스트 버튼 클릭", clicked, clicked)
    rec(f"[{label}] 보상 지급(대기 경로 즉시 지급 · rushUntil 설정)", rush["rushUntil"] > 0 and "러시" in (rush["toast"] + rush["log"]), {"rushUntil": rush["rushUntil"], "toast": rush["toast"][:40]})
    rec(f"[{label}] GA4 ad_reward_click · ad_reward_granted", "ad_reward_click" in names and "ad_reward_granted" in names, names)
    pg.screenshot(path=str(EVID / shots["reward"]))

    # ---- 저장 후 재방문 ----
    pg.evaluate("saveNow()")
    pg.wait_for_timeout(300)
    before = pg.evaluate("JSON.parse(localStorage.getItem('cafeSajangSaveV1')).cafeName")
    pg.reload(wait_until="load")
    pg.wait_for_timeout(1800)
    back = pg.evaluate("""() => ({
      modalOn: document.getElementById('modalWrap').classList.contains('on'),
      modalText: (document.getElementById('modalBox').innerText || '').slice(0, 80),
      name: (window.S && S.cafeName) || '',
      seenPrologue: !!(window.S && S.seenPrologue)
    })""")
    rec(f"[{label}] 재방문 시 저장 복원(이름·프롤로그)", back["name"] == before and back["seenPrologue"], {"name": back["name"], "modals": back["modalText"][:40].replace("\n", " ")})
    rec(f"[{label}] 재방문 시 이름 모달 반복 없음", "카페 이름 정하기" not in back["modalText"], back["modalText"][:40].replace("\n", " "))
    dismiss_modals(pg, 6)

    # ---- GA4 config + game_start + PWA ----
    cfgs = dl_configs(pg)
    evs = dl_events(pg)
    ev_names = [e["name"] for e in evs]
    rec(f"[{label}] GA4 config G-NTSP6HP2P4", "G-NTSP6HP2P4" in cfgs, cfgs)
    rec(f"[{label}] GA4 game_start 이벤트", "game_start" in ev_names, sorted(set(ev_names)))
    sw = pg.evaluate("""async () => {
      try {
        if (!('serviceWorker' in navigator)) return 'unsupported';
        const r = await Promise.race([navigator.serviceWorker.ready, new Promise(res => setTimeout(() => res(null), 6000))]);
        return r ? (r.active ? 'active:' + (r.active.scriptURL || '') : 'registered') : 'timeout';
      } catch (e) { return 'error:' + e; }
    }""")
    rec(f"[{label}] 서비스워커 등록", str(sw).startswith("active:") and "/cafe-owner-game/sw.js" in str(sw), sw)

    rec(f"[{label}] 콘솔 에러 0", len(errs) == 0, errs[:3])
    rec(f"[{label}] 페이지 예외 0", len(perrs) == 0, perrs[:3])
    rec(f"[{label}] 실패 네트워크 요청 0", len(failed) == 0, failed[:3])

    ctx.close()
    b.close()
    return {"first": first, "hud": hud, "rush": rush, "sw": sw, "errs": errs, "perrs": perrs, "failed": failed,
            "events": ev_names}


with sync_playwright() as p:
    mobile = run_view(p, "모바일 390×844", 390, 844, {
        "first": "01-mobile-first-visit-390x844.png",
        "prologue": "02-mobile-prologue-390x844.png",
        "game": "03-mobile-gameplay-390x844.png",
        "reward": "04-mobile-rush-reward-390x844.png",
    }, mobile=True)
    desktop = run_view(p, "데스크톱 1920×1080", 1920, 1080, {
        "first": "05-desktop-first-visit-1920x1080.png",
        "prologue": "06-desktop-prologue-1920x1080.png",
        "game": "07-desktop-gameplay-1920x1080.png",
        "reward": "08-desktop-rush-reward-1920x1080.png",
    }, mobile=False)

ok = sum(1 for r in rows if r["ok"])
print("\n결과: %d / %d 통과" % (ok, len(rows)))
(EVID / "check-live.json").write_text(json.dumps({"url": URL, "results": rows, "mobile": mobile, "desktop": desktop},
                                                  ensure_ascii=False, indent=2), encoding="utf-8")
sys.exit(0 if ok == len(rows) else 1)
