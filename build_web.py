#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《카페 사장 키우기》 웹판 생성기.

    python3 build_web.py

- 원본: src/game-raw.html (사용자가 제미나이로 만든 HTML 그대로. 게임 로직·문항·밸런스·문구는 손대지 않는다)
- 산출: index.html (GitHub Pages 배포본)
- 넣는 것
  1. GA4(G-NTSP6HP2P4) · 메타/OG/canonical/theme-color
  2. 상·하단 애드센스 자리(플레이스홀더 → AD_CONFIG 채우면 실제 광고)
  3. 보상형 광고 어댑터(AD_CONFIG · window.AdBridge.showRewarded(placement) → Promise<boolean>)
     - 게임 본문이 쓰는 placement: offline_double | hire_refresh | rush_boost
     - 승인 전에는 광고 호출 없이 즉시 지급(true)
     - 원스토어 빌드 분기(mode:'onestore' · window.__ONESTORE_ADS__)
  4. GA4 이벤트: page_view(config 자동) · game_start · ad_reward_click · ad_impression · ad_reward_granted
  5. PWA 배선(manifest · 서비스워커 · 아이콘)
- 여러 번 실행해도 같은 산출이 나온다(원본에서 매번 새로 만든다).
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE / "src" / "game-raw.html"
OUT = HERE / "index.html"

HEAD_OLD = '<link rel="icon" href="data:,">\n<title>카페 사장 키우기</title>\n'

HEAD_EXTRA = """<title>카페 사장 키우기 — 카페 창업 운영 시뮬레이션 | 무료 웹게임</title>
    <meta name="description" content="실제 카페 운영에서 겪는 무단결근·피크 공석·인건비를 그대로 담은 방치형 카페 경영 시뮬레이션. 요일별 알바·사장 시간표, 평일/주말 영업시간, 시간대별 매출, 알바 캐릭터 20명, 최대 4배속으로 창업 전에 미리 운영해 보세요. 무료 웹게임.">
    <meta property="og:title" content="카페 사장 키우기">
    <meta property="og:description" content="실제 카페 운영에서 겪는 무단결근·피크 공석·인건비를 그대로 담아 만든 카페 경영 시뮬레이션 — 알바 20명 면접·요일별 시간표·평일/주말 영업시간·시간대별 매출·최대 4배속으로 창업 준비까지.">
    <meta property="og:type" content="website">
<meta property="og:site_name" content="케미테크 웹툴">
<meta property="og:image" content="https://mkkplus1-star.github.io/cafe-owner-game/og-image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="카페 사장 키우기 — 무료 웹게임">
<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">
<script type="application/ld+json">{"@context": "https://schema.org", "@type": "VideoGame", "name": "카페 사장 키우기", "url": "https://mkkplus1-star.github.io/cafe-owner-game/", "description": "실제 카페 운영에서 겪는 무단결근·피크 공석·인건비를 그대로 담은 방치형 카페 경영 시뮬레이션. 요일별 알바·사장 시간표, 평일/주말 영업시간, 시간대별 매출, 최대 4배속 운영.", "image": "https://mkkplus1-star.github.io/cafe-owner-game/og-image.png", "inLanguage": "ko-KR", "genre": ["경영 시뮬레이션", "방치형"], "applicationCategory": "Game", "operatingSystem": "Web", "playMode": "SinglePlayer", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"}, "publisher": {"@type": "Organization", "name": "케미테크 웹툴", "url": "https://mkkplus1-star.github.io/"}}</script>
    <meta property="og:url" content="https://mkkplus1-star.github.io/cafe-owner-game/">
    <meta property="og:locale" content="ko_KR">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="theme-color" content="#17120f">
    <link rel="canonical" href="https://mkkplus1-star.github.io/cafe-owner-game/">
<link rel="alternate" hreflang="ko" href="https://mkkplus1-star.github.io/cafe-owner-game/">
<link rel="alternate" hreflang="en" href="https://mkkplus1-star.github.io/cafe-owner-game/en/">
<link rel="alternate" hreflang="x-default" href="https://mkkplus1-star.github.io/cafe-owner-game/">

    <!-- GA4: 방문·조회수 추적 -->
    <script async src="https://www.googletagmanager.com/gtag/js?id=G-NTSP6HP2P4"></script>
    <script>
        window.dataLayer = window.dataLayer || [];
        function gtag(){dataLayer.push(arguments);}
        gtag('js', new Date());
        gtag('config', 'G-NTSP6HP2P4'); /* config 가 page_view 를 자동 전송한다 */
    </script>

    <!-- PWA-STORE-HEAD:BEGIN (build_web.py 자동 삽입. 손으로 고치지 말 것) -->
    <link rel="manifest" href="./manifest.webmanifest">
    <meta name="mobile-web-app-capable" content="yes">
    <meta name="apple-mobile-web-app-capable" content="yes">
    <meta name="apple-mobile-web-app-title" content="카페 사장 키우기">
    <link rel="apple-touch-icon" href="./icons/apple-touch-icon-180.png">
    <link rel="icon" type="image/png" sizes="32x32" href="./icons/favicon-32.png">
    <link rel="icon" type="image/png" sizes="192x192" href="./icons/icon-192.png">
    <!-- PWA-STORE-HEAD:END -->
"""

CSS_EXTRA = """
  /* ===== 광고 자리(애드센스 배너 · 보상형) — 레이아웃만, 게임 로직과 무관 ===== */
  .ad-slot { width: 100%; }
  #ad-top { padding: 8px 12px 0; }
  #ad-bottom { padding: 2px 0 0; }
  .ad-slot-empty {
    background-image: repeating-linear-gradient(45deg, rgba(154,136,113,.08) 0 8px, transparent 8px 16px);
    border: 1px dashed var(--line2);
    border-radius: 10px;
    min-height: 56px;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 7px;
    font-size: 10.5px;
    color: var(--mut);
    padding: 0 10px;
    text-align: center;
  }
  .ad-slot-empty b {
    font-size: 9px; letter-spacing: .18em; font-weight: 800; color: var(--sub);
    border: 1px solid var(--line2); border-radius: 4px; padding: 1px 5px;
  }
  .ad-head { display: flex; justify-content: space-between; font-size: 9px; color: var(--mut); padding: 0 2px 2px; }
  .ad-head b { font-weight: 700; }
  @keyframes adBar { from { width: 0%; } to { width: 100%; } }
  .ad-progress { animation: adBar var(--ad-sec, 8s) linear forwards; height: 100%; background: var(--amber2); }
  .ad-demo-overlay {
    position: fixed; inset: 0; z-index: 400; background: rgba(10,7,5,.92);
    display: flex; align-items: center; justify-content: center; padding: 16px;
  }
  .ad-demo-box {
    width: 100%; max-width: 300px; background: #2a2019; border: 1px solid var(--line2);
    border-radius: 16px; padding: 18px; text-align: center; display: flex;
    flex-direction: column; gap: 9px; box-shadow: 0 18px 50px rgba(0,0,0,.6);
  }
  .ad-demo-kicker { font-size: 10px; font-weight: 700; letter-spacing: .16em; color: var(--mut); }
  .ad-demo-emoji { font-size: 32px; }
  .ad-demo-title { font-size: 15px; font-weight: 800; color: var(--cream); }
  .ad-demo-desc { font-size: 12px; color: var(--sub); }
  .ad-demo-desc b { color: var(--amber2); }
  .ad-demo-bar { width: 100%; height: 6px; background: #1c1410; border-radius: 99px; overflow: hidden; }
  .ad-demo-cancel { background: none; border: 0; color: var(--mut); font-size: 11px; font-weight: 700; text-decoration: underline; cursor: pointer; }
  .site-foot { margin: 4px 0 0; text-align: center; color: var(--mut); font-size: 11.5px; line-height: 1.8; }
  .site-foot a { color: var(--sub); text-decoration: underline; text-underline-offset: 2px; }
"""

FOLD_CSS = r"""<style id="cross-promo-fold-2026-12-20">/* 하단 '다른 게임' 링크 접기(2026-12-20): 기본 1줄 칩(약 38px)로 두고 누르면 펼침 */
details.cross-promo-fold{display:block;text-align:center;font-size:12px!important;line-height:1.35!important;padding:6px 0 0!important;margin:0 auto!important;color:#94a3b8}
details.cross-promo-fold>summary{cursor:pointer;list-style:none;display:inline-flex;align-items:center;justify-content:center;gap:4px;min-height:32px;padding:4px 14px;border:1px solid rgba(148,163,184,.45);border-radius:999px;background:rgba(15,23,42,.55);color:#94a3b8;font-size:12px;font-weight:700;line-height:1.2;user-select:none}
details.cross-promo-fold>summary::-webkit-details-marker{display:none}
details.cross-promo-fold>summary::marker{content:""}
details.cross-promo-fold[open]>summary{color:#cbd5e1;border-color:rgba(148,163,184,.65)}
details.cross-promo-fold .cross-promo-row{display:flex;flex-wrap:wrap;justify-content:center;gap:5px;margin-top:7px;padding:0 2px}
details.cross-promo-fold .cross-promo-row a{display:inline-block;padding:2px 9px!important;margin:0!important;font-size:11px!important;line-height:1.5!important;border:1px solid rgba(148,163,184,.45)!important;border-radius:999px;text-decoration:none!important;white-space:nowrap;color:#cbd5e1}
details.cross-promo-fold+.site-foot{margin-top:6px!important;font-size:10.5px!important;line-height:1.5!important}
</style>"""

BODY_TOP_AD = """<div id="app">
  <!-- 상단 광고 자리 (애드센스 승인 전: 플레이스홀더) -->
  <div class="ad-slot" id="ad-top" role="complementary" aria-label="광고"></div>
  <header id="hud"></header>"""

BODY_BOTTOM_AD = """    <section class="tabpage" id="tab-review"></section>
    <!-- 하단 광고 자리 (애드센스 승인 전: 플레이스홀더) -->
    <div class="ad-slot" id="ad-bottom" role="complementary" aria-label="광고"></div>
    <details class="cross-promo cross-promo-fold">
      <summary>🎮 다른 게임 보기 (5종)</summary>
      <div class="cross-promo-row"><a href="https://mkkplus1-star.github.io/pro-reporter-game/" target="_blank" rel="noopener">프로신고러 키우기</a><a href="https://mkkplus1-star.github.io/hazmat-expert-game/" target="_blank" rel="noopener">위험물 전문가 키우기</a><a href="https://mkkplus1-star.github.io/chem-career-game/" target="_blank" rel="noopener">화학 전공 인생 시뮬레이션</a><a href="https://mkkplus1-star.github.io/human-or-ai-game/" target="_blank" rel="noopener">인간인가 AI인가</a><a href="https://mkkplus1-star.github.io/family-legacy-game/" target="_blank" rel="noopener">충신이냐 역적이냐: 2000년 가문 키우기</a></div>
    </details>
    <p class="site-foot"><a href="./privacy.html">개인정보처리방침</a> · <a href="https://mkkplus1-star.github.io/#games" target="_blank" rel="noopener">웹게임 모음</a> · <a href="./en/" hreflang="en">English</a></p>
  </main>"""

# 게임 init() 끝에 GA4 game_start 를 넣는다(게임 로직 무관, 한 줄).
INIT_OLD = """  document.addEventListener("visibilitychange",function(){if(document.hidden)saveNow();});
  window.addEventListener("beforeunload",saveNow);
}"""
INIT_NEW = """  document.addEventListener("visibilitychange",function(){if(document.hidden)saveNow();});
  window.addEventListener("beforeunload",saveNow);
  /* GA4: 게임 시작 이벤트 (build_web.py 삽입) — 웹/원스토어 환경 구분 */
  try{ if(typeof gtag==="function") gtag("event","game_start",{ env: window.__ONESTORE_BUILD__ ? "onestore" : "web" }); }catch(e){}
}"""

AD_ENGINE = r"""<!-- 광고 자리(애드센스 배너 + 보상형·전면 광고 어댑터) — 게임 로직·밸런스와 분리 (build_web.py 자동 삽입) -->
<script>
/* ================================================================
   광고 자리 — 애드센스 배너 + 보상형·전면 광고 어댑터
   - 게임 본문(규칙·밸런스·문구)은 건드리지 않고 '광고 자리'만 맡는다.
   - 게임은 window.AdBridge.showRewarded(placement) → Promise<boolean> 계약을 쓴다.
     placement: offline_double | hire_refresh | rush_boost
   - AD_CONFIG.adsenseClient·adsenseSlots를 채우면 실제 애드센스 광고로 바뀌고,
     비어 있으면 '웹 · 광고 자리(승인 전)' 플레이스홀더가 표시된다.
   - 승인 전에는 광고를 부르지 않고 즉시 지급(true)한다.
   - 원스토어 빌드는 mode:'onestore' + one-bridge.js(window.__ONESTORE_ADS__) 경로를 탄다.
   ================================================================ */
const AD_CONFIG = {
  mode: "auto",                             // "auto"(웹) | "onestore"(원스토어 빌드에서 고정)
  onestore: { placements: { offline_double: "", hire_refresh: "", rush_boost: "", interstitial: "" } }, // 원스토어 지면 ID — 원스토어 빌드는 one-bridge.js PLACEMENTS(2026-12-17 발급) 우선. 웹 빌드는 빈 값
  adsenseClient: "",                        // 애드센스 승인 후 "ca-pub-1789929172356675" 입력
  adsenseSlots: { top: "", bottom: "" },    // 광고 단위(슬롯) ID — 비어 있으면 플레이스홀더 유지
  h5Rewarded: true,                         // AdSense H5 보상형(adBreak) 훅 사용
  demoSeconds: 8,                           // 승인 후 광고가 없을 때만 쓰는 짧은 대기
  rewards: {
    offline_double: { icon: "📺", title: "자리를 비운 사이 2배 정산 시청" },
    hire_refresh:   { icon: "📺", title: "면접 후보 새로고침 시청" },
    rush_boost:     { icon: "📺", title: "러시 아워 부스트 시청" }
  }
};

function gtagEvent(name, params) {
  try { if (typeof gtag === "function") gtag("event", name, params || {}); } catch (e) {}
}

const AdBridge = (function () {
  let adsLimited = false;
  let sessionStart = Date.now();

  function isOnestore() {
    const mode = (AD_CONFIG && AD_CONFIG.mode) || "";
    if (mode === "onestore") return true;
    if (mode === "web") return false;
    return !!(window.__ONESTORE_BUILD__ || window.__ONESTORE_ADS__);
  }
  function envName() { return isOnestore() ? "onestore" : "web"; }
  function adConfigured() { return !!AD_CONFIG.adsenseClient; }
  function onestoreHasPlacements() {
    return !!(onestorePlacement("offline_double") || onestorePlacement("hire_refresh") || onestorePlacement("rush_boost"));
  }

  function loadAdSense() {
    const client = AD_CONFIG.adsenseClient;
    if (!client || document.getElementById("adsbygoogle-js")) return;
    const s = document.createElement("script");
    s.id = "adsbygoogle-js";
    s.async = true;
    s.crossOrigin = "anonymous";
    s.src = "https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=" + encodeURIComponent(client);
    document.head.appendChild(s);
  }

  function placeholder(el, label) {
    if (!el) return;
    el.innerHTML = '<div class="ad-slot-empty"><b>AD</b><span>' + label + '</span></div>';
  }

  function renderWebBanner(which) {
    const el = document.getElementById("ad-" + which);
    if (!el) return;
    const client = AD_CONFIG.adsenseClient;
    const slot = AD_CONFIG.adsenseSlots[which] || "";
    if (client && slot) {
      el.innerHTML =
        '<div class="ad-head"><b>광고</b><span>Google AdSense</span></div>' +
        '<ins class="adsbygoogle" style="display:block;width:100%" data-ad-client="' + client + '" data-ad-slot="' + slot + '" data-ad-format="auto" data-full-width-responsive="true"></ins>';
      try { (window.adsbygoogle = window.adsbygoogle || []).push({}); } catch (e) {}
    } else {
      placeholder(el, "웹 · 광고 자리(승인 전) · 승인 후 자동 표시");
    }
  }

  // ---------- 원스토어 H5 Game SDK (리워드·전면) ----------
  function onestorePlacement(type) {
    const b = window.__ONESTORE_ADS__ || {};
    const bridge = b.placements || {};
    const conf = (AD_CONFIG.onestore && AD_CONFIG.onestore.placements) || {};
    return bridge[type] || conf[type] || "";
  }
  function hideAdArea(id) {
    const el = document.getElementById(id);
    if (el) { el.style.display = "none"; }
  }
  function hideAllAdAreas() { hideAdArea("ad-top"); hideAdArea("ad-bottom"); }
  function markLimited() {
    adsLimited = true;
    hideAllAdAreas();
  }
  function isLimited() { return adsLimited; }

  async function onestoreRewarded(type) {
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
  }

  // ---------- 원스토어 전면(인터스티셜) — 후반부 등급 승급일 2회만 ----------
  // 2026-12-16: 전면광고는 초반에 뜨면 이탈이 크다 → 원스토어 빌드 + 후반부 등급
  // (브랜드 카페 grade 3 · 프랜차이즈 본점 grade 4) 승급일 정산에서 등급당 1회만 요청한다.
  // 2026-12-20: 더 늦춤 — 게임 시작 후 5분(300초) 보호 · 300초 쿨다운 · 하루 2회 상한.
  const INT_GATE = { grades: [3, 4], minSessionMs: 300000, minGapMs: 300000, dailyCap: 2, key: "cafeOwnerInt.v1" };
  const intMem = { last: 0, date: "", count: 0, grades: [] };
  const intSessionStart = Date.now();

  function intLoad() {
    let raw = null, usable = false;
    try { raw = localStorage.getItem(INT_GATE.key); usable = true; } catch (e) { usable = false; }
    let st = null;
    if (usable && raw) { try { st = JSON.parse(raw); } catch (e) { st = null; } }
    if (!usable) st = intMem;
    if (!st || typeof st !== "object") st = { last: 0, date: "", count: 0, grades: [] };
    return {
      last: Number(st.last) || 0,
      date: typeof st.date === "string" ? st.date : "",
      count: Number(st.count) || 0,
      grades: Array.isArray(st.grades) ? st.grades.map(Number) : []
    };
  }
  function intSave(st) {
    intMem.last = st.last; intMem.date = st.date; intMem.count = st.count; intMem.grades = st.grades.slice();
    try { localStorage.setItem(INT_GATE.key, JSON.stringify(st)); } catch (e) {}
  }
  function intDayKey() {
    const d = new Date();
    return d.getFullYear() + "-" + (d.getMonth() + 1) + "-" + d.getDate();
  }
  function interstitialCan(grade) {
    try {
      if (!isOnestore()) return false;
      const g = Math.floor(Number(grade));
      if (INT_GATE.grades.indexOf(g) < 0) return false;
      const b = window.__ONESTORE_ADS__;
      if (!b || typeof b.showInterstitial !== "function") return false;
      if (b.isSupported && !b.isSupported("interstitial")) return false;
      if (!onestorePlacement("interstitial")) return false;
      if (Date.now() - (Number(window.__cafeIntSessionStart) || intSessionStart) < INT_GATE.minSessionMs) return false;   // 게임 시작 후 5분 보호
      const st = intLoad();
      const today = intDayKey();
      if (st.date !== today) { st.count = 0; }
      if (st.count >= INT_GATE.dailyCap) return false;
      if (Date.now() - st.last < INT_GATE.minGapMs) return false;
      if (st.grades.indexOf(g) >= 0) return false;     // 등급당 1회
      return true;
    } catch (e) { return false; }
  }
  function interstitialOnGrade(grade) {
    try {
      if (!interstitialCan(grade)) return false;
      const g = Math.floor(Number(grade));
      const st = intLoad();
      const today = intDayKey();
      if (st.date !== today) { st.count = 0; }
      st.date = today;
      st.last = Date.now();
      st.count += 1;
      st.grades.push(g);
      intSave(st);   // 요청 전에 기록 — 응답이 없어도 쿨다운·상한·중복이 지켜진다
      const b = window.__ONESTORE_ADS__;
      const p = b.showInterstitial({ placementId: onestorePlacement("interstitial"), tag: "grade" + g });
      if (p && typeof p.catch === "function") p.catch(function () {});
      gtagEvent("ad_impression", { reward_type: "interstitial", env: "onestore", grade: g });
      return true;
    } catch (e) { return false; }
  }

  // ---------- 웹: H5 보상형(adBreak) · 데모 오버레이 ----------
  function h5Rewarded(type) {
    return new Promise(function (resolve) {
      let rewarded = false, settled = false;
      const done = function (r) { if (!settled) { settled = true; resolve(r); } };
      try {
        window.adBreak({
          type: "reward",
          name: "cafe_owner_" + type,
          beforeReward: function (showAdFn) { try { showAdFn(); } catch (e) { done({ ok: false, reason: "error" }); } },
          adDismissed: function () {},
          adViewed: function () { rewarded = true; },
          adBreakDone: function (info) {
            const status = (info && info.breakStatus) || "done";
            done({ ok: rewarded && status !== "frequencyCapped" && status !== "other", reason: rewarded ? "rewarded" : status });
          }
        });
      } catch (e) { done({ ok: false, reason: "error" }); }
      setTimeout(function () { done({ ok: false, reason: "timeout" }); }, 45000);
    });
  }

  function demoRewarded(type) {
    return new Promise(function (resolve) {
      const sec = AD_CONFIG.demoSeconds || 8;
      const reward = (AD_CONFIG.rewards && AD_CONFIG.rewards[type]) || { title: "보상 시청" };
      const overlay = document.createElement("div");
      overlay.id = "ad-demo-overlay";
      overlay.className = "ad-demo-overlay";
      overlay.innerHTML =
        '<div class="ad-demo-box">' +
          '<div class="ad-demo-kicker">AD · 광고 자리 (데모)</div>' +
          '<div class="ad-demo-emoji">📺</div>' +
          '<div class="ad-demo-title">보상형 광고 준비 중</div>' +
          '<div class="ad-demo-desc">' + reward.title + ' 지급까지 <b id="ad-demo-sec">' + sec + '</b>초</div>' +
          '<div class="ad-demo-bar"><div class="ad-progress" style="--ad-sec:' + sec + 's"></div></div>' +
          '<button type="button" id="ad-demo-cancel" class="ad-demo-cancel">그만 보기</button>' +
        '</div>';
      document.body.appendChild(overlay);
      let left = sec, closed = false;
      const tick = setInterval(function () {
        left -= 1;
        const el = document.getElementById("ad-demo-sec");
        if (el) el.textContent = String(Math.max(0, left));
        if (left <= 0) finish(true);
      }, 1000);
      function finish(ok) {
        if (closed) return;
        closed = true;
        clearInterval(tick);
        overlay.remove();
        resolve({ ok: ok, reason: ok ? "demo" : "canceled" });
      }
      const cancelBtn = document.getElementById("ad-demo-cancel");
      if (cancelBtn) cancelBtn.onclick = function () { finish(false); };
    });
  }

  function init() {
    if (isOnestore()) {
      // 원스토어 Web SDK에는 배너 지면이 없다 — 상·하단 배너 자리를 숨긴다.
      hideAllAdAreas();
      if (!onestoreHasPlacements()) markLimited(); // 지면 발급 전: 광고 없는 보상 지급 금지
      return;
    }
    loadAdSense();
    renderWebBanner("top");
    renderWebBanner("bottom");
  }

  async function showRewarded(placement) {
    const type = placement || "unknown";
    const env = envName();
    const live = env === "onestore" ? onestoreHasPlacements() : adConfigured();
    gtagEvent("ad_reward_click", { reward_type: type, env: env, ad_status: live ? "live" : "pending" });

    if (env === "onestore") {
      if (adsLimited || !onestoreHasPlacements()) return false;
      const ok = await onestoreRewarded(type);
      if (ok) gtagEvent("ad_reward_granted", { reward_type: type, env: "onestore", ad_status: "live" });
      return ok;
    }
    // 승인 전(웹): 광고를 부르지 않고 즉시 지급 → 플레이가 막히지 않는다
    if (!adConfigured()) {
      gtagEvent("ad_reward_granted", { reward_type: type, env: "web", ad_status: "pending" });
      return true;
    }
    let res = null;
    if (AD_CONFIG.h5Rewarded && typeof window.adBreak === "function") {
      const r = await h5Rewarded(type);
      if (r.ok) { res = r; }
      else if (r.reason === "frequencyCapped") return false;
      else res = await demoRewarded(type);
    } else {
      res = await demoRewarded(type);
    }
    const ok = !!(res && res.ok);
    if (ok) gtagEvent("ad_impression", { reward_type: type, env: "web" });
    if (ok) gtagEvent("ad_reward_granted", { reward_type: type, env: "web", ad_status: "live" });
    return ok;
  }

  return { init: init, showRewarded: showRewarded, isOnestore: isOnestore, isLimited: isLimited,
           markLimited: markLimited, env: envName,
           interstitialCan: interstitialCan, interstitialOnGrade: interstitialOnGrade,
           intMilestones: INT_GATE.grades, intMinSessionMs: INT_GATE.minSessionMs,
           intMinGapMs: INT_GATE.minGapMs, intDailyCap: INT_GATE.dailyCap };
})();
window.AdBridge = AdBridge;   // 게임 본문은 window.AdBridge.showRewarded(placement) 계약을 쓴다

(function bootAds() {
  function run() { try { AdBridge.init(); } catch (e) {} }
  if (document.readyState === "complete") run();
  else window.addEventListener("load", run);
})();
</script>"""

BODY_TAIL = """</script>
""" + AD_ENGINE + """
    <!-- PWA-STORE:BEGIN (서비스 워커 등록 — build_web.py 자동 삽입) -->
    <script>
        if ('serviceWorker' in navigator && location.protocol === 'https:') {
            window.addEventListener('load', function () {
                navigator.serviceWorker.register('./sw.js').catch(function () {});
            });
        }
    </script>
    <!-- PWA-STORE:END -->
</body>
</html>
"""


def must_replace(html, old, new, label, count=1):
    n = html.count(old)
    if n != count:
        sys.exit("%s 앵커를 찾지 못했습니다 (발견 %d건)" % (label, n))
    return html.replace(old, new, count)


def main() -> int:
    html = SRC.read_text(encoding="utf-8")

    # 1) head: 메타·OG·canonical·GA4·PWA 배선
    html = must_replace(html, HEAD_OLD, HEAD_EXTRA, "head")

    # 2) 광고 자리 CSS (게임 CSS 끝에 추가)
    html = must_replace(html, "</style>\n</head>", CSS_EXTRA + FOLD_CSS + "</style>\n</head>", "style")

    # 3) 상단 광고 자리 (앱 맨 위, HUD 앞)
    html = must_replace(
        html,
        '<div id="app">\n  <header id="hud"></header>',
        BODY_TOP_AD,
        "app-top",
    )

    # 4) 하단 광고 자리 + 다른 게임·개인정보처리방침 안내 (main 끝)
    html = must_replace(
        html,
        '    <section class="tabpage" id="tab-review"></section>\n  </main>',
        BODY_BOTTOM_AD,
        "main-bottom",
    )

    # 5) init() 끝에 GA4 game_start 이벤트
    html = must_replace(html, INIT_OLD, INIT_NEW, "init-end")

    # 6) 광고 어댑터 + PWA 서비스워커 등록 (게임 스크립트 뒤)
    html = must_replace(html, "</script>\n</body>\n</html>", BODY_TAIL, "body-tail")

    OUT.write_text(html, encoding="utf-8")

    checks = [
        ("GA4 G-NTSP6HP2P4", "G-NTSP6HP2P4" in html and "page_view" in html),
        ("GA4 game_start", '"game_start"' in html),
        ("상단 광고 자리", 'id="ad-top"' in html),
        ("하단 광고 자리", 'id="ad-bottom"' in html),
        ("AD_CONFIG", "const AD_CONFIG = {" in html and "adsenseClient: \"\"" in html),
        ("보상형 adBreak", "type: \"reward\"" in html),
        ("게임 계약 window.AdBridge.showRewarded", "window.AdBridge = AdBridge" in html and "window.AdBridge&&typeof window.AdBridge.showRewarded" in html),
        ("GA4 광고 이벤트 3종", all(k in html for k in ("ad_reward_click", "ad_impression", "ad_reward_granted"))),
        ("보상 placement 3종", all(k in html for k in ("offline_double", "hire_refresh", "rush_boost"))),
        ("원스토어 분기", "isOnestore" in html and "__ONESTORE_ADS__" in html and "interstitialOnGrade" in html),
        ("PWA manifest", 'rel="manifest"' in html),
        ("서비스워커 등록", "navigator.serviceWorker.register" in html),
        ("canonical", "https://mkkplus1-star.github.io/cafe-owner-game/" in html),
        ("원문 보존(설정 상수)", "var MIN_WAGE = 10700;" in html and "PRICE_BASE = 2850" in html),
        ("원문 보존(저장 키)", 'var SAVE_KEY = "cafeSajangSaveV1";' in html),
        ("원문 보존(등급)", "프랜차이즈 본점" in html and "동네 카페" in html),
    ]
    for name, ok in checks:
        print(("OK   " if ok else "FAIL ") + name)
    print("index.html:", OUT.stat().st_size, "bytes")
    return 0 if all(ok for _, ok in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
