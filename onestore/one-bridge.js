// 원스토어(ONE store) Web 상품 전용 브리지 — 《카페 사장 키우기》.
// - 원스토어 앱 웹뷰에서 로드되는 페이지에만 포함된다(일반 웹에서는 initializeAsync 가
//   { err: "Platform Not Supported" } 를 돌려주고 아무 것도 하지 않는다).
// - 게임 코드는 window.__ONESTORE_ADS__ 를 발견하면 원스토어 광고 경로로 분기한다(AD_CONFIG.mode = 'onestore').
// - 광고 지면 ID(placementId)는 ONEconsole > 앱 수익화 > 인앱 광고 에서 게임별로 발급된 값.
//   2026-12-17 발급분을 아래 PLACEMENTS 에 넣었다 — 값이 없으면 게임이 배너 자리를 숨기고
//   광고 보상 요청을 하지 않는다(광고 없는 보상 지급 방지).
import { createSDK } from "https://h5sdk.onestore.net/lib/v1.2.0/onestore-h5-sdk.min.js";

// 지면 ID — ONEconsole > 앱 수익화 > 인앱 광고 에서 발급된 상용 ID (2026-12-17 발급분).
// 보상형 3종(offline_double · hire_refresh · rush_boost)은 리워드 지면 1개를 공용으로 쓴다(시청 1회 = 노출 1회).
// 힌트: interstitial 은 게임 내 7일마다(첫 노출은 시작 5분 경과·Day 7 이후) 일일 정산 팝업이 닫힌 뒤,
//       300초 간격·하루 2회 상한으로만 노출.
const PLACEMENTS = {
  offline_double: "xAAAU-D7HW-XQDH-YP7B",
  hire_refresh: "xAAAU-D7HW-XQDH-YP7B",
  rush_boost: "xAAAU-D7HW-XQDH-YP7B",
  interstitial: "xCYS2-XUY6-HXCF-UUYE"
};

const sdk = createSDK();

// 이벤트 리스너는 initializeAsync() 이전에 등록한다.
sdk.on("pause", function () {
  // 광고·백그라운드 전환: 게임 저장 훅을 한 번 흔들어 준다.
  try { window.dispatchEvent(new Event("pagehide")); } catch (e) {}
});
sdk.on("resume", function () {});
sdk.on("exit", function () {
  // 앱이 게임 화면을 닫기 직전 — 저장은 0.5초 안에 동기로 끝나야 한다.
  try { window.dispatchEvent(new Event("pagehide")); } catch (e) {}
  try { document.dispatchEvent(new Event("visibilitychange")); } catch (e) {}
});
try {
  // 인게임 팝업이 열려 있으면 백키를 게임이 소비한다. 기본은 앱 종료 확인 팝업에 맡긴다.
  sdk.onBackPressed(function () {
    return !!(window.__ONESTORE_BACK_CONSUME__ && window.__ONESTORE_BACK_CONSUME__());
  });
} catch (e) {}

// 초기화 상태 — 게임이 '광고를 누른 시점'에 준비가 끝났는지 확인하고, 실패 사유를 구분해 안내할 수 있게 한다.
// idle → ready | unsupported(일반 브라우저 등) | failed(앱 응답 없음)
let initState = "idle";

window.__ONESTORE_ADS__ = {
  placements: PLACEMENTS,
  initState: function () { return initState; },
  isReady: function () { return initState === "ready"; },
  getDiag: function () {
    // 진단용 — 게임 화면에서는 쓰지 않는다(콘솔·검증 스크립트용).
    let platform = "", rewarded = false;
    try { platform = sdk.getPlatform(); } catch (e) {}
    try { rewarded = !!sdk.ads.isSupported("rewarded"); } catch (e) {}
    return { state: initState, platform: platform, rewarded: rewarded, placements: PLACEMENTS };
  },
  isSupported: function (type) {
    try { return type ? sdk.ads.isSupported(type) : sdk.ads.isSupported(); } catch (e) { return false; }
  },
  showRewarded: function (opt) {
    try {
      return sdk.ads.showRewardedAsync({ placementId: opt.placementId, requestId: opt.requestId })
        .catch(function (e) { return { status: "failed", reason: (e && e.reason) || "error" }; });
    } catch (e) { return Promise.resolve({ status: "failed", reason: "error" }); }
  },
  showInterstitial: function (opt) {
    try {
      return sdk.ads.showInterstitialAsync({ placementId: opt.placementId })
        .catch(function (e) { return { status: "failed", reason: (e && e.reason) || "error" }; });
    } catch (e) { return Promise.resolve({ status: "failed", reason: "error" }); }
  },
  getRewardStatus: function (requestId) {
    try {
      return sdk.ads.getRewardStatusAsync({ requestId: requestId })
        .catch(function (e) { return { status: "failed", reason: (e && e.reason) || "error" }; });
    } catch (e) { return Promise.resolve({ status: "failed", reason: "error" }); }
  }
};

function applySafeArea(area) {
  if (!area) return;
  try {
    const root = document.documentElement;
    if (area.top) root.style.setProperty("--ost-safe-top", area.top + "px");
    if (area.bottom) {
      // 게임 CSS(#tabs·모달·토스트)가 쓰는 하단 안전 여백 변수에 그대로 연결한다.
      root.style.setProperty("--ost-safe-bottom", area.bottom + "px");
      root.style.setProperty("--bottom-padding", area.bottom + "px");
    }
  } catch (e) {}
}

sdk.initializeAsync()
  .then(function (info) {
    if (info && info.err) { initState = "unsupported"; return; }   // 일반 브라우저 — 웹 동작 그대로
    initState = "ready";
    applySafeArea(info && info.safeArea);
    sdk.setLoadingProgress(100);            // 단일 HTML — 로딩은 즉시 끝난다
    return sdk.startGameAsync().catch(function () {});
  })
  .catch(function (e) {
    // 초기화 실패(앱 응답 없음 등)해도 게임은 계속 돈다. 광고만 비활성.
    initState = "failed";
    console.warn("[onestore] initializeAsync 실패", e && e.reason);
  });
