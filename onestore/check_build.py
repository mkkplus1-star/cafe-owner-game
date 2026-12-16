#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""원스토어 Web 상품 실행 페이지 검증 — 라이브 URL을 실제 브라우저로 띄워 확인한다.

    python3 onestore/check_build.py [URL]

확인:
  A. 기본(지면 미발급) 상태
     · 원스토어 빌드 플래그 · one-bridge 로드 · mode onestore · 지면 4종 빈 값
     · 지면 발급 전: 상·하단 배너 자리 숨김 · adsLimited 적용(광고 없는 보상 지급 금지)
     · 외부 광고(애드센스) 문자열/요청 0건 · PWA(매니페스트·서비스워커) 제거 · canonical /onestore/
     · 콘솔 에러·페이지 예외 0
  B. 지면 발급 상태(one-bridge.js 응답을 가짜 브리지로 바꿔 끼움 — 발급 후 동작 예행)
     · 지면 인식: adsLimited 해제 · 배너 자리 숨김 유지
     · 보상형: rewarded → true(+ad_impression·ad_reward_granted), dismissed → false
     · 전면: 후반부 등급(3·4)만 · 등급당 1회 · 180초 쿨다운 · 하루 3회 상한
     · 후반부 전면광고 래퍼(reportModal) 설치 확인
     · 게임 진입(이름 모달 → 프롤로그 → HUD)과 콘솔 에러 0
결과: evidence/check-build.json · evidence/09·10-onestore-*.png
"""
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
URL = sys.argv[1] if len(sys.argv) > 1 else "https://mkkplus1-star.github.io/cafe-owner-game/onestore/"
HERE = pathlib.Path(__file__).resolve().parent
EVID = HERE.parent / "evidence"
EVID.mkdir(exist_ok=True)

rows = []


def rec(name, ok, detail=""):
    rows.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("OK   " if ok else "FAIL ") + name + ((" — " + str(detail)) if detail != "" else ""))


FAKE_BRIDGE_JS = """
window.__FAKE_CALLS__ = [];
window.__FAKE_REWARD__ = 'rewarded';
window.__FAKE_INTERSTITIAL__ = 'shown';
window.__ONESTORE_ADS__ = {
  placements: { offline_double: 'test-rwd', hire_refresh: 'test-rwd', rush_boost: 'test-rwd', interstitial: 'test-int' },
  isSupported: function (t) { return true; },
  showRewarded: function (opt) {
    window.__FAKE_CALLS__.push({ kind: 'rewarded', placementId: opt.placementId, requestId: opt.requestId });
    var st = window.__FAKE_REWARD__;
    return Promise.resolve({ status: st, reason: st === 'rewarded' ? '' : 'user_canceled' });
  },
  showInterstitial: function (opt) {
    window.__FAKE_CALLS__.push({ kind: 'interstitial', placementId: opt.placementId, tag: opt.tag });
    return Promise.resolve({ status: window.__FAKE_INTERSTITIAL__ });
  },
  getRewardStatus: function () { return Promise.resolve({ status: 'rewarded' }); }
};
"""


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

    # ================= A. 기본(지면 미발급) =================
    ctx, pg, errs, perrs, hosts = new_page(b, with_fake=False)
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(6000)   # waitForPlacements(20) × 250ms = 5초 뒤 markLimited
    info = pg.evaluate("""() => {
      const vis = id => { const e = document.getElementById(id); return e ? getComputedStyle(e).display !== 'none' : null; };
      return {
        buildFlag: !!window.__ONESTORE_BUILD__,
        bridge: !!window.__ONESTORE_ADS__,
        placements: (window.__ONESTORE_ADS__ && window.__ONESTORE_ADS__.placements) || null,
        mode: (typeof AD_CONFIG !== 'undefined' && AD_CONFIG.mode) || null,
        adTop: vis('ad-top'), adBottom: vis('ad-bottom'),
        limited: (typeof AdBridge !== 'undefined' && AdBridge.isLimited) ? AdBridge.isLimited() : null,
        adsenseStrings: (document.documentElement.innerHTML.match(/adsbygoogle|googlesyndication|pagead2|doubleclick/g) || []).length,
        manifest: !!document.querySelector('link[rel="manifest"]'),
        canonical: (document.querySelector('link[rel="canonical"]') || {}).href || '',
        modal: (document.getElementById('modalBox').innerText || '').slice(0, 40),
        overflow: document.documentElement.scrollWidth - window.innerWidth
      };
    }""")
    rec("[기본] 원스토어 빌드 플래그", info["buildFlag"] is True, info["buildFlag"])
    rec("[기본] one-bridge 브리지 로드", info["bridge"] is True, info["bridge"])
    rec("[기본] 광고 모드 onestore", info["mode"] == "onestore", info["mode"])
    rec("[기본] 지면 4종 미발급(빈 값)", info["placements"] == {"offline_double": "", "hire_refresh": "", "rush_boost": "", "interstitial": ""}, info["placements"])
    rec("[기본] 상단 배너 자리 숨김", info["adTop"] is False, info["adTop"])
    rec("[기본] 하단 배너 자리 숨김", info["adBottom"] is False, info["adBottom"])
    rec("[기본] 지면 발급 전 보상 차단(adsLimited)", info["limited"] is True, info["limited"])
    rec("[기본] 외부 광고 문자열 0건", info["adsenseStrings"] == 0, info["adsenseStrings"])
    rec("[기본] PWA 배선 제거(manifest 없음)", info["manifest"] is False, info["manifest"])
    rec("[기본] canonical = /onestore/", info["canonical"].endswith("/cafe-owner-game/onestore/"), info["canonical"])
    rec("[기본] 첫 방문 모달 = 카페 이름 정하기", "카페 이름 정하기" in info["modal"], info["modal"].replace("\n", " "))
    rec("[기본] 가로 넘침 0", info["overflow"] <= 1, info["overflow"])
    bad_hosts = sorted(h for h in hosts if "doubleclick" in h or "googlesyndication" in h or "adservice" in h)
    rec("[기본] 외부 광고 요청 0건", len(bad_hosts) == 0, bad_hosts)
    rec("[기본] 콘솔 에러 0건", len(errs) == 0, errs[:3])
    rec("[기본] 페이지 예외 0건", len(perrs) == 0, perrs[:3])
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
      wrapperInstalled: typeof window.reportModal === 'function' && String(window.reportModal).indexOf('interstitialOnGrade') >= 0,
      milestones: (typeof AdBridge !== 'undefined' && AdBridge.intMilestones) || null
    })""")
    rec("[발급] 가짜 브리지 지면 인식", b_info["bridge"] is True and (b_info["placements"] or {}).get("rush_boost") == "test-rwd", b_info["placements"])
    rec("[발급] adsLimited 해제", b_info["limited"] is False, b_info["limited"])
    rec("[발급] 배너 자리 숨김 유지", b_info["adTop"] == "none" and b_info["adBottom"] == "none", {"top": b_info["adTop"], "bottom": b_info["adBottom"]})
    rec("[발급] 전면광고 후반부 래퍼 설치(reportModal)", b_info["wrapperInstalled"] is True, b_info["wrapperInstalled"])
    rec("[발급] 전면 마일스톤 = 등급 [3, 4]", b_info["milestones"] == [3, 4], b_info["milestones"])

    flow = pg.evaluate("""(async () => {
      const out = {};
      try {
        // 1) 보상형: rewarded → true, 호출 기록 · GA4 이벤트
        window.__FAKE_CALLS__ = [];
        const evBefore = (window.dataLayer || []).length;
        window.__FAKE_REWARD__ = 'rewarded';
        out.okTrue = await AdBridge.showRewarded('rush_boost');
        out.callsAfterTrue = window.__FAKE_CALLS__.slice();
        const evs = (window.dataLayer || []).slice(evBefore).map(a => Array.from(a)).filter(x => x[0] === 'event').map(x => x[1]);
        out.events = evs;
        // 2) 보상형: dismissed → false
        window.__FAKE_REWARD__ = 'dismissed';
        out.okFalse = await AdBridge.showRewarded('offline_double');
        // 3) 전면 게이트 — 등급 3·4만
        window.__FAKE_CALLS__ = [];
        try { localStorage.removeItem('cafeOwnerInt.v1'); } catch (e) {}
        out.grade2 = AdBridge.interstitialOnGrade(2);
        out.grade3 = AdBridge.interstitialOnGrade(3);
        out.callAfter3 = window.__FAKE_CALLS__.slice();
        out.grade3again = AdBridge.interstitialOnGrade(3);            // 등급당 1회
        out.grade4cooldown = AdBridge.interstitialOnGrade(4);         // 180초 쿨다운에 막힘
        // 쿨다운 경과를 모사
        const d = new Date();
        const today = d.getFullYear() + '-' + (d.getMonth() + 1) + '-' + d.getDate();
        localStorage.setItem('cafeOwnerInt.v1', JSON.stringify({ last: Date.now() - 181000, date: today, count: 1, grades: [3] }));
        out.grade4afterCooldown = AdBridge.interstitialOnGrade(4);
        // 하루 3회 상한
        localStorage.setItem('cafeOwnerInt.v1', JSON.stringify({ last: Date.now() - 181000, date: today, count: 3, grades: [3] }));
        out.capped = AdBridge.interstitialOnGrade(4);
        out.totalCalls = window.__FAKE_CALLS__.length;
      } catch (e) { out.error = String(e); }
      return out;
    })()""")
    rec("[발급] 보상형 rewarded → true", flow.get("okTrue") is True, flow.get("okTrue"))
    c0 = (flow.get("callsAfterTrue") or [{}])[0]
    rec("[발급] 보상형 지면 ID = test-rwd · requestId 포함", c0.get("placementId") == "test-rwd" and str(c0.get("requestId", "")).startswith("cafe-"), c0)
    rec("[발급] 보상형 GA4 ad_reward_click·ad_impression·ad_reward_granted", all(k in (flow.get("events") or []) for k in ("ad_reward_click", "ad_impression", "ad_reward_granted")), flow.get("events"))
    rec("[발급] 보상형 dismissed → false", flow.get("okFalse") is False, flow.get("okFalse"))
    rec("[발급] 전면: 등급 2 미노출", flow.get("grade2") is False, flow.get("grade2"))
    rec("[발급] 전면: 등급 3 최초 1회 노출", flow.get("grade3") is True and len(flow.get("callAfter3") or []) == 1, flow.get("callAfter3"))
    c3 = (flow.get("callAfter3") or [{}])[0]
    rec("[발급] 전면 지면 ID = test-int · tag grade3", c3.get("placementId") == "test-int" and c3.get("tag") == "grade3", c3)
    rec("[발급] 전면: 등급 3 중복 차단(등급당 1회)", flow.get("grade3again") is False, flow.get("grade3again"))
    rec("[발급] 전면: 180초 쿨다운 차단", flow.get("grade4cooldown") is False, flow.get("grade4cooldown"))
    rec("[발급] 전면: 쿨다운 경과 후 등급 4 노출", flow.get("grade4afterCooldown") is True, flow.get("grade4afterCooldown"))
    rec("[발급] 전면: 하루 3회 상한 차단", flow.get("capped") is False, flow.get("capped"))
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

    b.close()

ok = sum(1 for r in rows if r["ok"])
print("\n결과: %d / %d 통과" % (ok, len(rows)))
(EVID / "check-build.json").write_text(json.dumps({"url": URL, "default": info, "withPlacements": b_info, "flow": flow, "results": rows},
                                                   ensure_ascii=False, indent=2), encoding="utf-8")
sys.exit(0 if ok == len(rows) else 1)
