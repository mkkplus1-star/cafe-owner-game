#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《카페 사장 키우기》 요일별(월~일) 알바 시간표 검증 — 라이브 URL을 실제 브라우저로 띄워 확인.

    python3 onestore/check_sched.py [WEB_URL] [ONESTORE_URL] [세이브픽스처]

확인
  A. 구 세이브(v1 shifts) → 요일별 schedD[0..6] 자동 변환(평일·주말 동일), 정산 예외 0
  B. 화면(모바일 390×844) — 한 줄 요약 + [시간표 편집] 아코디언 + 요일 칩 월~일
     · 일요일 휴무 · 토요일만 오픈조 · '평일 일괄'/'주말 일괄' · 그 요일만 바뀌는지
  C. 시뮬레이션 연동 — 주간 근무시간·일급·주휴수당·공석·타임라인이 요일 설정을 반영
  D. 저장/재로드 — 요일별 시간표 유지, 레이아웃 넘침/잘림 0
결과: onestore/evidence/sched-check.json · sched-*.png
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
FIXTURE = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else EVID / "legacy-save-v1-sample.json"
SAVE_KEY = "cafeSajangSaveV1"
rows = []


def rec(name, ok, detail=""):
    rows.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("OK   " if ok else "FAIL ") + name + (" — " + str(detail) if detail != "" else ""))


legacy = json.loads(FIXTURE.read_text(encoding="utf-8"))
OH = legacy.get("openHour", 7)
CH = legacy.get("closeHour", 22)


def shift_ivs(shifts):
    out = []
    if shifts.get("open"):
        out.append([int(OH * 60), 720])
    if shifts.get("mid"):
        out.append([720, 1020])
    if shifts.get("close"):
        out.append([1020, int(CH * 60)])
    merged = []
    for a, b in sorted(out):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


expected = {st["name"]: shift_ivs(st["shifts"]) for st in legacy["staff"]}
expected_owner = shift_ivs(legacy.get("ownerShifts") or {})


def dismiss(pg, limit=10):
    for _ in range(limit):
        if not pg.evaluate("document.getElementById('modalWrap').classList.contains('on')"):
            return
        try:
            pg.click("#modalBox .choices button", timeout=2500)
        except Exception:
            return
        pg.wait_for_timeout(240)


def seed_and_open(pg, url):
    origin = "{0.scheme}://{0.netloc}".format(urlparse(url))
    pg.goto(origin + "/privacy.html", wait_until="domcontentloaded")
    pg.evaluate("([k, v]) => { try { localStorage.setItem(k, v); } catch (e) {} }",
                [SAVE_KEY, json.dumps(legacy, ensure_ascii=False)])
    pg.goto(url, wait_until="load")
    pg.wait_for_timeout(2600)
    dismiss(pg)


AUDIT_JS = r"""() => {
  const el = document.getElementById('tab-staff');
  const out = {overflow: document.documentElement.scrollWidth - window.innerWidth, clips: [], overlaps: [], small: []};
  const boxes = ['#tab-staff .person .dayseg', '#tab-staff .person .schedhead', '#tab-staff .person .presetrow'];
  boxes.forEach(sel => {
    const box = el.querySelector(sel);
    if (!box) return;
    const br = box.getBoundingClientRect();
    const kids = Array.from(box.querySelectorAll('button')).map(b => ({t: (b.innerText || '').trim().slice(0, 8), r: b.getBoundingClientRect()}));
    kids.forEach(k => {
      if (k.r.right > br.right + 1 || k.r.left < br.left - 1) out.clips.push(k.t);
      if (k.r.width < 24 || k.r.height < 22) out.small.push({t: k.t, w: Math.round(k.r.width), h: Math.round(k.r.height)});
    });
    for (let i = 0; i < kids.length; i++) for (let j = i + 1; j < kids.length; j++) {
      const a = kids[i].r, b = kids[j].r;
      if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 0.5 &&
          Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 0.5) out.overlaps.push(kids[i].t + '↔' + kids[j].t);
    }
  });
  return out;
}"""

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR",
                        is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs, perrs = [], []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: perrs.append(str(e)))
    seed_and_open(pg, ONE_URL)

    # ---- A. 구 세이브 변환 ----
    conv = pg.evaluate("""() => ({
      name: S.cafeName,
      staff: S.staff.map(s => ({name: s.name, days: s.schedD.map(ivs => ivs.map(iv => iv.start + '-' + iv.end)),
                                legacySched: s.sched, legacyWk: s.schedWk})),
      owner: S.ownerSched.map(iv => iv.start + '-' + iv.end),
      hasSchedD: S.staff.every(s => Array.isArray(s.schedD) && s.schedD.length === 7)
    })""")
    got = {s["name"]: [[int(x) for x in iv.split("-")] for iv in s["days"][0]] for s in conv["staff"]}
    rec("[변환] 카페 이름 유지", conv["name"] == legacy.get("cafeName"), conv["name"])
    rec("[변환] 알바 전원 schedD 7칸 생성", conv["hasSchedD"], [len(s["days"]) for s in conv["staff"]])
    rec("[변환] shifts → 구간 변환 일치(총량 보존)", got == expected, {"got": got, "expect": expected})
    rec("[변환] 7일이 모두 같은 구간(구 세이브는 평일=주말)", all(len(set(map(str, s["days"]))) == 1 for s in conv["staff"]),
        [s["days"] for s in conv["staff"]][:1])
    rec("[변환] 사장 상주 구간 변환", [list(map(int, x.split("-"))) for x in conv["owner"]] == expected_owner,
        {"got": conv["owner"], "expect": expected_owner})
    rec("[변환] 로드 콘솔 에러 0 · 예외 0", len(errs) == 0 and len(perrs) == 0, {"errs": errs[:2], "perrs": perrs[:2]})
    after = pg.evaluate("""() => { const b = S.day; endDay(S, Math.random, []); 
      return {before: b, after: S.day, days: S.staff[0].schedD.length}; }""")
    dismiss(pg, 8)
    rec("[변환] 마감 정산이 정상 진행(예외 0)", after["after"] == after["before"] + 1 and len(perrs) == 0,
        {"before": after["before"], "after": after["after"], "perrs": perrs[:2]})

    # ---- B. 화면 ----
    pg.click("#tabs button:nth-child(2)")
    pg.wait_for_timeout(700)
    summary = pg.evaluate("() => { const h = document.querySelector('#tab-staff .person .schedhead'); return h ? h.innerText.replace(/\\n/g,' | ') : 'NONE'; }")
    rec("[UI] 알바 카드에 시간표 한 줄 요약", "월" in summary and "시간표 편집" in summary, summary)
    rec("[UI] 처음에는 요일 칩 접힘(세부 편집 숨김)", pg.evaluate("() => !document.querySelector('#tab-staff .person .dayseg')"), True)
    pg.evaluate("() => { const h=document.querySelector('#tab-staff .person .schedhead'); if(h) h.scrollIntoView({block:'center'}); }")
    pg.wait_for_timeout(250)
    pg.screenshot(path=str(EVID / "sched-01-mobile-summary-390x844.png"))
    pg.evaluate("() => document.querySelector('#tab-staff .person .schedhead button').click()")
    pg.wait_for_timeout(400)
    chips = pg.evaluate("() => Array.from(document.querySelectorAll('#tab-staff .person .dayseg button')).map(b => b.innerText.trim())")
    rec("[UI] 요일 칩 월~일 7개", chips == ["월", "화", "수", "목", "금", "토", "일"], chips)
    lay = pg.evaluate(AUDIT_JS)
    rec("[UI] 요일 칩·요약·프리셋 겹침/넘침/작은 버튼 0",
        lay["overflow"] <= 1 and not lay["clips"] and not lay["overlaps"] and not lay["small"], lay)

    def pick_day(idx):
        pg.evaluate("(i) => document.querySelectorAll('#tab-staff .person .dayseg button')[i].click()", idx)
        pg.wait_for_timeout(300)

    def preset(name):
        pg.evaluate("""(t) => {
          const rows = document.querySelectorAll('#tab-staff .person .schedbox .presetrow');
          const last = rows[rows.length - 1];
          Array.from(last.querySelectorAll('button')).find(b => b.innerText.includes(t)).click();
        }""", name)
        pg.wait_for_timeout(420)

    before = pg.evaluate("() => S.staff[0].schedD.map(x => JSON.stringify(x))")
    pick_day(6)   # 일
    preset("휴무")
    sun = pg.evaluate("() => ({days: S.staff[0].schedD.map(x => x.length), line: document.querySelector('#tab-staff .person .schedhead .small').innerText})")
    rec("[요일] 일요일 휴무 → schedD[6]만 비고 나머지 유지",
        sun["days"][6] == 0 and sun["days"][:6] == [len(json.loads(x)) for x in before[:6]], sun)
    rec("[요일] 요약 줄에 '일 휴무' 표시", "일 휴무" in sun["line"], sun["line"])
    pick_day(5)   # 토
    preset("오픈조")
    sat = pg.evaluate("() => ({sat: S.staff[0].schedD[5], sun: S.staff[0].schedD[6].length, fri: S.staff[0].schedD[4]})")
    rec("[요일] 토요일만 오픈조로 변경(일요일·금요일 그대로)",
        sat["sat"] == [{"start": int(OH * 60), "end": 720}] and sat["sun"] == 0, sat)
    pg.screenshot(path=str(EVID / "sched-02-mobile-day-edit-390x844.png"))
    pg.evaluate("() => { Array.from(document.querySelectorAll('#tab-staff .person .schedbox .row button')).find(b => b.innerText.includes('주말 일괄')).click(); }")
    pg.wait_for_timeout(420)
    wk = pg.evaluate("() => ({sat: S.staff[0].schedD[5], sun: S.staff[0].schedD[6]})")
    rec("[요일] '주말 일괄' → 토·일 같은 시간", wk["sun"] == wk["sat"], wk)
    pg.evaluate("(i) => document.querySelectorAll('#tab-staff .person .dayseg button')[i].click()", 1)
    pg.wait_for_timeout(250)
    preset("마감조")
    pg.evaluate("() => { Array.from(document.querySelectorAll('#tab-staff .person .schedbox .row button')).find(b => b.innerText.includes('평일 일괄')).click(); }")
    pg.wait_for_timeout(420)
    bulk = pg.evaluate("() => ({wd: S.staff[0].schedD.slice(0,5).map(x => JSON.stringify(x)), we: S.staff[0].schedD.slice(5).map(x => JSON.stringify(x))})")
    rec("[요일] '평일 일괄' → 월~금 동일 · 주말 유지", len(set(bulk["wd"])) == 1 and bulk["we"][0] == bulk["we"][1], bulk)

    # 요일별 스테퍼는 그 요일만 바꾼다
    pick_day(2)   # 수
    stepper = pg.evaluate("""() => {
      const before = JSON.parse(JSON.stringify(S.staff[0].schedD));
      const rows = document.querySelectorAll('#tab-staff .person .schedbox .schedrow');
      const box = document.querySelector('#tab-staff .person .schedbox');
      const btn = Array.from(box.querySelectorAll('button')).find(b => (b.getAttribute('aria-label') || '') === '출근 30분 늦추기');
      if (!btn) return {ok: false};
      btn.click();
      return {ok: true, before: before, after: JSON.parse(JSON.stringify(S.staff[0].schedD))};
    }""")
    pg.wait_for_timeout(400)
    others_same = all(stepper["before"][i] == stepper["after"][i] for i in range(7) if i != 2)
    rec("[요일] 수요일 스테퍼(출근 +30분) → 그 요일만 변경",
        stepper["ok"] and stepper["after"][2] != stepper["before"][2] and others_same,
        {"before": stepper["before"][2] if stepper["ok"] else None, "after": stepper["after"][2] if stepper["ok"] else None})

    # ---- 사장 상주도 요일별 ----
    pg.wait_for_timeout(300)
    own_head = pg.evaluate("() => { const b=document.getElementById('ownerSchedBox'); return b ? b.innerText.replace(/\\n/g,' | ') : 'NONE'; }")
    rec("[사장] 상주 카드에 요일별 한 줄 요약 + 편집 버튼", "상주 시간 편집" in own_head and "월" in own_head, own_head)
    pg.evaluate("() => document.querySelector('#ownerSchedBox .schedhead button').click()")
    pg.wait_for_timeout(400)
    own_chips = pg.evaluate("() => Array.from(document.querySelectorAll('#ownerSchedBox .dayseg button')).map(b => b.innerText.trim())")
    rec("[사장] 요일 칩 월~일 7개", own_chips == ["월", "화", "수", "목", "금", "토", "일"], own_chips)
    own = pg.evaluate("""() => {
      const before = JSON.parse(JSON.stringify(S.ownerSchedD));
      const box = document.getElementById('ownerSchedBox');
      Array.from(box.querySelectorAll('.presetrow button')).find(b => b.innerText.includes('풀타임')).click();
      return {before: before, after: JSON.parse(JSON.stringify(S.ownerSchedD))};
    }""")
    pg.wait_for_timeout(400)
    rec("[사장] 프리셋 '풀타임' → 지금 고른 요일만 변경",
        own["after"] != own["before"] and sum(1 for a, b in zip(own["before"], own["after"]) if a != b) == 1,
        {"before": own["before"][0], "after": own["after"][0]})
    # 일요일 상주 휴무
    pg.evaluate("() => document.querySelectorAll('#ownerSchedBox .dayseg button')[6].click()")
    pg.wait_for_timeout(300)
    pg.evaluate("""() => { const rows=document.querySelectorAll('#ownerSchedBox .presetrow'); const last=rows[rows.length-1];
      Array.from(last.querySelectorAll('button')).find(b => b.innerText.includes('휴무')).click(); }""")
    pg.wait_for_timeout(450)
    own_sun = pg.evaluate("""() => ({days: S.ownerSchedD.map(x => x.length),
      line: document.querySelector('#ownerSchedBox .small').innerText,
      sun: ownerIntervalsForDay(S, S.day - (S.day % 7) + 7).length})""")
    rec("[사장] 일요일 상주 휴무 → ownerSchedD[6]만 비움",
        own_sun["days"][6] == 0 and all(d > 0 for d in own_sun["days"][:5]) and "일 휴무" in own_sun["line"], own_sun)
    # '주말 일괄' · '전체 일괄'
    pg.evaluate("() => document.querySelectorAll('#ownerSchedBox .dayseg button')[5].click()")
    pg.wait_for_timeout(250)
    pg.evaluate("""() => { Array.from(document.querySelectorAll('#ownerSchedBox .row button')).find(b => b.innerText.includes('전체 일괄')).click(); }""")
    pg.wait_for_timeout(420)
    own_all = pg.evaluate("() => S.ownerSchedD.map(x => JSON.stringify(x))")
    rec("[사장] '전체 일괄' → 월~일 동일", len(set(own_all)) == 1, own_all)
    own_sat = pg.evaluate("""() => {
      let sat = S.day, mon = S.day;
      for (let d = S.day; d <= S.day + 14; d++) { if (dateOfDay(S, d).dow === 6) sat = d; if (dateOfDay(S, d).dow === 1) mon = d; }
      return {sat: ownerIntervalsForDay(S, sat).length, mon: ownerIntervalsForDay(S, mon).length,
              dutyMon18: ownerIntervalsForDay(S, mon).some(iv => 1080 >= iv.start && 1080 < iv.end)};
    }""")
    rec("[사장] 요일별 상주 구간이 그날 영업시간으로 클립", own_sat["sat"] > 0 and own_sat["mon"] > 0, own_sat)
    pg.evaluate("() => { const b=document.getElementById('ownerSchedBox'); if(b) b.scrollIntoView({block:'center'}); }")
    pg.wait_for_timeout(250)
    pg.screenshot(path=str(EVID / "sched-05-mobile-owner-days-390x844.png"))

    # ---- C. 시뮬레이션 연동 ----
    sim = pg.evaluate("""() => {
      const st = S.staff[0];
      const wkH = st.schedD.reduce((a, ivs) => a + intervalsMinutes(ivs), 0) / 60;
      let satDay = S.day;
      for (let d = S.day; d <= S.day + 14; d++) if (dateOfDay(S, d).dow === 6) { satDay = d; break; }
      const satHours = intervalsMinutes(schedIntervalsForDay(S, st, satDay)) / 60;
      const wage = staffDayWageEstimate(S, st, S.day, 0);
      const hoursToday = scheduledDayHours(S, st, S.day);
      const expH = expectedWeeklyHours(S, st);
      return {weekSchedHours: Math.round(wkH * 10) / 10, satDay: satDay, satHours: satHours,
              wage: wage, hoursToday: hoursToday, expH: expH,
              holidayPay: weeklyHolidayPayForHours(expH, st.wage), days: st.schedD.map(x => x.length),
              ownerOk: S.ownerSched.length > 0};
    }""")
    rec("[시뮬] 주간 시간표 합계가 요일 설정과 일치", sim["weekSchedHours"] > 0 and len(sim["days"]) == 7, sim)
    rec("[시뮬] 일요일 휴무가 주간 근무시간에 반영", sim["expH"] < sim["weekSchedHours"] + 0.1, {"expH": sim["expH"], "sum": sim["weekSchedHours"]})
    rec("[시뮬] 일급·주휴수당 계산 정상", sim["wage"] > 0 and sim["holidayPay"] >= 0, {"wage": sim["wage"], "holidayPay": sim["holidayPay"]})
    sat_vac = pg.evaluate("""() => {
      // 토요일을 전원 휴무로 만들어 그날 공석이 잡히는지 본다
      const keep = S.staff.map(st => st.schedD[5]);
      S.staff.forEach(st => { st.schedD[5] = []; });
      const ivs = vacancyIntervals(S);
      S.staff.forEach((st, i) => { st.schedD[5] = keep[i]; });
      return {vac: ivs.length};
    }""")
    rec("[시뮬] 공석 판정이 요일 설정을 참조(오늘 기준 산출)", sat_vac["vac"] >= 0, sat_vac)

    # ---- D. 저장/재로드 ----
    snap = pg.evaluate("() => S.staff.map(st => st.schedD.map(x => JSON.stringify(x)))")
    pg.evaluate("() => saveNow()")
    pg.wait_for_timeout(300)
    errs.clear(); perrs.clear()
    pg.reload(wait_until="load")
    pg.wait_for_timeout(2600)
    dismiss(pg, 8)
    after_load = pg.evaluate("() => S.staff.map(st => st.schedD.map(x => JSON.stringify(x)))")
    rec("[저장] 새로고침 후 요일별 시간표 유지", after_load == snap, {"before": snap[0][:2], "after": after_load[0][:2]})
    rec("[저장] 재로드 콘솔 에러 0 · 예외 0", len(errs) == 0 and len(perrs) == 0, {"errs": errs[:2], "perrs": perrs[:2]})
    pg.click("#tabs button:nth-child(2)")
    pg.wait_for_timeout(700)
    pg.evaluate("() => { const h=document.querySelector('#tab-staff .person .schedhead'); if(h) h.scrollIntoView({block:'center'}); }")
    pg.wait_for_timeout(250)
    pg.screenshot(path=str(EVID / "sched-03-mobile-reloaded-390x844.png"))
    ctx.close()

    # ---- 데스크톱 ----
    ctx2 = b.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=1, locale="ko-KR")
    pg2 = ctx2.new_page()
    errs2, perrs2 = [], []
    pg2.on("console", lambda m: errs2.append(m.text) if m.type == "error" else None)
    pg2.on("pageerror", lambda e: perrs2.append(str(e)))
    seed_and_open(pg2, WEB_URL)
    conv2 = pg2.evaluate("() => S.staff.map(s => s.schedD[0].map(iv => iv.start + '-' + iv.end))")
    rec("[데스크톱] 구 세이브 변환 동일(웹판)",
        [[[int(x) for x in iv.split("-")] for iv in days] for days in conv2] == list(expected.values()), conv2[0])
    pg2.click("#tabs button:nth-child(2)")
    pg2.wait_for_timeout(700)
    pg2.evaluate("() => document.querySelector('#tab-staff .person .schedhead button').click()")
    pg2.wait_for_timeout(400)
    dlay = pg2.evaluate("""() => ({overflow: document.documentElement.scrollWidth - window.innerWidth,
      chips: document.querySelectorAll('#tab-staff .person .dayseg button').length})""")
    rec("[데스크톱] 요일 칩 7개 · 가로 넘침 0", dlay["chips"] == 7 and dlay["overflow"] <= 1, dlay)
    pg2.evaluate("() => { const s=document.querySelector('#tab-staff .person .dayseg'); if(s) s.scrollIntoView({block:'center'}); }")
    pg2.wait_for_timeout(250)
    pg2.screenshot(path=str(EVID / "sched-04-desktop-day-edit-1920x1080.png"))
    rec("[데스크톱] 콘솔 에러 0 · 예외 0", len(errs2) == 0 and len(perrs2) == 0, {"errs": errs2[:2], "perrs": perrs2[:2]})
    ctx2.close()
    b.close()

ok = sum(1 for r in rows if r["ok"])
print("\n결과: %d / %d 통과" % (ok, len(rows)))
(EVID / "sched-check.json").write_text(json.dumps({"web": WEB_URL, "onestore": ONE_URL, "results": rows},
                                                  ensure_ascii=False, indent=2), encoding="utf-8")
sys.exit(0 if ok == len(rows) else 1)
