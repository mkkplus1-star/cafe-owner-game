/* ==========================================================================
   Playgama Ad 어댑터 — 웹 빌드(mkkplus1-star.github.io/<게임>/) 전용
   --------------------------------------------------------------------------
   - CLID 가 비어 있으면 스크립트조차 내려받지 않는다 → 지금 붙여도 기존 동작·수익 변화 0.
   - /onestore/ · /toss/ 빌드에서는 절대 동작하지 않는다(브리지 플래그로 차단).
   - 보상 지급은 'rewarded' 이벤트에서만. 'closed' 는 재개 신호일 뿐이다.
   - SDK: https://playgama.com/ads/v0.3.js?clid=...  (문서: wiki.playgama.com/playgama-ad)
   ========================================================================== */
window.PlaygamaAds = (function () {
  var CLID = '';            // TODO Playgama 대시보드 발급값: p_xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
  var GAME_ID = '';         // TODO 게임 식별자(리포트 'Games' 탭에 이 이름으로 집계): 예 'pro-reporter'
  var loadPromise = null;
  var inited = false;

  function isOtherStore() {
    return !!(window.__ONESTORE_ADS__ || window.__ONESTORE_BUILD__ || window.__AIT_ADS__ || window.__APPS_IN_TOSS__);
  }
  function enabled() { return !!CLID && !isOtherStore() && typeof document !== 'undefined'; }

  function load() {
    if (!enabled()) return Promise.resolve(false);
    if (loadPromise) return loadPromise;
    loadPromise = new Promise(function (resolve) {
      var s = document.createElement('script');
      s.src = 'https://playgama.com/ads/v0.3.js?clid=' + encodeURIComponent(CLID);
      s.async = true;
      s.onload = function () {
        (async function () {
          try {
            if (!window.pgAds) return resolve(false);
            await window.pgAds.init(GAME_ID ? { gameId: GAME_ID } : undefined);
            inited = true;
            resolve(true);
          } catch (e) { resolve(false); }
        })();
      };
      s.onerror = function () { resolve(false); };
      document.head.appendChild(s);
    });
    return loadPromise;
  }

  /* 보상형: resolve('rewarded' | 'closed' | 'empty' | 'error')
     'rewarded' 일 때만 보상을 지급한다. */
  function showRewarded(gameId) {
    if (gameId) GAME_ID = gameId;
    return load().then(function (ok) {
      if (!ok || !inited) return 'error';
      return new Promise(function (resolve) {
        var settled = false, granted = false;
        function done(v) { if (settled) return; settled = true; resolve(v); }
        window.pgAds.requestOutOfPageAd('rewarded').then(function (ad) {
          if (!ad) return done('error');
          ad.addEventListener('rewarded', function () { granted = true; });
          ad.addEventListener('closed', function () { done(granted ? 'rewarded' : 'closed'); });
          ad.addEventListener('empty', function () { done('empty'); });
          if (ad.state === 'ready') ad.show();
          else if (ad.state === 'empty') done('empty');
          else ad.addEventListener('ready', function () { try { ad.show(); } catch (e) { done('error'); } });
        }).catch(function () { done('error'); });
      });
    });
  }

  /* 전면광고: 게임 흐름이 멈추지 않도록 반드시 resolve 후 재개한다. */
  function showInterstitial(gameId) {
    if (gameId) GAME_ID = gameId;
    return load().then(function (ok) {
      if (!ok || !inited) return 'error';
      return new Promise(function (resolve) {
        var settled = false;
        function done(v) { if (settled) return; settled = true; resolve(v); }
        window.pgAds.requestOutOfPageAd('interstitial').then(function (ad) {
          if (!ad) return done('error');
          ad.addEventListener('closed', function () { done('closed'); });
          ad.addEventListener('empty', function () { done('empty'); });
          if (ad.state === 'ready') ad.show();
          else if (ad.state === 'empty') done('empty');
          else ad.addEventListener('ready', function () { try { ad.show(); } catch (e) { done('error'); } });
        }).catch(function () { done('error'); });
      });
    });
  }

  /* 배너: 기존 #ad-top / #ad-bottom 컨테이너에 그대로 렌더.
     재고 없으면 컨테이너를 접어 빈 영역을 남기지 않는다. */
  function mountBanner(elId, type, sizes) {
    return load().then(function (ok) {
      if (!ok || !inited) return false;
      var el = document.getElementById(elId);
      if (!el) return false;
      return window.pgAds.requestPageAd({
        el: elId,
        type: type || 'banner_1',
        sizes: sizes || [[300, 250], [320, 100], 'fluid']
      }).then(function (ad) {
        if (!ad) return false;
        ad.addEventListener('empty', function () {
          el.innerHTML = '';
          if (el.classList) el.classList.add('hidden');
        });
        return true;
      }).catch(function () { return false; });
    });
  }

  return {
    enabled: enabled,
    load: load,
    showRewarded: showRewarded,
    showInterstitial: showInterstitial,
    mountBanner: mountBanner
  };
})();
