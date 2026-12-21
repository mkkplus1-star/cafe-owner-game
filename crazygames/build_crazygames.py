#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the CrazyGames edition of 《Coffee Shop Tycoon: US Edition》 (English).

Input : ../en/index.html (unchanged English web build)
        cg-bridge.js     (CrazyGames HTML5 SDK v3 bridge, inlined)
Output: index.html
        coffee-shop-tycoon-crazygames.zip

Changes vs. en/index.html
  - head: GA4 + PWA-STORE-HEAD + Playgama adapter removed → CrazyGames SDK v3 + bridge inline
  - ads: AdSense / ONE store / Playgama code removed → rewarded ads via CrazyGames SDK,
    midgame ad after day-end reports (every 3rd day or a cafe tier-up day)
  - cross-promotion removed: "More free games"/privacy footer, ad slot placeholders
  - PWA service worker registration removed
  - gameplayStart/gameplayStop on modal/pause changes, happytime on top-tier (Franchise Flagship)
  - simulation frozen while a CrazyGames video ad is requested / on screen
Game rules, numbers, texts and layout are untouched.
"""
import os, re, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, 'en', 'index.html')
OUT = os.path.join(HERE, 'index.html')
BRIDGE = os.path.join(HERE, 'cg-bridge.js')
ZIP = os.path.join(HERE, 'coffee-shop-tycoon-crazygames.zip')

CG_HEAD = (
    '    <!-- CrazyGames HTML5 SDK v3 (must load before the game code) -->\n'
    '    <script src="https://sdk.crazygames.com/crazygames-sdk-v3.js"></script>\n'
    '    <script id="crazygames-sdk-bridge">\n@@BRIDGE@@\n    </script>\n'
)

AD_MODULE = r'''<!-- CrazyGames build: rewarded ads through the CrazyGames HTML5 SDK v3 (window.CG). No AdSense, ONE store or third-party ad code. -->
<script>
/* ================================================================
   Ad slots — CrazyGames HTML5 SDK v3 (window.CG)
   - The game uses the window.AdBridge.showRewarded(placement) → Promise<boolean> contract.
     placement: offline_double | hire_refresh | rush_boost
   - A rewarded ad grants the reward only after adFinished. adError (adblock / adsDisabled /
     unfilled / adCooldown) → false, with a clear toast, and the game keeps running.
   - If the SDK is missing, blocked or disabled the game stays playable (pre-approval fallback = true).
   - No banner slots in this build.
   ================================================================ */
function gtagEvent() {}

const AdBridge = (function () {
  let lastFailureMessage = "";
  function failMessage(code) {
    const map = {
      adsDisabled: "Ads are not available right now. Please try again later.",
      unfilled: "No ad is available right now. Please try again later.",
      adblock: "An ad blocker is preventing ads from showing. Please try again later.",
      adCooldown: "An ad was just shown. Please try again in a few minutes.",
      notReady: "Ads are not ready yet. Please try again shortly.",
      busy: "An ad is already loading. Please wait a moment.",
      timeout: "The ad did not respond. Please try again shortly.",
      error: "Something went wrong with the ad. Please try again shortly.",
      other: "The ad could not be loaded. Please try again shortly."
    };
    return map[code] || map.other;
  }
  async function showRewarded(placement) {
    lastFailureMessage = "";
    const ready = await CG.whenReady(8000);
    if (!ready) return true;          // SDK unavailable → never block play
    const r = await CG.requestAd("rewarded");
    if (r && r.ok) return true;
    lastFailureMessage = failMessage((r && r.code) || "other");
    return false;
  }
  function init() {
    try { document.querySelectorAll(".ad-slot").forEach(function (el) { el.style.display = "none"; }); } catch (e) {}
  }
  function isOnestore() { return false; }
  function isLimited() { return false; }
  function markLimited() {}
  function env() { return "crazygames"; }
  return { init: init, showRewarded: showRewarded, isOnestore: isOnestore, isLimited: isLimited,
           markLimited: markLimited, env: env,
           get lastFailureMessage() { return lastFailureMessage; } };
})();
window.AdBridge = AdBridge;   // The game uses the window.AdBridge.showRewarded(placement) contract

(function bootAds() {
  function run() { try { AdBridge.init(); } catch (e) {} }
  if (document.readyState === "complete") run();
  else window.addEventListener("load", run);
})();
</script>'''

HOOKS = r'''<script id="crazygames-hooks">
// ===== CrazyGames: gameplay start/stop · happytime · midgame ad after day-end reports =====
(function () {
  let pendingMidgame = false;

  function cgPlaying() {
    try { return !!(typeof S !== "undefined" && S && !modalOpen && !paused); } catch (e) { return false; }
  }
  function cgSync() { if (cgPlaying()) CG.gameplayStart(); else CG.gameplayStop(); }

  function firePendingMidgame() {
    if (!pendingMidgame) return;
    if (typeof modalOpen !== "undefined" && modalOpen) return;
    if (typeof modalQueue !== "undefined" && modalQueue.length) return;
    pendingMidgame = false;
    try { CG.requestAd("midgame"); } catch (e) {}
  }

  function watch() {
    var mw = document.getElementById("modalWrap");
    if (mw && window.MutationObserver) {
      new MutationObserver(function () {
        cgSync();
        if (!modalOpen) firePendingMidgame();
      }).observe(mw, { attributes: true, attributeFilter: ["class"] });
    }
    cgSync();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", watch); else watch();

  // pauseOn/pauseOff are the only ways the sim freezes (pause button) → mirror into gameplay events
  if (typeof window.setPaused === "function") {
    var _origSetPaused = window.setPaused;
    window.setPaused = function () { var r = _origSetPaused.apply(this, arguments); try { cgSync(); } catch (e) {} return r; };
  }

  // Day-end report: queue a midgame ad on a cafe tier-up day or every 3rd day (after all popups close)
  if (typeof window.reportModal === "function") {
    var _origReportModal = window.reportModal;
    window.reportModal = function (report, gradeUp) {
      try {
        var isTierUp = gradeUp !== null && gradeUp !== undefined;
        if (isTierUp || (report && report.day && report.day % 3 === 0)) pendingMidgame = true;
      } catch (e) {}
      return _origReportModal.apply(this, arguments);
    };
  }

  // Top tier ("Franchise Flagship", tier index 4) → CrazyGames celebration (used sparingly)
  if (typeof window.gradeUpModal === "function") {
    var _origGradeUpModal = window.gradeUpModal;
    window.gradeUpModal = function (g) {
      var r = _origGradeUpModal.apply(this, arguments);
      try { if (Number(g) >= 4) CG.happytime(); } catch (e) {}
      return r;
    };
  }
})();
</script>
'''


def rep(s, old, new, count=1, label=''):
    c = s.count(old)
    if c != count:
        sys.exit('replace mismatch [%s]: found %d expected %d :: %r' % (label, c, count, old[:90]))
    return s.replace(old, new)


def main():
    html = open(SRC, encoding='utf-8').read()
    bridge = open(BRIDGE, encoding='utf-8').read().strip('\n')

    # 0) SEO/OG tags that point at the external web edition (canonical, hreflang, og:url, og:image, ld+json)
    #    Share URL constant: keep the variable but drop the external address (this bundle runs on CrazyGames)
    html = rep(html, 'var SHARE_URL = "https://mkkplus1-star.github.io/cafe-owner-game/en/";', 'var SHARE_URL = "";', 1, 'share url')
    html = re.sub(r'^.*mkkplus1-star\.github\.io.*\n', '', html, flags=re.M)

    # 1) Playgama adapter script tag
    html = re.sub(r'<!-- Playgama Ads adapter[^\n]*\n<script src="playgama-ads\.js"></script>\n\n?', '', html, count=1)

    # 2) GA4 → CrazyGames SDK v3 + bridge; drop PWA-STORE head (manifest/icons are outside the bundle)
    i = html.find('    <!-- GA4: visit and pageview tracking -->')
    if i < 0:
        sys.exit('GA4 block not found')
    j = html.find('    <!-- PWA-STORE-HEAD:END -->\n', i)
    if j < 0:
        sys.exit('PWA-STORE-HEAD end not found')
    j += len('    <!-- PWA-STORE-HEAD:END -->\n')
    html = html[:i] + CG_HEAD.replace('@@BRIDGE@@', bridge) + html[j:]

    # 3) ad slot placeholders + cross-promo footer
    html = rep(html, '  <!-- Top ad slot (placeholder until AdSense approval) -->\n  <div class="ad-slot" id="ad-top" role="complementary" aria-label="Advertisement"></div>\n', '', 1, 'ad-top')
    html = rep(html, '    <!-- Bottom ad slot (placeholder until AdSense approval) -->\n    <div class="ad-slot" id="ad-bottom" role="complementary" aria-label="Advertisement"></div>\n', '', 1, 'ad-bottom')
    html = re.sub(r'    <details class="cross-promo cross-promo-fold">.*?</details>\n', '', html, count=1, flags=re.S)
    html = re.sub(r'    <p class="site-foot">[^\n]*\n', '', html, count=1)
    html = re.sub(r'<style[^>]*>(?:(?!</style>).)*cross-promo(?:(?!</style>).)*</style>\n', '', html, count=2)

    # 4) old ads module → CrazyGames ad module (in place)
    start = html.find('<!-- Ad slots (AdSense banner + rewarded/interstitial adapter) — kept separate from game logic and balance (auto-inserted by build_web.py) -->')
    if start < 0:
        sys.exit('ads module comment not found')
    end = html.find('</script>\n', start)
    if end < 0:
        sys.exit('ads module end not found')
    end += len('</script>\n')
    html = html[:start] + AD_MODULE + '\n' + html[end:]

    # 5) PWA service-worker registration block → removed
    i = html.find('    <!-- PWA-STORE:BEGIN (service worker registration — auto-inserted by build_web.py) -->')
    if i < 0:
        sys.exit('PWA-STORE block not found')
    j = html.find('<!-- PWA-STORE:END -->\n', i)
    if j < 0:
        sys.exit('PWA-STORE end not found')
    j += len('<!-- PWA-STORE:END -->\n')
    html = html[:i] + html[j:]

    # 6) freeze the simulation while a CrazyGames video ad is requested / on screen
    html = rep(html,
        'function tick(){\n  if(!S)return;\n  if(paused){',
        'function tick(){\n  if(!S)return;\n  if(window.CG && CG.adBusy)return; /* CrazyGames: frozen while a video ad is requested/on screen */\n  if(paused){', 1, 'tick guard')

    # 7) rewarded-ad failure toast uses the CrazyGames error reason
    html = rep(html,
        '      else toast("Watch the ad to the end to claim the reward.");',
        '      else toast(window.AdBridge&&window.AdBridge.lastFailureMessage?window.AdBridge.lastFailureMessage:"Watch the ad to the end to claim the reward.");', 1, 'fail toast')

    # 8) CrazyGames hooks before </body>
    html = rep(html, '</body>', HOOKS + '</body>', 1, 'hooks insert')

    low = html.lower()
    for bad in ('googletagmanager', 'adsbygoogle', 'playgama', 'mkkplus1-star.github.io', 'serviceworker', 'onestore/build'):
        if bad in low:
            sys.exit('leftover removed reference: %s' % bad)

    open(OUT, 'w', encoding='utf-8').write(html)
    with zipfile.ZipFile(ZIP, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(OUT, 'index.html')
    print('wrote', OUT, len(html.encode('utf-8')), 'bytes')
    print('wrote', ZIP, os.path.getsize(ZIP), 'bytes')


if __name__ == '__main__':
    main()
