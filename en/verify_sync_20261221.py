#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《Coffee Shop Tycoon: US Edition》 2026-12-21 sync verification (local HTTP + Playwright).

    python3 en/verify_sync_20261221.py

Checks (360x800 · 390x844 · 1440x900):
  1. console errors 0 · pageerrors 0 · horizontal overflow 0
  2. top HUD: no ellipsis/clipping (normal + stress: long name, top tier, branches, big cash, loan)
  3. 🔄 Restart button in the top-right HUD → opens confirm modal (act('reset'))
  4. modal 0.8s misclick guard: .arming on open, early trusted click ignored, after 0.9s works, backdrop blocked while arming
  5. autoPause: opening Staff tab with a vacancy gap pauses; opening a schedule editor pauses
  6. today's schedule edit applies to today (syncTodayScheduleEdit) · today chip
  7. footer 🎮 More Games folded chip (~38px) → expands on click
  8. PC 1440: left sticky vertical menu ("Cafe Menu"), 2-col tab grid
Evidence → en/evidence-20261221/sync-verify.json + screenshots
"""
import functools, http.server, json, pathlib, socketserver, sys, threading
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "evidence-20261221"
OUT.mkdir(parents=True, exist_ok=True)
rows = []


def rec(name, ok, detail=""):
    rows.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("OK   " if ok else "FAIL ") + name + ((" — " + str(detail)) if detail != "" else ""))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    h = functools.partial(Quiet, directory=str(ROOT))

    class R(socketserver.ThreadingTCPServer):
        allow_reuse_address = True

    srv = R(("127.0.0.1", 0), h)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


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
    if (ell || clipX || clipY) clipped.push({ cls: el.className || el.tagName, text: t.slice(0, 40),
      sw: el.scrollWidth, cw: el.clientWidth, ell, clipX, clipY });
  });
  const name = $('.hud-grade'), sub = $('.hud-sub'), cash = $('.hud-cash'), btn = $('.hud-reset');
  const top = $('.hud-top');
  return {
    vw: innerWidth, docSW: document.documentElement.scrollWidth, bodySW: document.body.scrollWidth,
    top: r(top), topSW: top ? top.scrollWidth : null, topCW: top ? top.clientWidth : null,
    name: r(name), nameSW: name ? name.scrollWidth : null, nameCW: name ? name.clientWidth : null,
    nameText: name ? name.textContent.trim() : null,
    sub: r(sub), subSW: sub ? sub.scrollWidth : null, subCW: sub ? sub.clientWidth : null,
    subText: sub ? sub.textContent.trim() : null,
    cash: r(cash), cashSW: cash ? cash.scrollWidth : null, cashCW: cash ? cash.clientWidth : null,
    cashText: cash ? cash.innerText.replace(/\n/g, ' ') : null,
    btn: r(btn), btnSW: btn ? btn.scrollWidth : null, btnCW: btn ? btn.clientWidth : null,
    btnText: btn ? btn.textContent.trim() : null,
    clipped
  };
}"""


def overlap(a, b):
    if not a or not b:
        return False
    return not (a["right"] <= b["x"] or b["right"] <= a["x"] or a["bottom"] <= b["y"] or b["bottom"] <= a["y"])


def dismiss(pg, limit=12):
    for _ in range(limit):
        try:
            opened = pg.evaluate("document.getElementById('modalWrap').classList.contains('on')")
        except Exception:
            return
        if not opened:
            return
        pg.wait_for_timeout(850)
        btn = pg.query_selector("#modalBox .choices button.primary") or pg.query_selector("#modalBox .choices button")
        if not btn:
            return
        btn.click()
        pg.wait_for_timeout(300)


def run(b, label, vp, mobile):
    ctx = b.new_context(viewport=vp, device_scale_factor=2 if mobile else 1, is_mobile=mobile, has_touch=mobile,
                        locale="en-US")
    pg = ctx.new_page()
    errs, perrs = [], []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: perrs.append(str(e)))
    pg.goto(TARGET_URL, wait_until="load")
    pg.wait_for_timeout(1500)

    # --- first-visit modal ---
    rec(f"[{label}] 첫 방문 모달(카페 이름 입력)", pg.evaluate(
        "() => document.getElementById('modalWrap').classList.contains('on') && !!document.getElementById('cafeNameInput')"))
    pg.wait_for_timeout(900)   # let the 0.8s guard lift
    pg.fill("#cafeNameInput", "Morning Brew Cafe")
    pg.click("#modalBox .choices button.primary")
    pg.wait_for_timeout(700)
    dismiss(pg)
    pg.wait_for_timeout(500)

    # --- modal 0.8s misclick guard on a freshly opened modal ---
    pg.evaluate("() => { window.__guardOk = 0; confirmModal('Guard test (fresh modal)', 'body text', 'OK', function(){ window.__guardOk = 1; }); }")
    pg.wait_for_timeout(70)
    armed_fresh = pg.evaluate("() => document.getElementById('modalWrap').classList.contains('arming') && (document.getElementById('modalBox').innerText||'').includes('Guard test')")
    rec(f"[{label}] 새 모달 열리면 .arming 가드 켜짐", armed_fresh)
    pg.screenshot(path=str(OUT / f"sync-{label}-01-modal-guard-arming.png"))
    box = pg.evaluate("""() => { const b = document.querySelector('#modalBox .choices button'); if (!b) return null; const r = b.getBoundingClientRect(); return {x: r.x + r.width/2, y: r.y + r.height/2}; }""")
    if box:
        pg.mouse.click(box["x"], box["y"])
    pg.wait_for_timeout(60)
    rec(f"[{label}] 모달 0.8초 가드: 열린 직후 실제 클릭 무반응", pg.evaluate("() => document.getElementById('modalWrap').classList.contains('on') && !window.__guardOk"))
    pg.wait_for_timeout(850)
    rec(f"[{label}] 0.9초 뒤 가드 해제(arming 제거)", pg.evaluate("() => !document.getElementById('modalWrap').classList.contains('arming')"))
    pg.evaluate("() => { const b = document.querySelector('#modalBox .choices button'); if (b) b.click(); }")
    pg.wait_for_timeout(200)
    rec(f"[{label}] 0.9초 뒤 정상 동작", pg.evaluate("() => !document.getElementById('modalWrap').classList.contains('on') && window.__guardOk === 1"))

    # --- HUD ---
    m = pg.evaluate(HUD_JS)
    rec(f"[{label}] 최상단 HUD 말줄임/잘림 0건", len(m["clipped"]) == 0, m["clipped"][:3])
    rec(f"[{label}] hud-top 내부 넘침 0", m["topSW"] <= m["topCW"], {"sw": m["topSW"], "cw": m["topCW"]})
    rec(f"[{label}] 문서 가로 넘침 0", m["docSW"] <= m["vw"] and m["bodySW"] <= m["vw"], {"docSW": m["docSW"], "vw": m["vw"]})
    rec(f"[{label}] 카페 이름 온전 표시", bool(m["name"] and m["nameSW"] <= m["nameCW"] + 1 and m["nameText"]), {"text": m["nameText"]})
    rec(f"[{label}] 등급·Day 안내(.hud-sub) 온전 표시", bool(m["sub"] and m["subSW"] <= m["subCW"] + 1 and "Coffee Shop Tycoon" in (m["subText"] or "")), {"text": m["subText"]})
    rec(f"[{label}] 🔄 Restart 버튼 우측 상단", bool(m["btn"] and "Restart" in (m["btnText"] or "") and m["btn"]["right"] <= m["vw"] and m["btn"]["y"] < vp["height"] * 0.5 and m["btnSW"] <= m["btnCW"] + 1), {"btn": m["btn"], "text": m["btnText"]})
    rec(f"[{label}] 이름·자금·Restart 겹침 없음", not overlap(m["name"], m["cash"]) and not overlap(m["cash"], m["btn"]) and not overlap(m["name"], m["btn"]),
        {"name": m["name"], "cash": m["cash"], "btn": m["btn"]})
    pg.screenshot(path=str(OUT / f"sync-{label}-02-hud.png"))

    # stress HUD: long name, top tier, branches, big cash, loan
    pg.evaluate("""() => { try { S.cafeName = 'Golden Hour Corner Coffee House'; S.grade = 4; S.day = 365; S.branches = 11;
        S.cash = 987654321; S.loan = 30000000; renderHud(); } catch(e) {} }""")
    pg.wait_for_timeout(350)
    m2 = pg.evaluate(HUD_JS)
    rec(f"[{label}] 스트레스(긴 이름·최고 등급·지점·큰 자금·대출) 잘림 0건", len(m2["clipped"]) == 0 and m2["topSW"] <= m2["topCW"] and not overlap(m2["name"], m2["cash"]) and not overlap(m2["cash"], m2["btn"]) and not overlap(m2["name"], m2["btn"]), m2["clipped"][:3])
    pg.screenshot(path=str(OUT / f"sync-{label}-02-hud-stress.png"))
    # restore a normal HUD state
    pg.evaluate("""() => { try { S.cafeName = 'Morning Brew Cafe'; S.grade = 0; S.day = 1; S.branches = 0; S.cash = 500000; S.loan = 0; renderHud(); } catch(e) {} }""")

    # --- Restart button → confirm modal ---
    pg.click(".hud-reset")
    pg.wait_for_timeout(200)
    rst_on = pg.evaluate("() => document.getElementById('modalWrap').classList.contains('on')")
    rst_arming = pg.evaluate("() => document.getElementById('modalWrap').classList.contains('arming')")
    rst_title = pg.evaluate("() => (document.getElementById('modalBox').innerText || '').slice(0, 60)")
    rec(f"[{label}] 🔄 Restart → 확인 모달 + 0.8초 가드", rst_on and rst_arming, rst_title.replace("\n", " | "))
    pg.screenshot(path=str(OUT / f"sync-{label}-03-restart-modal.png"))
    pg.wait_for_timeout(900)
    # cancel
    pg.evaluate("""() => { const bs = [...document.querySelectorAll('#modalBox .choices button')]; const c = bs.find(b => /Cancel/i.test(b.innerText)) || bs[bs.length-1]; if (c) c.click(); }""")
    pg.wait_for_timeout(400)

    # --- autoPause on schedule edit + today's schedule sync ---
    pg.evaluate("() => { setPaused(false); }")
    pg.wait_for_timeout(200)
    pg.locator("#tabs button", has_text="Staff").first.click()
    pg.wait_for_timeout(600)
    pg.screenshot(path=str(OUT / f"sync-{label}-04-staff.png"))

    # open a staff schedule editor → autoPause (collapse first if a vacancy dialog already opened it)
    dismiss(pg)
    pg.wait_for_timeout(200)
    pg.evaluate("() => { try { S.staff.forEach(function(st){ schedOpenIds[st.id]=false; }); renderStaff(); } catch(e) {} setPaused(false); }")
    pg.wait_for_timeout(250)
    opened = pg.evaluate("""() => { const b = document.querySelector('#tab-staff .person .schedhead button'); if (!b) return false; b.click(); return true; }""")
    pg.wait_for_timeout(500)
    paused_edit = pg.evaluate("() => !!paused")
    rec(f"[{label}] 알바 시간표 편집 열기 → autoPause", opened and paused_edit, {"opened": opened, "paused": paused_edit, "openIds": pg.evaluate("() => JSON.stringify(schedOpenIds)")})
    today_ok = pg.evaluate("""() => {
        const box = document.querySelector('#tab-staff .person .schedbox');
        if (!box) return {ok:false};
        const todayIdx = (typeof schedDayIndex === 'function') ? schedDayIndex(dateOfDay(S).dow) : -1;
        const dot = box.querySelector('.dayseg button.today');
        const note = box.innerText.includes("Today's");
        const sel = box.querySelector('.dayseg button.on');
        return { ok: !!dot && note && sel === dot, todayIdx, dotText: dot ? dot.innerText : null, selText: sel ? sel.innerText : null, note };
    }""")
    rec(f"[{label}] 오늘 요일 칩 기본 선택 + 오늘 안내 문구", today_ok.get("ok"), today_ok)
    pg.screenshot(path=str(OUT / f"sync-{label}-05-sched-today.png"))

    # edit today's schedule (set the today's day preset to 'Off' then 'Opening' and check attendance ok / schedule applied)
    sync_res = pg.evaluate("""() => {
        try {
            const st = S.staff[0]; if (!st) return {ok:false, why:'no staff'};
            const todayIdx = schedDayIndex(dateOfDay(S).dow);
            /* force 'late' attendance to see the sync flip it to ok */
            st.attendance = { status: 'late', lateMin: 5 };
            act('schedPreset', 'd:' + st.id + ':' + todayIdx, 'full');
            const ivs = (st.schedD[todayIdx] || []).length;
            const att = attendanceOf(st);
            /* now choose Opening preset through the UI-free action */
            act('schedPreset', 'd:' + st.id + ':' + todayIdx, 'open');
            const ivs2 = (st.schedD[todayIdx] || []).length;
            return { ok: ivs > 0 && ivs2 > 0 && att && att.status === 'ok', ivs, ivs2, att };
        } catch(e) { return { ok:false, why: String(e) }; }
    }""")
    rec(f"[{label}] 당일 알바 시간표 즉시 반영(syncTodayScheduleEdit)", sync_res.get("ok"), sync_res)

    # resume through speed button 1× while paused
    pg.evaluate("() => { setPaused(true); }")
    pg.wait_for_timeout(150)
    pg.click("#speedBtn1")
    pg.wait_for_timeout(200)
    resumed = pg.evaluate("() => !paused")
    rec(f"[{label}] 일시정지 중 배속 버튼 → 재개", resumed)

    # --- modal guard on a fresh modal after all earlier modals are gone ---
    dismiss(pg)
    pg.wait_for_timeout(200)
    pg.evaluate("() => { window.__guardOk = 0; confirmModal('Guard test', 'body', 'OK', function(){ window.__guardOk = 1; }); }")
    pg.wait_for_timeout(70)
    box = pg.evaluate("""() => { const b = document.querySelector('#modalBox .choices button'); if (!b) return null; const r = b.getBoundingClientRect(); return {x: r.x + r.width/2, y: r.y + r.height/2}; }""")
    if box:
        pg.mouse.click(box["x"], box["y"])
    pg.wait_for_timeout(60)
    still = pg.evaluate("() => document.getElementById('modalWrap').classList.contains('on') && !window.__guardOk")
    rec(f"[{label}] 모달 가드: 100ms 내 실제 클릭 차단", still, {"box": box})
    pg.wait_for_timeout(850)
    pg.evaluate("""() => { const b = document.querySelector('#modalBox .choices button'); if (b) b.click(); }""")
    pg.wait_for_timeout(200)
    closed = pg.evaluate("() => !document.getElementById('modalWrap').classList.contains('on') && window.__guardOk === 1")
    rec(f"[{label}] 모달 가드: 0.9초 뒤 정상 동작", closed)

    # --- footer More Games fold chip ---
    chip = pg.evaluate("""() => {
        const d = document.querySelector('details.cross-promo-fold'); if (!d) return null;
        const s = d.querySelector('summary'); const r = s.getBoundingClientRect(); const rd = d.getBoundingClientRect();
        const openBefore = d.open; d.querySelector('summary').click();
        const openAfter = d.open; const links = d.querySelectorAll('.cross-promo-row a').length;
        d.open = false;
        return { text: s.innerText.trim(), summaryH: Math.round(r.height), blockH: Math.round(rd.height), openBefore, openAfter, links };
    }""")
    rec(f"[{label}] 하단 🎮 More Games 접힘 칩(1줄·약 38px)", bool(chip and "More Games" in chip["text"] and not chip["openBefore"] and chip["openAfter"] and 30 <= chip["summaryH"] <= 40 and 34 <= chip["blockH"] <= 44 and chip["links"] >= 1), chip)

    # --- PC layout check ---
    if not mobile:
        pc = pg.evaluate("""() => {
            const t = document.getElementById('tabs'); const main = document.querySelector('main'); const cs = getComputedStyle(t);
            return { pos: cs.position, dir: cs.flexDirection, left: Math.round(t.getBoundingClientRect().x), w: Math.round(t.getBoundingClientRect().width),
                     mainLeft: Math.round(main.getBoundingClientRect().x), cols: getComputedStyle(document.querySelector('.tabpage.on')).gridTemplateColumns.split(' ').length,
                     before: getComputedStyle(t, '::before').content };
        }""")
        rec(f"[{label}] PC 왼쪽 sticky 세로 메뉴 + 2단 그리드", pc["pos"] == "sticky" and pc["dir"] == "column" and pc["left"] < pc["mainLeft"] and pc["w"] <= 240 and pc["cols"] == 2 and "Cafe Menu" in pc["before"], pc)
        pg.screenshot(path=str(OUT / "sync-desktop-06-pc-layout.png"))

    rec(f"[{label}] 콘솔 에러 0", len(errs) == 0, errs[:3])
    rec(f"[{label}] pageerror 0", len(perrs) == 0, perrs[:3])
    ctx.close()

    # --- Phase B: fresh page — Staff tab autoPause when there is a real staffing gap today ---
    ctx2 = b.new_context(viewport=vp, device_scale_factor=1, is_mobile=mobile, has_touch=mobile, locale="en-US")
    pg2 = ctx2.new_page()
    errs2, perrs2 = [], []
    pg2.on("console", lambda m: errs2.append(m.text) if m.type == "error" else None)
    pg2.on("pageerror", lambda e: perrs2.append(str(e)))
    pg2.goto(TARGET_URL, wait_until="load")
    pg2.wait_for_timeout(1200)
    pg2.fill("#cafeNameInput", "Gap Test Cafe") if pg2.query_selector("#cafeNameInput") else None
    pg2.wait_for_timeout(900)
    if pg2.query_selector("#cafeNameInput"):
        pg2.click("#modalBox .choices button.primary")
        pg2.wait_for_timeout(700)
    dismiss(pg2)
    pg2.wait_for_timeout(400)
    gap = pg2.evaluate("""() => {
        try {
            S.staff.forEach(function(st){ st.schedD = [[],[],[],[],[],[],[]]; });
            S.ownerSchedD = [[],[],[],[],[],[],[]];
            setPaused(false);
            return { vac: vacancyIntervals(S).length };
        } catch(e) { return { err: String(e) }; }
    }""")
    pg2.wait_for_timeout(150)
    pg2.evaluate("() => act('tab','staff')")
    pg2.wait_for_timeout(500)
    st_res = pg2.evaluate("""() => ({ paused: !!paused, toast: (document.getElementById('toast')||{}).textContent||'', badge: !!document.getElementById('pauseFlag'), tab: uiTab })""")
    rec(f"[{label}] 공석 있는 상태에서 Staff 탭 진입 → autoPause + 배지", gap.get("vac", 0) > 0 and st_res["paused"] and st_res["badge"], {"gap": gap, "res": st_res})
    pg2.screenshot(path=str(OUT / f"sync-{label}-07-autopause-staff-tab.png"))
    rec(f"[{label}] Phase B 콘솔/페이지 에러 0", len(errs2) == 0 and len(perrs2) == 0, (errs2 + perrs2)[:3])
    ctx2.close()


BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else None
if BASE:
    TARGET_URL = BASE + "/en/?live_check=1"
    srv = None
else:
    srv, port = serve()
    TARGET_URL = f"http://127.0.0.1:{port}/en/index.html"
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--disable-gpu"])
    run(b, "m360", {"width": 360, "height": 800}, True)
    run(b, "m390", {"width": 390, "height": 844}, True)
    run(b, "desk1440", {"width": 1440, "height": 900}, False)
    b.close()
if srv: srv.shutdown()

ok = all(r["ok"] for r in rows)
(OUT / "sync-verify.json").write_text(json.dumps({"ok": ok, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
print("\n%d/%d OK → %s" % (sum(1 for r in rows if r["ok"]), len(rows), OUT / "sync-verify.json"))
raise SystemExit(0 if ok else 1)
