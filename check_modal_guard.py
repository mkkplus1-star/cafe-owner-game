#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《카페 사장 키우기》 팝업 오클릭 방지 가드(0.8초) 검증 — 라이브(또는 지정) URL을 실제 브라우저로 띄워 확인한다.

    python3 check_modal_guard.py [WEB_URL] [ONESTORE_URL]

확인 (웹 모바일 390×844 · 웹 PC 1280×800 · 원스토어 모바일 390×844):
  A. 모달이 막 열린 직후(가드 0.8초):
     · #modalWrap 에 arming 클래스 · .modal pointer-events:none · 버튼 흐리게(opacity .5)
     · 열리고 ~100ms 안에 실제 탭/클릭(터치 or 마우스) → 무반응(모달 유지·제목 그대로)
     · 가드 중 배경(backdrop) 클릭 → 무반응
     · 가드 중 키보드 Enter 활성화(신뢰된 클릭) → 무반응
  B. 0.8초 뒤(900ms):
     · arming 해제 · pointer-events:auto · 버튼 또렷(opacity 1)
     · 같은 버튼을 실제 탭/클릭 → 정상 동작
  C. 모달이 이어서 뜰 때(이름 → 프롤로그, 초기화 확인 → 이름)마다 새 가드가 다시 걸린다
  D. queueModal 로 여는 모든 팝업(일일 정산·돌발·손님·광고 등 공통 경로)과 확인 모달도 동일
  E. 가드가 끝난 뒤에도 배경(backdrop) 클릭으로는 닫히지 않는다(명시적 버튼으로만 닫힘)
  F. 콘솔 에러 0 · 페이지 예외 0
결과: evidence/check-modal-guard.json · evidence/modal-guard-*.png
"""
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
WEB = sys.argv[1] if len(sys.argv) > 1 else "https://mkkplus1-star.github.io/cafe-owner-game/"
ONE = sys.argv[2] if len(sys.argv) > 2 else "https://mkkplus1-star.github.io/cafe-owner-game/onestore/"
HERE = pathlib.Path(__file__).resolve().parent
EVID = HERE / "evidence"
EVID.mkdir(exist_ok=True)
GUARD_MS = 800

rows = []


def rec(name, ok, detail=""):
    rows.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("OK   " if ok else "FAIL ") + name + ((" — " + str(detail)) if detail != "" else ""))


SNAP_JS = """() => {
  const w = document.getElementById('modalWrap');
  const box = document.getElementById('modalBox');
  const btn = box ? box.querySelector('button') : null;
  const cs = btn ? getComputedStyle(btn) : null;
  const mcs = box ? getComputedStyle(box) : null;
  const h2 = box ? box.querySelector('h2') : null;
  return {
    on: !!(w && w.classList.contains('on')),
    arming: !!(w && w.classList.contains('arming')),
    title: h2 ? (h2.innerText || '').replace(/\\s+/g, ' ').trim() : '',
    pointerEvents: mcs ? mcs.pointerEvents : null,
    btnOpacity: cs ? parseFloat(cs.opacity) : null,
    openedAt: (typeof modalOpenedAt !== 'undefined') ? modalOpenedAt : null,
    elapsed: (typeof modalOpenedAt !== 'undefined') ? Math.round(Date.now() - modalOpenedAt) : null,
    modalOpen: (typeof modalOpen !== 'undefined') ? !!modalOpen : null,
    guardMs: (typeof MODAL_GUARD_MS !== 'undefined') ? MODAL_GUARD_MS : null,
    day: (typeof S !== 'undefined' && S) ? S.day : null,
    seenPrologue: (typeof S !== 'undefined' && S) ? !!S.seenPrologue : null,
    gClosed: window.__gClosed || 0
  };
}"""

BTN_JS = """(txt) => {
  const bs = Array.from(document.querySelectorAll('#modalBox button'));
  const b = bs.find(x => ((x.innerText || x.textContent || '')).replace(/\\s+/g, ' ').trim().includes(txt));
  if (!b) return {found: false, texts: bs.map(x => (x.innerText || '').trim())};
  b.scrollIntoView({block: 'center'});
  const r = b.getBoundingClientRect();
  return {found: true, x: Math.round((r.left + r.width / 2) * 10) / 10, y: Math.round((r.top + r.height / 2) * 10) / 10,
          w: Math.round(r.width), h: Math.round(r.height), text: (b.innerText || '').trim(),
          inView: (r.top + r.height / 2) >= 0 && (r.top + r.height / 2) <= innerHeight
                  && (r.left + r.width / 2) >= 0 && (r.left + r.width / 2) <= innerWidth};
}"""


def snap(pg):
    return pg.evaluate(SNAP_JS)


def rel_wait(pg, ms):
    """modalOpenedAt 기준으로 ms 가 경과할 때까지 기다리고, 그때 경과(ms)를 돌려준다."""
    return pg.evaluate("""(ms) => new Promise(res => {
      const tick = () => { const e = Date.now() - modalOpenedAt;
        if (e >= ms) res(Math.round(e)); else setTimeout(tick, Math.max(1, Math.min(20, ms - e))); };
      tick();
    })""", ms)


def btn_rect(pg, text):
    return pg.evaluate(BTN_JS, text)


def real_tap(pg, x, y, touch):
    if touch:
        pg.touchscreen.tap(x, y)
    else:
        pg.mouse.click(x, y)


def run_view(b, tag, url, vp, mobile, shot_prefix=None):
    ctx = b.new_context(viewport=vp, device_scale_factor=2 if mobile else 1, locale="ko-KR",
                        is_mobile=mobile, has_touch=mobile)
    pg = ctx.new_page()
    errs, perrs = [], []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: perrs.append(str(e)))
    pg.goto(url, wait_until="commit")
    pg.wait_for_function("() => { const w=document.getElementById('modalWrap'); return !!(w && w.classList.contains('on')); }",
                         timeout=15000, polling=10)

    def shot(name):
        if shot_prefix:
            pg.screenshot(path=str(EVID / ("modal-guard-%s-%s.png" % (shot_prefix, name))))

    # ---------- A. 첫 방문: 카페 이름 모달이 곧바로 뜬다 ----------
    s0 = snap(pg)
    rec(f"[{tag}] 가드 상수 800ms · 모달 열림 직후 armed", s0["guardMs"] == GUARD_MS and s0["on"] and s0["arming"]
        and s0["elapsed"] is not None and s0["elapsed"] < GUARD_MS, {"elapsed": s0["elapsed"], "guardMs": s0["guardMs"]})
    rec(f"[{tag}] 가드 중 .modal pointer-events:none", s0["pointerEvents"] == "none",
        {"pointerEvents": s0["pointerEvents"], "title": s0["title"]})

    # ~100ms 시점: 실제 탭/클릭 → 무반응
    e100 = rel_wait(pg, 100)
    r = btn_rect(pg, "건너뛰기")
    rec(f"[{tag}] 이름 모달 '건너뛰기' 버튼 위치 확보(뷰포트 안)", r.get("found") and r.get("inView"), r)
    if r.get("found"):
        real_tap(pg, r["x"], r["y"], mobile)
        s_after = snap(pg)
        pg.wait_for_timeout(60)
        s_after2 = snap(pg)
        rec(f"[{tag}] 가드 중({s_after['elapsed']}ms) 실제 클릭 → 무반응(모달 유지·이름 모달 그대로)",
            s_after2["on"] and "카페 이름" in s_after2["title"] and s_after2["arming"],
            {"elapsedAtClick": s_after["elapsed"], "elapsedAfter": s_after2["elapsed"], "on": s_after2["on"], "title": s_after2["title"]})
        rec(f"[{tag}] 가드 중 버튼 흐리게(opacity<1)", s_after2["btnOpacity"] is not None and s_after2["btnOpacity"] < 0.9 and s_after2["arming"],
            {"btnOpacity": s_after2["btnOpacity"], "elapsed": s_after2["elapsed"]})
    # 가드 중 배경(backdrop) 클릭 → 무반응
    pg.mouse.click(6, 6)
    pg.wait_for_timeout(50)
    sb = snap(pg)
    rec(f"[{tag}] 가드 중 배경(backdrop) 클릭 → 무반응", sb["on"] and "카페 이름" in sb["title"] and sb["arming"],
        {"on": sb["on"], "title": sb["title"], "elapsed": sb["elapsed"]})
    # 가드 중 키보드 Enter(신뢰된 클릭) → 무반응
    pg.evaluate("() => { const b = document.querySelector('#modalBox button'); if (b) b.focus(); }")
    pg.keyboard.press("Enter")
    pg.wait_for_timeout(50)
    sk = snap(pg)
    rec(f"[{tag}] 가드 중 키보드 Enter 활성화 → 무반응", sk["on"] and "카페 이름" in sk["title"] and sk["arming"],
        {"on": sk["on"], "title": sk["title"], "elapsed": sk["elapsed"], "arming": sk["arming"]})

    # ---------- B. 900ms 뒤: 가드 해제 + 정상 클릭 ----------
    e900 = rel_wait(pg, 900)
    s_ready = snap(pg)
    rec(f"[{tag}] {e900}ms 경과 → arming 해제 · pointer-events:auto", (not s_ready["arming"]) and s_ready["pointerEvents"] == "auto",
        {"elapsed": s_ready["elapsed"], "arming": s_ready["arming"], "pointerEvents": s_ready["pointerEvents"]})
    pg.wait_for_timeout(260)   # 버튼 밝아지는 전환(.2s)
    s_bright = snap(pg)
    rec(f"[{tag}] 가드 해제 뒤 버튼 또렷해짐(opacity≈1)", s_bright["btnOpacity"] is not None and s_bright["btnOpacity"] >= 0.99,
        {"btnOpacity": s_bright["btnOpacity"]})

    # 이어서 뜨는 프롤로그 모달도 새 가드가 걸린다: 900ms 뒤 클릭 → 이름 모달 닫히고 프롤로그 등장
    r = btn_rect(pg, "건너뛰기")
    if r.get("found"):
        real_tap(pg, r["x"], r["y"], mobile)
        pg.wait_for_timeout(90)
        s2 = snap(pg)
        rec(f"[{tag}] 900ms 뒤 클릭 → 정상 동작(프롤로그 모달로 전환)", s2["on"] and "카페 사장 키우기" in s2["title"] and s2["title"] != s0["title"],
            {"title": s2["title"], "elapsed": s2["elapsed"]})
        rec(f"[{tag}] 이어서 뜬 모달도 새 가드(arming·경과 {s2['elapsed']}ms)", s2["arming"] and s2["elapsed"] is not None and s2["elapsed"] < GUARD_MS,
            {"arming": s2["arming"], "elapsed": s2["elapsed"]})

        # ---------- 프롤로그 모달: 가드 중 실제 클릭 무반응 → 900ms 뒤 정상 ----------
        rel_wait(pg, 100)
        rp = btn_rect(pg, "영업 시작하기")
        if rp.get("found"):
            real_tap(pg, rp["x"], rp["y"], mobile)
            pg.wait_for_timeout(70)
            sp = snap(pg)
            rec(f"[{tag}] 프롤로그 모달 가드 중 클릭 → 무반응",
                sp["on"] and "카페 사장 키우기" in sp["title"] and sp["arming"] and sp["seenPrologue"] is False,
                {"on": sp["on"], "title": sp["title"], "elapsed": sp["elapsed"], "seenPrologue": sp["seenPrologue"]})
            rel_wait(pg, 900)
            pg.wait_for_timeout(120)
            real_tap(pg, rp["x"], rp["y"], mobile)
            pg.wait_for_timeout(180)
            sp2 = snap(pg)
            rec(f"[{tag}] 프롤로그 모달 900ms 뒤 클릭 → 영업 시작(모달 닫힘)",
                (not sp2["on"]) and sp2["modalOpen"] is False and sp2["seenPrologue"] is True,
                {"on": sp2["on"], "modalOpen": sp2["modalOpen"], "seenPrologue": sp2["seenPrologue"], "day": sp2["day"]})

    # ---------- C. 공통 queueModal 경로(일일 정산·돌발·손님·광고 모두 이 큐를 쓴다) ----------
    pg.evaluate("""() => { window.__gClosed = 0;
      queueModal('<h2>가드 테스트 팝업</h2><div class="mbody"><p>이벤트 팝업 공통 경로</p></div>' +
                 choiceBtns(['확인']), [function(){ window.__gClosed += 1; }]); }""")
    pg.wait_for_timeout(30)
    sg0 = snap(pg)
    rec(f"[{tag}] queueModal 팝업 열림 → armed", sg0["on"] and sg0["arming"] and "가드 테스트 팝업" in sg0["title"],
        {"on": sg0["on"], "arming": sg0["arming"], "title": sg0["title"], "elapsed": sg0["elapsed"]})
    rel_wait(pg, 100)
    rg = btn_rect(pg, "확인")
    if rg.get("found"):
        real_tap(pg, rg["x"], rg["y"], mobile)
        pg.wait_for_timeout(70)
        sg1 = snap(pg)
        rec(f"[{tag}] queueModal 팝업 가드 중 클릭 → 무반응(콜백 미실행)",
            sg1["on"] and "가드 테스트 팝업" in sg1["title"] and sg1["gClosed"] == 0,
            {"on": sg1["on"], "gClosed": sg1["gClosed"], "elapsed": sg1["elapsed"]})
        rel_wait(pg, 900)
        pg.wait_for_timeout(120)
        real_tap(pg, rg["x"], rg["y"], mobile)
        pg.wait_for_timeout(160)
        sg2 = snap(pg)
        rec(f"[{tag}] queueModal 팝업 900ms 뒤 클릭 → 정상 동작(콜백 1회·닫힘)",
            (not sg2["on"]) and sg2["gClosed"] == 1,
            {"on": sg2["on"], "gClosed": sg2["gClosed"]})

    # ---------- D. 확인 모달(처음부터) — 가드 중 취소 무반응 → 900ms 뒤 취소 → 유지 ----------
    d_before = snap(pg)["day"]
    pg.evaluate("() => act('reset')")
    pg.wait_for_timeout(30)
    sr0 = snap(pg)
    rec(f"[{tag}] act('reset') 확인 모달 열림 → armed", sr0["on"] and sr0["arming"] and "처음부터" in sr0["title"],
        {"on": sr0["on"], "arming": sr0["arming"], "title": sr0["title"], "elapsed": sr0["elapsed"]})
    rel_wait(pg, 100)
    rc = btn_rect(pg, "취소")
    if rc.get("found"):
        real_tap(pg, rc["x"], rc["y"], mobile)
        pg.wait_for_timeout(70)
        sr1 = snap(pg)
        rec(f"[{tag}] 확인 모달 가드 중 '취소' 클릭 → 무반응(모달 유지)",
            sr1["on"] and "처음부터" in sr1["title"], {"on": sr1["on"], "title": sr1["title"], "elapsed": sr1["elapsed"]})
        rel_wait(pg, 900)
        pg.wait_for_timeout(120)
        real_tap(pg, rc["x"], rc["y"], mobile)
        pg.wait_for_timeout(160)
        sr2 = snap(pg)
        rec(f"[{tag}] 확인 모달 900ms 뒤 '취소' 클릭 → 닫힘·상태 유지(Day {d_before})",
            (not sr2["on"]) and sr2["day"] == d_before, {"on": sr2["on"], "day": sr2["day"]})

    # ---------- E1. 확인 모달 가드 중 '처음부터 시작' 무반응 → 900ms 뒤 확정 → Day 1 + 이름 모달 새 가드 ----------
    pg.evaluate("() => act('reset')")
    pg.wait_for_timeout(30)
    se0 = snap(pg)
    rec(f"[{tag}] 확인 모달 다시 열림 → armed", se0["on"] and se0["arming"] and "처음부터" in se0["title"],
        {"on": se0["on"], "arming": se0["arming"], "elapsed": se0["elapsed"]})
    rel_wait(pg, 100)
    rcf = btn_rect(pg, "처음부터 시작")
    re_confirm = None
    if rcf.get("found"):
        real_tap(pg, rcf["x"], rcf["y"], mobile)   # 가드 중 → 무반응이어야 함
        pg.wait_for_timeout(70)
        re_confirm = snap(pg)
    rec(f"[{tag}] 확인 모달 가드 중 '처음부터 시작' 클릭 → 무반응(초기화 안 됨)",
        bool(re_confirm and re_confirm["on"] and "처음부터" in re_confirm["title"] and re_confirm["day"] == d_before),
        re_confirm and {"on": re_confirm["on"], "title": re_confirm["title"], "day": re_confirm["day"], "elapsed": re_confirm["elapsed"]})
    rel_wait(pg, 900)
    pg.wait_for_timeout(120)
    if rcf.get("found"):
        real_tap(pg, rcf["x"], rcf["y"], mobile)
        pg.wait_for_timeout(160)
        sr3 = snap(pg)
        rec(f"[{tag}] 900ms 뒤 '처음부터 시작' → Day 1 초기화 + 카페 이름 모달 · 새 가드",
            sr3["on"] and sr3["day"] == 1 and "카페 이름" in sr3["title"] and sr3["arming"] and sr3["elapsed"] < GUARD_MS,
            {"on": sr3["on"], "day": sr3["day"], "title": sr3["title"], "arming": sr3["arming"], "elapsed": sr3["elapsed"]})

    # ---------- E2. 가드 해제 뒤 backdrop 클릭으로는 닫히지 않음 ----------
    rel_wait(pg, 950)
    pg.wait_for_timeout(120)
    pg.mouse.click(8, 8)          # 가드 끝난 뒤 배경 클릭
    pg.wait_for_timeout(140)
    sd = snap(pg)
    rec(f"[{tag}] 가드 해제 뒤 배경(backdrop) 클릭 → 닫히지 않음(명시적 버튼으로만)",
        sd["on"] and "카페 이름" in sd["title"] and not sd["arming"],
        {"on": sd["on"], "title": sd["title"], "arming": sd["arming"]})
    # 이름 모달은 '건너뛰기' 버튼으로 정상 닫기(가드 끝난 상태)
    rs = btn_rect(pg, "건너뛰기")
    if rs.get("found"):
        real_tap(pg, rs["x"], rs["y"], mobile)
        pg.wait_for_timeout(140)

    # ---------- E3. 가드 화면(어두운 버튼 + 상단 막대) / 해제 후 화면 스크린샷 ----------
    pg.evaluate("""() => {
      queueModal('<h2>가드 화면 확인</h2><div class="msub">팝업이 막 뜬 순간</div>' +
                 '<div class="mbody"><p>0.8초 동안 버튼이 잠깁니다.</p></div>' + choiceBtns(['확인']), [function(){}]);
    }""")
    pg.wait_for_function("""() => { const w = document.getElementById('modalWrap'); const b = document.querySelector('#modalBox .btn');
      return !!(w && w.classList.contains('arming') && b && parseFloat(getComputedStyle(b).opacity) < 0.6); }""",
                         timeout=2000, polling=10)
    shot("01-arming")
    pg.wait_for_function("() => !document.getElementById('modalWrap').classList.contains('arming')", timeout=3000, polling=20)
    pg.wait_for_timeout(280)
    shot("02-ready")
    rr = btn_rect(pg, "확인")
    if rr.get("found"):
        real_tap(pg, rr["x"], rr["y"], mobile)
        pg.wait_for_timeout(140)

    # ---------- F. 콘솔 에러·페이지 예외 ----------
    rec(f"[{tag}] 콘솔 에러 0 · 페이지 예외 0", len(errs) == 0 and len(perrs) == 0,
        {"errs": errs[:5], "perrs": perrs[:5]})
    ctx.close()


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
    run_view(b, "웹 모바일 390", WEB, {"width": 390, "height": 844}, True, "web-mobile-390x844")
    run_view(b, "웹 PC 1280", WEB, {"width": 1280, "height": 800}, False, "web-desktop-1280x800")
    run_view(b, "원스토어 모바일 390", ONE, {"width": 390, "height": 844}, True, "onestore-mobile-390x844")
    b.close()

ok = all(r["ok"] for r in rows)
(EVID / "check-modal-guard.json").write_text(
    json.dumps({"url": {"web": WEB, "onestore": ONE}, "ok": ok, "guardMs": GUARD_MS, "rows": rows},
               ensure_ascii=False, indent=1), encoding="utf-8")
print("\n%d/%d OK" % (sum(1 for r in rows if r["ok"]), len(rows)))
sys.exit(0 if ok else 1)
