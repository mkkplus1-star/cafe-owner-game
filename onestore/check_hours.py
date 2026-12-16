#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《카페 사장 키우기》 영업시간 30분 단위 개편 검증 — 라이브 URL을 실제 브라우저로 띄워 확인한다.

    python3 onestore/check_hours.py [WEB_URL] [ONESTORE_URL] [세이브픽스처]

확인:
  A. 구 세이브(정수 시간) 호환 — 07:00~22:00 그대로, 타임라인 15행, 정산 정상
  B. 30분 단위 조절 UI (모바일 390×844) — .schedgrp 스테퍼 배치·겹침·잘림·줄바꿈 0
  C. 07:30~21:30 적용 연동 — 개점 07:30 · 마감 21:30 정산 · 스케줄 클립 · 공석 · 타임라인 · 고정비
  D. 허용 범위(오픈 05:00~10:00 · 마감 18:00~23:00 · 최소 6시간)와 저장/재로드
결과: onestore/evidence/hours-check.json · hours-0*.png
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
FIXTURE = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else EVID / "legacy-save-v1-sample.json"
SAVE_KEY = "cafeSajangSaveV1"

rows = []


def rec(name, ok, detail=""):
    rows.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("OK   " if ok else "FAIL ") + name + ((" — " + str(detail)) if detail != "" else ""))


legacy = json.loads(FIXTURE.read_text(encoding="utf-8"))
LEG_OPEN = legacy.get("openHour", 7)
LEG_CLOSE = legacy.get("closeHour", 22)

CARD_JS = r"""() => {
  const card = document.getElementById('hoursCard');
  if (!card) return {found: false};
  const cr = card.getBoundingClientRect();
  const out = {found: true, overflow: document.documentElement.scrollWidth - window.innerWidth,
               groups: [], rows: [], overlaps: [], outOfBox: [], smallBtns: [], texts: [], labels: [],
               wrapGroups: [], textClip: []};
  const vis = el => { const cs = getComputedStyle(el), r = el.getBoundingClientRect();
    return cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 0 && r.height > 0; };
  const kids = Array.from(card.querySelectorAll('.schedrow')).map(row => {
    const r = row.getBoundingClientRect();
    const items = Array.from(row.children).filter(vis).map(el => {
      const b = el.getBoundingClientRect();
      return {el, tag: el.tagName, cls: String(el.className || ''), txt: (el.innerText || '').replace(/\s+/g, ' ').trim(),
              r: {left: b.left, right: b.right, top: b.top, bottom: b.bottom, width: b.width, height: b.height}};
    });
    for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++) {
      const a = items[i].r, b = items[j].r;
      const ix = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const iy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (ix > 1 && iy > 1) out.overlaps.push({a: items[i].txt, b: items[j].txt});
    }
    items.forEach(it => {
      if (it.r.left < cr.left - 1 || it.r.right > cr.right + 1 || it.r.right > window.innerWidth + 1)
        out.outOfBox.push({txt: it.txt, cls: it.cls, left: Math.round(it.r.left), right: Math.round(it.r.right)});
      if (it.el.scrollWidth > it.el.clientWidth + 1)
        out.textClip.push({txt: it.txt, cls: it.cls, sw: it.el.scrollWidth, cw: it.el.clientWidth});
    });
    out.rows.push({txt: items.map(x => x.txt).join(' | '), height: Math.round(r.height),
                   lineCount: new Set(items.map(x => Math.round((x.r.top + x.r.bottom) / 2))).size});
    return items;
  });
  Array.from(card.querySelectorAll('.schedgrp')).forEach(g => {
    const gk = Array.from(g.children).filter(vis);
    const lines = new Set(gk.map(el => Math.round((el.getBoundingClientRect().top + el.getBoundingClientRect().bottom) / 2)));
    out.groups.push({txt: (g.innerText || '').replace(/\s+/g, ' ').trim(), lines: lines.size,
                     w: Math.round(g.getBoundingClientRect().width)});
    if (lines.size !== 1) out.wrapGroups.push((g.innerText || '').replace(/\s+/g, ' ').trim());
  });
  Array.from(card.querySelectorAll('button')).forEach(b => {
    const r = b.getBoundingClientRect();
    out.labels.push(b.getAttribute('aria-label') || (b.innerText || '').trim());
    if (r.width + 0.5 < 32 || r.height + 0.5 < 30)
      out.smallBtns.push({txt: b.getAttribute('aria-label') || b.innerText, w: Math.round(r.width), h: Math.round(r.height)});
  });
  out.stepperTimes = Array.from(card.querySelectorAll('.schedtime')).map(e => (e.innerText || '').trim());
  out.texts = (card.innerText || '').split('\n').map(s => s.trim()).filter(Boolean);
  return out;
}"""


def audit_card(pg, label):
    lay = pg.evaluate(CARD_JS)
    rec(f"[{label}] 운영 시간 카드 존재", lay.get("found") is True, lay.get("found"))
    if not lay.get("found"):
        return lay
    rec(f"[{label}] 가로 넘침 0", lay["overflow"] <= 1, lay["overflow"])
    rec(f"[{label}] 요소 겹침 0", len(lay["overlaps"]) == 0, lay["overlaps"][:3])
    rec(f"[{label}] 카드·화면 밖 이탈 0", len(lay["outOfBox"]) == 0, lay["outOfBox"][:3])
    rec(f"[{label}] 텍스트 잘림 0", len(lay["textClip"]) == 0, lay["textClip"][:3])
    rec(f"[{label}] 버튼 최소 크기(≥32×30) 미달 0", len(lay["smallBtns"]) == 0, lay["smallBtns"][:3])
    rec(f"[{label}] 오픈/마감 스테퍼 그룹 2개", len(lay["groups"]) == 2, lay["groups"])
    rec(f"[{label}] 스테퍼 그룹 안 줄바꿈 0", len(lay["wrapGroups"]) == 0, lay["wrapGroups"])
    rec(f"[{label}] 스테퍼 4버튼(−/+/−/+) 존재", len(lay["labels"]) >= 4, lay["labels"][:6])
    rec(f"[{label}] 시각 표시 HH:MM 형식", all(len(t) == 5 and t[2] == ":" for t in lay["stepperTimes"]),
        lay["stepperTimes"])
    print(f"    [{label}] rows: " + " / ".join(f"{r['txt']}({r['lineCount']}줄)" for r in lay["rows"]))
    return lay



def dismiss_modals(pg, limit=10):
    for _ in range(limit):
        if not pg.evaluate("document.getElementById('modalWrap').classList.contains('on')"):
            return
        btn = pg.query_selector("#modalBox .choices button")
        if not btn:
            return
        btn.click()
        pg.wait_for_timeout(220)


def seed_and_open(ctx, pg, target_url):
    """같은 오리진의 빈 페이지에서 구 세이브를 심은 뒤 게임 페이지로 이동한다.
    (add_init_script 로 심으면 reload 마다 세이브를 되돌려 저장 검증이 불가능하다.)"""
    from urllib.parse import urlparse
    origin = "{0.scheme}://{0.netloc}".format(urlparse(target_url))
    pg.goto(origin + "/privacy.html", wait_until="domcontentloaded")
    pg.evaluate("([k, v]) => { try { localStorage.setItem(k, v); } catch (e) {} }",
                [SAVE_KEY, json.dumps(legacy, ensure_ascii=False)])
    pg.goto(target_url, wait_until="load")


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])

    # ============ A~D: 원스토어 라이브 · 모바일 390×844 · 구 세이브 ============
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR",
                        is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs, perrs = [], []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: perrs.append(str(e)))
    seed_and_open(ctx, pg, ONE_URL)
    pg.wait_for_timeout(2800)
    dismiss_modals(pg)
    pg.click("#tabs button:nth-child(1)")
    pg.wait_for_timeout(600)

    # A. 구 세이브(정수 시간) 호환
    a = pg.evaluate("""() => ({
      openHour: S.openHour, closeHour: S.closeHour,
      pendingOpen: S.pendingOpen, pendingClose: S.pendingClose,
      clock: S.clockMin, openText: hourText(S.openHour) + '~' + hourText(S.closeHour),
      timeline: coverageTimeline(S).length, tlFirst: coverageTimeline(S)[0].start,
      tlLast: coverageTimeline(S)[coverageTimeline(S).length - 1].end,
      hasHelpers: ['normalizeHours','hourText','openMinOf','closeMinOf','hourChanged'].every(k => typeof window[k] === 'function')
    })""")
    rec("[구세이브] openHour 7 · closeHour 22 그대로 유지", a["openHour"] == LEG_OPEN and a["closeHour"] == LEG_CLOSE,
        {"open": a["openHour"], "close": a["closeHour"], "fixture": [LEG_OPEN, LEG_CLOSE]})
    rec("[구세이브] pending 도 7/22 (변경 없음)", a["pendingOpen"] == LEG_OPEN and a["pendingClose"] == LEG_CLOSE,
        [a["pendingOpen"], a["pendingClose"]])
    rec("[구세이브] 표시 07:00~22:00", a["openText"] == "07:00~22:00", a["openText"])
    rec("[구세이브] 타임라인 15행(07:00~22:00)", a["timeline"] == 15 and a["tlFirst"] == 420 and a["tlLast"] == 1320,
        {"rows": a["timeline"], "first": a["tlFirst"], "last": a["tlLast"]})
    rec("[헬퍼] normalizeHours·hourText·openMinOf·closeMinOf·hourChanged 노출", a["hasHelpers"], a["hasHelpers"])
    lay_default = audit_card(pg, "모바일 390×844 · 기본")
    rec("[UI] 변경 없을 때는 '영업 07:00~22:00 · 15시간' 한 줄",
        any(r["txt"].startswith("영업") and "07:00~22:00" in r["txt"] for r in lay_default["rows"]),
        [r["txt"] for r in lay_default["rows"]])
    pg.evaluate("document.getElementById('hoursCard').scrollIntoView({block:'center'})")
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(EVID / "hours-01-mobile-default-390x844.png"))

    # B. 30분 단위 조절 UI
    card = pg.query_selector("#hoursCard")
    card.query_selector('button[aria-label="오픈 30분 늦추기"]').click()
    pg.wait_for_timeout(420)
    card = pg.query_selector("#hoursCard")
    card.query_selector('button[aria-label="마감 30분 앞당기기"]').click()
    pg.wait_for_timeout(420)
    b1 = pg.evaluate("""() => ({pendingOpen: S.pendingOpen, pendingClose: S.pendingClose,
      openHour: S.openHour, closeHour: S.closeHour,
      times: Array.from(document.querySelectorAll('#hoursCard .schedtime')).map(e => e.innerText.trim()),
      changed: hourChanged(S),
      cardText: (document.getElementById('hoursCard').innerText || '')})""")
    rec("[30분] 오픈 + 1회 → pendingOpen 7.5 (07:30)", b1["pendingOpen"] == 7.5, b1["pendingOpen"])
    rec("[30분] 마감 − 1회 → pendingClose 21.5 (21:30)", b1["pendingClose"] == 21.5, b1["pendingClose"])
    rec("[30분] 스테퍼 표시 07:30 / 21:30", b1["times"] == ["07:30", "21:30"], b1["times"])
    rec("[30분] 변경 전에는 적용 전(오늘 07:00~22:00 유지)", b1["openHour"] == LEG_OPEN and b1["closeHour"] == LEG_CLOSE,
        [b1["openHour"], b1["closeHour"]])
    rec("[30분] '다음 날 07:30~21:30 · 14시간' 표시",
        "07:30~21:30" in b1["cardText"] and "14시간" in b1["cardText"],
        [l for l in b1["cardText"].split("\n") if "07:30" in l or "14시간" in l])
    rec("[30분] '오늘 07:00~22:00' 병기", "오늘" in b1["cardText"] and "07:00~22:00" in b1["cardText"],
        [l for l in b1["cardText"].split("\n") if "오늘" in l])
    lay_changed = audit_card(pg, "모바일 390×844 · 30분 변경")
    pg.evaluate("document.getElementById('hoursCard').scrollIntoView({block:'center'})")
    pg.wait_for_timeout(250)
    pg.screenshot(path=str(EVID / "hours-02-mobile-halfhour-390x844.png"))

    # C. 적용·연동 (다음 날 = startDay)
    c = pg.evaluate("""() => {
      const out = {};
      // 07:30~21:30 적용
      startDay(S, Math.random, false);
      out.applied = {openHour: S.openHour, closeHour: S.closeHour, clock: S.clockMin};
      out.openMin = openMinOf(S); out.closeMin = closeMinOf(S);
      // 알바 스케줄: 영업시간에 맞춘 프리셋
      const st = S.staff[0];
      st.sched = presetIntervals('open', S.pendingOpen, S.pendingClose);
      st.schedWk = null;
      out.openPreset = JSON.parse(JSON.stringify(st.sched));
      out.closePreset = JSON.parse(JSON.stringify(presetIntervals('close', S.pendingOpen, S.pendingClose)));
      out.midPreset = JSON.parse(JSON.stringify(presetIntervals('mid', S.pendingOpen, S.pendingClose)));
      // 오늘 실제 근무 구간(영업시간 클립)
      out.clip = JSON.parse(JSON.stringify(schedIntervalsForDay(S, st, S.day)));
      // 사장 상주: 마감조 → 21:30까지
      S.ownerSched = presetIntervals('close', S.pendingOpen, S.pendingClose); ensureOwnerSched(S);
      out.ownerSched = JSON.parse(JSON.stringify(S.ownerSched));
      // 공석 구간이 영업시간 안에서만 잡히는지
      S.staff.forEach(s2 => { s2.sched = presetIntervals('open', S.pendingOpen, S.pendingClose); s2.schedWk = null; });
      out.vacancy = JSON.parse(JSON.stringify(vacancyIntervals(S)));
      // 타임라인
      const tl = coverageTimeline(S);
      out.timeline = {rows: tl.length, first: tl[0].start, last: tl[tl.length - 1].end,
                      hours: tl.map(x => x.start + '-' + x.end)};
      // 인건비: 07:30~12:00(4.5시간) 근무 알바 일급
      const w1 = st.wage;
      st.sched = [{start: 450, end: 720}]; st.attendance = {}; st.weekWorkMin = 0;
      out.wageHalfHour = staffDayWageEstimate(S, st, S.day, 0);
      out.wageHalfHourExpect = Math.round(w1 * 4.5);
      out.schedSummary = schedSummary(schedIntervalsForDay(S, st, S.day));
      // 고정비: 30분 짧아진 영업시간 반영
      const keepO = S.openHour, keepC = S.closeHour;
      const fx145 = fixedCostsDaily(S).total;
      S.closeHour = 22; const fx15 = fixedCostsDaily(S).total;
      S.closeHour = keepC; S.openHour = keepO;
      out.fixed = {h145: fx145, h15: fx15};
      return out;
    }""")
    rec("[적용] startDay → openHour 7.5 · clockMin 450 (07:30 개점)",
        c["applied"]["openHour"] == 7.5 and c["applied"]["clock"] == 450 and c["openMin"] == 450 and c["closeMin"] == 1290,
        c["applied"])
    rec("[적용] 오픈조 프리셋 = 07:30~12:00", c["openPreset"] == [{"start": 450, "end": 720}], c["openPreset"])
    rec("[적용] 마감조 프리셋 = 17:00~21:30", c["closePreset"] == [{"start": 1020, "end": 1290}], c["closePreset"])
    rec("[적용] 미들조 프리셋 = 12:00~17:00", c["midPreset"] == [{"start": 720, "end": 1020}], c["midPreset"])
    rec("[적용] 사장 상주 마감조 = 17:00~21:30", c["ownerSched"] == [{"start": 1020, "end": 1290}], c["ownerSched"])
    rec("[적용] 타임라인 14행 · 07:30 시작 · 21:30 종료",
        c["timeline"]["rows"] == 14 and c["timeline"]["first"] == 450 and c["timeline"]["last"] == 1290,
        {k: c["timeline"][k] for k in ("rows", "first", "last")})
    rec("[적용] 타임라인 1시간 간격(마지막 칸 21:30 종료)",
        c["timeline"]["hours"][:3] == ["450-510", "510-570", "570-630"]
        and c["timeline"]["hours"][-1] == "1230-1290", c["timeline"]["hours"])
    rec("[적용] 공석 구간이 07:30~21:30 안에서만 산출",
        all(450 <= iv["start"] and iv["end"] <= 1290 for iv in c["vacancy"]), c["vacancy"][:3])
    rec("[적용] 07:30~12:00(4.5시간) 일급 = 시급×4.5",
        c["wageHalfHour"] == c["wageHalfHourExpect"], {"got": c["wageHalfHour"], "expect": c["wageHalfHourExpect"]})
    rec("[적용] 근무 요약 07:30~12:00 (4.5시간)", c["schedSummary"].startswith("07:30~12:00"),
        c["schedSummary"])
    rec("[적용] 고정비: 30분 짧은 영업(14.5h) < 15h", c["fixed"]["h145"] < c["fixed"]["h15"], c["fixed"])

    # C-2. 하루 시뮬레이션: 07:30 개점 → 21:30 정산
    d = pg.evaluate("""() => {
      S.staff.forEach(s2 => { s2.sched = [{start: 450, end: 1290}]; s2.schedWk = null; s2.attendance = {}; });
      S.ownerSched = [{start: 450, end: 1290}]; ensureOwnerSched(S);
      const d0 = S.day; let steps = 0, lastClock = S.clockMin, midCheck = null;
      while (S.day === d0 && steps < 2000) {
        lastClock = S.clockMin;
        if (steps === 0) midCheck = S.clockMin;
        stepGame(S, 1, Math.random, []);
        steps++;
      }
      return {start: midCheck, endAt: lastClock + 1, steps: steps, dayAfter: S.day, d0: d0,
              nextClock: S.clockMin, nextOpen: openMinOf(S), report: S.lastReport ? S.lastReport.day : null,
              revenue: S.lastReport ? S.lastReport.revenue : 0, wages: S.lastReport ? S.lastReport.wages : 0};
    }""")
    rec("[시뮬] 07:30 개점(clockMin 450)에서 시작", d["start"] == 450, d["start"])
    rec("[시뮬] 21:30(1290분)에 정산 — 그 전에 끝나지 않음", d["endAt"] == 1290 and d["steps"] == 840,
        {"endAt": d["endAt"], "steps": d["steps"]})
    rec("[시뮬] 다음 날도 07:30 개점", d["nextClock"] == 450 and d["nextOpen"] == 450, d["nextClock"])
    rec("[시뮬] 정산 리포트 생성·매출/인건비 계산", (d["report"] is not None) and d["revenue"] >= 0 and d["wages"] >= 0, d)

    # D. 허용 범위·저장/재로드
    e = pg.evaluate("""() => {
      const out = {};
      S.pendingOpen = 7.5; S.pendingClose = 21.5;
      for (let i = 0; i < 40; i++) act('openHour', -1);
      out.openMin = S.pendingOpen;
      for (let i = 0; i < 40; i++) act('closeHour', 1);
      out.closeMax = S.pendingClose;
      for (let i = 0; i < 40; i++) act('openHour', 1);
      out.openMax = S.pendingOpen;
      for (let i = 0; i < 40; i++) act('closeHour', -1);
      out.closeMin = S.pendingClose;
      out.spanMin = Math.round((S.pendingClose - S.pendingOpen) * 60);
      out.grid = [S.pendingOpen, S.pendingClose].every(v => Math.abs(v * 2 - Math.round(v * 2)) < 1e-9);
      return out;
    }""")
    rec("[범위] 오픈 최소 05:00", e["openMin"] == 5, e["openMin"]),
    rec("[범위] 마감 최대 23:00", e["closeMax"] == 23, e["closeMax"])
    rec("[범위] 오픈 최대 10:00", e["openMax"] == 10, e["openMax"])
    rec("[범위] 마감 최소 18:00", e["closeMin"] == 18, e["closeMin"])
    rec("[범위] 30분 격자 유지", e["grid"] is True, [e["openMin"], e["closeMax"]])

    pg.evaluate("""() => { S.pendingOpen = 7.5; S.pendingClose = 21.5; startDay(S, Math.random, false);
      S.pendingOpen = 8; S.pendingClose = 23; saveNow(); }""")
    pg.wait_for_timeout(400)
    saved = pg.evaluate("() => JSON.parse(localStorage.getItem(%s))" % json.dumps(SAVE_KEY))
    rec("[저장] 세이브에 8 / 23 (30분·정수 혼용) 저장",
        saved.get("pendingOpen") == 8 and saved.get("pendingClose") == 23
        and saved.get("openHour") == 7.5 and saved.get("closeHour") == 21.5,
        {k: saved.get(k) for k in ("openHour", "closeHour", "pendingOpen", "pendingClose")})

    errs.clear(); perrs.clear()
    pg.reload(wait_until="load")
    pg.wait_for_timeout(2600)
    dismiss_modals(pg)
    r = pg.evaluate("""() => ({openHour: S.openHour, closeHour: S.closeHour, pendingOpen: S.pendingOpen,
      pendingClose: S.pendingClose, clock: S.clockMin, text: hourText(S.openHour) + '~' + hourText(S.closeHour),
      timeline: coverageTimeline(S).length})""")
    rec("[재로드] 30분 영업시간 그대로 복원(07:30~21:30 · 다음 날 08:00~23:00)",
        r["openHour"] == 7.5 and r["closeHour"] == 21.5 and r["pendingOpen"] == 8 and r["pendingClose"] == 23,
        r)
    rec("[재로드] 표시·타임라인 정상(07:30~21:30 · 14행)", r["text"] == "07:30~21:30" and r["timeline"] == 14, r)
    pg.click("#tabs button:nth-child(1)")
    pg.wait_for_timeout(700)
    pg.evaluate("document.getElementById('hoursCard').scrollIntoView({block:'center'})")
    pg.wait_for_timeout(250)
    pg.screenshot(path=str(EVID / "hours-03-mobile-reloaded-390x844.png"))
    lay_reload = audit_card(pg, "모바일 390×844 · 재로드")

    # 알바 탭: 30분 영업시간에 맞춘 스케줄 편집기 배치 유지
    pg.click("#tabs button:nth-child(2)")
    pg.wait_for_timeout(800)
    pg.evaluate("window.scrollTo(0,0)")
    pg.wait_for_timeout(250)
    pg.screenshot(path=str(EVID / "hours-04-mobile-staff-tab-390x844.png"))
    staff_ui = pg.evaluate("""() => ({
      stepbtns: document.querySelectorAll('#tab-staff .stepbtn').length,
      boxes: document.querySelectorAll('#tab-staff .schedbox').length,
      timeline: document.querySelectorAll('#tab-staff .tlrow').length,
      ownerSummary: (document.getElementById('tab-staff').innerText.match(/현재: [0-9:]+~[0-9:]+/) || [''])[0],
      overflow: document.documentElement.scrollWidth - window.innerWidth
    })""")
    rec("[알바탭] 스케줄 편집·타임라인 유지(스케줄 박스 6 · 30분 스테퍼 · 가로 넘침 0)",
        staff_ui["boxes"] == 6 and staff_ui["stepbtns"] >= 16 and staff_ui["overflow"] <= 1, staff_ui)

    # 영업시간 밖으로 잡힌 근무 구간 안내(구 세이브 07:00 스케줄 + 08:00 오픈)
    hint = pg.evaluate("""() => {
      const box = document.querySelectorAll('#tab-staff .schedbox')[1];
      if (!box) return {found: false};
      const br = box.getBoundingClientRect();
      const over = Array.from(box.querySelectorAll('.schedrow > *')).filter(el => {
        const r = el.getBoundingClientRect();
        return r.width > 0 && (r.right > br.right + 1 || r.left < br.left - 1);
      }).map(el => (el.innerText || '').slice(0, 20));
      return {found: true, text: (box.innerText || ''),
              hint: (box.innerText || '').includes('밖 구간은 근무'),
              overflow: document.documentElement.scrollWidth - window.innerWidth,
              outside: over};
    }""")
    rec("[알바 스케줄] 영업시간 밖 구간 안내 문구 표시(07:00 출근 · 08:00 오픈)",
        hint.get("hint") is True, [l for l in (hint.get("text") or "").split("\n") if "밖 구간" in l][:1])
    rec("[알바 스케줄] 안내 문구 삽입 후에도 박스 밖 이탈 0", len(hint.get("outside") or []) == 0 and hint["overflow"] <= 1,
        {"overflow": hint["overflow"], "outside": (hint.get("outside") or [])[:3]})
    pg.evaluate("document.querySelectorAll('#tab-staff .schedbox')[1].scrollIntoView({block:'center'})")
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(EVID / "hours-05-mobile-sched-outside-hours-390x844.png"))
    rec("[모바일] 콘솔 에러 0 · 페이지 예외 0", len(errs) == 0 and len(perrs) == 0,
        {"errs": errs[:3], "perrs": perrs[:3]})
    ctx.close()

    # ============ 웹판(데스크톱 1920×1080) 확인 ============
    ctx2 = b.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=1, locale="ko-KR")
    pg2 = ctx2.new_page()
    errs2, perrs2 = [], []
    pg2.on("console", lambda m: errs2.append(m.text) if m.type == "error" else None)
    pg2.on("pageerror", lambda e: perrs2.append(str(e)))
    seed_and_open(ctx2, pg2, WEB_URL)
    pg2.wait_for_timeout(2800)
    dismiss_modals(pg2)
    pg2.click("#tabs button:nth-child(1)")
    pg2.wait_for_timeout(700)
    w = pg2.evaluate("""() => ({openHour: S.openHour, closeHour: S.closeHour,
      timeline: coverageTimeline(S).length, text: hourText(S.openHour) + '~' + hourText(S.closeHour)})""")
    rec("[데스크톱] 구 세이브 07:00~22:00 · 타임라인 15행(웹판 동일)",
        w["openHour"] == LEG_OPEN and w["closeHour"] == LEG_CLOSE and w["timeline"] == 15, w)
    lay_desk = audit_card(pg2, "데스크톱 1920×1080")
    pg2.evaluate("document.getElementById('hoursCard').scrollIntoView({block:'center'})")
    pg2.wait_for_timeout(300)
    pg2.screenshot(path=str(EVID / "hours-06-desktop-default-1920x1080.png"))
    pg2.query_selector('#hoursCard button[aria-label="오픈 30분 늦추기"]').click()
    pg2.wait_for_timeout(350)
    pg2.query_selector('#hoursCard button[aria-label="마감 30분 앞당기기"]').click()
    pg2.wait_for_timeout(350)
    w2 = pg2.evaluate("""() => ({o: S.pendingOpen, c: S.pendingClose,
      times: Array.from(document.querySelectorAll('#hoursCard .schedtime')).map(e => e.innerText.trim())})""")
    rec("[데스크톱] 스테퍼 클릭 → 07:30 / 21:30", w2["o"] == 7.5 and w2["c"] == 21.5 and w2["times"] == ["07:30", "21:30"], w2)
    lay_desk2 = audit_card(pg2, "데스크톱 1920×1080 · 30분 변경")
    pg2.evaluate("document.getElementById('hoursCard').scrollIntoView({block:'center'})")
    pg2.wait_for_timeout(250)
    pg2.screenshot(path=str(EVID / "hours-07-desktop-halfhour-1920x1080.png"))
    rec("[데스크톱] 콘솔 에러 0 · 페이지 예외 0", len(errs2) == 0 and len(perrs2) == 0,
        {"errs": errs2[:2], "perrs": perrs2[:2]})
    ctx2.close()
    b.close()

ok = sum(1 for r in rows if r["ok"])
print("\n결과: %d / %d 통과" % (ok, len(rows)))
out = {"webUrl": WEB_URL, "onestoreUrl": ONE_URL, "fixture": str(FIXTURE),
       "legacyHours": [LEG_OPEN, LEG_CLOSE],
       "default": a, "halfHour": b1, "applied": c, "simulation": d, "range": e, "reload": r,
       "layout": {"mobileDefault": lay_default, "mobileChanged": lay_changed, "mobileReload": lay_reload,
                  "desktopDefault": lay_desk, "desktopChanged": lay_desk2},
       "results": rows}
(EVID / "hours-check.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
sys.exit(0 if ok == len(rows) else 1)
