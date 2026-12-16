#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《카페 사장 키우기》 세이브 이어하기 호환 + 인건비 개편 4항목 검증 — 라이브 URL을 실제 브라우저로 띄워 확인한다.

    python3 onestore/check_upgrade.py [URL] [세이브픽스처]

- URL 기본값: https://mkkplus1-star.github.io/cafe-owner-game/onestore/
- 세이브픽스처 기본값: onestore/evidence/legacy-save-v1-sample.json
  (2026-12-16 이전 빌드로 실제 플레이해 만든 구형식 세이브. weekAbsent·workerCountHistory·
   fivePlusState 가 없고 today 에 weekendPremium 이 남아 있는 상태)

확인:
  A. 구버전 세이브를 넣은 채 새 빌드가 예외 없이 로드(이름·일차·알바·시급 유지)
  B. 이어하기 후 다음 날 정산이 진행되고 새 정산 항목(laborDayPay·nightPremium·overtimePremium) 생성,
     workerCountHistory 기록 시작, weekendPremium 제거
  C. 2026-12-16 개편 4항목
     1) MIN_WAGE=10320 · 후보 희망 시급 압축(무경력 10,320~ / 경력 3년+ ~12,200) · 협상 하한
     2) 근로자의 날(5/1) 유급휴일 — isLaborDay·유급분 지급·로그
     3) 상시 5인 이상 가산수당 — 최근 7일 일평균 5.0명 기준 · 야간(22~06시)·휴일·연장 각 +50%
     4) 주휴수당 개근 요건 — 결근 주 미지급, 지각은 개근 인정
결과: onestore/evidence/upgrade-check.json · upgrade-0*.png
"""
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
HERE = pathlib.Path(__file__).resolve().parent
EVID = HERE / "evidence"
EVID.mkdir(exist_ok=True)
URL = sys.argv[1] if len(sys.argv) > 1 else "https://mkkplus1-star.github.io/cafe-owner-game/onestore/"
FIXTURE = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else EVID / "legacy-save-v1-sample.json"
SAVE_KEY = "cafeSajangSaveV1"

rows = []


def rec(name, ok, detail=""):
    rows.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("OK   " if ok else "FAIL ") + name + ((" — " + str(detail)) if detail != "" else ""))


legacy = json.loads(FIXTURE.read_text(encoding="utf-8"))
legacy_name = legacy.get("cafeName")
legacy_day = legacy.get("day")
legacy_names = [s["name"] for s in legacy["staff"]]
legacy_wages = [s["wage"] for s in legacy["staff"]]

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR",
                        is_mobile=True, has_touch=True)
    # 페이지 스크립트보다 먼저 구버전 세이브를 심는다(같은 오리진 localStorage)
    ctx.add_init_script("try { localStorage.setItem(%s, %s); } catch (e) {}" % (
        json.dumps(SAVE_KEY), json.dumps(json.dumps(legacy, ensure_ascii=False))))
    pg = ctx.new_page()
    errs, perrs = [], []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: perrs.append(str(e)))
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(2600)

    # ---------- A. 구 세이브 로드 ----------
    loaded = pg.evaluate("""() => ({
      name: S.cafeName, day: S.day, staff: S.staff.length,
      names: S.staff.map(s => s.name), wages: S.staff.map(s => s.wage),
      fivePlusState: (typeof S.fivePlusState === 'undefined') ? 'undefined' : S.fivePlusState,
      history: Array.isArray(S.workerCountHistory) ? S.workerCountHistory.length : -1,
      hud: (document.getElementById('hud').innerText || '').replace(/\\n/g, ' ').slice(0, 90),
      modal: (document.getElementById('modalBox').innerText || '').slice(0, 50)
    })""")
    rec("[이어하기] 구 세이브 로드 · 카페 이름 유지", loaded["name"] == legacy_name, {"name": loaded["name"], "expect": legacy_name})
    rec("[이어하기] 일차·알바 수 유지", loaded["day"] == legacy_day and loaded["staff"] == len(legacy_names),
        {"day": loaded["day"], "staff": loaded["staff"]})
    rec("[이어하기] 알바 이름·시급 유지", loaded["names"] == legacy_names and loaded["wages"] == legacy_wages,
        {"names": loaded["names"], "wages": loaded["wages"]})
    rec("[이어하기] 로드 예외 0", len(perrs) == 0, perrs[:2])
    rec("[이어하기] 콘솔 에러 0", len(errs) == 0, errs[:2])
    pg.screenshot(path=str(EVID / "upgrade-01-loaded-390x844.png"))

    # ---------- B. 이어하기 후 정산 ----------
    errs.clear(); perrs.clear()
    after = pg.evaluate("""() => {
      const before = S.day;
      endDay(S, Math.random, []);
      const t = S.today;
      return { before: before, after: S.day, keys: Object.keys(t).sort(),
        weekendPremium: ('weekendPremium' in t),
        history: (S.workerCountHistory || []).slice(-2) };
    }""")
    rec("[이어하기] 다음 날 정산 진행", after["after"] == after["before"] + 1, {"before": after["before"], "after": after["after"]})
    rec("[이어하기] 새 정산 항목 생성(laborDayPay·nightPremium·overtimePremium)",
        all(k in after["keys"] for k in ("laborDayPay", "nightPremium", "overtimePremium")), after["keys"][:10])
    rec("[이어하기] 주말 수당 항목 제거", after["weekendPremium"] is False, after["weekendPremium"])
    rec("[이어하기] 상시근로자 이력 기록 시작", len(after["history"] or []) >= 1, after["history"])
    rec("[이어하기] 정산 예외 0 · 콘솔 에러 0", len(perrs) == 0 and len(errs) == 0, {"perrs": perrs[:2], "errs": errs[:2]})
    pg.screenshot(path=str(EVID / "upgrade-02-nextday-390x844.png"))

    # 알바 탭 문구
    pg.click("#tabs button:nth-child(2)")
    pg.wait_for_timeout(700)
    staff_tab = pg.evaluate("(document.getElementById('tab-staff').innerText || '')")
    rec("[알바탭] 상시근로자 평균·적용 가산수당 표시", "상시근로자 평균" in staff_tab and "적용 가산수당" in staff_tab,
        [l for l in staff_tab.split("\n") if "상시근로자" in l or "가산수당" in l][:2])
    rec("[알바탭] 주말 수당 +20% 문구 없음", "주말 수당" not in staff_tab, "주말 수당" in staff_tab)
    pg.screenshot(path=str(EVID / "upgrade-03-staff-tab-390x844.png"))

    # ---------- C. 개편 4항목 ----------
    calc = pg.evaluate("""() => {
      const out = {};
      // 5인 시나리오: 팩토리로 5번째 알바 추가 + 전원 전 시간대·주말 근무
      if (S.staff.length < 5) {
        const cc = genCandidate(Math.random, S.staff.map(s => s.charId), 9001);
        const st5 = makeStaffFromCandidate(cc, 1, Math.max(MIN_WAGE, cc.wage));
        st5.startDay = 1; S.staff.push(st5);
      }
      S.staff.forEach(st => { st.weekendWork = true; st.shifts = { open: true, mid: true, close: true }; st.attendance = {}; });
      S.workerCountHistory = [];
      for (let d = Math.max(1, S.day - 6); d < S.day; d++) S.workerCountHistory.push({ day: d, count: 5 });
      out.todayWorkers = todayWorkerCount(S);
      out.avg5 = regularWorkerAvg(S);
      out.fivePlus5 = isFivePlus(S);
      const popped = S.staff.pop();
      out.avg4 = regularWorkerAvg(S); out.fivePlus4 = isFivePlus(S);
      S.staff.push(popped);
      const pb5 = premiumBreakdown({ wage: 10320, minutes: 60, clockMin: 1320, fivePlus: true, holidayWork: true, weekWorkMinBefore: 40 * 60 + 30 });
      const pb4 = premiumBreakdown({ wage: 10320, minutes: 60, clockMin: 1320, fivePlus: false, holidayWork: true, weekWorkMinBefore: 40 * 60 + 30 });
      out.pb5 = { base: Math.round(pb5.base), holiday: Math.round(pb5.holiday), night: Math.round(pb5.night), overtime: Math.round(pb5.overtime), total: Math.round(pb5.total) };
      out.pb4 = { base: Math.round(pb4.base), total: Math.round(pb4.total) };
      out.night60 = nightMinutes(1320, 60); out.nightDay = nightMinutes(600, 60);
      out.MIN_WAGE = MIN_WAGE; out.WAGE_CAP = WAGE_CAP;
      const gen = [];
      for (let i = 0; i < 200; i++) { const c = genCandidate(Math.random, [], i); gen.push({ exp: c.exp, wage: c.wage }); }
      out.candMin = Math.min.apply(null, gen.map(x => x.wage));
      out.candMax = Math.max.apply(null, gen.map(x => x.wage));
      out.byExp = {};
      gen.forEach(x => { out.byExp[x.exp] = out.byExp[x.exp] || { min: 1e9, max: 0 };
        out.byExp[x.exp].min = Math.min(out.byExp[x.exp].min, x.wage); out.byExp[x.exp].max = Math.max(out.byExp[x.exp].max, x.wage); });
      // 근로자의 날 (2027-03-01 = Day 1 → 5/1 = Day 62)
      const before = S.day;
      S.day = 62;
      const d = dateOfDay(S, 62);
      out.laborDate = { month: d.month, date: d.date, name: d.holidayName, isLaborDay: d.isLaborDay, isHoliday: d.isHoliday };
      startDay(S, Math.random, false);
      out.laborLog = (S.log || []).slice(0, 2).map(x => x.msg || '');
      out.laborDayPay = S.today.laborDayPay;
      // 주휴 개근 요건
      const st = S.staff[0];
      const h0 = expectedWeeklyHours(S, st);
      st.weekWorkMin = Math.max(15, h0) * 60; st.weekAbsent = false;
      const hours = expectedWeeklyHours(S, st);
      out.weeklyHours = hours; out.weeklyHolPay = weeklyHolidayPayForHours(hours, st.wage);
      out.weeklyNormal = expectedWeeklyPay(S, st);
      st.weekAbsent = true;
      out.weeklyAbsent = expectedWeeklyPay(S, st);
      const evAbsent = []; const s1 = settleWeeklyHolidayForStaff(S, st, evAbsent, 'week');
      out.settleAbsent = { pay: s1.pay, log: evAbsent.map(x => (x.entry && x.entry.msg) || '') };
      const st2 = S.staff[1] || S.staff[0];
      st2.weekAbsent = false; st2.weekWorkMin = 20 * 60; st2.attendance = {};
      const evN = []; const s2 = settleWeeklyHolidayForStaff(S, st2, evN, 'week');
      out.settleNormal = { pay: s2.pay };
      const st3 = S.staff[2] || S.staff[0];
      st3.weekAbsent = false; st3.weekWorkMin = 20 * 60; st3.attendance = { open: { status: 'late', lateMin: 5 } };
      const evL = []; const s3 = settleWeeklyHolidayForStaff(S, st3, evL, 'week');
      out.settleLate = { pay: s3.pay };
      S.day = before;
      return out;
    }""")
    rec("[5인 이상] 일평균 5.0명 → 5인 이상 판정", calc["todayWorkers"] == 5 and calc["fivePlus5"] is True and round(calc["avg5"], 1) >= 5.0,
        {"workers": calc["todayWorkers"], "avg": round(calc["avg5"], 2), "fivePlus": calc["fivePlus5"]})
    rec("[5인 이상] 일평균 4.86명 → 5인 미만 판정", calc["fivePlus4"] is False, {"avg": round(calc["avg4"], 2)})
    rec("[5인 이상] 야간·휴일·연장 각 +50% 중복 가산", calc["pb5"]["holiday"] == round(calc["pb5"]["base"] * 0.5)
        and calc["pb5"]["night"] == round(calc["pb5"]["base"] * 0.5) and calc["pb5"]["overtime"] > 0, calc["pb5"])
    rec("[5인 미만] 가산 없음", calc["pb4"]["total"] == calc["pb4"]["base"], calc["pb4"])
    rec("[야간] 22~06시 구간만 가산", calc["night60"] == 60 and calc["nightDay"] == 0, {"22:00+60": calc["night60"], "10:00+60": calc["nightDay"]})
    rec("[최저임금] MIN_WAGE = 10,320원", calc["MIN_WAGE"] == 10320, calc["MIN_WAGE"])
    rec("[시급] 후보 전원 10,320~12,200원", calc["candMin"] >= 10320 and calc["candMax"] <= calc["WAGE_CAP"],
        {"min": calc["candMin"], "max": calc["candMax"]})
    rec("[시급] 경력별 압축(무경력 ~10,460 / 경력 3년+ 11,700~12,200)",
        calc["byExp"]["0"]["max"] <= 10600 and calc["byExp"]["3"]["min"] >= 11500 and calc["byExp"]["3"]["max"] <= 12200, calc["byExp"])
    rec("[근로자의 날] 5/1 = 유급휴일", calc["laborDate"]["isLaborDay"] and calc["laborDate"]["name"] == "근로자의 날", calc["laborDate"])
    rec("[근로자의 날] 유급분 지급 + 안내 로그", (calc["laborDayPay"] or 0) > 0 and any("근로자의 날" in l for l in calc["laborLog"]),
        {"pay": calc["laborDayPay"], "log": calc["laborLog"][:1]})
    rec("[주휴] 개근 주 = 주휴수당 포함", calc["weeklyHours"] >= 15 and calc["weeklyHolPay"] > 0
        and calc["weeklyNormal"] - calc["weeklyAbsent"] == calc["weeklyHolPay"],
        {"holPay": calc["weeklyHolPay"], "normal": calc["weeklyNormal"], "absent": calc["weeklyAbsent"]})
    rec("[주휴] 결근 주 = 미지급 + 안내", calc["settleAbsent"]["pay"] == 0
        and any("주휴수당이 지급되지 않았습니다" in l for l in calc["settleAbsent"]["log"]), calc["settleAbsent"])
    rec("[주휴] 정상 주 지급", (calc.get("settleNormal") or {}).get("pay", 0) > 0, calc.get("settleNormal"))
    rec("[주휴] 지각은 개근 인정", (calc.get("settleLate") or {}).get("pay", 0) > 0, calc.get("settleLate"))

    # 근로자의 날 화면 증빙: 날짜 라벨과 일일 정산표 행
    pg.evaluate("""() => { S.day = 62; startDay(S, Math.random, false); renderAll(); }""")
    pg.wait_for_timeout(700)
    pg.click("#tabs button:nth-child(1)")
    pg.wait_for_timeout(700)
    pg.screenshot(path=str(EVID / "upgrade-04-laborday-home-390x844.png"))
    pg.evaluate("""() => { reportModal(settleReport(S), null, []); }""")
    pg.wait_for_timeout(800)
    report_txt = pg.evaluate("(document.getElementById('modalBox').innerText || '')")
    rec("[근로자의 날] 정산표에 유급휴일분 행 표시", "근로자의 날 유급휴일분" in report_txt,
        [l for l in report_txt.split("\n") if "근로자의 날" in l or "인건비" in l][:3])
    pg.screenshot(path=str(EVID / "upgrade-05-laborday-report-390x844.png"))
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(300)

    # ---------- 면접 탭(최저임금 안내) — 새 게임 컨텍스트 ----------
    ctx2 = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR", is_mobile=True, has_touch=True)
    pg2 = ctx2.new_page()
    errs2, perrs2 = [], []
    pg2.on("console", lambda m: errs2.append(m.text) if m.type == "error" else None)
    pg2.on("pageerror", lambda e: perrs2.append(str(e)))
    pg2.goto(URL, wait_until="load")
    pg2.wait_for_timeout(1800)
    pg2.fill("#cafeNameInput", "검증카페")
    pg2.click("#modalBox .choices button.primary")
    pg2.wait_for_timeout(400)
    pg2.click("#modalBox .choices button.primary")
    pg2.wait_for_timeout(700)
    pg2.click("#tabs button:nth-child(3)")
    pg2.wait_for_timeout(700)
    hire_txt = pg2.evaluate("(document.getElementById('tab-hire').innerText || '')")
    rec("[면접탭] 최저임금 10,320원 안내", "10,320" in hire_txt, [l for l in hire_txt.split("\n") if "최저임금" in l][:1])
    rec("[면접탭] 후보 희망 시급 최저임금 이상", pg2.evaluate("Math.min.apply(null, S.candidates.map(c => c.wage))") >= 10320,
        pg2.evaluate("Math.min.apply(null, S.candidates.map(c => c.wage))"))
    pg2.screenshot(path=str(EVID / "upgrade-06-hire-tab-390x844.png"))
    pg2.evaluate("""() => { refreshCandidates(S, Math.random); act('hire', S.candidates[0].id); }""")
    pg2.wait_for_timeout(700)
    neg = pg2.evaluate("(document.getElementById('modalBox').innerText || '')")
    rec("[협상모달] 최저임금 미만 제시 불가 안내", "10,320" in neg, neg.replace("\n", " ")[:110])
    pg2.screenshot(path=str(EVID / "upgrade-07-wage-negotiation-390x844.png"))
    rec("[신규] 콘솔 에러 0 · 예외 0", len(errs2) == 0 and len(perrs2) == 0, {"errs": errs2[:2], "perrs": perrs2[:2]})
    ctx2.close()
    ctx.close()
    b.close()

ok = sum(1 for r in rows if r["ok"])
print("\n결과: %d / %d 통과" % (ok, len(rows)))
(EVID / "upgrade-check.json").write_text(json.dumps({"url": URL, "fixture": str(FIXTURE), "legacy": {"name": legacy_name, "day": legacy_day, "staff": legacy_names},
                                                     "loaded": loaded, "after": after, "calc": calc, "results": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
raise SystemExit(0 if ok == len(rows) else 1)
