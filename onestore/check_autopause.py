#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《카페 사장 키우기》 자동 일시정지 + 당일 시간표 조절 검증 — 라이브 URL을 실제 브라우저로 띄워 확인.

    python3 onestore/check_autopause.py [WEB_URL]

확인:
  A. 공석 예고(vacancyWarn) 팝업 → 자동 일시정지 (paused=true · HUD '일시정지 중' · ▶ 재개 버튼 · 운영 배너)
     · 모달을 닫아도 정지 유지(시계·손님 그대로)
  B. 공석 팝업 '알바 스케줄 조정하러 가기' → 알바 탭 + 공석 직전 근무 알바의 '오늘' 시간표 편집이 바로 열림(일시정지 유지)
  C. 공석 발생(임시 휴업) 팝업 → 자동 일시정지 · '알바 탭 열기' 뒤에도 정지 유지
  D. 오늘 공석 구간이 있을 때 알바 탭 진입 → 자동 일시정지
  E. 시간표 편집을 열면(알바·사장 상주) → 자동 일시정지
  F. ▶ 재개 버튼으로 재개 / 일시정지 중 1×·2×·4× 배속 버튼을 누르면 그 배속으로 재개
  G. 당일(오늘 요일) 시간표 조절 — 기본 선택이 오늘 · 오늘 칩/안내 표시 · 바꾸면 지금 즉시 반영
     · 지난 시간대(이미 지난 근무·급여)는 그대로, 현재/앞으로 남은 시간대에만 적용
     · 출결 보정: 출결 없음/지각 → 출근, 무단 결근 → 유지
결과: onestore/evidence/check-autopause.json · autopause-*.png
"""
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
HERE = pathlib.Path(__file__).resolve().parent
EVID = HERE / "evidence"
EVID.mkdir(exist_ok=True)

URL = sys.argv[1] if len(sys.argv) > 1 else "https://mkkplus1-star.github.io/cafe-owner-game/"

rows = []


def rec(name, ok, detail=""):
    rows.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("OK   " if ok else "FAIL ") + name + ((" — " + str(detail)) if detail != "" else ""))


def dismiss_modals(pg, limit=12):
    for _ in range(limit):
        if not pg.evaluate("document.getElementById('modalWrap').classList.contains('on')"):
            return
        btn = pg.query_selector("#modalBox .choices button")
        if not btn:
            return
        btn.click()
        pg.wait_for_timeout(250)


def start_game(pg, name="검증카페"):
    pg.wait_for_timeout(1800)
    if pg.query_selector("#cafeNameInput"):
        pg.fill("#cafeNameInput", name)
        pg.click("#modalBox .choices button.primary")
        pg.wait_for_timeout(500)
    for _ in range(2):
        if pg.evaluate("document.getElementById('modalWrap').classList.contains('on')"):
            b = pg.query_selector("#modalBox .choices button.primary") or pg.query_selector("#modalBox .choices button")
            if b:
                b.click()
                pg.wait_for_timeout(500)
    dismiss_modals(pg, 8)


HUD_JS = """() => {
  const q = id => document.getElementById(id);
  const flag = q('pauseFlag');
  const btn = q('pauseBtn');
  return {
    paused: !!window.paused,
    flagVisible: !!(flag && flag.offsetParent !== null),
    flagText: flag ? (flag.innerText || '').replace(/\\n/g, ' ').trim() : '',
    btnText: btn ? (btn.innerText || '').replace(/\\n/g, ' ').trim() : '',
    btnAria: btn ? btn.getAttribute('aria-pressed') : null,
    floorBanner: !!(document.querySelector('#tab-home #pauseBanner')),
    hudText: (q('hud') ? q('hud').innerText : '').replace(/\\n/g, ' ').slice(0, 120)
  };
}"""

SNAP_JS = """() => ({day: S.day, clock: S.clockMin, paused: !!window.paused, speed: window.speed,
  served: S.today.served, wages: Math.round(S.today.wages || 0),
  weekWorkMin: S.staff.map(st => +(st.weekWorkMin || 0).toFixed(2)),
  modal: document.getElementById('modalWrap').classList.contains('on'),
  modalTitle: ((document.querySelector('#modalBox h2') || {}).innerText || '').trim()})"""


def wait_modal(pg, contains=None, tries=20, gap=250):
    for _ in range(tries):
        st = pg.evaluate("() => ({on: document.getElementById('modalWrap').classList.contains('on'), txt: (document.getElementById('modalBox') || {}).innerText || ''})")
        if st["on"] and (contains is None or contains in st["txt"]):
            return st["txt"]
        pg.wait_for_timeout(gap)
    return ""


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR",
                        is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs, perrs = [], []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: perrs.append(str(e)))

    pg.goto(URL, wait_until="load")
    pg.evaluate("() => { try { localStorage.clear(); } catch (e) {} }")
    pg.reload(wait_until="load")
    start_game(pg)
    dismiss_modals(pg, 8)

    # ================= A. 공석 예고 → 자동 일시정지 =================
    pg.evaluate("""() => {
      paused = false; modalOpen = false; modalQueue = []; document.getElementById('modalWrap').classList.remove('on');
      S.day = 1; S.openHour = 7; S.closeHour = 22; S.clockMin = 690;  /* 월요일 11:30 — 12:00 공석 30분 전 */
      S._incidentSeen = {}; S.tempClosed = false; S.vacancyWarned = {day: S.day, keys: {}};
      S.staff.forEach(st => { st.schedD = [[{start:420,end:720}],[{start:420,end:720}],[{start:420,end:720}],[{start:420,end:720}],[{start:420,end:720}],[],[ ]]; ensureSched(S, st); st.attendance = {status:'ok', lateMin:0}; });
      S.ownerSchedD = [[],[],[],[],[],[],[]]; ensureOwnerSched(S);
      S.queue = []; S.today = emptyToday(); window.speed = 1; renderAll();
    }""")
    txt = wait_modal(pg, "공석 예고", tries=24, gap=250)
    pg.wait_for_timeout(150)
    hud = pg.evaluate(HUD_JS)
    snap0 = pg.evaluate(SNAP_JS)
    rec("[A] 공석 예고 팝업 표시", "카운터 공석 예고" in txt, txt.replace("\n", " | ")[:80])
    rec("[A] 공석 예고 → 자동 일시정지(paused=true)", hud["paused"] is True and snap0["paused"] is True, snap0["paused"])
    rec("[A] HUD '일시정지 중' 배지 표시", hud["flagVisible"] and "일시정지 중" in hud["flagText"], {"flag": hud["flagText"], "hud": hud["hudText"][:70]})
    rec("[A] 일시정지 버튼이 ▶ 재개로 바뀜(aria-pressed=true)", "재개" in hud["btnText"] and hud["btnAria"] == "true", {"btn": hud["btnText"], "aria": hud["btnAria"]})
    rec("[A] 운영 탭 일시정지 배너 표시", hud["floorBanner"] is True, hud["floorBanner"])
    pg.screenshot(path=str(EVID / "autopause-01-vacancy-warn-paused-390x844.png"))
    # 모달을 닫아도(마지막 선택지: 키오스크에 맡기기) 정지 유지
    pg.evaluate("() => { const bs=[...document.querySelectorAll('#modalBox .choices button')]; bs[bs.length-1].click(); }")
    pg.wait_for_timeout(1400)
    snap1 = pg.evaluate(SNAP_JS)
    rec("[A] 모달을 닫아도 정지 유지(시계·서빙 그대로)", snap1["paused"] and abs(snap1["clock"] - snap0["clock"]) < 0.001 and snap1["served"] == snap0["served"],
        {"before": snap0["clock"], "after": snap1["clock"], "served": [snap0["served"], snap1["served"]]})

    # ================= B. '알바 스케줄 조정하러 가기' → 오늘 시간표 편집 열림 =================
    pg.evaluate("""() => {
      paused = false; modalOpen = false; modalQueue = []; document.getElementById('modalWrap').classList.remove('on');
      S.clockMin = 690; S.vacancyWarned = {day: S.day, keys: {}}; S._incidentSeen = {}; S.tempClosed = false;
      window.speed = 1; renderAll();
    }""")
    txt = wait_modal(pg, "공석 예고", tries=24, gap=250)
    pg.evaluate("() => { const b=document.querySelector('#modalBox .choices button'); b && b.click(); }")
    pg.wait_for_timeout(500)
    bstate = pg.evaluate("""() => {
      const st = S.staff[0], ti = schedDayIndex(dateOfDay(S).dow);
      const box = document.getElementById('schedBox-' + st.id);
      const chips = box ? [...box.querySelectorAll('.dayseg button')] : [];
      const on = chips.find(c => c.classList.contains('on'));
      return {tab: (window.uiTab || document.querySelector('#tabs button.on').innerText), paused: !!window.paused,
        sel: schedDaySel[st.id], todayIdx: ti, opened: schedOpenIds[st.id] === true,
        onChip: on ? on.innerText.trim() : null, onIsToday: !!(on && on.classList.contains('today')),
        todayChipTitle: chips[ti] ? chips[ti].getAttribute('title') : null,
        note: box ? ((box.querySelector('.tiny.amber') || {}).innerText || '') : '',
        hud: (document.getElementById('pauseFlag') || {}).innerText || ''};
    }""")
    rec("[B] 선택지 0 → 알바 탭 이동", bstate["tab"] == "staff", bstate["tab"])
    rec("[B] 공석 직전 알바의 오늘 시간표 편집이 바로 열림", bstate["opened"] and bstate["sel"] == bstate["todayIdx"],
        {"sel": bstate["sel"], "today": bstate["todayIdx"], "opened": bstate["opened"]})
    rec("[B] 선택된 요일 칩 = 오늘(.today) · 오늘 표시", bstate["onIsToday"] and "오늘" in (bstate["todayChipTitle"] or ""), {"chip": bstate["onChip"], "title": bstate["todayChipTitle"]})
    rec("[B] 오늘 시간표 안내 문구 표시", "오늘(" in bstate["note"] and "바로 반영" in bstate["note"], bstate["note"])
    rec("[B] 편집 화면에서도 일시정지 유지", bstate["paused"] is True and "일시정지" in (bstate["hud"] or ""), {"paused": bstate["paused"], "hud": bstate["hud"]})
    pg.screenshot(path=str(EVID / "autopause-02-vacancy-today-editor-390x844.png"))

    # ================= C. 공석 발생(임시 휴업) → 자동 일시정지 =================
    pg.evaluate("""() => {
      paused = false; modalOpen = false; modalQueue = []; document.getElementById('modalWrap').classList.remove('on');
      if (window.uiTab !== 'home') act('tab', 'home');
      S.day = 1; S.clockMin = 719.2; S.openHour = 7; S.closeHour = 22;
      S._incidentSeen = {}; S.tempClosed = false; S.vacancyWarned = {day: S.day, keys: {'720-1320': true}};
      S.staff.forEach(st => { st.schedD = [[{start:420,end:720}],[{start:420,end:720}],[],[],[],[],[]]; ensureSched(S, st); st.attendance = {status:'ok', lateMin:0}; });
      S.ownerSchedD = [[],[],[],[],[],[],[]]; ensureOwnerSched(S);
      S.queue = []; S.today = emptyToday(); window.speed = 1; renderAll();
    }""")
    txt = wait_modal(pg, "임시 휴업", tries=30, gap=250)
    pg.wait_for_timeout(150)
    c0 = pg.evaluate(SNAP_JS)
    rec("[C] 공석 발생(임시 휴업) 팝업 표시", "임시 휴업" in txt, txt.replace("\n", " | ")[:80])
    rec("[C] 공석 발생 → 자동 일시정지", c0["paused"] is True, c0["paused"])
    pg.evaluate("() => { const bs=[...document.querySelectorAll('#modalBox .choices button')]; bs[bs.length-1].click(); }")
    pg.wait_for_timeout(1000)
    c1 = pg.evaluate(SNAP_JS)
    rec("[C] '알바 탭 열기' 후 알바 탭 이동 · 정지 유지", c1["paused"] and abs(c1["clock"] - c0["clock"]) < 0.001 and pg.evaluate("() => window.uiTab") == "staff",
        {"paused": c1["paused"], "before": c0["clock"], "after": c1["clock"], "tab": pg.evaluate("() => window.uiTab")})
    pg.screenshot(path=str(EVID / "autopause-03-vacancy-incident-390x844.png"))

    # ================= D. 공석 구간이 있는 상태에서 알바 탭 진입 → 자동 정지 =================
    d = pg.evaluate("""() => {
      paused = true; /* 틱이 사건을 일으키지 않게 잠시 세워 두고 상태만 만든다 */
      if (window.uiTab !== 'home') act('tab', 'home');
      S.clockMin = 800; S._incidentSeen = {};
      const vac = vacancyIntervals(S).length;
      paused = false;
      act('tab', 'staff');
      return {vac: vac, paused: !!window.paused, tab: window.uiTab,
              flag: (document.getElementById('pauseFlag') || {}).innerText || ''};
    }""")
    rec("[D] 오늘 공석 구간 있음 + 알바 탭 진입 → 자동 일시정지", d["vac"] > 0 and d["paused"] is True and "일시정지" in d["flag"], d)

    # ================= E. 시간표 편집 열기 → 자동 일시정지 =================
    e = pg.evaluate("""() => {
      paused = false;
      act('schedOpen', 'owner');
      const own = {paused: !!window.paused, toast: (document.getElementById('toast') || {}).innerText || ''};
      act('schedOpen', 'owner');  /* 접기 */
      paused = false;
      const st = S.staff[0];
      schedOpenIds[st.id] = false;   /* B에서 열어 둔 편집을 닫힌 상태로 되돌린 뒤 연다 */
      act('schedOpen', st.id);
      const staffOpen = {paused: !!window.paused, toast: (document.getElementById('toast') || {}).innerText || '',
                         flag: (document.getElementById('pauseFlag') || {}).innerText || ''};
      return {own: own, staff: staffOpen};
    }""")
    rec("[E] 사장 상주 편집 열기 → 자동 일시정지", e["own"]["paused"] is True, e["own"])
    rec("[E] 알바 시간표 편집 열기 → 자동 일시정지 + 안내", e["staff"]["paused"] is True and "시간표 편집" in e["staff"]["toast"], e["staff"])

    # ================= F. 재개: ▶ 재개 버튼 / 배속 버튼 =================
    pg.evaluate("""() => {
      /* 안전한 영업 상태(공석 없음)로 만든 뒤 재개 확인 */
      S.clockMin = 500; S._incidentSeen = {}; S.tempClosed = false;
      S.staff.forEach(st => { st.schedD = [[{start:420,end:1320}],[{start:420,end:1320}],[{start:420,end:1320}],[{start:420,end:1320}],[{start:420,end:1320}],[{start:420,end:1320}],[{start:420,end:1320}]]; ensureSched(S, st); st.attendance = {status:'ok', lateMin:0}; });
      S.ownerSchedD = [[{start:420,end:1320}],[{start:420,end:1320}],[{start:420,end:1320}],[{start:420,end:1320}],[{start:420,end:1320}],[{start:420,end:1320}],[{start:420,end:1320}]]; ensureOwnerSched(S);
      if (window.uiTab !== 'home') act('tab', 'home');
      window.speed = 1;
      if (!window.paused) document.getElementById('pauseBtn').click();   /* F 시작 = 일시정지 상태 */
      renderAll();
    }""")
    pg.wait_for_timeout(200)
    f0 = pg.evaluate(SNAP_JS)
    pg.click("#pauseBtn")   # 일시정지 → 재개
    pg.wait_for_timeout(900)
    f1 = pg.evaluate(SNAP_JS)
    hud1 = pg.evaluate(HUD_JS)
    rec("[F] ▶ 재개 버튼 → paused=false · 배지 사라짐", (not f1["paused"]) and (not hud1["flagVisible"]) and "일시정지" in hud1["btnText"], {"paused": f1["paused"], "btn": hud1["btnText"]})
    rec("[F] ▶ 재개 후 시간 진행", f1["clock"] > f0["clock"], {"before": f0["clock"], "after": f1["clock"]})
    pg.click("#pauseBtn")   # 다시 일시정지
    pg.wait_for_timeout(200)
    f2 = pg.evaluate(SNAP_JS)
    pg.click("#speedBtn2")  # 일시정지 중 배속 버튼 → 그 배속으로 재개
    pg.wait_for_timeout(700)
    f3 = pg.evaluate(SNAP_JS)
    rec("[F] 일시정지 중 2× 배속 버튼 → 재개(speed=2)", f2["paused"] and (not f3["paused"]) and f3["speed"] == 2 and f3["clock"] > f2["clock"],
        {"pausedBefore": f2["paused"], "pausedAfter": f3["paused"], "speed": f3["speed"], "clock": [f2["clock"], f3["clock"]]})
    pg.click("#speedBtn1")
    pg.wait_for_timeout(150)

    # ================= G. 당일 시간표 조절(오늘=수요일로 고정) =================
    g0 = pg.evaluate("""() => {
      paused = true;
      /* 오늘이 수요일인 날로 옮긴다(월요일이 아닌 날에도 당일 편집이 되는지 확인) */
      let wed = S.day;
      for (let d = S.day; d <= S.day + 14; d++) if (dateOfDay(S, d).dow === 3) { wed = d; break; }
      S.day = wed; S.clockMin = 12 * 60;   /* 수요일 12:00 */
      S.openHour = 7; S.closeHour = 22; S.today = emptyToday(); S.queue = []; S.vacancyWarned = {day: S.day, keys: {}}; S._incidentSeen = {}; S.tempClosed = false;
      const st = S.staff[0], ti = schedDayIndex(dateOfDay(S).dow);
      S.staff.forEach(x => { x.schedD[ti] = [{start:420,end:1020}]; ensureSched(S, x); x.attendance = {status:'ok', lateMin:0}; x.weekWorkMin = 120; });
      S.ownerSchedD = [[],[],[],[],[],[],[]]; ensureOwnerSched(S);
      delete schedDaySel[st.id]; schedOpenIds[st.id] = false;
      if (window.uiTab !== 'staff') act('tab', 'staff');
      paused = true;  /* act('tab') 의 공석 자동정지와 무관하게 상태 고정 */
      renderAll();
      const before = {day: S.day, dow: dateOfDay(S).dow, ti: ti, sched: JSON.parse(JSON.stringify(st.schedD[ti])),
        intervals: schedIntervalsForDay(S, st, S.day), working: workingStaff(S).length, vac: vacancyIntervals(S),
        weekWorkMin: st.weekWorkMin, wages: Math.round(S.today.wages || 0), clock: S.clockMin};
      act('schedOpen', st.id);   /* 편집 열기 — 기본 선택이 오늘(수)이어야 한다 */
      const box = document.getElementById('schedBox-' + st.id);
      const chips = [...box.querySelectorAll('.dayseg button')];
      const on = chips.find(c => c.classList.contains('on'));
      const after = {sel: schedDaySel[st.id], onChip: on ? on.innerText.trim() : null, onIsToday: !!(on && on.classList.contains('today')),
        todayIdx: ti, note: (box.querySelector('.tiny.amber') || {}).innerText || '',
        presetLabel: (box.querySelector('.presetrow .slab') || {}).innerText || '',
        before: before};
      return after;
    }""")
    rec("[G] 오늘=수요일(월요일 아님) · 편집 기본 선택 = 오늘", g0["before"]["dow"] == 3 and g0["sel"] == g0["todayIdx"] and g0["onIsToday"] and g0["onChip"] == "수",
        {"dow": g0["before"]["dow"], "sel": g0["sel"], "onChip": g0["onChip"]})
    rec("[G] 오늘 안내 문구·라벨에 (오늘) 표시", "오늘(수요일)" in g0["note"] and "(오늘)" in g0["presetLabel"], {"note": g0["note"], "label": g0["presetLabel"]})
    pg.screenshot(path=str(EVID / "autopause-04-today-editor-390x844.png"))

    # G-1) 오늘 프리셋 '마감조' → 지금(12시) 즉시 근무 없음 · 공석 12~17시 발생 · 지난 근무/급여 그대로
    g1 = pg.evaluate("""() => {
      const st = S.staff[0], ti = schedDayIndex(dateOfDay(S).dow);
      const box = document.getElementById('schedBox-' + st.id);
      const rows = box.querySelectorAll('.presetrow'); const last = rows[rows.length - 1];
      [...last.querySelectorAll('button')].find(b => b.innerText.includes('마감조')).click();
      const st2 = S.staff[0];
      return {sched: JSON.parse(JSON.stringify(st2.schedD[ti])), intervals: schedIntervalsForDay(S, st2, S.day),
        working: workingStaff(S).map(x => x.name), vac: vacancyIntervals(S), weekWorkMin: st2.weekWorkMin,
        wages: Math.round(S.today.wages || 0), clock: S.clockMin, paused: !!window.paused,
        toast: (document.getElementById('toast') || {}).innerText || '',
        att: JSON.parse(JSON.stringify(attendanceOf(st2) || null))};
    }""")
    rec("[G-1] 오늘 프리셋 '마감조'(17~22시) → 오늘 시간표 즉시 변경", g1["sched"] == [{"start": 1020, "end": 1320}] and g1["intervals"] == [{"start": 1020, "end": 1320}], g1["sched"])
    rec("[G-1] 12시 현재 근무 없음 · 지금(12시)~17시 공석으로 판정", g1["working"] == [] and any(v["start"] <= 720 and v["end"] == 1020 for v in g1["vac"]), {"working": g1["working"], "vac": g1["vac"]})
    rec("[G-1] 지난 근무시간·누적 급여·시계 그대로", g1["weekWorkMin"] == 120 and g1["wages"] == 0 and g1["clock"] == 720, {"weekWorkMin": g1["weekWorkMin"], "wages": g1["wages"], "clock": g1["clock"]})
    rec("[G-1] 토스트에 '오늘 바로 반영' · 일시정지 유지", "오늘 바로 반영" in g1["toast"] and g1["paused"], {"toast": g1["toast"], "paused": g1["paused"]})

    # G-2) 지난 시간대(이미 지난 오전·현재 12시) 포함해서 '풀타임' → 지금부터 바로 근무
    g2 = pg.evaluate("""() => {
      const st = S.staff[0], ti = schedDayIndex(dateOfDay(S).dow);
      const box = document.getElementById('schedBox-' + st.id);
      const rows = box.querySelectorAll('.presetrow'); const last = rows[rows.length - 1];
      [...last.querySelectorAll('button')].find(b => b.innerText.includes('풀타임')).click();
      const st2 = S.staff[0];
      return {intervals: schedIntervalsForDay(S, st2, S.day), working: workingStaff(S).map(x => x.name),
        vac: vacancyIntervals(S), sched: JSON.parse(JSON.stringify(st2.schedD[ti]))};
    }""")
    rec("[G-2] '풀타임' → 오늘 07~19시(지난 시간 포함) 구간 · 지금(12시) 바로 근무", g2["intervals"] == [{"start": 420, "end": 1140}] and g2["working"] == ["김서연"],
        {"intervals": g2["intervals"], "working": g2["working"]})
    rec("[G-2] 현재 근무 중이면 그 시간 공석 아님(공석은 19시 이후만)", all(v["start"] >= 1140 for v in g2["vac"]), g2["vac"])

    # G-3) 지난 시간 위에서 퇴근 시간을 '지금 이전'으로 당기기 → 그때부터 공석 (오류·음수 없음)
    g3 = pg.evaluate("""() => {
      const st = S.staff[0], ti = schedDayIndex(dateOfDay(S).dow);
      const r = act('schedStep', 'd:' + st.id + ':' + ti, '0:end:-30');  /* 한 번에 30분씩만 줄어든다 */
      let n = 0;
      while (schedIntervalsForDay(S, st, S.day)[0].end > 690 && n < 40) { act('schedStep', 'd:' + st.id + ':' + ti, '0:end:-30'); n++; }
      const st2 = S.staff[0];
      const tl = [...document.querySelectorAll('#tab-staff .tlrow')].map(r => ({cls: r.className, t: r.innerText.replace(/\\n/g, ' ')}));
      return {intervals: schedIntervalsForDay(S, st2, S.day), working: workingStaff(S).map(x => x.name), vac: vacancyIntervals(S),
        clock: S.clockMin, clockText: fmtClock(S.clockMin), steps: n,
        minEnd: Math.min(...schedIntervalsForDay(S, st2, S.day).map(iv => iv.end)),
        pastRows: tl.filter(x => x.cls.includes('past')).length, nowRows: tl.filter(x => x.cls.includes('now')).length,
        neg: document.body.innerText.includes('NaN') || document.body.innerText.includes('-0분')};
    }""")
    rec("[G-3] 퇴근 시각을 지금(12:00) 이전으로 → 지금부터 공석 처리", g3["working"] == [] and g3["vac"] and g3["vac"][0]["start"] <= 720, {"working": g3["working"], "vac": g3["vac"], "end": g3["intervals"]})
    rec("[G-3] 타임라인 지난 시간(.past)·지금 시간(.now) 표시", g3["pastRows"] >= 1 and g3["nowRows"] == 1, {"past": g3["pastRows"], "now": g3["nowRows"]})
    rec("[G-3] NaN·음수 시간 없음 · 시계 그대로(일시정지)", g3["neg"] is False and g3["clock"] == 720 and g3["minEnd"] >= 420, g3)

    # G-4) 출결 보정: 출결 없음(null) → 오늘 편집 시 출근으로 → 지금 근무
    g4 = pg.evaluate("""() => {
      const st = S.staff[0], ti = schedDayIndex(dateOfDay(S).dow);
      st.attendance = null;
      act('schedPreset', 'd:' + st.id + ':' + ti, 'close');   /* 17~22시 */
      act('schedStep', 'd:' + st.id + ':' + ti, '0:start:-30'); /* 16:30 */
      S.clockMin = 1020; /* 17:00 */
      const st2 = S.staff[0];
      return {att: JSON.parse(JSON.stringify(attendanceOf(st2))), working: workingStaff(S).map(x => x.name),
        intervals: schedIntervalsForDay(S, st2, S.day)};
    }""")
    rec("[G-4] 출결 없음 → 오늘 편집 시 출근(정상)으로 보정 · 지금 근무", g4["att"] == {"status": "ok", "lateMin": 0} and g4["working"] == ["김서연"],
        {"att": g4["att"], "working": g4["working"], "ivs": g4["intervals"]})

    # G-5) 지각(late) → 오늘 편집 시 출근(정상)으로 재설정
    g5 = pg.evaluate("""() => {
      const st = S.staff[0], ti = schedDayIndex(dateOfDay(S).dow);
      st.attendance = {status:'late', lateMin:30};
      act('schedStep', 'd:' + st.id + ':' + ti, '0:end:30');
      const st2 = S.staff[0];
      return {att: JSON.parse(JSON.stringify(attendanceOf(st2))), working: workingStaff(S).map(x => x.name)};
    }""")
    rec("[G-5] 지각 상태에서 오늘 편집 → 출근(정상) 재설정 후 근무", g5["att"] == {"status": "ok", "lateMin": 0} and g5["working"] == ["김서연"], g5)

    # G-6) 무단 결근(absent) → 오늘 편집해도 결근 유지(그날 사건) · 안내
    g6 = pg.evaluate("""() => {
      const st = S.staff[0], ti = schedDayIndex(dateOfDay(S).dow);
      st.attendance = {status:'absent', lateMin:0};
      act('schedStep', 'd:' + st.id + ':' + ti, '0:end:30');
      const st2 = S.staff[0];
      return {att: JSON.parse(JSON.stringify(attendanceOf(st2))), working: workingStaff(S).map(x => x.name),
        toast: (document.getElementById('toast') || {}).innerText || ''};
    }""")
    rec("[G-6] 무단 결근은 오늘 편집해도 유지 · 안내 문구", g6["att"]["status"] == "absent" and g6["working"] == [] and "무단 결근" in g6["toast"], g6)

    # G-7) 다른 요일 편집은 오늘에 영향 없음 · 오늘 칩을 누르면 다시 오늘
    g7 = pg.evaluate("""() => {
      const st = S.staff[0], ti = schedDayIndex(dateOfDay(S).dow), other = (ti + 1) % 7;
      const todayBefore = JSON.stringify(st.schedD[ti]);
      const box = document.getElementById('schedBox-' + st.id);
      const chips = [...box.querySelectorAll('.dayseg button')];
      chips[other].click();   /* 내일 요일 칩 */
      const box2 = document.getElementById('schedBox-' + st.id);
      const row = box2.querySelectorAll('.presetrow'); const last = row[row.length - 1];
      [...last.querySelectorAll('button')].find(b => b.innerText.includes('휴무')).click();
      const st2 = S.staff[0];
      const afterBox = document.getElementById('schedBox-' + st.id);
      const otherNote = (afterBox.querySelector('.tiny.amber') || {}).innerText || '';
      const chips2 = [...afterBox.querySelectorAll('.dayseg button')];
      chips2[ti].click();
      const st3 = S.staff[0];
      return {other: other, otherEmpty: st2.schedD[other].length === 0, todaySame: JSON.stringify(st3.schedD[ti]) === todayBefore,
        otherNote: otherNote, selBack: schedDaySel[st3.id] === ti};
    }""")
    rec("[G-7] 다른 요일 편집은 그 요일만 변경 · 오늘 유지", g7["otherEmpty"] and g7["todaySame"], g7)
    rec("[G-7] 다른 요일에는 오늘 안내 없음 · 오늘 칩으로 복귀", g7["otherNote"] == "" and g7["selBack"], g7)

    # G-8) '전체 일괄' → 오늘 포함 전 요일 동일 + 오늘 출결 보정
    g8 = pg.evaluate("""() => {
      const st = S.staff[0], ti = schedDayIndex(dateOfDay(S).dow);
      st.attendance = {status:'late', lateMin:20};
      const box = document.getElementById('schedBox-' + st.id);
      [...box.querySelectorAll('.row button')].find(b => b.innerText.includes('전체 일괄')).click();
      const st2 = S.staff[0];
      const s = st2.schedD.map(x => JSON.stringify(x));
      return {same: new Set(s).size === 1, att: JSON.parse(JSON.stringify(attendanceOf(st2))),
        toast: (document.getElementById('toast') || {}).innerText || ''};
    }""")
    rec("[G-8] '전체 일괄' → 월~일 동일 · 오늘 바로 반영 안내", g8["same"] and "오늘 바로 반영" in g8["toast"], g8)
    rec("[G-8] 전체 일괄 후 오늘 지각 출결 → 출근으로 보정", g8["att"] == {"status": "ok", "lateMin": 0}, g8["att"])

    # G-9) 가로 넘침 0 · 오늘 표시 스크린샷
    lay = pg.evaluate("() => ({overflow: document.documentElement.scrollWidth - window.innerWidth})")
    rec("[G-9] 모바일 390px 가로 넘침 0", lay["overflow"] <= 1, lay["overflow"])
    pg.evaluate("() => { const b=document.getElementById('schedBox-' + S.staff[0].id); if(b) b.scrollIntoView({block:'center'}); }")
    pg.wait_for_timeout(250)
    pg.screenshot(path=str(EVID / "autopause-05-today-edited-390x844.png"))

    rec("콘솔 에러 0건", len(errs) == 0, errs[:3])
    rec("페이지 예외 0건", len(perrs) == 0, perrs[:3])

    ctx.close()
    b.close()

ok = sum(1 for r in rows if r["ok"])
print("\n결과: %d / %d 통과" % (ok, len(rows)))
(EVID / "check-autopause.json").write_text(json.dumps({"url": URL, "results": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
sys.exit(0 if ok == len(rows) else 1)
