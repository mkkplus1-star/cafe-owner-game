/* ============================================================================
 * CrazyGames HTML5 SDK v3 bridge — shared by the three CrazyGames builds
 * (World War: Superpower 1870 · Human or AI? · Coffee Shop Tycoon: US Edition)
 *
 * Loaded inline right after the CrazyGames SDK v3 script tag in <head>.
 * (No closing script-tag text may appear in a comment inside an inline script.)
 * Exposes window.CG:
 *   CG.init()           — awaits CrazyGames.SDK.init(); safe on any host (local / disabled)
 *   CG.gameplayStart()  — game is in active gameplay (sent to SDK once ready)
 *   CG.gameplayStop()   — game is on a break (menu / modal / pause / ending)
 *   CG.happytime()      — special achievement celebration (used sparingly)
 *   CG.requestAd(type)  — 'rewarded' | 'midgame' → Promise<{ok, code, message}>
 *   CG.whenReady(ms)    — Promise<boolean>; resolves when SDK is ready or unavailable
 *   CG.isAudioMuted()   — true when platform setting muteAudio=true or an ad is on screen
 *
 * Behaviour when the SDK is missing / blocked / disabled (e.g. adblock, file://):
 *   nothing throws, gameplay events are dropped, requestAd() resolves {ok:false, code:'notReady'}
 *   and the game code decides its own fallback so play is never blocked.
 * ========================================================================== */
(function () {
  'use strict';
  var CG = {
    env: 'unknown',
    ready: false,       // SDK initialised and usable
    failed: false,      // SDK missing / disabled / init failed
    available: false,
    desired: false,     // game says: in gameplay
    sent: false,        // last state sent to the SDK
    adActive: false,    // an ad is on screen (requested → started → finished/error)
    adBusy: false,      // an ad request is pending or playing
    sdkMute: false,     // platform setting muteAudio
    audioMuted: false,  // effective mute (setting or ad)
    adsDisabled: false, // set after an adError with code adsDisabled (e.g. Basic Launch)
    lastAdError: null,
    lastSentAt: 0,      // SDK throttles gameplay events to 1/sec — debounce below
    _flushTimer: null,
    _sdk: null
  };
  window.CG = CG;

  function sdk() {
    try { return (window.CrazyGames && window.CrazyGames.SDK) || null; } catch (e) { return null; }
  }
  function callDirect(name) {
    try {
      if (CG._sdk && CG._sdk.game && typeof CG._sdk.game[name] === 'function') CG._sdk.game[name]();
    } catch (e) {}
  }
  function callGame(name) {
    if (CG.ready) callDirect(name);
  }
  function flushGameplay() {
    var target = !!(CG.ready && CG.desired && !CG.adActive);
    if (target === CG.sent) return;
    var wait = 1100 - (Date.now() - CG.lastSentAt);
    if (CG._flushTimer) { clearTimeout(CG._flushTimer); CG._flushTimer = null; }
    if (wait > 0) {
      // SDK drops gameplayStart/Stop calls that arrive within 1s of the previous one → coalesce.
      CG._flushTimer = setTimeout(function () { CG._flushTimer = null; flushGameplay(); }, wait);
      return;
    }
    CG.sent = target;
    CG.lastSentAt = Date.now();
    callGame(target ? 'gameplayStart' : 'gameplayStop');
  }
  CG.gameplayStart = function () { CG.desired = true; flushGameplay(); };
  CG.gameplayStop = function () { CG.desired = false; flushGameplay(); };
  CG.happytime = function () { if (CG.ready && !CG.adActive) callGame('happytime'); };

  function applyAudio() {
    var m = !!(CG.sdkMute || CG.adActive);
    CG.audioMuted = m;
    try { if (typeof window.__cgAudioMute === 'function') window.__cgAudioMute(m); } catch (e) {}
  }
  CG.applyAudio = applyAudio;
  CG.isAudioMuted = function () { return CG.audioMuted; };

  function onSettings(settings) {
    if (settings && typeof settings.muteAudio === 'boolean') {
      CG.sdkMute = settings.muteAudio;
      applyAudio();
    }
  }

  CG.init = function () {
    var s = sdk();
    if (!s || typeof s.init !== 'function') { CG.failed = true; CG.env = 'missing'; return; }
    CG._sdk = s;
    var p;
    try { p = s.init(); } catch (e) { CG.failed = true; CG.env = 'error'; return; }
    Promise.resolve(p).then(function () {
      var env = 'disabled';
      try { env = s.environment || 'disabled'; } catch (e) { env = 'disabled'; }
      CG.env = env;
      if (env === 'disabled') { CG.failed = true; CG.available = false; return; }
      CG.ready = true;
      CG.available = true;
      // In-game loading events (optional; only after init — calls before init throw in SDK v3)
      callDirect('loadingStart');
      setTimeout(function () { callDirect('loadingStop'); }, 0);
      try {
        var g = s.game;
        if (g) {
          if (g.settings) onSettings(g.settings);
          if (typeof g.addSettingsChangeListener === 'function') g.addSettingsChangeListener(onSettings);
        }
      } catch (e) {}
      applyAudio();
      flushGameplay();
    }).catch(function () { CG.failed = true; CG.available = false; });
  };

  CG.whenReady = function (ms) {
    if (CG.ready) return Promise.resolve(true);
    if (CG.failed) return Promise.resolve(false);
    return new Promise(function (resolve) {
      var t0 = Date.now();
      var iv = setInterval(function () {
        if (CG.ready) { clearInterval(iv); resolve(true); }
        else if (CG.failed || Date.now() - t0 > (ms || 8000)) { clearInterval(iv); resolve(false); }
      }, 100);
    });
  };

  CG.hasAdblock = function () {
    return new Promise(function (resolve) {
      try {
        if (!CG.ready || !CG._sdk || !CG._sdk.ad || typeof CG._sdk.ad.hasAdblock !== 'function') return resolve(false);
        Promise.resolve(CG._sdk.ad.hasAdblock()).then(function (v) { resolve(!!v); }).catch(function () { resolve(false); });
      } catch (e) { resolve(false); }
    });
  };

  // type: 'rewarded' | 'midgame' — resolves {ok:true, code:'finished'} or {ok:false, code, message}
  CG.requestAd = function (type) {
    return new Promise(function (resolve) {
      var ad = null;
      try { ad = CG.ready && CG._sdk && CG._sdk.ad; } catch (e) { ad = null; }
      if (!ad || typeof ad.requestAd !== 'function') return resolve({ ok: false, code: 'notReady' });
      if (CG.adBusy) return resolve({ ok: false, code: 'busy' });
      CG.adBusy = true;
      var settled = false;
      var timer = setTimeout(function () { finish({ ok: false, code: 'timeout' }); }, 120000);
      function finish(res) {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        CG.adBusy = false;
        CG.adActive = false;
        if (res && res.code === 'adsDisabled') CG.adsDisabled = true;
        if (!res.ok) CG.lastAdError = res.code || 'other';
        applyAudio();
        flushGameplay();
        resolve(res);
      }
      try {
        ad.requestAd(type, {
          adStarted: function () {
            CG.adActive = true;
            applyAudio();       // mute in-game audio while the ad plays
            flushGameplay();    // gameplayStop during the ad
          },
          adFinished: function () { finish({ ok: true, code: 'finished' }); },
          adError: function (err) {
            finish({ ok: false, code: (err && (err.code || err.reason)) || 'other', message: (err && err.message) || '' });
          }
        });
      } catch (e) { finish({ ok: false, code: 'error' }); }
    });
  };

  function boot() { try { CG.init(); } catch (e) { CG.failed = true; CG.env = 'error'; } }
  // The local SDK adapter appends its overlay to <body>, so wait until the DOM exists.
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
