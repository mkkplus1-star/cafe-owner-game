#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《카페 사장 키우기》 30분 구간 스케줄 개편 검증 — 라이브 URL을 실제 브라우저로 띄워 확인.

    python3 onestore/check_sched.py [WEB_URL] [ONESTORE_URL] [세이브픽스처]

확인:
  A. 구 세이브(legacy-save-v1-sample.json) 자동 변환
     · 알바별 옛 shifts → 30분 구간 sched[] 로 변환(총량·시간대 일치)
     · ownerShifts → ownerSched[] 변환
     · 로드·다음 날 정산 예외/콘솔 에러 0
  B. 스테퍼 버튼 배치 화면 점검 (모바일 390×844 · 데스크톱 1920×1080)
     · 가로 넘침 0 · 버튼 겹침 0 · 요소 잘림 0
     · .schedrow 안 줄바꿈(여러 줄로 나뉜 행) 현황을 그대로 기록
     · 스테퍼 −/+ · 프리셋 · 구간 추가/삭제 · 주말 따로 설정 · 사장 상주 편집 동작
  C. 광고 지점 유지(보상형 3종 계약·등급 3·4 전면 래퍼)
결과: onestore/evidence/sched-check.json · sched-0*.png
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


# ---------- 픽스처에서 기대 변환값 계산 (게임의 shiftsToIntervals 와 같은 규칙) ----------
legacy = json.loads(FIXTURE.read_text(encoding="utf-8"))
OH, CH = legacy.get("openHour", 7), legacy.get("closeHour", 22)


def shift_window(sid):
    if sid == "open":
        return [OH * 60, 12 * 60]
    if sid == "mid":
        return [12 * 60, 17 * 60]
    return [17 * 60, CH * 60]


def norm_intervals(ivs):
    ivs = [[int(round(a / 30) * 30), int(round(b / 30) * 30)] for a, b in ivs]
    ivs = sorted([x for x in ivs if x[1] - x[0] >= 30])
    out = []
    for a, b in ivs:
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def shifts_to_intervals(shifts):
    return norm_intervals([shift_window(sid) for sid in ("open", "mid", "close") if (shifts or {}).get(sid)])


expected_staff = [shifts_to_intervals(s.get("shifts")) for s in legacy["staff"]]
expected_owner = shifts_to_intervals(legacy.get("ownerShifts") or {"close": True})


def norm_sched(lst):
    return [[iv["start"], iv["end"]] for iv in (lst or [])]


LAYOUT_JS = r"""() => {
  const out = {winW: window.innerWidth, docOverflow: document.documentElement.scrollWidth - window.innerWidth,
               boxes: [], overlaps: [], clipped: [], viewportOut: [], textClip: [], wrappedRows: [], smallBtns: [],
               schedBtns: [], presetLines: [], presetCount: [], groupSplit: [], orphanLines: []};
  const lineCount = (els) => {
    const lines = [];
    els.forEach(el => {
      const r = el.getBoundingClientRect();
      const cy = (r.top + r.bottom) / 2;
      if (!lines.some(c => Math.abs(c - cy) <= 8)) lines.push(cy);
    });
    return lines.length;
  };
  const boxes = Array.from(document.querySelectorAll('#tab-staff .schedbox'));
  boxes.forEach((box, bi) => {
    const br = box.getBoundingClientRect();
    const bname = (box.innerText || '').replace(/\s+/g, ' ').slice(0, 24);
    const rows = Array.from(box.querySelectorAll('.schedrow')).filter(r => r.getBoundingClientRect().width > 0);
    const binfo = {idx: bi, name: bname, left: Math.round(br.left), right: Math.round(br.right),
                   width: Math.round(br.width), rows: rows.length, wrapped: []};
    rows.forEach((row, ri) => {
      const rr = row.getBoundingClientRect();
      const kids = Array.from(row.children).filter(el => {
        const cs = getComputedStyle(el), r = el.getBoundingClientRect();
        return cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 0 && r.height > 0;
      });
      const metas = kids.map(el => {
        const r = el.getBoundingClientRect();
        return {el, tag: el.tagName, cls: String(el.className || ''), txt: (el.innerText || '').trim().slice(0, 26),
                r: {left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: r.width, height: r.height}};
      });
      // 겹침
      for (let i = 0; i < metas.length; i++) for (let j = i + 1; j < metas.length; j++) {
        const a = metas[i].r, b = metas[j].r;
        const ix = Math.min(a.right, b.right) - Math.max(a.left, b.left);
        const iy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (ix > 1 && iy > 1) out.overlaps.push({box: bi, row: ri, a: metas[i].txt, b: metas[j].txt, ix: Math.round(ix), iy: Math.round(iy)});
      }
      // 스케줄박스·뷰포트 밖으로 잘림
      metas.forEach(m => {
        if (m.r.left < br.left - 1 || m.r.right > br.right + 1 || m.r.right > window.innerWidth + 1 || m.r.left < -1)
          out.viewportOut.push({box: bi, row: ri, txt: m.txt, cls: m.cls,
            left: Math.round(m.r.left), right: Math.round(m.r.right), boxLeft: Math.round(br.left), boxRight: Math.round(br.right)});
        if (m.el.scrollWidth > m.el.clientWidth + 1)
          out.textClip.push({box: bi, row: ri, txt: m.txt, cls: m.cls, sw: m.el.scrollWidth, cw: m.el.clientWidth});
        if (m.el.tagName === 'BUTTON') {
          if (m.r.height < 30 || m.r.width < 28)
            out.smallBtns.push({box: bi, row: ri, txt: m.txt, w: Math.round(m.r.width), h: Math.round(m.r.height)});
        }
      });
      // 줄 수: 같은 top(±2px) 그룹
      const lines = [];
      metas.forEach(m => {
        const cy = (m.r.top + m.r.bottom) / 2;
        let line = lines.find(L => Math.abs(L.cy - cy) <= 8);
        if (!line) { line = {cy: cy, top: m.r.top, items: [], metas: []}; lines.push(line); }
        line.items.push(m.txt || m.cls);
        line.metas.push(m);
      });
      if (lines.length > 1) {
        const desc = lines.map(L => L.items.join(' | ')).join('  //  ');
        out.wrappedRows.push({box: bi, row: ri, lineCount: lines.length, lines: lines.map(L => L.items), desc});
        binfo.wrapped.push({row: ri, lineCount: lines.length, desc});
        // 한 줄에 버튼 하나만 남은 줄(휴무·+ 가 혼자 떨어지는 문제)
        lines.forEach(L => {
          if (L.metas.length === 1 && L.metas[0].tag === 'BUTTON')
            out.orphanLines.push({box: bi, row: ri, txt: L.metas[0].txt, cls: L.metas[0].cls,
                                  lineCount: lines.length, desc: desc});
        });
      }
    });
    // 프리셋 행: 5개 버튼이 한 줄에 있는지
    Array.from(box.querySelectorAll('.schedrow.presetrow')).forEach((row, ri) => {
      const kids = Array.from(row.children).filter(el => el.getBoundingClientRect().width > 0);
      const btns = Array.from(row.querySelectorAll('button'));
      out.presetLines.push({box: bi, row: ri, buttons: btns.length, lines: lineCount(kids),
                            label: (kids[0] && kids[0].innerText || '').trim()});
      out.presetCount.push(btns.length);
    });
    // 출근/퇴근 그룹이 중간에서 쪼개졌는지
    Array.from(box.querySelectorAll('.schedgrp')).forEach((g, gi) => {
      const kids = Array.from(g.children).filter(el => el.getBoundingClientRect().width > 0);
      const n = lineCount(kids);
      if (n !== 1)
        out.groupSplit.push({box: bi, grp: gi, lines: n, txt: (g.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 30)});
    });
    // 박스 안 모든 버튼(중첩 포함) 터치 영역·박스 이탈
    box.querySelectorAll('button').forEach(btn => {
      const r = btn.getBoundingClientRect();
      const txt = (btn.innerText || '').trim().slice(0, 20);
      const isStep = btn.classList.contains('stepbtn');
      const needW = isStep ? 32 : 28, needH = 30;
      if (r.width + 0.5 < needW || r.height + 0.5 < needH)
        out.schedBtns.push({box: bi, txt, w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10, needW, needH});
      if (r.left < br.left - 1 || r.right > br.right + 1 || r.left < -1)
        out.viewportOut.push({box: bi, row: -1, txt, cls: String(btn.className || ''), left: Math.round(r.left),
                              right: Math.round(r.right), boxLeft: Math.round(br.left), boxRight: Math.round(br.right)});
      if (btn.scrollWidth > btn.clientWidth + 1)
        out.textClip.push({box: bi, row: -1, txt, cls: String(btn.className || ''), sw: btn.scrollWidth, cw: btn.clientWidth});
    });
    out.boxes.push(binfo);
  });
  return out;
}"""


def audit_layout(pg, label, shot_prefix=None):
    lay = pg.evaluate(LAYOUT_JS)
    rec(f"[{label}] 스케줄 화면 가로 넘침 0", lay["docOverflow"] <= 1, lay["docOverflow"])
    rec(f"[{label}] .schedbox {len(lay['boxes'])}개(사장 상주 1 + 알바 5)", len(lay["boxes"]) == 6, len(lay["boxes"]))
    rec(f"[{label}] 버튼·요소 겹침 0", len(lay["overlaps"]) == 0, lay["overlaps"][:3])
    rec(f"[{label}] 요소 잘림·화면 밖 이탈 0", len(lay["viewportOut"]) == 0, lay["viewportOut"][:3])
    rec(f"[{label}] 텍스트 잘림 0", len(lay["textClip"]) == 0, lay["textClip"][:3])
    rec(f"[{label}] 터치 버튼 최소 크기(≥28×30) 미달 0", len(lay["smallBtns"]) == 0, lay["smallBtns"][:3])
    rec(f"[{label}] 스케줄 버튼(스테퍼 ≥32×30 · 프리셋 ≥28×30) 미달 0", len(lay["schedBtns"]) == 0, lay["schedBtns"][:3])
    rec(f"[{label}] 프리셋 5버튼 한 줄 유지", len(lay["presetLines"]) >= 6
        and all(p["buttons"] == 5 and p["lines"] == 1 for p in lay["presetLines"]),
        [p for p in lay["presetLines"] if p["buttons"] != 5 or p["lines"] != 1][:3] or f'{len(lay["presetLines"])}개 행')
    rec(f"[{label}] 출근/퇴근 스테퍼 그룹 쪼개짐 0", len(lay["groupSplit"]) == 0, lay["groupSplit"][:3])
    rec(f"[{label}] 단독 버튼 줄(휴무·+ 혼자 떨어짐) 0", len(lay["orphanLines"]) == 0, lay["orphanLines"][:3])
    print(f"    [{label}] 여러 줄로 줄바꿈된 schedrow: {len(lay['wrappedRows'])}건")
    for w in lay["wrappedRows"][:12]:
        print(f"      box{w['box']} row{w['row']} ({w['lineCount']}줄): {w['desc']}")
    return lay


def dismiss_modals(pg, limit=10):
    for _ in range(limit):
        if not pg.evaluate("document.getElementById('modalWrap').classList.contains('on')"):
            return
        btn = pg.query_selector("#modalBox .choices button")
        if not btn:
            return
        btn.click()
        pg.wait_for_timeout(250)



def shot_schedbox(pg, idx, path):
    """스케줄 박스를 화면 중앙으로 스크롤한 뒤 뷰포트 스크린샷(게임이 계속 재렌더링하므로 요소 캡처 대신)."""
    ok = pg.evaluate("""(i) => {
      const b = document.querySelectorAll('#tab-staff .schedbox')[i];
      if (!b) return false;
      b.scrollIntoView({block: 'center'});
      return true;
    }""", idx)
    if not ok:
        return False
    pg.wait_for_timeout(250)
    pg.screenshot(path=str(path))
    return True


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])

    # ============ A + B(모바일) : 원스토어 라이브 + 구 세이브 ============
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR",
                        is_mobile=True, has_touch=True)
    ctx.add_init_script("try { localStorage.setItem(%s, %s); } catch (e) {}" % (
        json.dumps(SAVE_KEY), json.dumps(json.dumps(legacy, ensure_ascii=False))))
    pg = ctx.new_page()
    errs, perrs = [], []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: perrs.append(str(e)))
    pg.goto(ONE_URL, wait_until="load")
    pg.wait_for_timeout(2800)

    # A. 구 세이브 → 30분 구간 자동 변환
    conv = pg.evaluate("""() => ({
      name: S.cafeName, day: S.day,
      staff: S.staff.map(s => ({name: s.name, wage: s.wage, sched: s.sched, schedWk: s.schedWk,
                                shifts: s.shifts, att: s.attendance})),
      ownerSched: S.ownerSched, ownerShifts: S.ownerShifts,
      hasSchedWkField: S.staff.every(s => 'schedWk' in s)
    })""")
    got_staff = [norm_sched(s["sched"]) for s in conv["staff"]]
    got_owner = norm_sched(conv["ownerSched"])
    rec("[변환] 구 세이브 로드 · 카페 이름 유지", conv["name"] == legacy.get("cafeName"), conv["name"])
    rec("[변환] 알바 5명 sched[] 구간 자동 생성", all(got_staff) and len(got_staff) == len(existing := legacy["staff"]),
        [s["name"] + ":" + json.dumps(g) for s, g in zip(conv["staff"], got_staff)])
    rec("[변환] 알바별 옛 shifts → 시간 구간 일치 (총량 보존)", got_staff == expected_staff,
        {"got": got_staff, "expect": expected_staff})
    rec("[변환] 사장 ownerShifts → ownerSched 변환 일치", got_owner == expected_owner,
        {"got": got_owner, "expect": expected_owner})
    rec("[변환] schedWk 필드 초기화(평일과 동일)", conv["hasSchedWkField"] and all(s["schedWk"] is None for s in conv["staff"]),
        [s["schedWk"] for s in conv["staff"]])
    rec("[변환] 로드 콘솔 에러 0 · 예외 0", len(errs) == 0 and len(perrs) == 0, {"errs": errs[:2], "perrs": perrs[:2]})
    # 김서연(open+mid) 구간은 07:00~17:00 으로 합쳐져야 한다
    rec("[변환] 김서연 open+mid → 07:00~17:00(연속 구간 병합)",
        got_staff[0] == [[420, 1020]], got_staff[0])
    rec("[변환] 오영자 open+close → 비연속 2구간 유지",
        got_staff[3] == [[420, 720], [1020, 1320]], got_staff[3])
    pg.screenshot(path=str(EVID / "sched-01-mobile-loaded-390x844.png"))

    # 다음 날 정산 예외 0 (구조 변경 후에도 정산이 돈다)
    errs.clear(); perrs.clear()
    after = pg.evaluate("""() => {
      const b = S.day; endDay(S, Math.random, []);
      return {before: b, after: S.day,
              schedAfter: S.staff.map(s => s.sched),
              keys: Object.keys(S.today || {}).filter(k => ['laborDayPay','nightPremium','overtimePremium'].includes(k))};
    }""")
    rec("[변환] 다음 날 정산 진행 + 예외/에러 0",
        after["after"] == after["before"] + 1 and len(perrs) == 0 and len(errs) == 0,
        {"before": after["before"], "after": after["after"], "errs": errs[:2], "perrs": perrs[:2]})
    after_norm = [norm_sched(x) for x in after["schedAfter"]]
    rec("[변환] 정산 뒤에도 sched 구간 유지", after_norm == got_staff, after_norm[:2])

    # B. 스테퍼 화면 점검 (알바 탭)
    pg.click("#tabs button:nth-child(2)")
    pg.wait_for_timeout(900)
    pg.evaluate("window.scrollTo(0, 0)")
    pg.wait_for_timeout(200)
    pg.screenshot(path=str(EVID / "sched-02-mobile-staff-tab-top-390x844.png"))
    ui = pg.evaluate("""() => ({
      schedboxes: document.querySelectorAll('#tab-staff .schedbox').length,
      presetbtns: document.querySelectorAll('#tab-staff .schedbox .presetbtn').length,
      stepbtns: document.querySelectorAll('#tab-staff .stepbtn').length,
      intervalAdd: Array.from(document.querySelectorAll('#tab-staff .presetbtn')).filter(b => b.innerText.includes('구간 추가')).length,
      weekendSplit: Array.from(document.querySelectorAll('#tab-staff .presetbtn')).filter(b => b.innerText.includes('주말 따로 설정')).length,
      timelineRows: document.querySelectorAll('#tab-staff .tlrow').length,
      ownerHeading: (document.getElementById('tab-staff').innerText.includes('사장 상주 근무')),
      overflow: document.documentElement.scrollWidth - window.innerWidth
    })""")
    rec("[UI] 스케줄 편집 박스 6개(사장 상주 + 알바 5)", ui["schedboxes"] == 6, ui["schedboxes"])
    rec("[UI] 프리셋 버튼(오픈조·미들조·마감조·풀타임·휴무) 존재", ui["presetbtns"] >= 30, ui["presetbtns"])
    rec("[UI] 30분 스테퍼(−/+) 버튼 존재", ui["stepbtns"] >= 16, ui["stepbtns"])
    rec("[UI] '+ 구간 추가' 버튼 존재", ui["intervalAdd"] >= 1, ui["intervalAdd"])
    rec("[UI] '주말 따로 설정' 버튼 존재", ui["weekendSplit"] >= 1, ui["weekendSplit"])
    rec("[UI] 상단 시간대별 근무 인원 타임라인 15행", ui["timelineRows"] == 15, ui["timelineRows"])
    rec("[UI] 사장 상주 근무 섹션 존재", ui["ownerHeading"], ui["ownerHeading"])

    lay_mobile = audit_layout(pg, "모바일 390×844")

    # 요소별 증빙 스크린샷 (재렌더링 때문에 요소 캡처 대신 스크롤 후 뷰포트 캡처)
    shot_schedbox(pg, 0, EVID / "sched-03-mobile-owner-schedbox-390x844.png")
    shot_schedbox(pg, 1, EVID / "sched-04-mobile-staff-schedbox-390x844.png")

    # B-2. 스테퍼 상호작용: 첫 알바(김서연) 카드
    def first_staff_box():
        return pg.query_selector_all("#tab-staff .schedbox")[1]

    def row_text():
        return pg.evaluate("S.staff[0].sched")

    before_sched = pg.evaluate("JSON.parse(JSON.stringify(S.staff[0].sched))")
    # 퇴근 30분 늦추기 (+)
    box = first_staff_box()
    box.query_selector('button[aria-label="퇴근 30분 늦추기"]').click()
    pg.wait_for_timeout(500)
    after_plus = pg.evaluate("JSON.parse(JSON.stringify(S.staff[0].sched))")
    rec("[스테퍼] '퇴근 30분 늦추기' 클릭 → end +30분",
        after_plus[0]["end"] == before_sched[0]["end"] + 30, {"before": before_sched, "after": after_plus})
    # 출근 30분 늦추기 (+)
    box = first_staff_box()
    box.query_selector('button[aria-label="출근 30분 늦추기"]').click()
    pg.wait_for_timeout(500)
    after_start = pg.evaluate("JSON.parse(JSON.stringify(S.staff[0].sched))")
    rec("[스테퍼] '출근 30분 늦추기' 클릭 → start +30분",
        after_start[0]["start"] == before_sched[0]["start"] + 30, after_start)
    pg.screenshot(path=str(EVID / "sched-05-mobile-stepper-changed-390x844.png"))

    # 프리셋: 첫 알바 → 마감조
    box = first_staff_box()
    box.query_selector("button.presetbtn:has-text('마감조')").click()
    pg.wait_for_timeout(500)
    after_preset = pg.evaluate("JSON.parse(JSON.stringify(S.staff[0].sched))")
    rec("[프리셋] '마감조' → 17:00~22:00",
        after_preset == [{"start": 1020, "end": 1320}], after_preset)

    # 구간 추가 → 2구간
    box = first_staff_box()
    box.query_selector("button.presetbtn:has-text('구간 추가')").click()
    pg.wait_for_timeout(500)
    after_add = pg.evaluate("JSON.parse(JSON.stringify(S.staff[0].sched))")
    rec("[구간 추가] 마감조 → 2구간 생성", len(after_add) == 2, after_add)
    pg.evaluate("document.querySelectorAll('#tab-staff .schedbox')[1].scrollIntoView({block:'center'})")
    pg.wait_for_timeout(250)
    pg.screenshot(path=str(EVID / "sched-06-mobile-two-intervals-390x844.png"))
    lay_two = audit_layout(pg, "모바일 390×844 · 2구간")
    shot_schedbox(pg, 1, EVID / "sched-07-mobile-two-interval-box-390x844.png")

    # 구간 삭제 → 1구간
    box = first_staff_box()
    delbtn = box.query_selector("button.presetbtn:has-text('구간 삭제')")
    if delbtn:
        delbtn.click()
        pg.wait_for_timeout(500)
    after_del = pg.evaluate("JSON.parse(JSON.stringify(S.staff[0].sched))")
    rec("[구간 삭제] 2구간 → 1구간 복원", len(after_del) == 1, after_del)

    # 주말 따로 설정 → 주말 프리셋 표시 → 오픈조 설정 → 평일과 동일하게
    box = first_staff_box()
    box.query_selector("button.presetbtn:has-text('주말 따로 설정')").click()
    pg.wait_for_timeout(500)
    wk_split = pg.evaluate("({wk: S.staff[0].schedWk, hasSame: !!Array.from(document.querySelectorAll('#tab-staff .schedbox')[1].querySelectorAll('button')).find(b=>b.innerText.includes('평일과 동일하게')), hasWkLabel: document.querySelectorAll('#tab-staff .schedbox')[1].innerText.includes('주말')})")
    rec("[주말] '주말 따로 설정' → schedWk 배열 생성 + 동일하게 버튼",
        isinstance(wk_split["wk"], list) and wk_split["hasSame"], wk_split)
    pg.evaluate("""() => {
      const b = document.querySelectorAll('#tab-staff .schedbox')[1];
      const row = Array.from(b.querySelectorAll('.schedrow')).find(r => (r.children[0].innerText || '').trim() === '주말');
      const btn = Array.from(row.querySelectorAll('button')).find(x => x.innerText.trim() === '오픈조');
      btn.click();
    }""")
    pg.wait_for_timeout(500)
    wk_after = pg.evaluate("JSON.parse(JSON.stringify(S.staff[0].schedWk))")
    rec("[주말] 주말 오픈조 클릭 → 주말 구간 변경", wk_after == [{"start": 420, "end": 720}], wk_after)
    pg.evaluate("document.querySelectorAll('#tab-staff .schedbox')[1].scrollIntoView({block:'center'})")
    pg.wait_for_timeout(200)
    pg.screenshot(path=str(EVID / "sched-08-mobile-weekend-split-390x844.png"))
    lay_wk = audit_layout(pg, "모바일 390×844 · 주말 별도")
    box = first_staff_box()
    box.query_selector("button.presetbtn:has-text('주말을 평일과 동일하게')").click()
    pg.wait_for_timeout(500)
    wk_same = pg.evaluate("S.staff[0].schedWk")
    rec("[주말] '평일과 동일하게' → schedWk=null 복원", wk_same is None, wk_same)

    # 사장 상주 상주: 프리셋 클릭
    owner_box = pg.query_selector_all("#tab-staff .schedbox")[0]
    owner_before = pg.evaluate("JSON.parse(JSON.stringify(S.ownerSched))")
    owner_box.query_selector("button.presetbtn:has-text('풀타임')").click()
    pg.wait_for_timeout(500)
    owner_after = pg.evaluate("JSON.parse(JSON.stringify(S.ownerSched))")
    rec("[사장 상주] 프리셋 '풀타임' 클릭 → 12시간 상한 구간",
        owner_after != owner_before and owner_after[0]["end"] - owner_after[0]["start"] == 720, owner_after)
    # 상주 스테퍼: '퇴근 30분 앞당기기' 클릭 (start 는 영업 시작 07:00 경계라 − 불가)
    owner_box = pg.query_selector_all("#tab-staff .schedbox")[0]
    ob = pg.evaluate("JSON.parse(JSON.stringify(S.ownerSched))")
    owner_box.query_selector('button[aria-label="퇴근 30분 앞당기기"]').click()
    pg.wait_for_timeout(500)
    oa = pg.evaluate("JSON.parse(JSON.stringify(S.ownerSched))")
    rec("[사장 상주] 스테퍼 '퇴근 30분 앞당기기' 클릭 → end −30분", oa[0]["end"] == ob[0]["end"] - 30, {"before": ob, "after": oa})
    shot_schedbox(pg, 0, EVID / "sched-09-mobile-owner-edited-390x844.png")
    lay_owner = audit_layout(pg, "모바일 390×844 · 상주 편집")

    # C. 광고 지점 유지 (원스토어 빌드)
    ads = pg.evaluate("""() => ({
      bridge: typeof window.AdBridge === 'object',
      showRewarded: typeof (window.AdBridge || {}).showRewarded === 'function',
      placements: ['offline_double','hire_refresh','rush_boost'].every(k => (AdBridge.__proto__ && true) || String(AdBridge.showRewarded).length > 0),
      milestones: (window.AdBridge && AdBridge.intMilestones) || null,
      interstitial: typeof (window.AdBridge || {}).interstitialOnGrade === 'function',
      wrapper: typeof window.reportModal === 'function' && String(window.reportModal).indexOf('interstitialOnGrade') >= 0,
      rewardedContract: (typeof S !== 'undefined') && !!window.AdBridge && typeof window.AdBridge.showRewarded === 'function'
    })""")
    rec("[광고] 보상형 3종 계약(AdBridge.showRewarded) 유지", ads["bridge"] and ads["showRewarded"], ads)
    rec("[광고] 전면광고 등급 [3,4] 게이트 유지", ads["milestones"] == [3, 4] and ads["interstitial"], ads["milestones"])
    rec("[광고] 후반부 전면광고 래퍼(reportModal) 유지", ads["wrapper"], ads["wrapper"])
    placement_src = pg.evaluate("""() => {
      const html = document.documentElement.innerHTML;
      return ['offline_double','hire_refresh','rush_boost'].map(k => html.indexOf(k) >= 0);
    }""")
    rec("[광고] 보상 placement 3종 문자열 유지", all(placement_src), placement_src)

    rec("[모바일] 스테퍼 조작 중 콘솔 에러 0", len(errs) == 0, errs[:3])
    rec("[모바일] 스테퍼 조작 중 페이지 예외 0", len(perrs) == 0, perrs[:3])
    ctx.close()

    # ============ B(데스크톱 1920×1080) : 웹판 라이브 ============
    ctx2 = b.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=1, locale="ko-KR")
    ctx2.add_init_script("try { localStorage.setItem(%s, %s); } catch (e) {}" % (
        json.dumps(SAVE_KEY), json.dumps(json.dumps(legacy, ensure_ascii=False))))
    pg2 = ctx2.new_page()
    errs2, perrs2 = [], []
    pg2.on("console", lambda m: errs2.append(m.text) if m.type == "error" else None)
    pg2.on("pageerror", lambda e: perrs2.append(str(e)))
    pg2.goto(WEB_URL, wait_until="load")
    pg2.wait_for_timeout(2800)
    dismiss_modals(pg2)
    conv2 = pg2.evaluate("""() => ({staff: S.staff.map(s => s.sched), owner: S.ownerSched,
      name: S.cafeName, sw: !!navigator.serviceWorker})""")
    rec("[데스크톱] 구 세이브 구간 변환 동일(웹판)", [norm_sched(x) for x in conv2["staff"]] == expected_staff
        and norm_sched(conv2["owner"]) == expected_owner, conv2["staff"][0])
    pg2.click("#tabs button:nth-child(2)")
    pg2.wait_for_timeout(900)
    pg2.evaluate("window.scrollTo(0, 0)")
    pg2.wait_for_timeout(200)
    pg2.screenshot(path=str(EVID / "sched-10-desktop-staff-tab-top-1920x1080.png"))
    lay_desk = audit_layout(pg2, "데스크톱 1920×1080")
    shot_schedbox(pg2, 0, EVID / "sched-11-desktop-owner-schedbox-1920x1080.png")
    shot_schedbox(pg2, 1, EVID / "sched-12-desktop-staff-schedbox-1920x1080.png")
    pg2.screenshot(path=str(EVID / "sched-13-desktop-staff-tab-full-1920x1080.png"), full_page=True)
    rec("[데스크톱] 콘솔 에러 0 · 예외 0", len(errs2) == 0 and len(perrs2) == 0, {"errs": errs2[:2], "perrs": perrs2[:2]})
    ctx2.close()
    b.close()

ok = sum(1 for r in rows if r["ok"])
print("\n결과: %d / %d 통과" % (ok, len(rows)))
out = {
    "webUrl": WEB_URL, "onestoreUrl": ONE_URL, "fixture": str(FIXTURE),
    "conversion": {"expectedStaff": expected_staff, "expectedOwner": expected_owner, "got": conv},
    "layout": {"mobile": lay_mobile, "mobileTwoIntervals": lay_two, "mobileWeekend": lay_wk,
               "mobileOwnerEdited": lay_owner, "desktop": lay_desk},
    "results": rows,
}
(EVID / "sched-check.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
sys.exit(0 if ok == len(rows) else 1)
