#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《Coffee Shop Tycoon: US Edition》 영문판 웹 검증 — 실제 브라우저로 데스크톱·모바일에서 실행.

    python3 en/verify_en.py [URL] [OUT_DIR]

확인:
  ① 첫 화면(영문 title·HUD·광고 자리·이름 입력)
  ② 영업 시작 → 게임 진행(시계·손님·현금)
  ③ 시간 멈추기(Pause) 3초 정지 → 재개
  ④ 2× 배속 전환
  ⑤ 미국 노무 규칙(임금·팁·FLSA 오버타임) · 사장/직원 요일별 시간표(7칸·프리셋)
  ⑥ Manage(경영 현황) · Operations(운영·메뉴·날씨/이벤트) UI
  ⑦ 가로 넘침 0 (1440×900 · 390×844)
  ⑧ 콘솔 에러 0 · pageerror 0
결과: OUT_DIR/verify-en.json + 스크린샷
"""
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
HERE = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "evidence"
OUT.mkdir(parents=True, exist_ok=True)

URL = sys.argv[1] if len(sys.argv) > 1 else "https://mkkplus1-star.github.io/cafe-owner-game/en/"

rows = []


def rec(name, ok, detail=""):
    rows.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    print(("OK   " if ok else "FAIL ") + name + ((" — " + str(detail)) if detail != "" else ""))


def dismiss_modals(pg, limit=14):
    for _ in range(limit):
        try:
            opened = pg.evaluate("document.getElementById('modalWrap').classList.contains('on')")
        except Exception:
            return
        if not opened:
            return
        btn = pg.query_selector("#modalBox .choices button.primary") or pg.query_selector("#modalBox .choices button")
        if not btn:
            btn = pg.query_selector("#modalBox button")
        if not btn:
            return
        try:
            btn.click()
        except Exception:
            return
        pg.wait_for_timeout(300)


def start_game(pg, name="Verify Cafe"):
    pg.wait_for_timeout(2000)
    if pg.query_selector("#cafeNameInput"):
        pg.fill("#cafeNameInput", name)
        btn = pg.query_selector("#modalBox .choices button.primary") or pg.query_selector("#modalBox .choices button")
        if btn:
            btn.click()
            pg.wait_for_timeout(600)
    dismiss_modals(pg, 10)
    pg.wait_for_timeout(500)


def overflow(pg):
    return pg.evaluate(
        "() => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth"
    )


def snap(pg):
    return pg.evaluate(
        """() => ({
            paused: !!window.paused,
            speed: window.speed,
            day: (window.S && S.day) || null,
            clockMin: (window.S && S.clockMin) || null,
            served: (window.S && S.today && S.today.served) || 0,
            revenue: (window.S && S.today && Math.round(S.today.revenue)) || 0,
            cash: (window.S && Math.round(S.cash)) || 0
        })"""
    )


def run_view(pw, label, viewport, mobile):
    console_errors, page_errors = [], []
    b = pw.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    ctx = b.new_context(viewport=viewport, device_scale_factor=1, is_mobile=mobile, has_touch=mobile)
    pg = ctx.new_page()
    pg.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: page_errors.append(str(e)))

    tag = "%s-%dx%d" % (label, viewport["width"], viewport["height"])
    resp = pg.goto(URL, wait_until="load", timeout=45000)
    pg.wait_for_timeout(2600)

    # ① 첫 화면
    rec("[%s] HTTP 200" % label, resp is not None and resp.status == 200, resp.status if resp else "no response")
    title = pg.title()
    rec("[%s] 영문 title" % label, "Coffee Shop Tycoon" in title and "US Edition" in title, title)
    rec("[%s] HUD 표시" % label, pg.query_selector("#hud") is not None and bool(pg.inner_text("#hud").strip()),
        pg.inner_text("#hud")[:60].replace("\n", " | "))
    ad = pg.query_selector("#ad-top")
    rec("[%s] 애드센스 대기 슬롯" % label, ad is not None and "AD" in pg.inner_text("#ad-top"),
        (pg.inner_text("#ad-top") or "")[:45].replace("\n", " "))
    rec("[%s] 첫 방문 이름 입력" % label, pg.query_selector("#cafeNameInput") is not None)
    pg.screenshot(path=str(OUT / ("01-%s-first-visit.png" % tag)))
    o = overflow(pg)
    rec("[%s] 첫 화면 가로 넘침 0" % label, o <= 1, "overflow=%dpx" % o)

    # ② 영업 시작
    start_game(pg)
    pg.wait_for_timeout(1800)
    pg.screenshot(path=str(OUT / ("02-%s-gameplay.png" % tag)))
    s0 = snap(pg)
    rec("[%s] 영업 시작(시계 진행)" % label, s0["clockMin"] is not None and s0["cash"] > 0,
        "day=%s clock=%s cash=$%s" % (s0["day"], s0["clockMin"], s0["cash"]))
    rec("[%s] 게임 화면 가로 넘침 0" % label, overflow(pg) <= 1, "overflow=%dpx" % overflow(pg))

    # ③ 시간 멈추기
    dismiss_modals(pg)
    rec("[%s] Pause 버튼" % label, pg.query_selector("#pauseBtn") is not None)
    pg.click("#pauseBtn", timeout=6000)
    pg.wait_for_timeout(600)
    a = snap(pg)
    pg.wait_for_timeout(3200)
    c = snap(pg)
    rec("[%s] 시간 멈추기 3초 정지" % label,
        c["paused"] and a["clockMin"] == c["clockMin"] and a["served"] == c["served"] and a["revenue"] == c["revenue"],
        "clock %s→%s served %s→%s" % (a["clockMin"], c["clockMin"], a["served"], c["served"]))
    pg.screenshot(path=str(OUT / ("03-%s-paused.png" % tag)))
    pg.click("#pauseBtn", timeout=6000)
    pg.wait_for_timeout(2200)
    d = snap(pg)
    rec("[%s] 재개 후 다시 진행" % label, (not d["paused"]) and d["clockMin"] >= c["clockMin"],
        "clock %s→%s" % (c["clockMin"], d["clockMin"]))

    # ④ 2× 배속
    rec("[%s] 2× 배속 버튼" % label, pg.query_selector("#speedBtn2") is not None)
    pg.click("#speedBtn2", timeout=6000)
    pg.wait_for_timeout(400)
    e = snap(pg)
    rec("[%s] 2× 배속 적용" % label, e["speed"] == 2 and pg.query_selector("#speedBanner") is not None,
        "speed=%s" % e["speed"])
    pg.screenshot(path=str(OUT / ("04-%s-speed2.png" % tag)))
    pg.click("#speedBtn1", timeout=6000)
    pg.wait_for_timeout(300)
    rec("[%s] 1× 복귀" % label, snap(pg)["speed"] == 1)

    # ⑤ Staff 탭 — 미국 노무 · 요일별 시간표
    dismiss_modals(pg)
    tabs = pg.query_selector_all("#tabs button")
    rec("[%s] 탭 7종(영문)" % label, len(tabs) == 7, [t.inner_text().strip() for t in tabs])
    pg.locator("#tabs button", has_text="Staff").first.click(timeout=6000)
    pg.wait_for_timeout(800)
    body = pg.inner_text("#tab-staff")
    rec("[%s] 미국 노무 규칙(임금·팁·오버타임)" % label,
        "$15" in body and "tip" in body.lower() and "1.5x past 40" in body)

    # 사장(Owner on the Floor) 요일별 시간표
    o_open = pg.evaluate(
        """() => { const b = Array.from(document.querySelectorAll('#tab-staff #ownerSchedBox button')).find(x => /Edit your shifts|Edit coverage|Collapse/.test(x.innerText)); if (!b) return false; b.click(); return true; }"""
    )
    pg.wait_for_timeout(600)
    odays = pg.query_selector_all("#tab-staff #ownerSchedBox .dayseg button")
    rec("[%s] 사장 요일별 시간표 7칸" % label, o_open and len(odays) == 7, "days=%d" % len(odays))
    if len(odays) == 7:
        o_before = pg.evaluate("() => JSON.stringify((window.S.ownerSchedD||{})[5])")
        pg.evaluate("() => document.querySelectorAll('#tab-staff #ownerSchedBox .dayseg button')[5].click()")
        pg.wait_for_timeout(400)
        ok = pg.evaluate(
            """() => {
                const b = Array.from(document.querySelectorAll('#tab-staff #ownerSchedBox .presetrow button')).find(x => x.innerText.trim() === 'Full-time');
                if (!b) return false; b.click(); return true;
            }"""
        )
        pg.wait_for_timeout(500)
        o_after = pg.evaluate("() => JSON.stringify((window.S.ownerSchedD||{})[5])")
        rec("[%s] 사장 시간표 요일 적용(Sat Full-time)" % label, ok and o_before != o_after,
            "%s → %s" % (o_before, o_after))
    pg.screenshot(path=str(OUT / ("05-%s-owner-hours.png" % tag)))

    # 직원 개인 시간표 카드 (Sun=Off)
    opened = pg.evaluate(
        """() => { const b = document.querySelector('#tab-staff .person .schedhead button'); if (!b) return false; b.click(); return true; }"""
    )
    pg.wait_for_timeout(600)
    days = pg.query_selector_all("#tab-staff .person .dayseg button")
    rec("[%s] 직원 요일별 시간표 7칸" % label, opened and len(days) == 7, "days=%d" % len(days))
    if len(days) == 7:
        prev = pg.evaluate("() => JSON.stringify((window.S.staff[0].schedD||{})[6])")
        pg.evaluate("() => document.querySelectorAll('#tab-staff .person .dayseg button')[6].click()")
        pg.wait_for_timeout(400)
        preset_ok = pg.evaluate(
            """() => {
                const box = document.querySelector('#tab-staff .person');
                const b = box ? Array.from(box.querySelectorAll('.presetrow button')).find(x => x.innerText.trim() === 'Off') : null;
                if (!b) return false; b.click(); return true;
            }"""
        )
        pg.wait_for_timeout(500)
        after = pg.evaluate("() => JSON.stringify((window.S.staff[0].schedD||{})[6])")
        rec("[%s] 직원 시간표 Sun=Off 적용" % label, preset_ok and prev != after, "%s → %s" % (prev, after))
    pg.screenshot(path=str(OUT / ("06-%s-staff-schedule.png" % tag)))

    # ⑥ Manage · Operations
    pg.locator("#tabs button", has_text="Manage").first.click(timeout=6000)
    pg.wait_for_timeout(800)
    mtxt = pg.inner_text("#tab-manage")
    rec("[%s] Manage 탭 렌더" % label, len(mtxt) > 60, mtxt.split("\n")[0][:50])
    pg.screenshot(path=str(OUT / ("07-%s-manage.png" % tag)))

    pg.locator("#tabs button", has_text="Operations").first.click(timeout=6000)
    pg.wait_for_timeout(700)
    htxt = pg.inner_text("#tab-home")
    rec("[%s] 운영·메뉴·이벤트 UI" % label, "Menu" in htxt and len(htxt) > 200,
        htxt.split("\n")[0][:50])
    pg.screenshot(path=str(OUT / ("08-%s-operations.png" % tag)))

    # ⑦⑧
    rec("[%s] 전체 가로 넘침 0" % label, overflow(pg) <= 1, "overflow=%dpx" % overflow(pg))
    rec("[%s] 콘솔 에러 0" % label, len(console_errors) == 0, console_errors[:4])
    rec("[%s] pageerror 0" % label, len(page_errors) == 0, page_errors[:4])

    ctx.close()
    b.close()


def main() -> int:
    with sync_playwright() as pw:
        run_view(pw, "desktop", {"width": 1440, "height": 900}, False)
        run_view(pw, "mobile", {"width": 390, "height": 844}, True)
    ok = all(r["ok"] for r in rows)
    (OUT / "verify-en.json").write_text(
        json.dumps({"url": URL, "ok": ok, "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("\n%d/%d OK → %s" % (sum(1 for r in rows if r["ok"]), len(rows), OUT / "verify-en.json"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
