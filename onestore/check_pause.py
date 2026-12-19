#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《카페 사장 키우기》 일시정지(시간 멈추기) 검증 — 라이브 URL을 실제 브라우저로 띄워 확인.

    python3 onestore/check_pause.py [WEB_URL] [ONESTORE_URL]

확인:
  ① ⏸ 일시정지 클릭 후 3초 이상 지나도 clockMin·손님·서빙·피로/스트레스가 그대로 (시뮬레이션 정지)
  ② 일시정지 중 관리 조작 정상 — 알바 스케줄 스테퍼(출근 +30분) · 영업시간 스테퍼(오픈 +30분)
     · 조작해도 clockMin 은 그대로, paused 유지
  ③ ▶ 재개 클릭 후 멈춘 clockMin 에서 이어서 진행 (시계 증가·손님 재개)
  ④ 모바일 390×844 · 데스크톱 1920×1080 상단 헤더에서 버튼 겹침·잘림·가로 넘침 0
     (일시정지 중 = 배지 칩이 추가된 상태에서도 확인)
결과: onestore/evidence/check-pause.json · pause-mobile-390x844.png · pause-desktop-1920x1080.png
      · pause-onestore-390x844.png
"""
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
HERE = pathlib.Path(__file__).resolve().parent
EVID = HERE / "evidence"
EVID.mkdir(exist_ok=True)

WEB_URL = sys.argv[1] if len(sys.argv) > 1 else "https://mkkplus1-star.github.io/cafe-owner-game/"
ONE_URL = sys.argv[2] if len(sys.argv) > 2 else "https://mkkplus1-star.github.io/cafe-owner-game/onestore/"

rows = []


def rec(name, ok, detail=""):
    rows.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("OK   " if ok else "FAIL ") + name + ((" — " + str(detail)) if detail != "" else ""))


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


def start_game(pg, name="검증카페"):
    """첫 방문 이름 정하기 → 프롤로그 → 영업 시작까지 진행하고 모달을 모두 닫는다."""
    pg.wait_for_timeout(2200)
    if pg.query_selector("#cafeNameInput"):
        pg.fill("#cafeNameInput", name)
        pg.click("#modalBox .choices button.primary")
        pg.wait_for_timeout(500)
    for _ in range(4):
        if not pg.evaluate("document.getElementById('modalWrap').classList.contains('on')"):
            break
        pg.click("#modalBox .choices button.primary")
        pg.wait_for_timeout(500)
    dismiss_modals(pg, 8)
    pg.wait_for_timeout(400)


SNAP_JS = """() => ({
  paused: !!window.paused,
  day: S.day,
  clockMin: S.clockMin,
  served: S.today.served,
  left: S.today.left,
  revenue: Math.round(S.today.revenue),
  queue: S.queue.length,
  arrivals: S.arrivalAcc,
  fatigue: S.staff.map(s => +(s.fatigue || 0).toFixed(4)),
  stress: S.staff.map(s => +(s.stress || 0).toFixed(4)),
  modalOn: document.getElementById('modalWrap').classList.contains('on')
})"""

HUD_PAUSE_JS = """() => {
  const btn = document.getElementById('pauseBtn');
  const flag = document.getElementById('pauseFlag');
  const hud = document.getElementById('hud');
  return {
    btn: !!btn,
    label: btn ? (btn.innerText || '').trim() : '',
    ariaPressed: btn ? btn.getAttribute('aria-pressed') : '',
    flag: flag ? (flag.innerText || '').trim() : '',
    flagVisible: !!flag && flag.getBoundingClientRect().width > 0,
    hudText: (hud.innerText || '').replace(/\\n/g, ' ').slice(0, 260),
    hudPausedClass: hud.classList.contains('paused'),
    clockbarPaused: !!document.querySelector('.clockbar.paused'),
    floorBanner: !!Array.from(document.querySelectorAll('#tab-home .banner')).find(b => (b.innerText || '').includes('일시정지 중'))
  };
}"""

LAYOUT_JS = """() => {
  const btn = document.getElementById('pauseBtn');
  const hud = document.getElementById('hud');
  if (!btn || !hud) return { missing: true };
  const r = btn.getBoundingClientRect();
  const h = hud.getBoundingClientRect();
  const vw = window.innerWidth, vh = window.innerHeight;
  // 헤더 안 상태 칩끼리 겹침
  const row = btn.closest('.hud-row');
  const kids = row ? Array.from(row.children).map(e => ({ t: (e.innerText || '').trim().slice(0, 14), r: e.getBoundingClientRect() })) : [];
  let overlaps = [];
  for (let i = 0; i < kids.length; i++) {
    for (let j = i + 1; j < kids.length; j++) {
      const a = kids[i].r, b = kids[j].r;
      const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (ox > 0.5 && oy > 0.5) overlaps.push(kids[i].t + ' ↔ ' + kids[j].t + ' (' + ox.toFixed(1) + 'x' + oy.toFixed(1) + ')');
    }
  }
  // 누를 때 실제로 버튼이 잡히는지(다른 요소가 덮고 있지 않은지)
  const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
  const hit = document.elementFromPoint(cx, cy);
  return {
    missing: false,
    overflowX: document.documentElement.scrollWidth - vw,
    overflowY: document.documentElement.scrollHeight - vh,
    rect: { left: +r.left.toFixed(1), top: +r.top.toFixed(1), right: +r.right.toFixed(1), bottom: +r.bottom.toFixed(1), w: +r.width.toFixed(1), h: +r.height.toFixed(1) },
    hud: { left: +h.left.toFixed(1), top: +h.top.toFixed(1), right: +h.right.toFixed(1), bottom: +h.bottom.toFixed(1) },
    insideHud: r.top >= h.top - 0.5 && r.bottom <= h.bottom + 0.5 && r.left >= h.left - 0.5 && r.right <= h.right + 0.5,
    insideViewport: r.left >= -0.5 && r.right <= vw + 0.5 && r.top >= -0.5 && r.bottom <= vh + 0.5,
    textClipped: btn.scrollWidth > btn.clientWidth + 1 || btn.scrollHeight > btn.clientHeight + 1,
    hitIsButton: !!hit && (hit === btn || btn.contains(hit)),
    hitTag: hit ? (hit.tagName + (hit.id ? '#' + hit.id : '')) : '',
    overlaps: overlaps,
    chips: kids.map(k => k.t)
  };
}"""


def overlap_ok(lay, label, rows_out):
    ok = (not lay.get("missing")) and lay["overflowX"] <= 1 and lay["insideHud"] and lay["insideViewport"] \
        and not lay["textClipped"] and lay["hitIsButton"] and len(lay["overlaps"]) == 0 and lay["rect"]["h"] >= 26
    rec(f"[{label}] 상단 헤더 레이아웃 — 겹침·잘림·가로 넘침 0", ok,
        {"overflowX": lay.get("overflowX"), "rect": lay.get("rect"), "hud": lay.get("hud"),
         "overlaps": lay.get("overlaps"), "textClipped": lay.get("textClipped"),
         "hit": lay.get("hitTag"), "insideHud": lay.get("insideHud")})
    rows_out.append({"label": label, "layout": lay})
    return ok


def run_view(p, label, url, width, height, shot, extra_shot=None, reload_check=False):
    print("\n==== %s (%dx%d) %s" % (label, width, height, url))
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
    ctx = b.new_context(viewport={"width": width, "height": height}, device_scale_factor=2, locale="ko-KR",
                        is_mobile=(width < 500), has_touch=(width < 500))
    pg = ctx.new_page()
    errs, perrs = [], []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: perrs.append(str(e)))
    pg.goto(url, wait_until="load")
    start_game(pg)

    out = {"label": label, "url": url, "views": []}

    # ---- 0) 일시정지 전 기준선 ----
    base = pg.evaluate(SNAP_JS)
    rec(f"[{label}] 시작 상태 — 일시정지 아님 · clockMin {base['clockMin']}", not base["paused"], base)

    # ---- ① 일시정지 → 3초 경과 ----
    pg.click("#pauseBtn")
    pg.wait_for_timeout(350)
    st = pg.evaluate(SNAP_JS)
    hud1 = pg.evaluate(HUD_PAUSE_JS)
    rec(f"[{label}] ⏸ 클릭 → paused=true", st["paused"], st["paused"])
    rec(f"[{label}] 버튼이 ▶ 재개로 바뀜 · aria-pressed=true", "재개" in hud1["label"] and hud1["ariaPressed"] == "true",
        {"label": hud1["label"], "ariaPressed": hud1["ariaPressed"]})
    rec(f"[{label}] 상단 시계 옆 '일시정지 중' 표시", hud1["flagVisible"] and "일시정지 중" in hud1["flag"]
        and "일시정지 중" in hud1["hudText"], {"flag": hud1["flag"], "hud": hud1["hudText"][:80]})
    rec(f"[{label}] 운영 탭 배너 · 시계바 정지 표시", hud1["floorBanner"] and hud1["clockbarPaused"] and hud1["hudPausedClass"],
        {"banner": hud1["floorBanner"], "clockbar": hud1["clockbarPaused"], "hudClass": hud1["hudPausedClass"]})

    paused_at = st["clockMin"]
    pg.wait_for_timeout(3300)          # 3.3s = 정상 진행이면 게임 20분 상당
    st3 = pg.evaluate(SNAP_JS)
    d_clock = st3["clockMin"] - paused_at
    rec(f"[{label}] ① 3.3초 경과 — clockMin 진행 0분", abs(d_clock) < 1e-9, {"before": paused_at, "after": st3["clockMin"], "delta": d_clock})
    same_sim = (st3["served"] == st["served"] and st3["queue"] == st["queue"] and st3["left"] == st["left"]
                and st3["revenue"] == st["revenue"] and st3["day"] == st["day"]
                and st3["fatigue"] == st["fatigue"] and st3["stress"] == st["stress"])
    rec(f"[{label}] ① 손님·서빙·이탈·매출·피로·스트레스 변동 0", same_sim,
        {"served": [st["served"], st3["served"]], "queue": [st["queue"], st3["queue"]],
         "left": [st["left"], st3["left"]], "revenue": [st["revenue"], st3["revenue"]],
         "fatigue": [st["fatigue"], st3["fatigue"]], "stress": [st["stress"], st3["stress"]]})

    lay_paused = pg.evaluate(LAYOUT_JS)
    out["views"].append({"state": "paused", "layout": lay_paused})
    overlap_ok(lay_paused, label + " · 일시정지 중", [])
    if shot:
        pg.screenshot(path=str(EVID / shot))
        print("   screenshot:", shot)

    # ---- ② 일시정지 중 관리 조작 ----
    hours = pg.evaluate("""() => {
      const card = document.getElementById('hoursCard');
      if (!card) return { ok: false, why: 'hoursCard 없음' };
      const btn = Array.from(card.querySelectorAll('button')).find(b => (b.getAttribute('aria-label') || '') === '오픈 30분 늦추기');
      if (!btn) return { ok: false, why: '오픈 스테퍼 없음' };
      const before = hoursOfType(S, 'wd').open;
      btn.click();
      return { ok: true, before: before, after: hoursOfType(S, 'wd').open, label: (card.innerText || '').match(/\\d\\d:\\d\\d/g) };
    }""")
    pg.wait_for_timeout(350)
    after_hours = pg.evaluate(SNAP_JS)
    rec(f"[{label}] ② 영업시간(오픈 +30분) 조작 동작", hours.get("ok") and hours.get("after") != hours.get("before"),
        {"before": hours.get("before"), "after": hours.get("after")})
    rec(f"[{label}] ② 조작 중에도 시간 정지 유지", after_hours["paused"] and abs(after_hours["clockMin"] - paused_at) < 1e-9,
        {"paused": after_hours["paused"], "clockMin": after_hours["clockMin"]})

    sched = pg.evaluate("""() => {
      const tab = Array.from(document.querySelectorAll('#tabs button')).find(b => (b.innerText || '').includes('알바'));
      if (!tab) return { ok: false, why: '알바 탭 없음' };
      tab.click();
      return { ok: true };
    }""")
    pg.wait_for_timeout(500)
    # 알바 시간표는 [시간표 편집]을 눌러야 요일별 편집 폼이 펼쳐진다
    pg.evaluate("() => { const b=document.querySelector('#tab-staff .person .schedhead button'); if(b) b.click(); }")
    pg.wait_for_timeout(400)
    sched2 = pg.evaluate("""() => {
      const snap = () => JSON.stringify({ staff: S.staff.map(s => ({ id: s.id, d: s.schedD })), owner: S.ownerSched });
      const staffBox = document.querySelector('#tab-staff .person .schedbox') || document.querySelector('#tab-staff .schedbox');
      const btn = Array.from(staffBox.querySelectorAll('button')).find(b => (b.getAttribute('aria-label') || '') === '출근 30분 늦추기');
      if (!btn) return { ok: false, why: '출근 스테퍼 없음', staffHtml: (document.getElementById('tab-staff').innerText || '').slice(0, 80) };
      const before = snap();
      btn.click();
      const after = snap();
      return { ok: true, before: before, after: after, changed: before !== after,
               target: (btn.getAttribute('onclick') || '').slice(0, 60),
               text: (btn.closest('.schedrow') ? (btn.closest('.schedrow').innerText || '').replace(/\\n/g, ' ') : '') };
    }""")
    pg.wait_for_timeout(400)
    after_sched = pg.evaluate(SNAP_JS)
    rec(f"[{label}] ② 알바 스케줄(출근 +30분) 조작 동작", bool(sched2.get("ok")) and bool(sched2.get("changed")),
        {"before": sched2.get("before"), "after": sched2.get("after"), "why": sched2.get("why"),
         "target": sched2.get("target"), "row": sched2.get("text")})
    rec(f"[{label}] ② 스케줄 조작 중에도 시간 정지 유지", after_sched["paused"] and abs(after_sched["clockMin"] - paused_at) < 1e-9,
        {"paused": after_sched["paused"], "clockMin": after_sched["clockMin"]})
    # 스케줄을 건드리면 게임이 '카운터 공석' 안내 모달을 띄운다(정상 동작) — 닫고 계속한다.
    if after_sched.get("modalOn"):
        dismiss_modals(pg, 8)
        print("   (스케줄 변경 → 공석 안내 모달 뜨고 닫음)")
    # 운영 탭으로 복귀
    pg.evaluate("""() => {
      const tab = Array.from(document.querySelectorAll('#tabs button')).find(b => (b.innerText || '').includes('운영'));
      if (tab) tab.click();
    }""")
    pg.wait_for_timeout(400)
    out["hours"] = hours
    out["sched"] = sched2

    # ---- ③ 재개 ----
    dismiss_modals(pg, 10)          # 스케줄 변경으로 뜬 게임 안내 모달 정리(정상 동작)
    pre_resume = pg.evaluate(SNAP_JS)["clockMin"]
    # 클릭과 같은 순간에 시계를 읽어, 재개 후 흐른 시간이 섞이지 않게 한다.
    st_click = pg.evaluate("""() => {
      document.getElementById('pauseBtn').click();
      return { paused: !!window.paused, clockMin: S.clockMin, served: S.today.served,
               fatigue: S.staff.map(s => +(s.fatigue || 0).toFixed(4)),
               stress: S.staff.map(s => +(s.stress || 0).toFixed(4)) };
    }""")
    st_r = st_click
    # 2026-12-20: 공석 자동 일시정지 — 재개 직후 공석 예고/임시 휴업 팝업이 뜨면 닫고 ▶ 재개를 다시 눌러 진행 상태로 만든다.
    for _ in range(5):
        pg.wait_for_timeout(250)
        openm = pg.evaluate("() => document.getElementById('modalWrap').classList.contains('on')")
        paused_now = pg.evaluate("() => !!window.paused")
        if not openm and not paused_now:
            break
        if openm:
            dismiss_modals(pg, 3)
            pg.wait_for_timeout(200)
        if pg.evaluate("() => !!window.paused"):
            st_r = pg.evaluate("""() => {
              document.getElementById('pauseBtn').click();
              return { paused: !!window.paused, clockMin: S.clockMin, served: S.today.served,
                       fatigue: S.staff.map(s => +(s.fatigue || 0).toFixed(4)),
                       stress: S.staff.map(s => +(s.stress || 0).toFixed(4)) };
            }""")
    pg.wait_for_timeout(250)
    hud_r = pg.evaluate(HUD_PAUSE_JS)
    rec(f"[{label}] ▶ 재개 클릭 → paused=false · 배지 사라짐", (not st_click["paused"]) and (not st_r["paused"]) and (not hud_r["flagVisible"]) and "일시정지" in hud_r["label"],
        {"clicked": st_click["paused"], "paused": st_r["paused"], "flag": hud_r["flag"], "label": hud_r["label"]})
    rec(f"[{label}] ③ 재개 직후 시계 = 멈춘 시점 그대로", abs(st_click["clockMin"] - pre_resume) < 1.0,
        {"pausedAt": pre_resume, "resumedAt": st_click["clockMin"]})
    # 진행 확인 — 도중에 뜨는 안내 모달·자동 일시정지는 닫고 다시 재개하며 3초 이상 관찰한다.
    st_a = st_r
    for _ in range(14):
        pg.wait_for_timeout(450)
        dismiss_modals(pg, 3)
        if pg.evaluate("() => !!window.paused"):
            pg.evaluate("() => document.getElementById('pauseBtn').click()")
            pg.wait_for_timeout(150)
        st_a = pg.evaluate(SNAP_JS)
        if st_a["clockMin"] - pre_resume >= 10:
            break
    ahead = st_a["clockMin"] - pre_resume
    rec(f"[{label}] ③ 재개 후 시계 정상 진행 (≥10분)", ahead >= 10, {"from": pre_resume, "to": st_a["clockMin"], "delta": ahead})
    rec(f"[{label}] ③ 시뮬레이션 재개 (시계·손님·피로 중 변동)",
        (st_a["clockMin"] > st_r["clockMin"]) and (st_a["served"] >= st_r["served"])
        and (st_a["served"] != st_r["served"] or st_a["fatigue"] != st_r["fatigue"] or st_a["stress"] != st_r["stress"]),
        {"served": [st_r["served"], st_a["served"]], "fatigue": [st_r["fatigue"], st_a["fatigue"]],
         "stress": [st_r["stress"], st_a["stress"]]})

    lay_run = pg.evaluate(LAYOUT_JS)
    out["views"].append({"state": "running", "layout": lay_run})
    overlap_ok(lay_run, label + " · 진행 중", [])

    if extra_shot:
        pg.screenshot(path=str(EVID / extra_shot))

    # ---- ⑤ 일시정지 상태에서 새로고침(재방문·오프라인 복귀) — 멈춤 상태를 저장하지 않는다 ----
    if reload_check:
        pg.evaluate("() => { window.paused = true; }")
        pg.evaluate("saveNow()")
        pg.wait_for_timeout(200)
        pg.reload(wait_until="load")
        pg.wait_for_timeout(2000)
        rl = pg.evaluate("""() => ({ paused: !!window.paused, clockMin: S ? S.clockMin : null,
            label: (document.getElementById('pauseBtn') || {}).innerText || '',
            modal: (document.getElementById('modalWrap').classList.contains('on') ? (document.getElementById('modalBox').innerText || '').slice(0, 40) : '') })""")
        rec(f"[{label}] ⑤ 새로고침해도 일시정지 상태는 저장되지 않음(재개로 시작)", rl["paused"] is False and "일시정지" in rl["label"], rl)
        pg.wait_for_timeout(2000)
        rl2 = pg.evaluate("() => ({ paused: !!window.paused, clockMin: S ? S.clockMin : null })")
        rec(f"[{label}] ⑤ 재방문 후 시간 정상 진행 · 콘솔 에러 0", (rl2["clockMin"] or 0) > (rl["clockMin"] or 0) and len(errs) == 0,
            {"from": rl["clockMin"], "to": rl2["clockMin"], "errs": errs[:2]})
        # 일시정지 화면을 한 장 더 (모바일 증빙: 멈춘 상태)
    rec(f"[{label}] 콘솔 에러 0", len(errs) == 0, errs[:3])
    rec(f"[{label}] 페이지 예외 0", len(perrs) == 0, perrs[:3])

    out["errs"], out["perrs"] = errs, perrs
    out["snapshots"] = {"base": base, "paused": st, "after3s": st3, "resumed": st_r, "afterResume3s": st_a}
    ctx.close()
    b.close()
    return out


def run_pause_shot(p, label, url, shot):
    """일시정지 상태 모바일 스크린샷만 따로 (390×844)."""
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR",
                        is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.goto(url, wait_until="load")
    start_game(pg)
    pg.click("#pauseBtn")
    pg.wait_for_timeout(700)
    pg.screenshot(path=str(EVID / shot))
    ok = pg.evaluate("!!window.paused && !!document.getElementById('pauseFlag')")
    print("   screenshot:", shot, "paused:", ok)
    ctx.close()
    b.close()
    return ok


with sync_playwright() as p:
    web_m = run_view(p, "웹 · 모바일 390×844", WEB_URL, 390, 844, "pause-mobile-390x844.png", reload_check=True)
    web_d = run_view(p, "웹 · 데스크톱 1920×1080", WEB_URL, 1920, 1080, None, extra_shot="pause-desktop-1920x1080.png")
    one_m = run_view(p, "원스토어 · 모바일 390×844", ONE_URL, 390, 844, "pause-onestore-390x844.png")

ok = sum(1 for r in rows if r["ok"])
print("\n결과: %d / %d 통과" % (ok, len(rows)))
(EVID / "check-pause.json").write_text(
    json.dumps({"web": WEB_URL, "onestore": ONE_URL, "results": rows,
                "views": {"web_mobile": web_m, "web_desktop": web_d, "onestore_mobile": one_m}},
               ensure_ascii=False, indent=2), encoding="utf-8")
sys.exit(0 if ok == len(rows) else 1)
