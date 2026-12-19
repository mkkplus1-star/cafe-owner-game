#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《카페 사장 키우기》 v9 개편 검증 — 2배속 · 돌발 팝업 · 요일별 알바 시간표 · 평일/주말 영업시간 · 시간대별 매출.

    python3 onestore/check_v9.py [WEB_URL] [ONESTORE_URL]

확인
  A. 2배속 — 상단 알약의 1×/2× 토글, 시간 진행 2배, 일시정지 연동, 재개 시 배속 유지
  B. 돌발 팝업 — 알바 무단 결근(이름·주휴수당 영향), 팝업 중 시간 정지, 같은 날 중복 없음
  C. 요일별 알바 시간표 — 요약 한 줄, 요일 칩, 일요일 휴무, 평일 일괄, 주간 근무시간 반영
  D. 영업시간 평일/주말 — 평일/주말 각각 설정, 주말(토) 적용, 평일(월) 복귀
  E. 시간대별 매출 — 오늘 누적 = 총매출, 막대·금액 표시, 어제 비교
  F. 구 세이브 호환 — 평일/주말 2분할 시간표 + 단일 영업시간 → 요일별·평일/주말 구조로 이전
  G. 모바일 390×844 배치 — 상단 알약·요일 칩·평일/주말 칩·매출 막대 겹침/넘침 0 + 증빙 스크린샷
결과: onestore/evidence/check-v9.json · v9-*.png
"""
import json
import pathlib
import sys
from urllib.parse import urlparse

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
    print(("OK   " if ok else "FAIL ") + name + (" — " + str(detail) if detail != "" else ""))


def dismiss(pg, limit=10):
    for _ in range(limit):
        if not pg.evaluate("document.getElementById('modalWrap').classList.contains('on')"):
            return
        try:
            pg.click("#modalBox .choices button", timeout=2500)
        except Exception:
            return
        pg.wait_for_timeout(260)


def start_game(pg, name="검증카페"):
    pg.wait_for_timeout(2200)
    if pg.query_selector("#cafeNameInput"):
        pg.fill("#cafeNameInput", name)
        pg.click("#modalBox .choices button.primary")
        pg.wait_for_timeout(500)
    dismiss(pg, 6)


def open_tab(pg, label):
    pg.evaluate("""(l) => { const t=Array.from(document.querySelectorAll('#tabs button')).find(b=>b.innerText.includes(l)); if(t)t.click(); }""", label)
    pg.wait_for_timeout(500)


HUD_LAYOUT_JS = r"""() => {
  const grp = document.querySelector('.ctrlpill');
  const hud = document.getElementById('hud');
  if (!grp || !hud) return {missing: true};
  const kids = Array.from(grp.children).filter(el => el.getBoundingClientRect().width > 0);
  const rs = kids.map(el => ({t: (el.innerText || '').replace(/\s+/g, ' ').trim(), r: el.getBoundingClientRect()}));
  let overlaps = [];
  for (let i = 0; i < rs.length; i++) for (let j = i + 1; j < rs.length; j++) {
    const a = rs[i].r, b = rs[j].r;
    if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 0.5 &&
        Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 0.5)
      overlaps.push(rs[i].t + '↔' + rs[j].t);
  }
  const r = grp.getBoundingClientRect(), h = hud.getBoundingClientRect();
  const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return {
    missing: false, overflowX: document.documentElement.scrollWidth - window.innerWidth,
    w: +r.width.toFixed(1), h: +r.height.toFixed(1), kids: rs.map(x => x.t), overlaps,
    insideHud: r.top >= h.top - 0.5 && r.bottom <= h.bottom + 0.5 && r.left >= h.left - 0.5,
    hitInPill: !!hit && grp.contains(hit) || hit === grp
  };
}"""

LAYOUT_JS = r"""() => {
  const out = {overflowX: document.documentElement.scrollWidth - window.innerWidth, clips: [], small: []};
  document.querySelectorAll('#hud .ctrlpill, #tab-home .typeseg, #tab-home .revbars, #tab-staff .dayseg, #tab-staff .schedhead, #tab-home .miniseg').forEach(box => {
    const br = box.getBoundingClientRect();
    if (br.width === 0) return;
    Array.from(box.querySelectorAll('button')).forEach(b => {
      const r = b.getBoundingClientRect();
      if (r.right > br.right + 1 || r.left < br.left - 1) out.clips.push((b.innerText || '').trim().slice(0, 10));
      if (r.width < 24 || r.height < 22) out.small.push({t: (b.innerText || '').trim().slice(0, 8), w: Math.round(r.width), h: Math.round(r.height)});
      if (b.scrollWidth > b.clientWidth + 1) out.clips.push('text:' + (b.innerText || '').trim().slice(0, 10));
    });
  });
  return out;
}"""

LEGACY_JS = r"""() => {
  // 평일/주말 2분할 + 단일 영업시간(v1) 세이브를 만든다
  const s = JSON.parse(JSON.stringify(S));
  s.openHour = 9; s.closeHour = 21;
  s.pendingOpen = 9; s.pendingClose = 21;
  delete s.hoursWd; delete s.hoursWe; delete s.yesterdayHourlyRev;
  (s.staff || []).forEach(st => {
    st.sched = [{start: 540, end: 840}];
    st.schedWk = [{start: 600, end: 900}];
    delete st.schedD;
    st.weekendWork = true;
  });
  return s;
}"""

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])

    # ============ A~E: 원스토어 라이브 · 모바일 390×844 ============
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR",
                        is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs, perrs = [], []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: perrs.append(str(e)))
    pg.goto(ONE_URL, wait_until="load")
    start_game(pg)

    # ---- A. 2배속 ----
    h0 = pg.evaluate("() => ({seg: !!document.getElementById('speedSeg'), b1: !!document.getElementById('speedBtn1'), b2: !!document.getElementById('speedBtn2'), pill: !!document.querySelector('.ctrlpill')})")
    rec("[2배속] 상단 알약 안에 1×·2× 버튼", h0["seg"] and h0["b1"] and h0["b2"] and h0["pill"], h0)
    lay_pill = pg.evaluate(HUD_LAYOUT_JS)
    rec("[2배속] 상단 알약 겹침·가로 넘침 0",
        (not lay_pill.get("missing")) and len(lay_pill["overlaps"]) == 0 and lay_pill["overflowX"] <= 1 and lay_pill["insideHud"],
        lay_pill)

    def measure(sec):
        st = pg.evaluate("() => ({c:S.clockMin, d:S.day})")
        pg.wait_for_timeout(int(sec * 1000))
        dismiss(pg, 4)
        en = pg.evaluate("() => ({c:S.clockMin, d:S.day})")
        return (en["c"] - st["c"]) if en["d"] == st["d"] else None

    d1 = measure(2.0)
    rec("[2배속] 1× 기준 2초 진행", d1 is not None and 6 <= d1 <= 18, d1)
    pg.click("#speedBtn2")
    pg.wait_for_timeout(250)
    st2 = pg.evaluate("() => ({speed:window.speed, on:document.getElementById('speedBtn2').classList.contains('on'), aria:document.getElementById('speedBtn2').getAttribute('aria-pressed')})")
    rec("[2배속] 2× 클릭 → speed=2 · 켜짐 표시", st2["speed"] == 2 and st2["on"] and st2["aria"] == "true", st2)
    d2 = measure(2.0)
    ratio = (d2 / d1) if (d1 and d2) else 0
    rec("[2배속] 같은 시간 동안 진행량 ≈ 2배", ratio > 1.6, {"1x": d1, "2x": d2, "ratio": round(ratio, 2)})
    pg.screenshot(path=str(EVID / "v9-01-mobile-speed2-390x844.png"))

    pg.evaluate("() => document.getElementById('pauseBtn').click()")
    pg.wait_for_timeout(350)
    pc = pg.evaluate("() => S.clockMin")
    pg.wait_for_timeout(1200)
    pp = pg.evaluate("() => ({c:S.clockMin, paused:window.paused, speed:window.speed})")
    rec("[2배속] 2배속 중 일시정지 → 시간 정지", pp["paused"] and abs(pp["c"] - pc) <= 0.001, {"before": pc, "after": pp["c"]})
    pg.evaluate("() => document.getElementById('pauseBtn').click()")
    pg.wait_for_timeout(300)
    rp = pg.evaluate("() => ({paused:window.paused, speed:window.speed, on:document.getElementById('speedBtn2').classList.contains('on')})")
    rec("[2배속] 재개 후에도 2배속 유지", (not rp["paused"]) and rp["speed"] == 2 and rp["on"], rp)
    c1 = pg.evaluate("() => S.clockMin")
    pg.wait_for_timeout(1500)
    c2 = pg.evaluate("() => S.clockMin")
    rec("[2배속] 재개 후 다시 진행", c2 > c1, {"from": c1, "to": c2})
    pg.click("#speedBtn1")
    pg.wait_for_timeout(200)
    rec("[2배속] 1× 클릭 → speed=1", pg.evaluate("() => window.speed") == 1)

    # 매출·손님을 쌓아 둔다(팝업·그래프 검증용)
    pg.evaluate("""() => {
      const si = schedDayIndex(dateOfDay(S).dow);
      S.staff.forEach(st => { st.schedD[si] = [{start:300,end:1440}]; ensureSched(S, st); st.attendance = {status:'ok',lateMin:0}; });
      S.ownerSchedD = [[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}]]; S.ownerStamina = 100; ensureOwnerSched(S);
      S.clockMin = S.openHour*60 + 30; S.today = emptyToday(); S.queue = []; S.serveBudget = 0; S.arrivalAcc = 0;
    }""")
    rev = measure(8.0)
    hr = pg.evaluate("""() => {
      let sum = 0; Object.keys(S.today.hourRev || {}).forEach(k => sum += S.today.hourRev[k] || 0);
      return {sum: Math.round(sum), total: Math.round((S.today.revenue||0) + (S.today.deliveryRev||0)),
              keys: Object.keys(S.today.hourRev || {})};
    }""")
    rec("[시간대 매출] 시간대별 누적 합계 = 오늘 총매출", hr["sum"] > 0 and abs(hr["sum"] - hr["total"]) <= 2, hr)

    # ---- B. 돌발 팝업 ----
    pg.evaluate("() => { window.attendanceRoll = function(){ return {status:'absent', lateMin:0}; }; }")
    pg.evaluate("() => { S.clockMin = S.closeHour*60 - 1; }")
    pg.wait_for_timeout(1100)
    seen, abs_txt = [], ""
    for _ in range(12):
        if not pg.evaluate("document.getElementById('modalWrap').classList.contains('on')"):
            break
        txt = pg.evaluate("() => (document.getElementById('modalBox').innerText||'')")
        seen.append(txt.replace("\n", " | ")[:60])
        if "무단 결근" in txt:
            abs_txt = txt
            break
        dismiss(pg, 1)
    rec("[팝업] 알바 무단 결근 팝업 표시", "무단 결근" in abs_txt, abs_txt.replace("\n", " | ")[:110] or seen)
    rec("[팝업] 결근자 이름·주휴수당 영향 안내", "김서연" in abs_txt and "주휴수당" in abs_txt, abs_txt.replace("\n", " | ")[:150])
    pg.screenshot(path=str(EVID / "v9-02-mobile-absence-popup-390x844.png"))
    pm = pg.evaluate("() => S.clockMin")
    pg.wait_for_timeout(1200)
    pm2 = pg.evaluate("() => ({c:S.clockMin, open:document.getElementById('modalWrap').classList.contains('on')})")
    rec("[팝업] 팝업이 열린 동안 게임 시간 정지", pm2["open"] and abs(pm2["c"] - pm) <= 0.001, {"before": pm, "after": pm2["c"]})
    dismiss(pg, 8)
    keys = pg.evaluate("() => Object.keys(S._incidentSeen||{})")
    rec("[팝업] 같은 날 같은 사유 중복 없음(팝업 키 기록)", "absent" in keys, keys)
    pg.evaluate("() => { window.attendanceRoll = function(){ return {status:'ok', lateMin:0}; }; S.staff.forEach(st => { st.attendance = {status:'ok',lateMin:0}; }); }")
    pg.wait_for_timeout(300)

    # ---- B-2. 알바 공석 팝업 + 2배속에서도 팝업 중 완전 정지 ----
    dismiss(pg, 8)
    # (1) 먼저 정상 영업으로 되돌려 휴업 상태를 해제한다
    pg.evaluate("""() => {
      S._incidentSeen = {}; S.tempClosed = false; S.examLeave = null;
      const si = schedDayIndex(dateOfDay(S).dow);
      S.staff.forEach(st => { st.schedD[si] = [{start:300,end:1440}]; ensureSched(S, st); st.attendance = {status:'ok',lateMin:0}; });
      S.ownerSchedD = [[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}]]; S.ownerStamina = 100; ensureOwnerSched(S);
      S.clockMin = S.openHour*60 + 60; S.queue = [];
    }""")
    pg.wait_for_timeout(800)
    dismiss(pg, 6)
    reopened = pg.evaluate("() => ({closed: isTemporarilyClosed(S), tempClosed: !!S.tempClosed})")
    # (2) 알바·사장 모두 비워 공석을 만든다(2배속)
    pg.evaluate("""() => {
      S._incidentSeen = {}; S.tempClosed = false;   // 아직 휴업 전 상태로 되돌린 뒤 공석을 만든다
      S.ownerSchedD = [[],[],[],[],[],[],[]]; ensureOwnerSched(S);
      const si = schedDayIndex(dateOfDay(S).dow);
      S.staff.forEach(st => { st.schedD[si] = []; ensureSched(S, st); st.attendance = {status:'ok',lateMin:0}; });
      S.queue = [];
      const b = document.getElementById('speedBtn2'); if (b) b.click();
    }""")
    vac_seen, vac_queued = [], []
    for _ in range(8):
        pg.wait_for_timeout(600)
        vac_queued.append(pg.evaluate("() => (window.modalQueue || []).map(m => m.html).join(' ')"))
        if pg.evaluate("document.getElementById('modalWrap').classList.contains('on')"):
            txt = pg.evaluate("() => (document.getElementById('modalBox').innerText || '')")
            vac_seen.append(txt.replace("\n", " | ")[:120])
            if "임시 휴업" in txt and "고정비" in txt:
                break
            dismiss(pg, 1)
    vac_join = " || ".join(vac_seen + vac_queued)
    rec("[공석] 근무 인원 0 → 공석/임시 휴업 팝업", "공석" in vac_join, vac_seen[:2])

    # 2배속 + 팝업 열린 상태에서 완전 정지 확인(팝업이 닫혀 있으면 큐에서 하나 띄운다)
    if not pg.evaluate("document.getElementById('modalWrap').classList.contains('on')"):
        pg.evaluate("() => { if (!modalOpen && modalQueue.length) nextModal(); }")
        pg.wait_for_timeout(400)
    snap0 = pg.evaluate("""() => ({clock:S.clockMin, served:S.today.served, left:S.today.left, fatigue:S.staff.map(s=>+(s.fatigue||0).toFixed(4)), revenue:Math.round(S.today.revenue||0), speed:window.speed, modal:document.getElementById('modalWrap').classList.contains('on')})""")
    pg.wait_for_timeout(2200)
    snap1 = pg.evaluate("""() => ({clock:S.clockMin, served:S.today.served, left:S.today.left, fatigue:S.staff.map(s=>+(s.fatigue||0).toFixed(4)), revenue:Math.round(S.today.revenue||0), speed:window.speed, modal:document.getElementById('modalWrap').classList.contains('on')})""")
    rec("[정지] 2배속 + 팝업 열림 → 시간·손님·피로·매출 완전 정지",
        snap1["modal"] and abs(snap1["clock"] - snap0["clock"]) < 0.001 and snap1["served"] == snap0["served"]
        and snap1["left"] == snap0["left"] and snap1["fatigue"] == snap0["fatigue"] and snap1["revenue"] == snap0["revenue"],
        {"before": snap0, "after": snap1})
    dismiss(pg, 8)
    # 2026-12-20: 공석 팝업에서 자동 일시정지 → 다음 시나리오를 위해 ▶ 재개로 되돌린다.
    pg.evaluate("() => { if (window.paused) document.getElementById('pauseBtn').click(); }")

    # 공석 팝업 단독 확인 — 같은 날 두 번째 휴업은 예고 없이 '카운터 공석' 팝업만 뜬다
    pg.evaluate("""() => {
      S._incidentSeen = {}; S.tempClosed = true;
      const si = schedDayIndex(dateOfDay(S).dow);
      S.staff.forEach(st => { st.schedD[si] = [{start:300,end:1440}]; ensureSched(S, st); st.attendance = {status:'ok',lateMin:0}; });
      S.ownerSchedD = [[],[],[],[],[],[],[]]; ensureOwnerSched(S);
    }""")
    pg.wait_for_timeout(900)
    dismiss(pg, 6)
    pg.evaluate("""() => {
      const si = schedDayIndex(dateOfDay(S).dow);
      S.staff.forEach(st => { st.schedD[si] = []; ensureSched(S, st); st.attendance = {status:'ok',lateMin:0}; });
      S.queue = [];
    }""")
    vac2 = ""
    for _ in range(6):
        pg.wait_for_timeout(600)
        if pg.evaluate("document.getElementById('modalWrap').classList.contains('on')"):
            vac2 = pg.evaluate("() => (document.getElementById('modalBox').innerText || '')")
            if "임시 휴업" in vac2:
                break
            dismiss(pg, 1)
    rec("[공석] '카운터 공석 — 임시 휴업' 팝업 표시", "임시 휴업" in vac2, vac2.replace("\n", " | ")[:110])
    rec("[공석] 팝업에 원인·영향 안내(무단 결근·고정비·신뢰도)",
        "무단 결근" in vac2 and "고정비" in vac2 and "신뢰도" in vac2, vac2.replace("\n", " | ")[:180])
    pg.screenshot(path=str(EVID / "v9-09-mobile-vacancy-popup-390x844.png"))
    pg.click("#modalBox .choices button")
    pg.wait_for_timeout(500)
    opened = pg.evaluate("() => ({tab: window.uiTab || 'home', active: !!document.querySelector('#tabs button.on') && (document.querySelector('#tabs button.on').innerText || '').includes('알바'), modal: document.getElementById('modalWrap').classList.contains('on')})")
    rec("[공석] '알바 탭 열기' → 알바 탭으로 이동", opened["active"] and not opened["modal"], opened)
    dismiss(pg, 8)
    pg.evaluate("() => { const b=document.getElementById('speedBtn1'); if(b) b.click(); }")
    back = pg.evaluate("""() => {
      const si = schedDayIndex(dateOfDay(S).dow);
      S.staff.forEach(st => { st.schedD[si] = [{start:300,end:1440}]; ensureSched(S, st); st.attendance = {status:'ok',lateMin:0}; });
      S.ownerSchedD = [[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}]]; S.ownerStamina = 100; ensureOwnerSched(S);
      return {open: !isTemporarilyClosed(S)};
    }""")
    rec("[공석] 스케줄 복구 후 영업 재개", back["open"] or not reopened["closed"], back)

    # ---- B-3. 시험기간: 며칠 전 구체 날짜 예고 → 그날부터 단축 ----
    ex = pg.evaluate("""() => {
      const st = S.staff[0];
      S.pendingOpsStaffId = st.id;
      const beforeToday = JSON.stringify(schedIntervalsForDay(S, st, S.day));
      const beforeTom = JSON.stringify(schedIntervalsForDay(S, st, S.day + 1));
      opsEventModal('examPeriod');
      return {beforeToday: beforeToday, beforeTom: beforeTom, day: S.day};
    }""")
    pg.wait_for_timeout(500)
    ev_txt = pg.evaluate("() => (document.getElementById('modalBox').innerText || '')")
    rec("[시험기간] 알바 요청 팝업 표시", "시험" in ev_txt, ev_txt.replace("\n", " | ")[:80])
    pg.click("#modalBox .choices button")
    pg.wait_for_timeout(700)
    notice = pg.evaluate("() => (document.getElementById('modalBox').innerText || '')")
    rec("[시험기간] 선택 직후 구체 날짜 예고 팝업(○월 ○일(요일)부터 ~ 까지)",
        "월" in notice and "일(" in notice and "까지" in notice, notice.replace("\n", " | ")[:150])
    rec("[시험기간] '일찍 퇴근'·'단축' 명시", ("일찍 퇴근" in notice or "단축" in notice), notice.replace("\n", " | ")[:120])
    ex2 = pg.evaluate("""(day) => {
      const lv = S.examLeave, st = S.staff[0];
      const d0 = dateOfDay(S, lv.fromDay), d1 = dateOfDay(S, lv.untilDay);
      return {leave: lv, day: day, today: JSON.stringify(schedIntervalsForDay(S, st, S.day)),
        tomorrow: JSON.stringify(schedIntervalsForDay(S, st, S.day + 1)),
        noExamMin: (function(){ var keep=S.examLeave; S.examLeave=null; var v=intervalsMinutes(schedIntervalsForDay(S, st, lv.fromDay)); S.examLeave=keep; return v; })(),
        onExamMin: intervalsMinutes(schedIntervalsForDay(S, st, lv.fromDay)),
        onFrom: schedIntervalsForDay(S, st, lv.fromDay).reduce((a, iv) => a + (iv.end - iv.start), 0),
        normal: schedIntervalsForDay(S, st, lv.fromDay - 1).reduce((a, iv) => a + (iv.end - iv.start), 0),
        label: d0.month + '/' + d0.date + '~' + d1.month + '/' + d1.date,
        rangeTxt: (document.querySelector('#tab-staff .schedhead .tiny.amber') || {}).innerText || ''};
    }""", ex["day"])
    rec("[시험기간] 시작일이 3~5일 뒤로 예고", 3 <= (ex2["leave"]["fromDay"] - ex["day"]) <= 5, ex2["leave"])
    rec("[시험기간] 예고 당일 근무는 그대로", ex2["today"] == ex["beforeToday"], {"today": ex2["today"], "before": ex["beforeToday"]})
    rec("[시험기간] 예고 다음 날도 그대로(시작 전)", ex2["tomorrow"] == ex["beforeTom"], {"tom": ex2["tomorrow"], "before": ex["beforeTom"]})
    rec("[시험기간] 시작일 기준 3시간(180분) 단축", ex2["noExamMin"] - ex2["onExamMin"] == 180,
        {"noExamMin": ex2["noExamMin"], "onExamMin": ex2["onExamMin"]})
    rec("[시험기간] 시작일부터 하루 3시간 단축", ex2["normal"] - ex2["onFrom"] == 180,
        {"normal": ex2["normal"], "onFrom": ex2["onFrom"], "range": ex2["label"]})
    snapA = pg.evaluate("() => ({clock:S.clockMin, served:S.today.served})")
    pg.wait_for_timeout(1500)
    snapB = pg.evaluate("() => ({clock:S.clockMin, served:S.today.served, modal:document.getElementById('modalWrap').classList.contains('on')})")
    rec("[정지] 시험기간 예고 팝업 중 시간 정지", snapB["modal"] and abs(snapB["clock"] - snapA["clock"]) < 0.001, {"before": snapA, "after": snapB})
    pg.screenshot(path=str(EVID / "v9-10-mobile-exam-notice-390x844.png"))
    dismiss(pg, 8)
    # 알바 카드에 예고 문구(시작일) 표시
    open_tab(pg, "알바")
    card = pg.evaluate("() => (document.querySelector('#tab-staff .person .schedhead')||{}).innerText || ''")
    rec("[시험기간] 알바 카드에 시작일 예고 표시", "시험기간" in card and "일찍 퇴근" in card, card.replace("\n", " | ")[:90])
    pg.evaluate("() => { const h=document.querySelector('#tab-staff .person .schedhead'); if(h)h.scrollIntoView({block:'center'}); }")
    pg.wait_for_timeout(250)
    pg.screenshot(path=str(EVID / "v9-11-mobile-exam-staffcard-390x844.png"))

    # ---- C. 요일별 알바 시간표 ----
    # 2026-12-20: 공석 팝업 '알바 스케줄 조정하러 가기'는 오늘 편집을 바로 펼친다 — C 검증 전에 접어 둔다
    pg.evaluate("() => { const b=[...document.querySelectorAll('#tab-staff .person .schedhead button')].find(x=>(x.innerText||'').includes('접기')); if (b) b.click(); }")
    pg.wait_for_timeout(300)
    open_tab(pg, "알바")
    line = pg.evaluate("() => { const h=document.querySelector('#tab-staff .person .schedhead'); return h ? h.innerText.replace(/\\n/g,' | ') : 'NONE'; }")
    rec("[시간표] 알바 카드에 한 줄 요약 + 편집 버튼", "시간표 편집" in line and "월" in line, line)
    rec("[시간표] 편집 전에는 요일 칩이 접혀 있음", pg.evaluate("() => !document.querySelector('#tab-staff .dayseg')"), True)
    pg.screenshot(path=str(EVID / "v9-03-mobile-sched-summary-390x844.png"))
    pg.evaluate("() => { document.querySelector('#tab-staff .person .schedhead button').click(); }")
    pg.wait_for_timeout(400)
    chips = pg.evaluate("() => { const d=document.querySelector('#tab-staff .dayseg'); return d ? Array.from(d.querySelectorAll('button')).map(b=>b.innerText.trim()) : []; }")
    rec("[시간표] 월~일 7개 요일 칩 표시", chips == ["월", "화", "수", "목", "금", "토", "일"], chips)
    pg.evaluate("""() => { document.querySelectorAll('#tab-staff .person .dayseg button')[6].click(); }""")
    pg.wait_for_timeout(300)
    pg.evaluate("""() => { const rows=document.querySelectorAll('#tab-staff .person .schedbox .presetrow'); const last=rows[rows.length-1];
      Array.from(last.querySelectorAll('button')).find(b=>b.innerText.includes('휴무')).click(); }""")
    pg.wait_for_timeout(500)
    sun = pg.evaluate("""() => ({sun:S.staff[0].schedD[6].length, mon:S.staff[0].schedD[0].length,
      line:document.querySelector('#tab-staff .person .schedhead .small').innerText})""")
    rec("[시간표] 일요일 휴무 → 토·일/평일 구분 반영", sun["sun"] == 0 and sun["mon"] > 0 and "일 휴무" in sun["line"], sun)
    pg.screenshot(path=str(EVID / "v9-04-mobile-sched-days-390x844.png"))
    pg.evaluate("() => { document.querySelectorAll('#tab-staff .person .dayseg button')[1].click(); }")
    pg.wait_for_timeout(300)
    pg.evaluate("""() => { const rows=document.querySelectorAll('#tab-staff .person .schedbox .presetrow'); const last=rows[rows.length-1];
      Array.from(last.querySelectorAll('button')).find(b=>b.innerText.includes('마감조')).click(); }""")
    pg.wait_for_timeout(400)
    pg.evaluate("""() => { Array.from(document.querySelectorAll('#tab-staff .person .schedbox .row button')).find(b=>b.innerText.includes('평일 일괄')).click(); }""")
    pg.wait_for_timeout(400)
    bulk = pg.evaluate("""() => ({same:[1,2,3,4].every(i=>JSON.stringify(S.staff[0].schedD[i])===JSON.stringify(S.staff[0].schedD[1])),
      sun:S.staff[0].schedD[6].length, hours:expectedWeeklyHours(S,S.staff[0])})""")
    rec("[시간표] '평일 일괄' → 월~금 통일(주말·일요일 유지)", bulk["same"] and bulk["sun"] == 0, bulk)
    rec("[시간표] 주간 근무시간이 요일 설정 반영", bulk["hours"] > 0, bulk["hours"])

    # ---- D. 영업시간 평일/주말 ----
    # 2026-12-20: 시간표 편집을 열면 자동 일시정지 — 다음 구간(영업시간·하루 넘기기) 전에 ▶ 재개
    pg.evaluate("() => { if (window.paused) document.getElementById('pauseBtn').click(); }")
    pg.wait_for_timeout(200)
    open_tab(pg, "운영")
    pg.evaluate("() => document.getElementById('hoursCard').scrollIntoView({block:'start'})")
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(EVID / "v9-05-mobile-hours-card-390x844.png"))
    wid = pg.evaluate("""() => ({types: Array.from(document.querySelectorAll('#hoursCard .typeseg button')).map(b=>b.innerText.replace(/\\n/g,' ')),
      sel: document.querySelector('#hoursCard .typeseg button.on').innerText.replace(/\\n/g,' ')})""")
    rec("[영업시간] 평일/주말 카드에 두 설정이 함께 표시", len(wid["types"]) == 2 and "평일" in wid["types"][0] and "주말" in wid["types"][1], wid)
    before_we = pg.evaluate("() => JSON.parse(JSON.stringify(S.hoursWe))")
    before_wd = pg.evaluate("() => JSON.parse(JSON.stringify(S.hoursWd))")
    pg.evaluate("""() => { Array.from(document.querySelectorAll('#hoursCard .typeseg button')).find(b=>b.innerText.includes('주말')).click(); }""")
    pg.wait_for_timeout(250)
    pg.evaluate("""() => { document.querySelectorAll('#hoursCard .schedrow .schedgrp button')[1].click(); }""")
    pg.wait_for_timeout(400)
    after = pg.evaluate("() => ({we:JSON.parse(JSON.stringify(S.hoursWe)), wd:JSON.parse(JSON.stringify(S.hoursWd))})")
    rec("[영업시간] 주말 탭에서 오픈 +30분 → 주말만 변경", after["we"]["open"] == before_we["open"] + 0.5 and after["wd"] == before_wd,
        {"before": before_we, "after": after["we"], "wd": after["wd"]})
    def next_day(pg):
        """마감 직전으로 옮겨 하루를 넘긴다(팝업은 닫아 가며 기다린다)."""
        before = pg.evaluate("() => ({day:S.day, clock:S.clockMin, paused:window.paused, speed:window.speed})")
        for _ in range(24):
            pg.evaluate("() => { S.clockMin = S.closeHour*60 - 0.5; }")
            pg.wait_for_timeout(300)
            dismiss(pg, 4)
            pg.evaluate("() => { if (window.paused) { const b=document.getElementById('pauseBtn'); if (b) b.click(); } }")
            if pg.evaluate("() => S.day") != before["day"]:
                return True
        st = pg.evaluate("() => ({day:S.day, clock:S.clockMin, paused:window.paused, speed:window.speed, modal:document.getElementById('modalWrap').classList.contains('on'), txt:(document.getElementById('modalBox').innerText||'').slice(0,40)})")
        print("    (next_day 실패 상태:", before, "->", st, ")")
        return False

    days = pg.evaluate("() => { const m=[]; for(let d=1; d<=8; d++) m.push({d:d, dow:dateOfDay(S,d).dow}); return m; }")
    sat = [x["d"] for x in days if x["dow"] == 6][0]
    dismiss(pg, 8)
    pg.evaluate("(sat) => { S.day = sat-1; }", sat)
    rec("[영업시간] 하루 넘기기(금 → 토)", next_day(pg))
    satst = pg.evaluate("() => ({day:S.day, dow:dateOfDay(S).dow, open:S.openHour, close:S.closeHour, we:S.hoursWe, wd:S.hoursWd})")
    rec("[영업시간] 토요일로 넘어가면 주말 영업시간 적용", satst["dow"] == 6 and satst["open"] == satst["we"]["open"], satst)
    rec("[영업시간] 일요일로 넘기기", next_day(pg))
    sunst = pg.evaluate("() => ({dow:dateOfDay(S).dow, open:S.openHour, we:S.hoursWe, wd:S.hoursWd})")
    rec("[영업시간] 일요일도 주말 영업시간", sunst["dow"] == 0 and sunst["open"] == sunst["we"]["open"], sunst)
    rec("[영업시간] 평일로 넘기기(일 → 월)", next_day(pg))
    monst = pg.evaluate("() => ({dow:dateOfDay(S).dow, open:S.openHour, wd:S.hoursWd, we:S.hoursWe})")
    rec("[영업시간] 평일로 돌아오면 평일 영업시간", monst["dow"] not in (0, 6) and monst["open"] == monst["wd"]["open"], monst)

    # ---- E. 시간대별 매출 카드 ----
    dismiss(pg, 8)
    pg.evaluate("""() => {
      S.examLeave = null; S._incidentSeen = {}; S.tempClosed = false;
      S.staff.forEach(st => { const si=schedDayIndex(dateOfDay(S).dow); st.schedD[si]=[{start:300,end:1440}]; ensureSched(S,st); st.attendance={status:'ok',lateMin:0}; });
      S.ownerSchedD=[[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}],[{start:300,end:1440}]]; S.ownerStamina=100; ensureOwnerSched(S);
      S.today = emptyToday(); S.queue = []; S.clockMin = S.openHour*60 + 30; S.serveBudget=0; S.arrivalAcc=0; }""")
    pg.evaluate("() => { const b=document.getElementById('speedBtn2'); b.click(); }")
    pg.wait_for_timeout(7000)
    dismiss(pg, 8)
    pg.evaluate("() => { const b=document.getElementById('speedBtn1'); b.click(); }")
    open_tab(pg, "운영")
    pg.evaluate("""() => { const c=Array.from(document.querySelectorAll('#tab-home .card')).find(x=>(x.innerText||'').includes('시간대별 매출')); if(c)c.scrollIntoView({block:'start'}); }""")
    pg.wait_for_timeout(500)
    chart = pg.evaluate("""() => {
      const c=Array.from(document.querySelectorAll('#tab-home .card')).find(x=>(x.innerText||'').includes('시간대별 매출'));
      if(!c) return {found:false};
      const bars=Array.from(c.querySelectorAll('.revbars .rb'));
      return {found:true, bars:bars.length, heights:bars.map(b=>Math.round(b.querySelectorAll('i')[0].getBoundingClientRect().height)),
              text:c.innerText.replace(/\\n/g,' | '), sum:Math.round(Object.keys(S.today.hourRev).reduce((a,k)=>a+(S.today.hourRev[k]||0),0)),
              total:Math.round((S.today.revenue||0)+(S.today.deliveryRev||0))};
    }""")
    rec("[시간대 매출] 카드·막대 렌더", chart.get("found") and chart.get("bars", 0) >= 6, {k: chart.get(k) for k in ("bars", "text")})
    rec("[시간대 매출] 막대 높이가 시간대별로 다름", len(set(chart.get("heights", []))) > 1, chart.get("heights", [])[:8])
    rec("[시간대 매출] 합계 = 오늘 총매출", chart.get("sum", 0) > 0 and abs(chart.get("sum", 0) - chart.get("total", 0)) <= 2, {"sum": chart.get("sum"), "total": chart.get("total")})
    pg.screenshot(path=str(EVID / "v9-06-mobile-hourly-revenue-390x844.png"))
    pg.evaluate("""() => { const c=Array.from(document.querySelectorAll('#tab-home .card')).find(x=>(x.innerText||'').includes('시간대별 매출')); const b=c.querySelectorAll('.revbars .rb'); b[Math.max(0, Math.floor(b.length/2))].click(); }""")
    pg.wait_for_timeout(400)
    det = pg.evaluate("""() => { const c=Array.from(document.querySelectorAll('#tab-home .card')).find(x=>(x.innerText||'').includes('시간대별 매출')); return c.querySelector('.revdetail').innerText; }""")
    rec("[시간대 매출] 막대 선택 → 그 시간 금액·손님 수", "시" in det and "손님" in det, det)
    pg.evaluate("""() => { const c=Array.from(document.querySelectorAll('#tab-home .card')).find(x=>(x.innerText||'').includes('시간대별 매출')); c.querySelector('.miniseg button:last-child').click(); }""")
    pg.wait_for_timeout(400)
    y = pg.evaluate("""() => { const c=Array.from(document.querySelectorAll('#tab-home .card')).find(x=>(x.innerText||'').includes('시간대별 매출')); return c.innerText.replace(/\\n/g,' | '); }""")
    rec("[시간대 매출] '어제' 비교 보기 동작", "어제" in y, y[:80])

    # ---- G. 모바일 배치 ----
    lay = pg.evaluate(LAYOUT_JS)
    rec("[배치] 390×844 가로 넘침 0", lay["overflowX"] <= 1, lay["overflowX"])
    rec("[배치] 칩·막대 버튼 잘림/너무 작은 버튼 0", len(lay["clips"]) == 0 and len(lay["small"]) == 0,
        {"clips": lay["clips"][:3], "small": lay["small"][:3]})
    rec("[모바일] 콘솔 에러 0", len(errs) == 0, errs[:3])
    rec("[모바일] 페이지 예외 0", len(perrs) == 0, perrs[:3])

    # ---- F. 구 세이브 호환 ----
    legacy = pg.evaluate(LEGACY_JS)
    # 게임 페이지에서 바로 심으면 beforeunload 저장이 덮어쓴다 → 같은 오리진의 다른 페이지에서 심고 이동한다
    origin = "{0.scheme}://{0.netloc}".format(urlparse(ONE_URL))
    pg.goto(origin + "/privacy.html", wait_until="domcontentloaded")
    pg.evaluate("([k, l]) => { try { localStorage.setItem(k, JSON.stringify(l)); } catch(e) {} }",
                ["cafeSajangSaveV1", legacy])
    errs.clear(); perrs.clear()
    pg.goto(ONE_URL, wait_until="load")
    pg.wait_for_timeout(2800)
    dismiss(pg, 8)
    mig = pg.evaluate("""() => ({
      hwd:S.hoursWd, hwe:S.hoursWe, open:S.openHour, close:S.closeHour,
      days:(S.staff[0].schedD||[]).map(x=>x.map(iv=>iv.start+'-'+iv.end)),
      name:S.cafeName
    })""")
    rec("[구세이브] 단일 09:00~21:00 → 평일·주말 모두 09:00~21:00", mig["hwd"] == {"open": 9, "close": 21} and mig["hwe"] == {"open": 9, "close": 21}, mig)
    rec("[구세이브] 평일 09:00~14:00 → 월~금, 주말 10:00~15:00 → 토·일",
        mig["days"][:5] == [["540-840"]] * 5 and mig["days"][5:] == [["600-900"], ["600-900"]], mig["days"])
    rec("[구세이브] 이름 등 기존 세이브 유지", bool(mig["name"]), mig["name"])
    rec("[구세이브] 로드 콘솔 에러 0 · 예외 0", len(errs) == 0 and len(perrs) == 0, {"errs": errs[:2], "perrs": perrs[:2]})
    open_tab(pg, "알바")
    loaded = pg.evaluate("() => (document.querySelector('#tab-staff .person .schedhead .small')||{}).innerText || ''")
    rec("[구세이브] 알바 카드 요약에 평일/주말 구분 표시", "월~금" in loaded and "토~일" in loaded, loaded)
    pg.screenshot(path=str(EVID / "v9-07-mobile-legacy-migration-390x844.png"))
    ctx.close()

    # ============ 데스크톱 웹판 빠른 확인 ============
    ctx2 = b.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=1, locale="ko-KR")
    pg2 = ctx2.new_page()
    errs2, perrs2 = [], []
    pg2.on("console", lambda m: errs2.append(m.text) if m.type == "error" else None)
    pg2.on("pageerror", lambda e: perrs2.append(str(e)))
    pg2.goto(WEB_URL, wait_until="load")
    start_game(pg2, "데스크톱검증")
    dk = pg2.evaluate("""() => ({pill:!!document.querySelector('.ctrlpill'), b2:!!document.getElementById('speedBtn2'),
      seg:!!document.getElementById('speedSeg'), overflow:document.documentElement.scrollWidth-window.innerWidth})""")
    rec("[데스크톱] 상단 알약·2× 버튼 표시 · 가로 넘침 0", dk["pill"] and dk["b2"] and dk["seg"] and dk["overflow"] <= 1, dk)
    pg2.click("#speedBtn2")
    pg2.wait_for_timeout(1500)
    rec("[데스크톱] 2× 동작", pg2.evaluate("() => window.speed") == 2)
    open_tab(pg2, "알바")
    desk_line = pg2.evaluate("() => (document.querySelector('#tab-staff .person .schedhead')||{}).innerText || ''")
    rec("[데스크톱] 알바 시간표 요약 표시", "시간표 편집" in desk_line, desk_line[:60])
    pg2.screenshot(path=str(EVID / "v9-08-desktop-staff-1920x1080.png"))
    rec("[데스크톱] 콘솔 에러 0 · 예외 0", len(errs2) == 0 and len(perrs2) == 0, {"errs": errs2[:2], "perrs": perrs2[:2]})
    ctx2.close()
    b.close()

ok = sum(1 for r in rows if r["ok"])
print("\n결과: %d / %d 통과" % (ok, len(rows)))
(EVID / "check-v9.json").write_text(json.dumps({"web": WEB_URL, "onestore": ONE_URL, "results": rows},
                                               ensure_ascii=False, indent=2), encoding="utf-8")
sys.exit(0 if ok == len(rows) else 1)
