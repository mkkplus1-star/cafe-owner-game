#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""원스토어(ONE store) Web 상품용 실행 페이지 생성 — 《카페 사장 키우기》.

- 원본: ../index.html (웹판. 게임 로직·문항·밸런스는 건드리지 않는다)
- 하는 일
  1. window.__ONESTORE_BUILD__ = true 를 head 초입에 넣어 광고 어댑터가 원스토어 분기를 타게 한다.
  2. AD_CONFIG.mode = 'onestore' 로 고정한다(웹 외부 광고 분기 차단).
     지면 ID 자리는 one-bridge.js PLACEMENTS 가 갖는다(2026-12-17 발급분 반영). AD_CONFIG.onestore.placements
     는 빈 값으로 남긴다 — 게임은 브리지 값 우선(onestorePlacement). 값이 전혀 없을 때만 배너 자리를 숨기고
     보상형 광고를 요청하지 않는다(AdBridge.markLimited).
  3. 외부 광고(구글 애드센스) 로더·배너 렌더를 제거한다(원스토어는 인앱 광고만 허용).
  4. 지면 ID 모듈 브리지 로드 대기(보상형 대기 패치) — one-bridge.js(type=module)가 늦게 실행돼도
     init 시점에 섣불리 markLimited 로 굳지 않도록 0.25초×40(10초) 동안 지면 ID 를 기다린다.
  5. 보상형 광고 경로 패치 — 버튼을 누른 시점에 지면 ID·SDK 초기화를 최대 3~4초 기다린 뒤 요청하고
     (예전에는 모듈이 아직 안 실렸으면 곧바로 false → "광고를 끝까지 봐야…" 토스트),
     일회성 adsLimited 로 영구 차단하지 않는다. 실패 사유(no_fill·unsupported·dismissed·timeout…)를
     구분해 안내 문구·콘솔·window.__lastAdResult 에 남긴다.
  6. 전면광고 래퍼 — 게임 본문의 reportModal 을 감싸, **게임 내 경과 7일마다**(Day 7·14·21…) 일일 정산
     팝업이 모두 닫힌 뒤에만 전면광고를 요청한다(게임 시작 후 5분=300초 보호·최소 5분=300초 간격·하루 2회·리워드 시청 직후 5분 겹침 방지).
  7. 원스토어 브리지(one-bridge.js) 태그를 넣고 PWA(매니페스트·서비스워커) 배선을 뺀다.
- 실행 URL: https://mkkplus1-star.github.io/cafe-owner-game/onestore/
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "index.html")

FLAG = ('<meta charset="utf-8">\n'
        '<script>window.__ONESTORE_BUILD__ = true;</script>\n')
BRIDGE = ('    <!-- 원스토어 Web 상품 전용 브리지 (원스토어 빌드에서만 로드) -->\n'
          '    <script type="module" src="./one-bridge.js"></script>\n')

# 지면 ID 로드 대기 패치 (빌드 전용, 게임 본문 무수정)
WAIT_ANCHOR = "if (!onestoreHasPlacements()) markLimited(); // 지면 발급 전: 광고 없는 보상 지급 금지"
WAIT_REPLACE = "if (!onestoreHasPlacements()) waitForPlacements(40); // 원스토어 빌드: 모듈 브리지 로드 대기(지면 ID 주입 지연)"
INIT_ANCHOR = "  function init() {"
WAIT_HELPER = (
    "  // 원스토어 빌드 전용: one-bridge.js(모듈)가 늦게 로드되는 경우를 대비해 지면 ID 를 잠깐 기다린다.\n"
    "  function waitForPlacements(left) {\n"
    "    if (onestoreHasPlacements()) { adsLimited = false; return; }\n"
    "    if (left <= 0) { markLimited(); return; }\n"
    "    setTimeout(function () { waitForPlacements(left - 1); }, 250);\n"
    "  }\n"
)

# ---------------------------------------------------------------- 보상형 광고 경로 (빌드 전용)
REWARD_OLD = '''  async function onestoreRewarded(type) {
    const b = window.__ONESTORE_ADS__;
    if (!b || typeof b.showRewarded !== "function") return false;
    if (b.isSupported && !b.isSupported("rewarded")) return false;
    const placementId = onestorePlacement(type);
    if (!placementId) return false;
    const requestId = "cafe-" + Date.now() + "-" + Math.random().toString(36).slice(2, 10);
    let res = null;
    try { res = await b.showRewarded({ placementId: placementId, requestId: requestId }); }
    catch (e) { return false; }
    if (!res || res.status !== "rewarded") return false;
    // 정적 웹 게임이라 SSV 콜백 서버가 없다 — 완시청(rewarded) 수신 시 바로 지급한다.
    gtagEvent("ad_impression", { reward_type: type, env: "onestore" });
    return true;
  }'''

REWARD_NEW = '''  // 보상형 광고 — 실패 사유를 구분해 남긴다(안내 문구·진단용).
  // 예전에는 버튼을 누른 순간 one-bridge.js(ES 모듈)가 아직 안 실렸거나 SDK 초기화 전이면 곧바로 false
  // → "광고를 끝까지 봐야…" 토스트로 뭉개졌다. 이제 누른 시점에 지면·초기화를 잠깐 기다린 뒤 요청한다.
  let lastAdFail = "";
  function adFailText(reason) {
    const r = String(reason || "");
    if (r === "dismissed" || r === "user_cancelled" || r === "canceled") return "광고를 끝까지 봐야 보상을 받을 수 있어요.";
    if (r === "no_fill") return "지금은 보여줄 광고가 없어요. 잠시 뒤 다시 눌러 주세요. (no_fill)";
    if (r === "no_placement") return "원스토어 광고 지면을 불러오지 못했어요. 잠시 뒤 다시 눌러 주세요. (no_placement)";
    if (r === "no_bridge") return "원스토어 광고 모듈을 불러오지 못했어요. 잠시 뒤 다시 눌러 주세요. (no_bridge)";
    if (r === "unsupported" || r === "platform_not_supported") return "이 원스토어 앱 버전에서는 광고가 지원되지 않아요. 앱을 최신 버전으로 올려 주세요. (unsupported)";
    if (r === "sdk_error") return "광고 모듈 초기화에 실패했어요. 앱을 다시 실행한 뒤 눌러 주세요. (sdk_error)";
    if (r === "not_initialized") return "광고 준비가 아직 끝나지 않았어요. 잠시 뒤 다시 눌러 주세요. (not_initialized)";
    if (r === "already_showing" || r === "already_processing") return "광고 화면이 이미 열려 있어요. 잠시 뒤 다시 눌러 주세요. (already_showing)";
    if (r === "timeout") return "광고 응답이 없어 보상을 받지 못했어요. 잠시 뒤 다시 눌러 주세요. (timeout)";
    return "광고를 불러오지 못했어요. 잠시 뒤 다시 눌러 주세요. (" + (r || "failed") + ")";
  }
  function failMessage() { return lastAdFail ? adFailText(lastAdFail) : "광고를 끝까지 봐야 보상을 받을 수 있어요."; }
  function waitFor(fn, ms) {
    return new Promise(function (resolve) {
      const until = Date.now() + ms;
      (function tick() {
        let ok = false;
        try { ok = !!fn(); } catch (e) { ok = false; }
        if (ok) return resolve(true);
        if (Date.now() >= until) return resolve(false);
        setTimeout(tick, 250);
      })();
    });
  }
  function withTimeout(p, ms, fallback) {
    return new Promise(function (resolve) {
      let done = false;
      const t = setTimeout(function () { if (!done) { done = true; resolve(fallback); } }, ms);
      Promise.resolve(p).then(function (v) {
        if (!done) { done = true; clearTimeout(t); resolve(v); }
      }, function () {
        if (!done) { done = true; clearTimeout(t); resolve(fallback); }
      });
    });
  }
  async function onestoreSdkState(ms) {
    // one-bridge 의 initializeAsync 가 끝날 때까지(최대 ms) 기다린 뒤 상태를 돌려준다.
    const b = window.__ONESTORE_ADS__;
    if (!b || typeof b.initState !== "function") return "ready";   // 구버전 브리지: 그대로 진행
    await waitFor(function () { return b.initState() !== "idle"; }, ms);
    let st = "ready";
    try { st = b.initState(); } catch (e) { st = "ready"; }
    return st;
  }
  async function onestoreRewarded(type) {
    // 1) 브리지(모듈) — 늦게 실행되는 경우를 대비해 누른 시점에 최대 4초 기다린다.
    if (!window.__ONESTORE_ADS__) await waitFor(function () { return !!window.__ONESTORE_ADS__; }, 4000);
    if (!window.__ONESTORE_ADS__) return { ok: false, reason: "no_bridge" };
    // 2) 지면 ID — 브리지가 실렸는데 PLACEMENTS 가 비어 있는 상태(발급 전)만 막는다.
    if (!onestoreHasPlacements()) await waitFor(function () { return onestoreHasPlacements(); }, 4000);
    const placementId = onestorePlacement(type);
    if (!placementId) return { ok: false, reason: "no_placement" };
    // 3) SDK 초기화(initializeAsync) — 끝나기 전에 요청하면 앱이 거절할 수 있다.
    const st = await onestoreSdkState(3000);
    if (st === "unsupported") return { ok: false, reason: "unsupported" };
    if (st === "failed") return { ok: false, reason: "sdk_error" };
    const b = window.__ONESTORE_ADS__;
    if (!b || typeof b.showRewarded !== "function") return { ok: false, reason: "no_bridge" };
    if (b.isSupported && !b.isSupported("rewarded")) return { ok: false, reason: "unsupported" };
    const requestId = "cafe-" + Date.now() + "-" + Math.random().toString(36).slice(2, 10);
    let res = null;
    try {
      res = await withTimeout(b.showRewarded({ placementId: placementId, requestId: requestId }),
                              180000, { status: "failed", reason: "timeout" });
    } catch (e) { return { ok: false, reason: "error" }; }
    const status = (res && res.status) || "failed";
    if (status !== "rewarded") return { ok: false, reason: (res && res.reason) || status };
    // 정적 웹 게임이라 SSV 콜백 서버가 없다 — 완시청(rewarded) 수신 시 바로 지급한다.
    gtagEvent("ad_impression", { reward_type: type, env: "onestore" });
    return { ok: true, reason: "rewarded" };
  }'''

# showRewarded 의 원스토어 분기 — 일회성 adsLimited 영구 차단 제거 + 실패 사유 기록
REWARD_BRANCH_OLD = '''    if (env === "onestore") {
      if (adsLimited || !onestoreHasPlacements()) return false;
      const ok = await onestoreRewarded(type);
      if (ok) gtagEvent("ad_reward_granted", { reward_type: type, env: "onestore", ad_status: "live" });
      return ok;
    }'''

REWARD_BRANCH_NEW = '''    if (env === "onestore") {
      // adsLimited(지면 미발급·모듈 지연) 로 영구 차단하지 않는다 — 요청 시점에 지면·초기화를 확인한다.
      const r = await onestoreRewarded(type);
      lastAdFail = r.ok ? "" : (r.reason || "failed");
      window.__lastAdResult = { type: type, ok: !!r.ok, reason: lastAdFail, at: Date.now() };
      if (!r.ok) { try { console.warn("[onestore] 리워드 광고 실패:", lastAdFail); } catch (e) {} }
      if (r.ok) gtagEvent("ad_reward_granted", { reward_type: type, env: "onestore", ad_status: "live" });
      else gtagEvent("ad_reward_failed", { reward_type: type, env: "onestore", reason: lastAdFail });
      return !!r.ok;
    }'''

# 게임 본문의 실패 안내 문구 — 사유별 문구로 교체
TOAST_OLD = '      else toast("광고를 끝까지 봐야 보상을 받을 수 있어요.");'
TOAST_NEW = ('      else toast((window.AdBridge && typeof window.AdBridge.failMessage === "function"'
             ' && window.AdBridge.failMessage()) || "광고를 끝까지 봐야 보상을 받을 수 있어요.");')

# ---------------------------------------------------------------- 전면광고 5일 주기 (빌드 전용)
INT_START = "  // ---------- 원스토어 전면(인터스티셜) — 후반부 등급 승급일 2회만 ----------"
INT_END = "  // ---------- 웹: H5 보상형(adBreak) · 데모 오버레이 ----------"

INT_NEW = '''  // ---------- 원스토어 전면(인터스티셜) — 게임 내 경과 7일마다 ----------
  // 2026-12-17: 등급(3·4) 승급일 게이트 → 게임 내 5일 간격으로 변경.
  // 2026-12-20: 사용자 "너무 빨리 뜨니까 늦추자" → 7일 간격(Day 7·14·21…) + 게임 시작 후 5분 보호.
  // 일일 정산(reportModal) 팝업이 모두 닫힌 뒤 한 번 요청하고,
  // 게임 시작 후 최소 5분(300초) 경과 · 최소 5분(300초=300,000ms) 간격 · 실제 날짜(기기 로컬=KST) 기준
  // 하루 2회 상한을 지킨다. 리워드 광고를 본 직후 5분 안에는 겹치지 않게 띄우지 않는다(window.__cafeRewardedAt).
  const INT_GATE = { everyDays: 7, minSessionMs: 300000, minGapMs: 300000, dailyCap: 2, key: "cafeOwnerInt.v3" };
  const intMem = { last: 0, date: "", count: 0, days: [] };
  const intSessionStart = Date.now();

  function intLoad() {
    let raw = null, usable = false;
    try { raw = localStorage.getItem(INT_GATE.key); usable = true; } catch (e) { usable = false; }
    let st = null;
    if (usable && raw) { try { st = JSON.parse(raw); } catch (e) { st = null; } }
    if (!usable) st = intMem;
    if (!st || typeof st !== "object") st = { last: 0, date: "", count: 0, days: [] };
    return {
      last: Number(st.last) || 0,
      date: typeof st.date === "string" ? st.date : "",
      count: Number(st.count) || 0,
      days: Array.isArray(st.days) ? st.days.map(Number) : []
    };
  }
  function intSave(st) {
    intMem.last = st.last; intMem.date = st.date; intMem.count = st.count; intMem.days = st.days.slice();
    try { localStorage.setItem(INT_GATE.key, JSON.stringify(st)); } catch (e) {}
  }
  function intDayKey() {
    const d = new Date();
    return d.getFullYear() + "-" + (d.getMonth() + 1) + "-" + d.getDate();
  }
  function intMilestone(day) {
    // 게임 내 경과 일차가 7의 배수일 때만 그 일차(7·14·21…)를 돌려준다. 아니면 0.
    const d = Math.floor(Number(day));
    if (!(d > 0)) return 0;
    return (d % INT_GATE.everyDays === 0) ? d : 0;
  }
  function interstitialCan(day) {
    try {
      if (!isOnestore()) return false;
      const d = intMilestone(day);
      if (!d) return false;
      const b = window.__ONESTORE_ADS__;
      if (!b || typeof b.showInterstitial !== "function") return false;
      if (b.isSupported && !b.isSupported("interstitial")) return false;
      if (!onestorePlacement("interstitial")) return false;
      if (Date.now() - (Number(window.__cafeIntSessionStart) || intSessionStart) < INT_GATE.minSessionMs) return false;   // 게임 시작 후 5분 보호
      const st = intLoad();
      const today = intDayKey();
      if (st.date !== today) { st.count = 0; }
      if (st.count >= INT_GATE.dailyCap) return false;
      if (Date.now() - st.last < INT_GATE.minGapMs) return false;                                   // 5분 쿨다운
      if (Date.now() - (Number(window.__cafeRewardedAt) || 0) < INT_GATE.minGapMs) return false;    // 리워드 직후 겹침 방지
      if (st.days.indexOf(d) >= 0) return false;     // 같은 일차 1회
      return true;
    } catch (e) { return false; }
  }
  function interstitialOnDay(day) {
    try {
      if (!interstitialCan(day)) return false;
      const d = intMilestone(day);
      const st = intLoad();
      const today = intDayKey();
      if (st.date !== today) { st.count = 0; }
      st.date = today;
      st.last = Date.now();
      st.count += 1;
      st.days.push(d);
      intSave(st);   // 요청 전에 기록 — 응답이 없어도 쿨다운·상한·중복이 지켜진다
      const b = window.__ONESTORE_ADS__;
      const p = b.showInterstitial({ placementId: onestorePlacement("interstitial"), tag: "day" + d });
      if (p && typeof p.catch === "function") p.catch(function () {});
      gtagEvent("ad_impression", { reward_type: "interstitial", env: "onestore", day: d });
      return true;
    } catch (e) { return false; }
  }

'''

EXPORT_OLD = '''           interstitialCan: interstitialCan, interstitialOnGrade: interstitialOnGrade,
           intMilestones: INT_GATE.grades, intMinSessionMs: INT_GATE.minSessionMs,
           intMinGapMs: INT_GATE.minGapMs, intDailyCap: INT_GATE.dailyCap };'''

EXPORT_NEW = '''           interstitialCan: interstitialCan, interstitialOnDay: interstitialOnDay,
           intEveryDays: INT_GATE.everyDays, intMinSessionMs: INT_GATE.minSessionMs,
           intMinGapMs: INT_GATE.minGapMs, intDailyCap: INT_GATE.dailyCap, failMessage: failMessage,
           lastFailReason: function () { return lastAdFail; } };'''

# 전면광고 래퍼 (정산 팝업이 모두 닫힌 뒤 · 게임 내 5일마다)
INT_OVERLAY = (
    "    <!-- 원스토어 전면광고: 게임 내 7일마다(시작 5분 보호·일일 정산 팝업이 닫힌 뒤) — 게임 본문 무수정 -->\n"
    "    <script>\n"
    "      (function () {\n"
    "        var wrapped = false;\n"
    "        function drained(cb) {\n"
    "          var tries = 0;\n"
    "          var timer = setInterval(function () {\n"
    "            tries += 1;\n"
    "            var mq = (typeof modalQueue !== 'undefined' && modalQueue) ? modalQueue : [];\n"
    "            var open = (typeof modalOpen !== 'undefined') ? modalOpen : false;\n"
    "            if ((!open && mq.length === 0) || tries > 450) { clearInterval(timer); cb(); }\n"
    "          }, 200);\n"
    "        }\n"
    "        function boot() {\n"
    "          if (wrapped) return;\n"
    "          var AD = window.AdBridge;\n"
    "          if (!AD || typeof AD.interstitialOnDay !== 'function') return;\n"
    "          if (typeof window.reportModal !== 'function') return;\n"
    "          wrapped = true;\n"
    "          // 리워드 광고를 본 직후 5분 안에는 전면을 겹쳐 띄우지 않는다(시청 시각만 남긴다).\n"
    "          var origReward = AD.showRewarded;\n"
    "          if (typeof origReward === 'function') {\n"
    "            AD.showRewarded = function () {\n"
    "              var p = origReward.apply(this, arguments);\n"
    "              try {\n"
    "                if (p && typeof p.then === 'function') {\n"
    "                  p.then(function (ok) { if (ok) { window.__cafeRewardedAt = Date.now(); } });\n"
    "                }\n"
    "              } catch (e) {}\n"
    "              return p;\n"
    "            };\n"
    "          }\n"
    "          var orig = window.reportModal;\n"
    "          window.reportModal = function () {\n"
    "            var rep = arguments[0];\n"
    "            var r = orig.apply(this, arguments);\n"
    "            try {\n"
    "              var every = AD.intEveryDays || 7;\n"
    "              var d = (rep && typeof rep.day === 'number') ? rep.day\n"
    "                    : ((typeof S !== 'undefined' && S) ? S.day : 0);\n"
    "              if (d > 0 && d % every === 0 && !window.__cafeIntPending) {\n"
    "                window.__cafeIntPending = true;\n"
    "                drained(function () {\n"
    "                  window.__cafeIntPending = false;\n"
    "                  try { AD.interstitialOnDay(d); } catch (e) {}\n"
    "                });\n"
    "              }\n"
    "            } catch (e) {}\n"
    "            return r;\n"
    "          };\n"
    "        }\n"
    "        if (document.readyState === 'complete') boot();\n"
    "        else window.addEventListener('load', boot);\n"
    "      })();\n"
    "    </script>\n"
)

# 웹 외부 광고 로더 — 이름만 남기고 본문을 비운다(호출부는 그대로 둔다).
EXTERNAL_AD_FUNCS = {
    "loadAdSense": "원스토어 빌드: 구글 애드센스 스크립트 로드 제거",
    "renderWebBanner": "원스토어 빌드: 웹 배너(애드센스) 렌더 제거",
}


def strip_function_body(src, name, note):
    """`function name(...) { ... }` 의 본문을 빈 스텁으로 바꾼다. 찾지 못하면 None."""
    marker = "function %s(" % name
    i = src.find(marker)
    if i < 0:
        return None
    line_start = src.rfind("\n", 0, i) + 1
    indent = src[line_start:i]
    j = src.find("{", i)
    depth, k, quote = 0, j, None
    while k < len(src):
        c = src[k]
        if quote:
            if c == "\\":
                k += 2
                continue
            if c == quote:
                quote = None
            k += 1
            continue
        if c in "\"'`":
            quote = c
        elif c == "/" and src[k:k + 2] == "//":
            nl = src.find("\n", k)
            if nl < 0:
                return None
            k = nl + 1
            continue
        elif c == "/" and src[k:k + 2] == "/*":
            endc = src.find("*/", k)
            if endc < 0:
                return None
            k = endc + 2
            continue
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                break
        k += 1
    else:
        return None
    body_end = src.find("\n", k)
    if body_end < 0:
        body_end = len(src)
    return src[:line_start] + "%sfunction %s() { /* %s */ }" % (indent, name, note) + src[body_end:]


def cut_block(src, begin, end, label):
    i = src.find(begin)
    if i < 0:
        sys.exit("%s 블록을 찾지 못했습니다" % label)
    line_start = src.rfind("\n", 0, i) + 1
    j = src.find(end, i)
    if j < 0:
        sys.exit("%s 블록 끝을 찾지 못했습니다" % label)
    j = src.find("\n", j) + 1
    return src[:line_start] + src[j:]


def must_replace(html, old, new, label, count=1):
    n = html.count(old)
    if n != count:
        sys.exit("%s 앵커를 찾지 못했습니다 (발견 %d건)" % (label, n))
    return html.replace(old, new, count)


def replace_span(html, start, end, new, label):
    i = html.find(start)
    if i < 0:
        sys.exit("%s 시작 앵커를 찾지 못했습니다" % label)
    j = html.find(end, i)
    if j < 0:
        sys.exit("%s 끝 앵커를 찾지 못했습니다" % label)
    return html[:i] + new + html[j:]


html = open(SRC, encoding="utf-8").read()

if "window.__ONESTORE_BUILD__ = true" in html:
    sys.exit("이미 생성된 파일입니다. ../index.html(웹판)에서 다시 생성하세요.")
if "카페 사장 키우기" not in html:
    sys.exit("원본이 이 게임이 아닙니다: %s" % SRC)

# 1) 환경 플래그 — 게임 코드보다 먼저
html = must_replace(html, '<meta charset="utf-8">\n', FLAG, "charset")

# 2) 광고 모드 고정 — 웹 외부 광고 분기로 새지 않게 (지면 ID 자리는 one-bridge.js 가 갖는다)
html = must_replace(
    html,
    '  mode: "auto",',
    '  mode: "onestore",                         // 원스토어 빌드 고정 — 웹 외부 광고 분기 차단',
    "AD_CONFIG.mode",
)

# 3) 외부 광고 로더 함수 본문 제거 (애드센스 스크립트·배너를 만들지 않는다)
for name, note in EXTERNAL_AD_FUNCS.items():
    out = strip_function_body(html, name, note)
    if out is None:
        sys.exit("%s 함수를 찾지 못했습니다" % name)
    html = out

# 4) 보상형 대기 패치 — init() 의 markLimited 를 잠깐 미룬다
html = must_replace(html, INIT_ANCHOR, WAIT_HELPER + INIT_ANCHOR, "init-anchor")
html = must_replace(html, WAIT_ANCHOR, WAIT_REPLACE, "wait-anchor")

# 5) 보상형 광고 경로 — 지면·초기화 대기 + 실패 사유 구분(영구 차단 제거)
html = must_replace(html, REWARD_OLD, REWARD_NEW, "reward-fn")
html = must_replace(html, REWARD_BRANCH_OLD, REWARD_BRANCH_NEW, "reward-branch")
html = must_replace(html, TOAST_OLD, TOAST_NEW, "reward-toast")

# 6) 전면광고 — 등급 게이트 → 게임 내 5일 주기(300초·하루 3회)
html = replace_span(html, INT_START, INT_END, INT_NEW, "int-gate")
html = must_replace(html, EXPORT_OLD, EXPORT_NEW, "int-export")

# 7) PWA 배선 제거 (웹뷰 안에서는 매니페스트·서비스워커가 필요 없다)
html = cut_block(html, "<!-- PWA-STORE-HEAD:BEGIN", "<!-- PWA-STORE-HEAD:END", "PWA head")
html = cut_block(html, "<!-- PWA-STORE:BEGIN", "<!-- PWA-STORE:END", "PWA script")

# 8) 브리지 태그 + 전면광고 래퍼
if 'src="./one-bridge.js"' in html:
    sys.exit("one-bridge 태그가 이미 있습니다")
html = must_replace(html, "</body>", BRIDGE + INT_OVERLAY + "</body>", "body")

# 9) canonical 은 실행 URL 로 · 개인정보처리방침 상대경로 보정
html = must_replace(
    html,
    '<link rel="canonical" href="https://mkkplus1-star.github.io/cafe-owner-game/">',
    '<link rel="canonical" href="https://mkkplus1-star.github.io/cafe-owner-game/onestore/">',
    "canonical",
)
html = must_replace(html, '<a href="./privacy.html">개인정보처리방침</a>',
                    '<a href="../privacy.html">개인정보처리방침</a>', "privacy-link")

# 검색 색인 제외(2026-12-20): 원스토어 Web 상품 실행 페이지는 본체 웹판과 같은 내용이라 중복 색인을 막는다.
_ROBOTS_INDEX = '<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">'
if _ROBOTS_INDEX in html:
    html = html.replace(_ROBOTS_INDEX, '<meta name="robots" content="noindex,follow">', 1)
else:
    html = html.replace('</head>', '    <meta name="robots" content="noindex,follow">\n</head>', 1)

open(os.path.join(HERE, "index.html"), "w", encoding="utf-8").write(html)

checks = [
    ("환경 플래그", "window.__ONESTORE_BUILD__ = true" in html),
    ("one-bridge 태그", 'src="./one-bridge.js"' in html),
    ("광고 모드 고정", 'mode: "onestore"' in html),
    ("원스토어 지면 배선", "onestorePlacement" in html and "onestoreRewarded" in html),
    ("보상 즉시 지급(SSV 폴링 없음)", "getRewardStatus(requestId)" not in html),
    ("지면 로드 대기", "function waitForPlacements(" in html and "waitForPlacements(40)" in html),
    ("배너 자리 숨김", "function hideAllAdAreas()" in html),
    ("지면 발급 전 보상 차단", "markLimited" in html and "reason: \"no_placement\"" in html),
    ("보상 경로 영구 차단 제거", "adsLimited || !onestoreHasPlacements()" not in html),
    ("보상 지면·초기화 대기", "async function onestoreRewarded(type)" in html and "onestoreSdkState(3000)" in html),
    ("보상 실패 사유 구분", "function adFailText(" in html and "(no_fill)" in html and "__lastAdResult" in html),
    ("보상 안내 문구 교체", "AdBridge.failMessage()" in html),
    ("전면광고 게이트 7일 주기", "everyDays: 7" in html and "minGapMs: 300000" in html
                                 and "dailyCap: 2" in html and "minSessionMs: 300000" in html
                                 and "function interstitialOnDay(day)" in html),
    ("전면광고 후반부 래퍼", "window.reportModal = function ()" in html and "AD.interstitialOnDay(d)" in html),
    ("리워드 겹침 방지", "__cafeRewardedAt" in html),
    ("애드센스 제거", "adsbygoogle" not in html and "pagead2.googlesyndication" not in html),
    ("광고 호스트 문자열 0", "googlesyndication" not in html and "daumcdn" not in html),
    ("PWA 배선 제거", "PWA-STORE" not in html and "manifest.webmanifest" not in html),
    ("서비스워커 제거", "serviceWorker.register" not in html),
    ("canonical", "cafe-owner-game/onestore/" in html),
    ("게임 원문 보존", "var MIN_WAGE = 10700;" in html and "cafeSajangSaveV1" in html),
]
for name, ok in checks:
    print(("OK   " if ok else "FAIL ") + name)
print("onestore/index.html:", len(html.encode("utf-8")), "bytes")
sys.exit(0 if all(ok for _, ok in checks) else 1)
