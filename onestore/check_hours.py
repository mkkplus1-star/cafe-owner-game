#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《카페 사장 키우기》 영업시간 평일/주말 분리 검증 — 라이브 URL을 실제 브라우저로 띄워 확인.

    python3 onestore/check_hours.py [WEB_URL] [ONESTORE_URL] [세이브픽스처]

확인
  A. 구 세이브(단일 07:00~22:00) 호환 — 평일·주말 모두 07:00~22:00, 타임라인 15행
  B. 30분 단위 평일/주말 조절 UI(모바일 390×844) — 두 유형 칩·스테퍼·겹침/넘침 0
  C. 적용 연동 — 주말(토·일)과 평일(월)에 각각 다른 영업시간, 프리셋 클립·공석·타임라인·고정비
  D. 허용 범위(오픈 05:00~10:00 · 마감 18:00~23:00 · 최소 6시간)와 저장/재로드
결과: onestore/evidence/hours-check.json · hours-*.png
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
LEG_OPEN = legacy.get("openHour", 7)
LEG_CLOSE = legacy.get("closeHour", 22)

CARD_JS = r"""() => {
  const card = document.getElementById('hoursCard');
  if (!card) return {found: false};
  const cr = card.getBoundingClientRect();
  const out = {found: true, overflow: document.documentElement.scrollWidth - window.innerWidth,
               overlaps: [], outOfBox: [], smallBtns: [], clip: [],
               types: Array.from(card.querySelectorAll('.typeseg button')).map(b => b.innerText.replace(/\n/g, ' ')),
               times: Array.from(card.querySelectorAll('.schedtime')).map(e => e.innerText.trim())};
  const items = Array.from(card.querySelectorAll('.schedrow > *, .typeseg button'));
  items.forEach(el => {
    const r = el.getBoundingClientRect();
    if (el.tagName === 'BUTTON' && (r.width + 0.5 < 28 || r.height + 0.5 < 24))
      out.smallBtns.push({t: (el.innerText || '').trim().slice(0, 10), w: Math.round(r.width), h: Math.round(r.height)});
    if (r.right > cr.right + 1 || r.left < cr.left - 1) out.outOfBox.push((el.innerText || '').trim().slice(0, 10));
    if (el.scrollWidth > el.clientWidth + 1) out.clip.push((el.innerText || '').trim().slice(0, 10));
  });
  for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++) {
    const a = items[i].getBoundingClientRect(), b = items[j].getBoundingClientRect();
    if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 0.5 &&
        Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 0.5 &&
        !items[i].contains(items[j]) && !items[j].contains(items[i]))
      out.overlaps.push([(items[i].innerText || '').trim().slice(0, 8), (items[j].innerText || '').trim().slice(0, 8)]);
  }
  return out;
}"""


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


def audit(pg, label):
    lay = pg.evaluate(CARD_JS)
    rec(f"[{label}] 운영 시간 카드 존재", lay.get("found") is True, lay.get("found"))
    if not lay.get("found"):
        return lay
    rec(f"[{label}] 가로 넘침 0", lay["overflow"] <= 1, lay["overflow"])
    rec(f"[{label}] 요소 겹침 0", len(lay["overlaps"]) == 0, lay["overlaps"][:3])
    rec(f"[{label}] 카드 밖 이탈 0", len(lay["outOfBox"]) == 0, lay["outOfBox"][:3])
    rec(f"[{label}] 텍스트 잘림 0", len(lay["clip"]) == 0, lay["clip"][:3])
    rec(f"[{label}] 손가락 크기 미달 버튼 0", len(lay["smallBtns"]) == 0, lay["smallBtns"][:3])
    rec(f"[{label}] 평일·주말 두 유형 칩", len(lay["types"]) == 2, lay["types"])
    return lay


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR",
                        is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs, perrs = [], []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: perrs.append(str(e)))
    seed_and_open(pg, ONE_URL)

    # ---- A. 구 세이브 호환 ----
    a = pg.evaluate("""() => ({hwd: S.hoursWd, hwe: S.hoursWe, open: S.openHour, close: S.closeHour,
      clock: S.clockMin, timeline: coverageTimeline(S).length,
      first: coverageTimeline(S)[0].start, last: coverageTimeline(S).at(-1).end,
      helpers: ['hoursOfType','hoursForDay','fitHours','applyDayHours','hourChanged'].every(k => typeof window[k] === 'function')})""")
    rec("[구세이브] 단일 07:00~22:00 → 평일·주말 모두 07:00~22:00",
        a["hwd"] == {"open": LEG_OPEN, "close": LEG_CLOSE} and a["hwe"] == {"open": LEG_OPEN, "close": LEG_CLOSE},
        {"wd": a["hwd"], "we": a["hwe"]})
    rec("[구세이브] 오늘 영업 07:00~22:00 · 타임라인 15행",
        a["open"] == LEG_OPEN and a["close"] == LEG_CLOSE and a["timeline"] == 15 and a["first"] == 420 and a["last"] == 1320, a)
    rec("[헬퍼] 시간 모델 함수 노출", a["helpers"], a["helpers"])
    pg.click("#tabs button:nth-child(1)")
    pg.wait_for_timeout(600)
    lay0 = audit(pg, "모바일 390×844 · 기본")
    pg.evaluate("document.getElementById('hoursCard').scrollIntoView({block:'start'})")
    pg.wait_for_timeout(250)
    pg.screenshot(path=str(EVID / "hours-01-mobile-default-390x844.png"))

    # ---- B. 평일/주말 30분 조절 ----
    pg.evaluate("""() => { Array.from(document.querySelectorAll('#hoursCard .typeseg button')).find(b => b.innerText.includes('주말')).click(); }""")
    pg.wait_for_timeout(250)
    wk_before = pg.evaluate("() => JSON.parse(JSON.stringify(S.hoursWe))")
    pg.evaluate("""() => { const g=document.querySelectorAll('#hoursCard .schedgrp button'); g[1].click(); }""")  # 오픈 +30
    pg.wait_for_timeout(380)
    pg.evaluate("""() => { const g=document.querySelectorAll('#hoursCard .schedgrp button'); g[2].click(); }""")  # 마감 −30
    pg.wait_for_timeout(380)
    b1 = pg.evaluate("""() => ({we: S.hoursWe, wd: S.hoursWd, open: S.openHour, close: S.closeHour,
      times: Array.from(document.querySelectorAll('#hoursCard .schedtime')).map(e => e.innerText.trim()),
      changed: hourChanged(S),
      text: (document.getElementById('hoursCard').innerText || '').replace(/\\n/g, ' | ')})""")
    rec("[30분] 주말 오픈 +30분 → 주말만 07:30", b1["we"]["open"] == wk_before["open"] + 0.5 and b1["wd"] == {"open": LEG_OPEN, "close": LEG_CLOSE},
        {"we": b1["we"], "wd": b1["wd"]})
    rec("[30분] 주말 마감 −30분 → 21:30 · 스테퍼 표시 일치",
        b1["we"]["close"] == LEG_CLOSE - 0.5 and b1["times"] == ["07:30", "21:30"], b1["times"])
    rec("[30분] 오늘(평일)은 그대로 07:00~22:00", b1["open"] == LEG_OPEN and b1["close"] == LEG_CLOSE, [b1["open"], b1["close"]])
    rec("[30분] '다음 해당 영업일부터' 안내 표시", "다음" in b1["text"] and "07:30" in b1["text"], b1["text"][:90])
    lay1 = audit(pg, "모바일 390×844 · 주말 변경")
    pg.evaluate("document.getElementById('hoursCard').scrollIntoView({block:'start'})")
    pg.wait_for_timeout(250)
    pg.screenshot(path=str(EVID / "hours-02-mobile-weekend-390x844.png"))

    # 평일도 따로 바꾼다(08:00~22:00)
    pg.evaluate("""() => { Array.from(document.querySelectorAll('#hoursCard .typeseg button')).find(b => b.innerText.includes('평일')).click(); }""")
    pg.wait_for_timeout(250)
    pg.evaluate("""() => { const g=document.querySelectorAll('#hoursCard .schedgrp button'); g[1].click(); g[1].click(); }""")
    pg.wait_for_timeout(450)
    b2 = pg.evaluate("() => ({wd: S.hoursWd, we: S.hoursWe})")
    rec("[30분] 평일 오픈 +60분 → 08:00 · 주말은 07:30 유지", b2["wd"]["open"] == 8 and b2["we"]["open"] == 7.5, b2)

    # ---- C. 적용 연동 ----
    days = pg.evaluate("() => { const m=[]; for (let d=1; d<=10; d++) m.push({d:d, dow:dateOfDay(S,d).dow}); return m; }")
    sat = [x["d"] for x in days if x["dow"] == 6][0]
    c = pg.evaluate("""(sat) => {
      const out = {};
      S.day = sat; applyDayHours(S);
      out.sat = {open: S.openHour, close: S.closeHour, clock: openMinOf(S)};
      const st = S.staff[0];
      st.schedD[5] = presetIntervals('open', S.hoursWe.open, S.hoursWe.close);
      out.satPreset = JSON.parse(JSON.stringify(st.schedD[5]));
      out.satClip = JSON.parse(JSON.stringify(schedIntervalsForDay(S, st, sat)));
      st.schedD[5] = [{start: 300, end: 1440}];
      out.satClip2 = JSON.parse(JSON.stringify(schedIntervalsForDay(S, st, sat)));
      S.ownerSchedD = [[],[],[],[],[],[],[]]; ensureOwnerSched(S);
      S.staff.forEach(s2 => { s2.schedD[5] = []; s2.attendance = {}; });
      S.ownerSchedD = [[],[],[],[],[],[],[]]; ensureOwnerSched(S);
      const tlSat = coverageTimeline(S);
      out.satTimeline = {rows: tlSat.length, first: tlSat[0].start, last: tlSat.at(-1).end};
      out.satVac = JSON.parse(JSON.stringify(vacancyIntervals(S)));
      out.fixedTotal = Math.round(fixedCostsDaily(S).total);
      // 평일로 복귀
      S.day = sat + 2; applyDayHours(S);
      out.mon = {open: S.openHour, close: S.closeHour, clock: openMinOf(S), dow: dateOfDay(S).dow};
      return out;
    }""", sat)
    rec("[적용] 토요일 = 주말 영업시간(07:30~21:30) 개점", c["sat"]["open"] == 7.5 and c["sat"]["close"] == 21.5 and c["sat"]["clock"] == 450, c["sat"])
    rec("[적용] 주말 오픈조 프리셋 = 07:30~12:00", c["satPreset"] == [{"start": 450, "end": 720}], c["satPreset"])
    rec("[적용] 영업시간 밖 근무는 클립(05:00~24:00 → 07:30~21:30)", c["satClip2"] == [{"start": 450, "end": 1290}], c["satClip2"])
    rec("[적용] 토요일 타임라인 07:30~21:30(14행)", c["satTimeline"]["rows"] == 14 and c["satTimeline"]["first"] == 450
        and c["satTimeline"]["last"] == 1290, c["satTimeline"])
    rec("[적용] 공석 구간이 영업시간 안에서만", all(450 <= iv["start"] and iv["end"] <= 1290 for iv in c["satVac"]), c["satVac"][:2])
    rec("[적용] 고정비가 일할로 산출됨", c["fixedTotal"] > 0, c["fixedTotal"])
    rec("[적용] 평일(월)로 돌아오면 평일 08:00~22:00", c["mon"]["dow"] not in (0, 6) and c["mon"]["open"] == 8
        and c["mon"]["close"] == 22 and c["mon"]["clock"] == 480, c["mon"])

    # 하루 시뮬레이션: 주말 영업시간대로 개점→마감
    sim = pg.evaluate("""(sat) => {
      S.day = sat; applyDayHours(S);
      S.staff.forEach(st => { st.schedD[5] = [{start: 300, end: 1440}]; st.attendance = {}; });
      S.ownerSched = [{start: 300, end: 1440}]; ensureOwnerSched(S);
      S.clockMin = openMinOf(S);
      const d0 = S.day; let steps = 0, last = S.clockMin, startClock = S.clockMin;
      while (S.day === d0 && steps < 3000) { last = S.clockMin; stepGame(S, 1, Math.random, []); steps++; }
      return {startClock: startClock, endAt: last + 1, steps: steps, next: {clock: S.clockMin, open: openMinOf(S), dow: dateOfDay(S).dow},
              report: S.lastReport ? {rev: S.lastReport.revenue, hourly: !!S.lastReport.hourly} : null};
    }""", sat)
    rec("[시뮬] 주말 07:30 개점 → 21:30 정산", sim["startClock"] == 450 and sim["endAt"] == 1290 and sim["steps"] == 840, sim)
    rec("[시뮬] 다음 날(일)도 주말 영업시간 개점", sim["next"]["open"] == 450 and sim["next"]["dow"] == 0, sim["next"])
    rec("[시뮬] 정산 리포트에 시간대별 매출 포함", sim["report"] is not None and sim["report"]["hourly"], sim["report"])

    # ---- D. 허용 범위·저장/재로드 ----
    e = pg.evaluate("""() => {
      const out = {};
      S.hoursWd = {open: 7.5, close: 21.5};
      for (let i = 0; i < 40; i++) act('hourStep', 'wd:open:-1');
      out.openMin = S.hoursWd.open;
      for (let i = 0; i < 40; i++) act('hourStep', 'wd:close:1');
      out.closeMax = S.hoursWd.close;
      for (let i = 0; i < 40; i++) act('hourStep', 'wd:open:1');
      out.openMax = S.hoursWd.open;
      for (let i = 0; i < 40; i++) act('hourStep', 'wd:close:-1');
      out.closeMin = S.hoursWd.close;
      out.spanMin = Math.round((S.hoursWd.close - S.hoursWd.open) * 60);
      out.grid = [S.hoursWd.open, S.hoursWd.close].every(v => Math.abs(v * 2 - Math.round(v * 2)) < 1e-9);
      return out;
    }""")
    rec("[범위] 오픈 최소 05:00", e["openMin"] == 5, e["openMin"])
    rec("[범위] 마감 최대 23:00", e["closeMax"] == 23, e["closeMax"])
    rec("[범위] 오픈 최대 10:00", e["openMax"] == 10, e["openMax"])
    rec("[범위] 마감 최소 18:00", e["closeMin"] == 18, e["closeMin"])
    rec("[범위] 영업 최소 6시간·30분 격자 유지", e["spanMin"] >= 360 and e["grid"] is True, e)

    pg.evaluate("() => { S.hoursWd = {open: 8, close: 22}; S.hoursWe = {open: 9, close: 21}; saveNow(); }")
    pg.wait_for_timeout(400)
    saved = pg.evaluate("() => JSON.parse(localStorage.getItem('cafeSajangSaveV1'))")
    rec("[저장] 평일 08:00~22:00 · 주말 09:00~21:00 저장",
        saved.get("hoursWd") == {"open": 8, "close": 22} and saved.get("hoursWe") == {"open": 9, "close": 21},
        {k: saved.get(k) for k in ("hoursWd", "hoursWe")})
    errs.clear(); perrs.clear()
    pg.reload(wait_until="load")
    pg.wait_for_timeout(2600)
    dismiss(pg)
    r = pg.evaluate("""() => ({wd: S.hoursWd, we: S.hoursWe, open: S.openHour, close: S.closeHour,
      dow: dateOfDay(S).dow, timeline: coverageTimeline(S).length})""")
    rec("[재로드] 평일·주말 영업시간 그대로 복원", r["wd"] == {"open": 8, "close": 22} and r["we"] == {"open": 9, "close": 21}, r)
    applied = pg.evaluate("() => { const keep = {o: S.openHour, c: S.closeHour}; applyDayHours(S); const out = {open: S.openHour, close: S.closeHour, dow: dateOfDay(S).dow}; S.openHour = keep.o; S.closeHour = keep.c; return out; }")
    rec("[재로드] 요일에 맞는 영업시간이 적용됨(일요일=주말 09:00~21:00 / 평일 08:00~22:00)",
        (applied["open"] == 9 and applied["close"] == 21) if applied["dow"] in (0, 6) else (applied["open"] == 8 and applied["close"] == 22),
        applied)
    pg.click("#tabs button:nth-child(1)")
    pg.wait_for_timeout(600)
    audit(pg, "모바일 390×844 · 재로드")
    pg.evaluate("document.getElementById('hoursCard').scrollIntoView({block:'start'})")
    pg.wait_for_timeout(250)
    pg.screenshot(path=str(EVID / "hours-03-mobile-reloaded-390x844.png"))
    rec("[모바일] 콘솔 에러 0 · 예외 0", len(errs) == 0 and len(perrs) == 0, {"errs": errs[:2], "perrs": perrs[:2]})
    ctx.close()

    # ---- 데스크톱 ----
    ctx2 = b.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=1, locale="ko-KR")
    pg2 = ctx2.new_page()
    errs2, perrs2 = [], []
    pg2.on("console", lambda m: errs2.append(m.text) if m.type == "error" else None)
    pg2.on("pageerror", lambda e: perrs2.append(str(e)))
    seed_and_open(pg2, WEB_URL)
    pg2.click("#tabs button:nth-child(1)")
    pg2.wait_for_timeout(700)
    w = pg2.evaluate("() => ({open: S.openHour, close: S.closeHour, timeline: coverageTimeline(S).length})")
    rec("[데스크톱] 구 세이브 07:00~22:00 · 타임라인 15행", w["open"] == LEG_OPEN and w["close"] == LEG_CLOSE and w["timeline"] == 15, w)
    audit(pg2, "데스크톱 1920×1080")
    pg2.evaluate("document.getElementById('hoursCard').scrollIntoView({block:'center'})")
    pg2.wait_for_timeout(300)
    pg2.screenshot(path=str(EVID / "hours-04-desktop-default-1920x1080.png"))
    pg2.evaluate("""() => { Array.from(document.querySelectorAll('#hoursCard .typeseg button')).find(b => b.innerText.includes('주말')).click(); }""")
    pg2.wait_for_timeout(250)
    pg2.query_selector_all('#hoursCard .schedgrp button')[1].click()
    pg2.wait_for_timeout(400)
    w2 = pg2.evaluate("() => ({we: S.hoursWe, wd: S.hoursWd})")
    rec("[데스크톱] 주말 칩 + 스테퍼 → 주말만 변경", w2["we"]["open"] == 7.5 and w2["wd"]["open"] == 7, w2)
    rec("[데스크톱] 콘솔 에러 0 · 예외 0", len(errs2) == 0 and len(perrs2) == 0, {"errs": errs2[:2], "perrs": perrs2[:2]})
    ctx2.close()
    b.close()

ok = sum(1 for r in rows if r["ok"])
print("\n결과: %d / %d 통과" % (ok, len(rows)))
(EVID / "hours-check.json").write_text(json.dumps({"web": WEB_URL, "onestore": ONE_URL, "results": rows},
                                                  ensure_ascii=False, indent=2), encoding="utf-8")
sys.exit(0 if ok == len(rows) else 1)
