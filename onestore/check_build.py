#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""원스토어 Web 상품 실행 페이지 검증 — 라이브(또는 지정) URL을 실제 브라우저로 띄워 확인한다.

    python3 onestore/check_build.py [URL]

확인:
  A. 실배포 상태(2026-12-20 지면 ID 발급 + 전면 7일 주기·세션 5분 보호·300초·하루 2회 반영 후)
     · 원스토어 빌드 플래그 · one-bridge 로드 · mode onestore · 지면 4종에 발급 ID
     · adsLimited 해제 · 상·하단 배너 자리 숨김은 유지(원스토어 Web 에는 배너 지면이 없다)
     · 전면 게이트 = 게임 내 7일 · 세션 300,000ms · 간격 300,000ms · 하루 2회 / 보상 실패 사유 안내 함수 존재
     · 브리지 초기화 상태(일반 브라우저 = unsupported) · 외부 광고 문자열/요청 0건
     · PWA(매니페스트·서비스워커) 제거 · canonical /onestore/ · 콘솔 에러·페이지 예외 0
  B. 지면 발급 상태(one-bridge.js 응답을 가짜 브리지로 바꿔 끼움 — 보상·전면 로직 예행)
     · 지면 인식: adsLimited 해제 · 배너 자리 숨김 유지
     · 보상형: rewarded → true / dismissed·no_fill·unsupported → false + 사유별 안내 문구
     · 보상형: 브리지·지면이 늦게 실려도(0.8초 뒤) 누른 시점에 기다렸다 성공(영구 차단 회귀 방지)
     · 전면: 7의 배수 일차만 · 시작 5분 미경과 차단 · 같은 일차 1회 · 300초 쿨다운 · 하루 2회 상한 · 리워드 직후 5분 겹침 방지
  C. 보상 버튼 3종 노출·실 ID 배선(실플레이 세이브 주입 후 팝업·버튼 직접 클릭)
     · 자리를 비운 사이 팝업의 '광고 보고 2배로 받기' 버튼 노출 → 오프라인 2배 지급
     · 운영 탭 러시 부스트·면접 탭 새 후보 보기 버튼 노출 → 발급된 리워드 ID 로 요청
     · 전면광고도 발급된 전면 ID 로 요청
  D. 실제 정산 흐름(게임 본문 endDay → reportModal) — 시작 5분 미경과 Day 7 미노출 · 5분 경과 후 Day 14 노출(태그 day14)
     · 300초 쿨다운 안의 Day 21 미노출 · 저장값(days·count) 기록 확인
결과: evidence/check-build.json · evidence/09·10·11·12-onestore-*.png
"""
import json
import pathlib
import sys
import time

from playwright.sync_api import sync_playwright

# 2026-12-17 ONEconsole > 수익화 > 인앱 광고 발급분(2026-12-17 원본으로 교체된 one-bridge.js PLACEMENTS) — onestore/one-bridge.js PLACEMENTS 와 같아야 한다
REAL_PLACEMENTS = {
    "offline_double": "xAAAU-D7HW-XQDH-YP7B",
    "hire_refresh": "xAAAU-D7HW-XQDH-YP7B",
    "rush_boost": "xAAAU-D7HW-XQDH-YP7B",
    "interstitial": "xCYS2-XUY6-HXCF-UUYE",
}

# 전면광고 기준(2026-12-20 사용자 지시: 더 늦춤): 게임 내 7일마다 · 시작 5분 보호 · 300초(5분) · 하루 2회
INT_EVERY_DAYS = 7
INT_MIN_SESSION_MS = 300000
INT_MIN_GAP_MS = 300000
INT_DAILY_CAP = 2
INT_KEY = "cafeOwnerInt.v3"

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
URL = sys.argv[1] if len(sys.argv) > 1 else "https://mkkplus1-star.github.io/cafe-owner-game/onestore/"
HERE = pathlib.Path(__file__).resolve().parent
EVID = HERE.parent / "evidence"
EVID.mkdir(exist_ok=True)
FIXTURE = HERE / "evidence" / "legacy-save-v1-sample.json"   # 실플레이 세이브(이름·알바·Day 13)

rows = []


def rec(name, ok, detail=""):
    rows.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("OK   " if ok else "FAIL ") + name + ((" — " + str(detail)) if detail != "" else ""))


FAKE_BRIDGE_JS = """
window.__FAKE_CALLS__ = [];
window.__FAKE_REWARD__ = 'rewarded';
window.__FAKE_REASON__ = '';
window.__FAKE_INTERSTITIAL__ = 'shown';
window.__FAKE_SUPPORT__ = { rewarded: true, interstitial: true };
window.__ONESTORE_ADS__ = {
  placements: { offline_double: 'test-rwd', hire_refresh: 'test-rwd', rush_boost: 'test-rwd', interstitial: 'test-int' },
  initState: function () { return 'ready'; },
  isReady: function () { return true; },
  isSupported: function (t) { return window.__FAKE_SUPPORT__[t] !== false; },
  showRewarded: function (opt) {
    window.__FAKE_CALLS__.push({ kind: 'rewarded', placementId: opt.placementId, requestId: opt.requestId });
    var st = window.__FAKE_REWARD__;
    return Promise.resolve({ status: st, reason: st === 'rewarded' ? '' : (window.__FAKE_REASON__ || 'user_cancelled') });
  },
  showInterstitial: function (opt) {
    window.__FAKE_CALLS__.push({ kind: 'interstitial', placementId: opt.placementId, tag: opt.tag });
    return Promise.resolve({ status: window.__FAKE_INTERSTITIAL__ });
  },
  getRewardStatus: function () { return Promise.resolve({ status: 'rewarded' }); }
};
"""

CLOSE_MODALS_JS = """() => {
  let closed = 0;
  for (let i = 0; i < 8; i++) {
    const w = document.getElementById('modalWrap');
    if (!w || !w.classList.contains('on')) break;
    const b = document.querySelector('#modalBox .choices button.primary') ||
              document.querySelector('#modalBox .choices button');
    if (!b) break;
    b.click(); closed += 1;
  }
  return closed;
}"""


def new_page(b, with_fake=False):
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR",
                        is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    if with_fake:
        pg.route("**/onestore/one-bridge.js", lambda route: route.fulfill(status=200,
                 content_type="application/javascript; charset=utf-8", body=FAKE_BRIDGE_JS))
    errs, perrs, hosts = [], [], set()
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: perrs.append(str(e)))
    pg.on("request", lambda r: hosts.add(r.url.split("/")[2] if "://" in r.url else r.url))
    return ctx, pg, errs, perrs, hosts


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])

    # ================= A. 실배포(지면 ID 발급 + 전면 5일 주기 반영) =================
    ctx, pg, errs, perrs, hosts = new_page(b, with_fake=False)
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(6000)   # waitForPlacements(40) × 250ms = 10초 상한 · 6초면 브리지·SDK 확인에 충분
    info = pg.evaluate("""() => {
      const vis = id => { const e = document.getElementById(id); return e ? getComputedStyle(e).display !== 'none' : null; };
      const br = window.__ONESTORE_ADS__;
      let diag = null;
      try { diag = br && br.getDiag ? br.getDiag() : null; } catch (e) { diag = String(e); }
      return {
        buildFlag: !!window.__ONESTORE_BUILD__,
        bridge: !!br,
        placements: (br && br.placements) || null,
        initState: (br && br.initState) ? br.initState() : null,
        diag: diag,
        mode: (typeof AD_CONFIG !== 'undefined' && AD_CONFIG.mode) || null,
        adTop: vis('ad-top'), adBottom: vis('ad-bottom'),
        limited: (typeof AdBridge !== 'undefined' && AdBridge.isLimited) ? AdBridge.isLimited() : null,
        everyDays: (typeof AdBridge !== 'undefined') ? AdBridge.intEveryDays : null,
        minSessionMs: (typeof AdBridge !== 'undefined') ? AdBridge.intMinSessionMs : null,
        minGapMs: (typeof AdBridge !== 'undefined') ? AdBridge.intMinGapMs : null,
        dailyCap: (typeof AdBridge !== 'undefined') ? AdBridge.intDailyCap : null,
        failMessageFn: (typeof AdBridge !== 'undefined' && typeof AdBridge.failMessage === 'function'),
        adsenseStrings: (document.documentElement.innerHTML.match(/adsbygoogle|googlesyndication|pagead2|doubleclick/g) || []).length,
        manifest: !!document.querySelector('link[rel="manifest"]'),
        canonical: (document.querySelector('link[rel="canonical"]') || {}).href || '',
        modal: (document.getElementById('modalBox').innerText || '').slice(0, 40),
        overflow: document.documentElement.scrollWidth - window.innerWidth
      };
    }""")
    rec("[실배포] 원스토어 빌드 플래그", info["buildFlag"] is True, info["buildFlag"])
    rec("[실배포] one-bridge 브리지 로드", info["bridge"] is True, info["bridge"])
    rec("[실배포] 광고 모드 onestore", info["mode"] == "onestore", info["mode"])
    rec("[실배포] 지면 4종 발급 ID 반영", info["placements"] == REAL_PLACEMENTS, info["placements"])
    rec("[실배포] 브리지 초기화 상태 = unsupported(일반 브라우저)", info["initState"] == "unsupported", info["initState"])
    rec("[실배포] 진단값(platform=BROWSER·rewarded=false)",
        isinstance(info["diag"], dict) and info["diag"].get("platform") == "BROWSER" and info["diag"].get("rewarded") is False,
        info["diag"])
    rec("[실배포] adsLimited 해제(보상 경로 열림)", info["limited"] is False, info["limited"])
    rec("[실배포] 상단 배너 자리 숨김(배너 지면 없음)", info["adTop"] is False, info["adTop"])
    rec("[실배포] 하단 배너 자리 숨김(배너 지면 없음)", info["adBottom"] is False, info["adBottom"])
    rec("[실배포] 전면 주기 = 게임 내 7일", info["everyDays"] == INT_EVERY_DAYS, info["everyDays"])
    rec("[실배포] 전면 시작 5분 보호 = 300,000ms", info["minSessionMs"] == INT_MIN_SESSION_MS, info["minSessionMs"])
    rec("[실배포] 전면 최소 간격 = 300,000ms(5분)", info["minGapMs"] == INT_MIN_GAP_MS, info["minGapMs"])
    rec("[실배포] 전면 하루 상한 = 2회", info["dailyCap"] == INT_DAILY_CAP, info["dailyCap"])
    rec("[실배포] 보상 실패 사유 안내 함수", info["failMessageFn"] is True, info["failMessageFn"])
    rec("[실배포] 외부 광고 문자열 0건", info["adsenseStrings"] == 0, info["adsenseStrings"])
    rec("[실배포] PWA 배선 제거(manifest 없음)", info["manifest"] is False, info["manifest"])
    rec("[실배포] canonical = /onestore/", info["canonical"].endswith("/cafe-owner-game/onestore/"), info["canonical"])
    rec("[실배포] 첫 방문 모달 = 카페 이름 정하기", "카페 이름 정하기" in info["modal"], info["modal"].replace("\n", " "))
    rec("[실배포] 가로 넘침 0", info["overflow"] <= 1, info["overflow"])
    bad_hosts = sorted(h for h in hosts if "doubleclick" in h or "googlesyndication" in h or "adservice" in h)
    rec("[실배포] 외부 광고 요청 0건", len(bad_hosts) == 0, bad_hosts)
    rec("[실배포] 콘솔 에러 0건", len(errs) == 0, errs[:3])
    rec("[실배포] 페이지 예외 0건", len(perrs) == 0, perrs[:3])
    pg.screenshot(path=str(EVID / "09-onestore-default-390x844.png"))
    ctx.close()

    # ================= B. 지면 발급 상태(가짜 브리지) =================
    ctx, pg, errs, perrs, hosts = new_page(b, with_fake=True)
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(2500)
    b_info = pg.evaluate("""() => ({
      bridge: !!window.__ONESTORE_ADS__,
      placements: (window.__ONESTORE_ADS__ || {}).placements || null,
      limited: (typeof AdBridge !== 'undefined' && AdBridge.isLimited) ? AdBridge.isLimited() : null,
      adTop: getComputedStyle(document.getElementById('ad-top')).display,
      adBottom: getComputedStyle(document.getElementById('ad-bottom')).display,
      wrapperInstalled: typeof window.reportModal === 'function' && String(window.reportModal).indexOf('interstitialOnDay') >= 0,
      everyDays: (typeof AdBridge !== 'undefined') ? AdBridge.intEveryDays : null,
      minSessionMs: (typeof AdBridge !== 'undefined') ? AdBridge.intMinSessionMs : null,
      minGapMs: (typeof AdBridge !== 'undefined') ? AdBridge.intMinGapMs : null,
      dailyCap: (typeof AdBridge !== 'undefined') ? AdBridge.intDailyCap : null
    })""")
    rec("[발급] 가짜 브리지 지면 인식", b_info["bridge"] is True and (b_info["placements"] or {}).get("rush_boost") == "test-rwd", b_info["placements"])
    rec("[발급] adsLimited 해제", b_info["limited"] is False, b_info["limited"])
    rec("[발급] 배너 자리 숨김 유지", b_info["adTop"] == "none" and b_info["adBottom"] == "none", {"top": b_info["adTop"], "bottom": b_info["adBottom"]})
    rec("[발급] 전면광고 정산 래퍼 설치(reportModal)", b_info["wrapperInstalled"] is True, b_info["wrapperInstalled"])
    rec("[발급] 전면 기준 = 7일 · 시작 5분 보호 · 300초 · 하루 2회",
        (b_info["everyDays"], b_info["minSessionMs"], b_info["minGapMs"], b_info["dailyCap"]) == (INT_EVERY_DAYS, INT_MIN_SESSION_MS, INT_MIN_GAP_MS, INT_DAILY_CAP),
        {"everyDays": b_info["everyDays"], "minSessionMs": b_info["minSessionMs"], "minGapMs": b_info["minGapMs"], "dailyCap": b_info["dailyCap"]})

    flow = pg.evaluate("""(async () => {
      const out = {};
      const KEY = 'cafeOwnerInt.v3';
      const d = new Date();
      const today = d.getFullYear() + '-' + (d.getMonth() + 1) + '-' + d.getDate();
      const setInt = (obj) => localStorage.setItem(KEY, JSON.stringify(obj));
      try {
        // 1) 보상형: rewarded → true, 호출 기록 · GA4 이벤트
        window.__FAKE_CALLS__ = [];
        const evBefore = (window.dataLayer || []).length;
        window.__FAKE_REWARD__ = 'rewarded';
        out.okTrue = await AdBridge.showRewarded('rush_boost');
        out.callsAfterTrue = window.__FAKE_CALLS__.slice();
        const evs = (window.dataLayer || []).slice(evBefore).map(a => Array.from(a)).filter(x => x[0] === 'event').map(x => x[1]);
        out.events = evs;
        out.failAfterOk = AdBridge.lastFailReason();
        // 2) 보상형 실패 사유 구분 — dismissed / no_fill / unsupported
        window.__FAKE_REWARD__ = 'dismissed'; window.__FAKE_REASON__ = '';
        out.okDismissed = await AdBridge.showRewarded('offline_double');
        out.msgDismissed = AdBridge.failMessage();
        window.__FAKE_REWARD__ = 'failed'; window.__FAKE_REASON__ = 'no_fill';
        out.okNoFill = await AdBridge.showRewarded('offline_double');
        out.msgNoFill = AdBridge.failMessage();
        window.__FAKE_SUPPORT__.rewarded = false;
        out.okUnsupported = await AdBridge.showRewarded('offline_double');
        out.msgUnsupported = AdBridge.failMessage();
        window.__FAKE_SUPPORT__.rewarded = true;
        // 3) 회귀 방지: 브리지·지면이 늦게 실려도(0.8초 뒤) 누른 시점 대기 후 성공해야 한다
        window.__FAKE_REWARD__ = 'rewarded'; window.__FAKE_REASON__ = '';
        window.__FAKE_CALLS__ = [];
        const ads = window.__ONESTORE_ADS__;
        delete window.__ONESTORE_ADS__;
        setTimeout(function () { window.__ONESTORE_ADS__ = ads; }, 800);
        out.lateBridge = await AdBridge.showRewarded('offline_double');
        out.lateBridgeCalls = window.__FAKE_CALLS__.length;
        // 3b) 브리지는 있고 지면 ID 만 늦게 실리는 경우
        const saved = ads.placements;
        ads.placements = {};
        setTimeout(function () { ads.placements = saved; }, 800);
        out.latePlacement = await AdBridge.showRewarded('hire_refresh');
        // 4) 전면 게이트 — 게임 내 7일 주기 · 시작 후 5분 보호
        window.__FAKE_CALLS__ = [];
        window.__cafeRewardedAt = 0;
        try { localStorage.removeItem(KEY); } catch (e) {}
        window.__cafeIntSessionStart = Date.now();            // 방금 시작(세션 5분 미경과)
        out.day13 = AdBridge.interstitialOnDay(13);           // 7의 배수 아님
        out.day7TooEarly = AdBridge.interstitialOnDay(7);     // 진행은 맞지만 시작 5분 미경과 → 차단
        window.__cafeIntSessionStart = Date.now() - 301000;   // 시작 5분 경과
        out.day7 = AdBridge.interstitialOnDay(7);             // 첫 노출
        out.callAfterDay7 = window.__FAKE_CALLS__.slice();
        out.day7again = AdBridge.interstitialOnDay(7);        // 같은 일차 1회
        out.day14cooldown = AdBridge.interstitialOnDay(14);   // 300초 쿨다운 차단
        // 299초 경과 → 아직 차단 / 301초 경과 → 허용
        setInt({ last: Date.now() - 299000, date: today, count: 1, days: [7] });
        out.day14gap299 = AdBridge.interstitialOnDay(14);
        setInt({ last: Date.now() - 301000, date: today, count: 1, days: [7] });
        out.day14gap301 = AdBridge.interstitialOnDay(14);
        // 5) 리워드 시청 직후 5분 겹침 방지
        setInt({ last: Date.now() - 301000, date: today, count: 1, days: [7] });
        window.__cafeRewardedAt = Date.now();
        out.blockedByReward = AdBridge.interstitialOnDay(14);
        window.__cafeRewardedAt = Date.now() - 301000;
        out.day14afterRewardGap = AdBridge.interstitialOnDay(14);
        // 6) 하루 2회 상한
        setInt({ last: Date.now() - 301000, date: today, count: 2, days: [7, 14] });
        out.capped = AdBridge.interstitialOnDay(21);
        out.totalCalls = window.__FAKE_CALLS__.length;
        out.stored = JSON.parse(localStorage.getItem(KEY) || '{}');
      } catch (e) { out.error = String(e); }
      return out;
    })()""")
    rec("[발급] 보상형 rewarded → true", flow.get("okTrue") is True, flow.get("okTrue"))
    c0 = (flow.get("callsAfterTrue") or [{}])[0]
    rec("[발급] 보상형 지면 ID = test-rwd · requestId 포함", c0.get("placementId") == "test-rwd" and str(c0.get("requestId", "")).startswith("cafe-"), c0)
    rec("[발급] 보상형 GA4 ad_reward_click·ad_impression·ad_reward_granted", all(k in (flow.get("events") or []) for k in ("ad_reward_click", "ad_impression", "ad_reward_granted")), flow.get("events"))
    rec("[발급] 보상 성공 시 실패 사유 비움", flow.get("failAfterOk") == "", flow.get("failAfterOk"))
    rec("[발급] 보상 중도이탈(dismissed) → false + '끝까지 봐야' 안내",
        flow.get("okDismissed") is False and "끝까지 봐야" in (flow.get("msgDismissed") or ""),
        {"ok": flow.get("okDismissed"), "msg": flow.get("msgDismissed")})
    rec("[발급] 보상 no_fill → false + 재고 없음 안내(사유 표기)",
        flow.get("okNoFill") is False and "no_fill" in (flow.get("msgNoFill") or ""),
        {"ok": flow.get("okNoFill"), "msg": flow.get("msgNoFill")})
    rec("[발급] 보상 미지원 → false + 앱 업데이트 안내(unsupported)",
        flow.get("okUnsupported") is False and "unsupported" in (flow.get("msgUnsupported") or ""),
        {"ok": flow.get("okUnsupported"), "msg": flow.get("msgUnsupported")})
    rec("[발급] 회귀: 브리지가 0.8초 늦게 실려도 보상 성공", flow.get("lateBridge") is True and flow.get("lateBridgeCalls") == 1,
        {"ok": flow.get("lateBridge"), "calls": flow.get("lateBridgeCalls")})
    rec("[발급] 회귀: 지면 ID 가 0.8초 늦게 실려도 보상 성공", flow.get("latePlacement") is True, flow.get("latePlacement"))
    rec("[발급] 전면: Day 13(7의 배수 아님) 미노출", flow.get("day13") is False, flow.get("day13"))
    rec("[발급] 전면: Day 7 · 시작 5분 미경과 → 차단", flow.get("day7TooEarly") is False, flow.get("day7TooEarly"))
    rec("[발급] 전면: Day 7 첫 노출(5분 경과 후)", flow.get("day7") is True and len(flow.get("callAfterDay7") or []) == 1, flow.get("callAfterDay7"))
    c5 = (flow.get("callAfterDay7") or [{}])[0]
    rec("[발급] 전면 지면 ID = test-int · tag day7", c5.get("placementId") == "test-int" and c5.get("tag") == "day7", c5)
    rec("[발급] 전면: 같은 일차(Day 7) 중복 차단", flow.get("day7again") is False, flow.get("day7again"))
    rec("[발급] 전면: 300초 쿨다운 차단(직후 Day 14)", flow.get("day14cooldown") is False, flow.get("day14cooldown"))
    rec("[발급] 전면: 299초 경과 → 아직 차단", flow.get("day14gap299") is False, flow.get("day14gap299"))
    rec("[발급] 전면: 301초 경과 → Day 14 노출", flow.get("day14gap301") is True, flow.get("day14gap301"))
    rec("[발급] 전면: 리워드 시청 5분 내 겹침 차단", flow.get("blockedByReward") is False, flow.get("blockedByReward"))
    rec("[발급] 전면: 리워드 5분 경과 후 Day 14 노출", flow.get("day14afterRewardGap") is True, flow.get("day14afterRewardGap"))
    rec("[발급] 전면: 하루 2회 상한 차단", flow.get("capped") is False, flow.get("capped"))
    rec("[발급] 저장값 = days·count·last 기록", (flow.get("stored") or {}).get("count") == 2
        and (flow.get("stored") or {}).get("days") == [7, 14], flow.get("stored"))
    rec("[발급] evaluate 예외 없음", "error" not in flow, flow.get("error", ""))

    # 게임 진입 스모크 (원스토어 빌드에서도 게임이 그대로 도는지)
    pg.fill("#cafeNameInput", "원스토어카페")
    pg.click("#modalBox .choices button.primary")
    pg.wait_for_timeout(500)
    pg.click("#modalBox .choices button.primary")   # 영업 시작하기
    pg.wait_for_timeout(600)
    hud = pg.evaluate("""() => ({
      hud: (document.getElementById('hud').innerText || '').replace(/\\n/g, ' ').slice(0, 100),
      tabs: document.querySelectorAll('#tabs button').length,
      overflow: document.documentElement.scrollWidth - window.innerWidth
    })""")
    rec("[발급] 게임 진입 HUD·탭 정상", "동네 카페" in hud["hud"] and hud["tabs"] == 7, hud["hud"][:60])
    rec("[발급] 가로 넘침 0", hud["overflow"] <= 1, hud["overflow"])
    rec("[발급] 콘솔 에러 0건", len(errs) == 0, errs[:3])
    rec("[발급] 페이지 예외 0건", len(perrs) == 0, perrs[:3])
    bad_hosts = sorted(h for h in hosts if "doubleclick" in h or "googlesyndication" in h or "adservice" in h)
    rec("[발급] 외부 광고 요청 0건", len(bad_hosts) == 0, bad_hosts)
    pg.screenshot(path=str(EVID / "10-onestore-with-placements-390x844.png"))
    ctx.close()

    # ================= C. 보상 버튼 3종 노출·실 ID 배선(실세이브 주입) =================
    # 실플레이 세이브(Day 13 · 알바 5명)를 심고 띄운 뒤 오프라인 팝업·면접 탭·운영 탭의 보상 버튼을 실제로 눌러 본다.
    # 데스크톱 브라우저에는 원스토어 앱이 없으므로 SDK 응답만 스텁하고, **게임이 발급 ID 를 그대로 넘기는지**를 본다.
    ctx, pg, errs, perrs, hosts = new_page(b, with_fake=False)
    save = json.loads(FIXTURE.read_text(encoding="utf-8"))
    save["lastSeen"] = int(time.time() * 1000)          # 부팅 시 오프라인 자동 정산은 끄고 아래에서 직접 띄운다
    save["pendingOffline"] = None
    pg.add_init_script("try{localStorage.setItem('cafeSajangSaveV1', %s);}catch(e){}"
                       % json.dumps(json.dumps(save, ensure_ascii=False)))
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(3000)
    pg.evaluate("""() => { S.pendingOffline = { amount: 120000, hours: 3, claimed: false }; offlineModal(); }""")
    pg.wait_for_timeout(400)

    popup = pg.evaluate("""() => {
      const box = document.getElementById('modalBox');
      return {
        title: ((box.querySelector('h2') || {}).innerText || '').trim(),
        btns: Array.from(box.querySelectorAll('.choices button')).map(b => b.innerText.replace(/\\n/g, ' ')),
        pending: (typeof S !== 'undefined' && S.pendingOffline) ? S.pendingOffline.amount : null,
        limited: (typeof AdBridge !== 'undefined') ? AdBridge.isLimited() : null
      };
    }""")
    rec("[보상] 자리를 비운 사이 팝업 + '광고 보고 2배' 버튼 노출",
        "자리를 비운 사이" in popup["title"] and any("광고 보고 2배" in b for b in popup["btns"]),
        {"title": popup["title"], "btns": popup["btns"]})
    rec("[보상] 실배포 세이브에서도 adsLimited 해제", popup["limited"] is False, popup["limited"])

    pg.evaluate("""() => {
      window.__REAL_CALLS__ = [];
      const b = window.__ONESTORE_ADS__;
      if (!b) return;
      b.initState = function () { return 'ready'; };   // 데스크톱은 unsupported → 폰(준비 완료) 상태를 흉내
      b.isSupported = function () { return true; };
      b.showRewarded = function (opt) {
        window.__REAL_CALLS__.push({ kind: 'rewarded', placementId: opt.placementId, requestId: opt.requestId });
        return Promise.resolve({ status: 'rewarded' });
      };
      b.showInterstitial = function (opt) {
        window.__REAL_CALLS__.push({ kind: 'interstitial', placementId: opt.placementId, tag: opt.tag });
        return Promise.resolve({ status: 'shown' });
      };
    }""")

    # 1) 오프라인 2배
    pg.click("#modalBox .choices button")
    pg.wait_for_timeout(900)
    once = pg.evaluate("""() => ({
      calls: window.__REAL_CALLS__.slice(),
      toast: (document.getElementById('toast').innerText || '').replace(/\\n/g, ' '),
      claimed: (typeof S !== 'undefined' && S.pendingOffline) ? !!S.pendingOffline.claimed : null
    })""")
    c1 = (once["calls"] or [{}])[0]
    rec("[보상1] 오프라인 2배 → 발급 리워드 ID 로 광고 요청",
        c1.get("placementId") == REAL_PLACEMENTS["offline_double"] and str(c1.get("requestId", "")).startswith("cafe-"), c1)
    amt = popup["pending"]
    expect2x = ("{:,}원".format(int(amt) * 2)) if amt else ""
    rec("[보상1] 시청 후 2배 금액 지급", once["claimed"] is True and (expect2x == "" or expect2x in once["toast"]),
        {"pending": amt, "기대": expect2x, "toast": once["toast"]})
    pg.screenshot(path=str(EVID / "11-onestore-reward-buttons-390x844.png"))

    # 2) 러시 부스트(운영 탭)
    rush_btn = pg.evaluate("""() => {
      const b = Array.from(document.querySelectorAll('#tab-home button')).find(x => x.innerText.includes('러시 부스트'));
      return b ? b.innerText.replace(/\\n/g, ' ') : null;
    }""")
    rec("[보상2] 운영 탭 러시 부스트 버튼 노출", rush_btn is not None, rush_btn)
    pg.evaluate("""() => {
      const b = Array.from(document.querySelectorAll('#tab-home button')).find(x => x.innerText.includes('러시 부스트'));
      if (b) b.click();
    }""")
    pg.wait_for_timeout(800)
    rush = pg.evaluate("""() => ({ calls: window.__REAL_CALLS__.slice(),
                                  toast: (document.getElementById('toast').innerText || '').replace(/\\n/g, ' '),
                                  rushUntil: (typeof S !== 'undefined') ? S.rushUntil : null,
                                  now: (typeof absMin === 'function' && typeof S !== 'undefined') ? absMin(S) : null })""")
    c2 = (rush["calls"] or [{}])[-1]
    rec("[보상2] 러시 부스트 → 발급 리워드 ID 로 광고 요청",
        c2.get("placementId") == REAL_PLACEMENTS["rush_boost"], c2)
    rec("[보상2] 시청 후 30분 부스트 적용",
        rush["rushUntil"] is not None and rush["now"] is not None and rush["rushUntil"] > rush["now"],
        {"rushUntil": rush["rushUntil"], "now": rush["now"], "toast": rush["toast"]})

    # 3) 면접 후보 새로고침(면접 탭) — 무료 1회 뒤 3분 쿨다운에서 광고 경로
    pg.click("#tabs button:nth-child(3)")
    pg.wait_for_timeout(400)
    hire_btn = pg.evaluate("""() => {
      const b = Array.from(document.querySelectorAll('#tab-hire button')).find(x => x.innerText.includes('새 후보 보기'));
      return b ? b.innerText.replace(/\\n/g, ' ') : null;
    }""")
    rec("[보상3] 면접 탭 새 후보 보기 버튼 노출", hire_btn is not None, hire_btn)
    pg.evaluate("""() => {
      const b = Array.from(document.querySelectorAll('#tab-hire button')).find(x => x.innerText.includes('새 후보 보기'));
      if (b) b.click();
    }""")
    pg.wait_for_timeout(500)   # 무료 새로고침 1회(candFreeAt = now+180)
    pg.evaluate("""() => { window.__REAL_CALLS__ = [];
      const b = Array.from(document.querySelectorAll('#tab-hire button')).find(x => x.innerText.includes('새 후보 보기'));
      if (b) b.click(); }""")
    pg.wait_for_timeout(800)
    hire = pg.evaluate("""() => ({ calls: window.__REAL_CALLS__.slice(),
                                   toast: (document.getElementById('toast').innerText || '').replace(/\\n/g, ' '),
                                   label: (function(){const b = Array.from(document.querySelectorAll('#tab-hire button')).find(x => x.innerText.includes('새 후보 보기')); return b ? b.innerText.replace(/\\n/g, ' ') : null;})() })""")
    c3 = (hire["calls"] or [{}])[-1]
    rec("[보상3] 새 후보 보기(쿨다운) → 발급 리워드 ID 로 광고 요청",
        c3.get("placementId") == REAL_PLACEMENTS["hire_refresh"], c3)
    rec("[보상3] 시청 후 새 후보 도착", "새 면접 후보가 도착했어요" in hire["toast"], hire["toast"])

    rec("[보상] 콘솔 에러 0건", len(errs) == 0, errs[:3])
    rec("[보상] 페이지 예외 0건", len(perrs) == 0, perrs[:3])
    bad_hosts = sorted(h for h in hosts if "doubleclick" in h or "googlesyndication" in h or "adservice" in h)
    rec("[보상] 외부 광고 요청 0건", len(bad_hosts) == 0, bad_hosts)

    # ================= D. 실제 정산 흐름(endDay → reportModal) — Day 7(세션 5분 미경과)·Day 14·Day 21 =================
    # 게임 본문 정산을 그대로 돌려, 전면광고가 '게임 내 7일' · '시작 5분 경과 후'에만 나가고 300초 쿨다운이 걸리는지 본다.
    d_setup = pg.evaluate("""() => {
      try { localStorage.removeItem('cafeOwnerInt.v3'); } catch (e) {}
      window.__cafeRewardedAt = 0;
      window.__cafeIntPending = false;
      window.__cafeIntSessionStart = Date.now();   // 시작 직후(5분 미경과)
      window.__REAL_CALLS__ = [];
      S.day = 7;
      return { day: S.day };
    }""")
    pg.evaluate("""() => { const evs = []; endDay(S, Math.random, evs); handleEvents(evs); }""")
    pg.wait_for_timeout(400)
    day7_modal = pg.evaluate("""() => ((document.querySelector('#modalBox h2') || {}).innerText || '').trim()""")
    pg.evaluate(CLOSE_MODALS_JS)
    pg.wait_for_timeout(1200)
    day7 = pg.evaluate("""() => ({ calls: window.__REAL_CALLS__.slice(), day: S.day,
                                   int: localStorage.getItem('cafeOwnerInt.v3') })""")
    rec("[정산] Day 7 정산 팝업 표시", "Day 7 정산" in day7_modal, day7_modal)
    rec("[정산] Day 7 · 시작 5분 미경과 → 전면광고 미노출", len([c for c in (day7["calls"] or []) if c.get("kind") == "interstitial"]) == 0,
        day7["calls"])
    rec("[정산] Day 7 · 세션 5분 미경과 → 전면 기록 없음", day7["int"] is None, day7["int"])

    pg.evaluate("""() => { window.__REAL_CALLS__ = []; window.__cafeIntSessionStart = Date.now() - 301000; S.day = 14; }""")
    pg.evaluate("""() => { const evs = []; endDay(S, Math.random, evs); handleEvents(evs); }""")   # report.day = 14
    pg.wait_for_timeout(400)
    day14_modal = pg.evaluate("""() => ((document.querySelector('#modalBox h2') || {}).innerText || '').trim()""")
    pg.evaluate(CLOSE_MODALS_JS)
    pg.wait_for_timeout(1400)   # drained() 폴링(200ms) 뒤 전면 요청
    day14 = pg.evaluate("""() => ({ calls: window.__REAL_CALLS__.slice(), day: S.day,
                                    int: localStorage.getItem('cafeOwnerInt.v3') })""")
    inter14 = [c for c in (day14["calls"] or []) if c.get("kind") == "interstitial"]
    rec("[정산] Day 14 정산 팝업 표시", "Day 14 정산" in day14_modal, day14_modal)
    rec("[정산] Day 14 → 전면광고 1회 노출(팝업 닫힌 뒤)",
        len(inter14) == 1 and inter14[0].get("placementId") == REAL_PLACEMENTS["interstitial"] and inter14[0].get("tag") == "day14",
        inter14)
    stored14 = json.loads(day14["int"]) if day14["int"] else {}
    rec("[정산] Day 14 노출 기록(days=[14]·count=1)",
        stored14.get("days") == [14] and stored14.get("count") == 1, stored14)
    pg.screenshot(path=str(EVID / "12-onestore-day14-interstitial-390x844.png"))

    pg.evaluate("""() => { window.__REAL_CALLS__ = []; }""")
    for _ in range(7):   # Day 15~21 정산(300초 쿨다운 안) — 7번째(21일차)에서 7의 배수 도달
        pg.evaluate("""() => { const evs = []; endDay(S, Math.random, evs); handleEvents(evs); }""")
        pg.wait_for_timeout(250)
        pg.evaluate(CLOSE_MODALS_JS)
        pg.wait_for_timeout(250)
    pg.wait_for_timeout(1200)
    day21 = pg.evaluate("""() => ({ calls: window.__REAL_CALLS__.slice(), day: S.day,
                                    int: localStorage.getItem('cafeOwnerInt.v3') })""")
    inter21 = [c for c in (day21["calls"] or []) if c.get("kind") == "interstitial"]
    rec("[정산] Day 21 → 300초 쿨다운으로 미노출", len(inter21) == 0, {"day": day21["day"], "calls": inter21})
    rec("[정산] D 구간 콘솔 에러 0건", len(errs) == 0, errs[:5])
    rec("[정산] D 구간 페이지 예외 0건", len(perrs) == 0, perrs[:5])
    ctx.close()

    b.close()

ok = sum(1 for r in rows if r["ok"])
print("\n결과: %d / %d 통과" % (ok, len(rows)))
(EVID / "check-build.json").write_text(json.dumps({"url": URL, "live": info, "withPlacements": b_info, "flow": flow,
                                                   "rewardButtons": {"offline": once, "rush": rush, "hire": hire},
                                                   "dayEnd": {"setup": d_setup, "day7SessionBlocked": day7, "day14": day14, "day21Cooldown": day21},
                                                   "results": rows},
                                                   ensure_ascii=False, indent=2), encoding="utf-8")
sys.exit(0 if ok == len(rows) else 1)
