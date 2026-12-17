#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《카페 사장 키우기》 스토어 스크린샷 v2 — 최신 UI(2배속·요일별 시간표·평일/주말 영업시간·시간대별 매출·공석 팝업).

    python3 onestore/shoot_v2.py [URL] [OUTDIR]

데모 상태(day 12 금요일, 알바 3명, 등급 입소문 카페)를 페이지 안에서 직접 만들어
실제 플레이 화면처럼 촬영한다. 결과는 720×1280 PNG.
"""
import json
import os
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

CHROME = os.environ.get("CHROME", "/workspace/.chromelibs/chrome-wrap.sh")
if not os.path.exists(CHROME):
    CHROME = None

URL = sys.argv[1] if len(sys.argv) > 1 else "https://mkkplus1-star.github.io/cafe-owner-game/onestore/"
OUTDIR = sys.argv[2] if len(sys.argv) > 2 else "/workspace/work/cafe-owner-game/onestore-assets/screens"
RAW = OUTDIR + "/raw"
os.makedirs(RAW, exist_ok=True)
os.makedirs(OUTDIR, exist_ok=True)

BUILD = r"""
(arg) => {
  // ---------- 결정적 난수 ----------
  let seed = 20261217;
  const rng = () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };

  // ---------- 매장 기본 ----------
  S.hoursWd = {open: 7, close: 22};
  S.hoursWe = {open: 9, close: 21};
  S.openHour = 7; S.closeHour = 22;
  S.day = 12;
  S.rep = 61; S.grade = 2; S.cash = 8640000; S.cumProfit = 5920000; S.cumRevenue = 26400000;
  S.kiosks = 2; S.kioskBroken = 0; S.machine = 1; S.interior = 1; S.seats = 16; S.branches = 0;
  S.delivery.unlocked = true; S.delivery.on = true; S.delivery.rating = 4.7;
  S.warehouse = 0;
  S.bean = "normal";
  S.inv = {
    beans: {lots: [{q: 420, d: 12}]},
    milk: {lots: [{q: 300, d: 12}]},
    syrup: {lots: [{q: 260, d: 12}]},
    cup: {lots: [{q: 520, d: 12}]},
    dessert: {lots: [{q: 34, d: 12}]}
  };
  S.orders = [];

  // ---------- 알바 3명 (요일별 시간표) ----------
  const mk = (c, day) => makeStaffFromCandidate(c, day);
  S.staff = [S.staff[0]];
  const p1 = mk({id: "s_junho", charId: "park-junho", name: "박준호", female: false, age: "20대 초반",
    exp: 1, speed: 63, kind: 70, diligence: 68, wage: 10680, pref: "close",
    tags: ["성실", "주말 가능"], shifts: {open: false, mid: true, close: true}}, 1);
  const p2 = mk({id: "s_sora", charId: "han-sora", name: "한소라", female: true, age: "20대 중반",
    exp: 1, speed: 58, kind: 82, diligence: 61, wage: 10520, pref: "open",
    tags: ["친절", "주말 가능"], shifts: {open: true, mid: false, close: false}}, 1);
  S.staff.push(p1, p2);

  const iv = (s, e) => [{start: s * 60, end: e * 60}];
  const none = [];
  const seo = S.staff[0];
  // 김서연 오픈조 — 월~금 07:00~13:00 · 토 09:00~15:00 · 일 휴무
  seo.schedD = [iv(7, 13), iv(7, 13), iv(7, 13), iv(7, 13), iv(7, 13), iv(9, 18), none];
  // 박준호 미들조 — 화~토 11:00~19:00 · 월·일 휴무
  const pj = iv(11, 19);
  p1.schedD = [none, pj, pj, pj, pj, pj, none];
  // 한소라 마감조 — 월·수·금 15:00~22:00 · 토·일 10:00~18:00
  p2.schedD = [iv(15, 22), none, iv(15, 22), none, iv(15, 22), iv(10, 18), iv(10, 18)];
  const T = (st) => { st.tenureDays = 40; st.startDay = 1; st.firstDayPending = false; st.trainingUntilDay = 0;
                      st.loyalty = 74; st.stress = 26; st.fatigue = 18; st.weekWorkMin = 0; st.weekAbsent = false;
                      st.attendance = null; st.weekendWork = true; };
  S.staff.forEach(T);
  S.staff[0].loyalty = 81; S.staff[0].stress = 44; S.staff[0].fatigue = 31;
  refreshCandidates(S, rng);   // 재직 알바와 이름·캐릭터가 겹치지 않게 후보를 새로 뽑는다

  // ---------- 사장 상주: 월~금 11:30~14:30, 주말 휴무 ----------
  const ow = () => [{start: 11 * 60 + 30, end: 14 * 60 + 30}];
  S.ownerSchedD = [ow(), ow(), ow(), ow(), ow(), none, none];
  S.ownerSched = null;
  S.workerCountHistory = [5, 6, 7, 8, 9, 10, 11].map(d => ({day: d, count: 3}));

  // ---------- 오늘 시작 ----------
  S.delivery.unlocked = true;
  S.yesterdayHourlyRev = {7: 38200, 8: 61500, 9: 52800, 10: 47400, 11: 88600, 12: 141800, 13: 119400,
    14: 63600, 15: 57200, 16: 52900, 17: 69800, 18: 91200, 19: 96800, 20: 71600, 21: 42300};
  S.yesterdayHourlyServed = {7: 6, 8: 11, 9: 9, 10: 8, 11: 15, 12: 24, 13: 20, 14: 11, 15: 10, 16: 9,
    17: 12, 18: 15, 19: 16, 20: 12, 21: 7};
  startDay(S, rng, false);
  S.staff.forEach(st => { st.attendance = null; st.stress = 24; st.fatigue = 16; });
  S.staff[0].stress = 42; S.staff[0].fatigue = 29;
  S._staffEvents = [];
  S.opsEventAtMin = -1; S.drunkEventAtMin = -1; S.guestAtMin = -1; S.nextReviewAt = 1e9;
  S.promo.coupon = null; S.promo.eventUntilDay = 0; S.promo.timeSale = false;

  // ---------- 07:00 → 12:42 실제 영업 시뮬레이션 ----------
  const target = arg && arg.target ? arg.target : 12 * 60 + 42;
  let guard = 0;
  while (S.clockMin < target && guard++ < 400) {
    const ev = [];
    stepGame(S, 1, rng, ev);
    ev.length = 0;
  }
  S.clockMin = target;
  S.queue = [{wait: 2.5, patience: 13.4}, {wait: 1.4, patience: 11.8}, {wait: 0.6, patience: 12.6}];
  S.seated = S.seats - 5;
  lastServedSeen = S.today.served;
  // 데모 상태: 오늘 대량 발주분은 전날 입고된 것으로 두어 순이익이 정상으로 보이게 한다
  S.today.purchase = 0;
  S.today.waste = 0;
  window.speed = 2;
  paused = false;
  _lastHudHtml = "";
  renderAll();
  syncSpeedBanner();

  // 틱이 시간을 더 흘리지 않게 고정 (원본은 저녁 장면을 위해 보관)
  window.__origStepGame = window.__origStepGame || stepGame;
  window.__demoRng = rng;
  window.stepGame = function () { return []; };
  const t = document.getElementById('toast'); if (t) { t.classList.remove('on'); t.textContent = ''; }

  const dt = dateOfDay(S);
  return { candidates: S.candidates.map(c => c.name), staffNames: S.staff.map(c => c.name),
    day: S.day, date: dt.month + '/' + dt.date, dow: dt.dowName, weekend: dt.isWeekend,
    clock: fmtClock(S.clockMin), speed: window.speed, grade: GRADES[S.grade].name,
    staff: workingStaff(S).map(s => s.name), ownerDuty: ownerDutyOn(S),
    queue: S.queue.length, served: S.today.served, revenue: Math.round(S.today.revenue),
    hourRev: S.today.hourRev, name: cafeNameOf(S), seats: S.seats, seated: S.seated
  };
}
"""


SCROLL_JS = """(arg) => {
  let el = arg.sel ? document.querySelector(arg.sel) : null;
  if (!el && arg.text) {
    const h = [...document.querySelectorAll('#tab-home h3, #tab-staff h3')].find(x => x.innerText.includes(arg.text));
    el = h ? h.closest('.card') : null;
  }
  if (!el) return null;
  const hud = document.getElementById('hud');
  const off = (hud ? hud.getBoundingClientRect().height : 0) + 4;
  window.scrollTo(0, Math.round(el.getBoundingClientRect().top + window.scrollY - off));
  return Math.round(window.scrollY);
}"""


EVENING = r"""
(arg) => {
  const rng = window.__demoRng || Math.random;
  // 하루치 재고를 채워 두고(오후~저녁 영업) 20:30까지 진행
  S.inv = {
    beans: {lots: [{q: 700, d: S.day}]},
    milk: {lots: [{q: 500, d: S.day}]},
    syrup: {lots: [{q: 400, d: S.day}]},
    cup: {lots: [{q: 800, d: S.day}]},
    dessert: {lots: [{q: 40, d: S.day}]}
  };
  S.orders = [];
  let guard = 0;
  while (S.clockMin < arg.target && guard++ < 900) {
    const ev = [];
    window.stepGame(S, 1, rng, ev);
    ev.length = 0;
  }
  S.clockMin = arg.target;
  S.seated = Math.round(S.seats * 0.45);
  S.queue = [];
  window.speed = 2;
  paused = false;
  _lastHudHtml = "";
  lastServedSeen = S.today.served;
  S.today.purchase = 0; S.today.waste = 0;
  renderAll();
  syncSpeedBanner();
  window.stepGame = function () { return []; };
  const t = document.getElementById('toast'); if (t) { t.classList.remove('on'); t.textContent = ''; }
  const dt = dateOfDay(S);
  const rev = S.today.revenue + S.today.deliveryRev;
  const net = rev - S.today.cogs - S.today.wages - S.today.deliveryCommission - S.today.deliveryFeeShare
    - fixedCostsDaily(S).total - S.kiosks * KIOSK_MAINT;
  return {clock: fmtClock(S.clockMin), served: S.today.served, rev: Math.round(rev), net: Math.round(net),
          hourRev: S.today.hourRev, staff: workingStaff(S).map(s => s.name)};
}
"""


def shot(pg, name, scroll_to=None, keep=False):
    pg.evaluate("() => { const t=document.getElementById('toast'); if(t){t.classList.remove('on'); t.textContent='';} }")
    if scroll_to == "top":
        pg.evaluate("() => window.scrollTo(0, 0)")
    elif scroll_to:
        pg.evaluate(SCROLL_JS, scroll_to)
        pg.wait_for_timeout(200)
    pg.wait_for_timeout(280)
    pg.screenshot(path=RAW + "/" + name + ".png")


def main():
    errors = []
    info = {}
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
        ctx = b.new_context(
            viewport={"width": 430, "height": 764},
            device_scale_factor=2,
            locale="ko-KR",
            timezone_id="Asia/Seoul",
        )
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(URL, wait_until="load", timeout=60000)
        pg.wait_for_timeout(3000)

        # 이름 입력 → 프롤로그 건너뛰기 (새 게임 상태에서 바로 시작한다)
        pg.wait_for_selector("#cafeNameInput", timeout=15000)
        pg.fill("#cafeNameInput", "데일리 커피")
        pg.click("#modalBox .choices button.primary")
        pg.wait_for_timeout(600)
        for _ in range(6):
            if not pg.evaluate("document.getElementById('modalWrap').classList.contains('on')"):
                break
            pg.click("#modalBox .choices button")
            pg.wait_for_timeout(300)

        info = pg.evaluate(BUILD, {"target": 12 * 60 + 42})
        print(json.dumps({"info": info}, ensure_ascii=False, indent=1))

        # 01 운영(2배속·피크)
        pg.evaluate("""() => {
          S.seated = S.seats - 5;
          const fb = document.getElementById('floorBox');
          if (fb) fb.innerHTML = floorHtml();
        }""")
        pg.wait_for_timeout(250)
        shot(pg, "01-home", "top")

        # 02 알바 관리 상단 — 인원·인건비·시간대별 근무 인원
        pg.evaluate("() => act('tab','staff')")
        pg.wait_for_timeout(700)
        shot(pg, "02-staff", "top")

        # 03 사장 상주·알바 카드의 요일별 시간표 요약
        pg.wait_for_timeout(400)
        print("scroll03", pg.evaluate(SCROLL_JS, {"text": "사장 상주 근무"}))
        shot(pg, "03-staff-sched", keep=True)

        # 04 시간표 편집(월~일 요일 칩)
        pg.evaluate("() => { const b=[...document.querySelectorAll('#tab-staff .btn.sm')].find(x=>x.innerText.includes('시간표 편집')); if(b)b.click(); }")
        pg.wait_for_timeout(700)
        pg.wait_for_timeout(400)
        print("scroll04", pg.evaluate(SCROLL_JS, {"sel": "#tab-staff .person .schedbox"}))
        shot(pg, "04-sched", keep=True)

        # 05 영업시간 평일/주말
        pg.evaluate("() => act('tab','home')")
        pg.wait_for_timeout(700)
        shot(pg, "05-hours", {"sel": "#hoursCard"})

        # 06 면접
        pg.evaluate("() => act('tab','hire')")
        pg.wait_for_timeout(700)
        shot(pg, "06-hire", "top")

        # 07 돌발 팝업(알바 무단 결근)
        pg.evaluate("""() => {
          act('tab','staff');
          const ev = [];
          notifyIncident(S, ev, 'absent', '알바 무단 결근',
            'Day ' + S.day + ' · 출근 현황 · 결근 1명',
            '<p><b>한소라</b> 님이 오늘 출근하지 않았습니다.</p>' +
            '<p class="small sub">· 이번 주 주휴수당은 개근 요건을 못 채워 지급되지 않아요.<br>' +
            '· 오늘 근무 인원이 1명 줄어, 카운터가 비면 임시 휴업으로 이어질 수 있어요.<br>' +
            '· 발주 담당이 결근하면 그날 자동 발주도 멈춥니다.</p>');
          handleEvents(ev);
          window.scrollTo(0, 0);
        }""")
        pg.wait_for_timeout(800)
        shot(pg, "07-popup", "top")

        # 07 이후: 하루를 20:30까지 더 돌려 '오늘' 시간대별 매출이 꽉 찬 저녁 화면을 만든다
        pg.evaluate("""() => {
          const mw = document.getElementById('modalWrap');
          if (mw) mw.classList.remove('on');
          modalOpen = false; modalQueue = [];
          window.stepGame = window.__origStepGame;
        }""")
        pg.wait_for_timeout(300)
        evening = pg.evaluate(EVENING, {"target": 20 * 60 + 30})
        print("evening", json.dumps(evening, ensure_ascii=False))

        pg.evaluate("() => act('tab','home')")
        pg.wait_for_timeout(700)
        shot(pg, "08-revenue", {"text": "시간대별 매출"})

        info2 = pg.evaluate("() => ({h: document.documentElement.scrollHeight, w: document.documentElement.scrollWidth})")
        print("page", info2)
        b.close()

    made = []
    for name in ["01-home", "02-staff", "03-staff-sched", "04-sched", "05-hours", "06-hire", "07-popup", "08-revenue"]:
        src = RAW + "/" + name + ".png"
        if not os.path.exists(src):
            print("MISSING", src)
            continue
        im = Image.open(src).convert("RGB").resize((720, 1280), Image.LANCZOS)
        out = "%s/%s-720x1280.png" % (OUTDIR, name)
        im.save(out, optimize=True)
        made.append((out, os.path.getsize(out)))
    print(json.dumps({"errors": errors, "made": made}, ensure_ascii=False, indent=1))


main()
